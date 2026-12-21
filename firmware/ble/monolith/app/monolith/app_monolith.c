/*
 * Monolith application: the pack model, the 1 Hz supervision tick, the
 * notification schedule, Settings and Commands, and the pairing window.
 * Everything here runs in the BLEAppUtil task.
 *
 * Contract: docs/app/ble-gatt-spec.md (protocol 1.1) and
 * docs/app/firmware-interface.md. Reference behaviour: app/FakePack.
 *
 * Bring-up stage 2: the pack values are stand-ins (pack_model.c). Nothing
 * here opens I2C, so this image is never a second master on the gauge bus.
 */
#include <stdarg.h>
#include <stdio.h>
#include <string.h>

#include <ti/drivers/Power.h>
#include <ti/drivers/dpl/ClockP.h>

#include "ti_ble_config.h"
#include "ti/ble/stack_util/icall/app/icall_ble_api.h"
#include "ti/ble/app_util/framework/bleapputil_api.h"
#include "ti/ble/app_util/menu/menu_module.h"
#include <app_main.h>

#include "monolith_gatt.h"
#include "pack_model.h"
#if MONO_GAUGE
#include "pack_bus.h"
#endif

/* ---- Tunables ------------------------------------------------------------ */
#define TICK_MS                     1000
#define STATUS_HEARTBEAT_S          5       /* spec: at least every 10 s; the app gives up at 15 s */
#define TEMPS_PERIOD_ATTACHED_S     5
#define TEMPS_PERIOD_IDLE_S         60
#define IDLE_DROP_S                 60      /* spec 7: no subscriptions for 60 s */
#define PAIRING_WINDOW_S            120     /* spec 6 */
#define RESET_DELAY_MS              300     /* lets the Command Result go out first */
#define DROP_DELAY_MS               300
#define GAUGE_FAULT_AFTER_S         5       /* no good gauge read for this long sets GAUGE_FAULT */

#ifndef MONO_GAUGE
#define MONO_GAUGE 0
#endif

/* Dev builds also open the pairing window for 2 minutes after every reset,
 * so a phone that lost its bond can pair again without a cable (stage 3
 * opens it on cable attach, as the spec says). 0 to turn off. */
#ifndef MONO_PAIRING_AFTER_BOOT
#define MONO_PAIRING_AFTER_BOOT 1
#endif

/* Settings record in NV (spec 4.5: persisted with a CRC). */
#define MONO_NV_SETTINGS        BLE_NVID_CUST_START
#define SETTINGS_NV_MAGIC       0x4D53      /* "MS" */

typedef struct
{
    uint16_t magic;
    uint8_t  data[MONO_LEN_SETTINGS];
    uint16_t crc;
} SettingsNv;

/* ---- State --------------------------------------------------------------- */
static MonoPack pack;

static uint16_t connHandle = LINKDB_CONNHANDLE_INVALID;
static uint32_t connectedS;
static uint32_t unsubscribedS;
static bool     eraseBondsOnDisconnect;

static uint32_t pairingUntilS;      /* uptime at which the window closes */
static uint8_t  pairingModeSet = 0xFF;

static uint8_t  lastStatus[MONO_LEN_STATUS];
static uint8_t  lastPorts[MONO_LEN_PORTS];
static uint8_t  lastTemps[MONO_LEN_TEMPERATURES];
static uint8_t  lastSoc = 0xFF;
static uint32_t lastStatusSentS;
static uint32_t lastTempsSentS;
static bool     statusEverSent, tempsEverSent;

static ClockP_Struct tickClock, resetClock, dropClock;

/* ---- Logging ------------------------------------------------------------- */
/* One line to the UART log and, if the phone subscribed, the Debug Log
 * characteristic (spec 4.8: one line per notification, at most 48 bytes). */
static void monoLog(const char *fmt, ...)
{
    char line[MONO_LEN_DEBUG_LOG_MAX + 1];
    va_list ap;
    va_start(ap, fmt);
    int n = vsnprintf(line, sizeof(line), fmt, ap);
    va_end(ap);
    if (n < 0)
    {
        return;
    }
    if (n > MONO_LEN_DEBUG_LOG_MAX)
    {
        n = MONO_LEN_DEBUG_LOG_MAX;
    }
    MenuModule_printf(APP_MENU_PROFILE_STATUS_LINE, 0, "%s", line);
    MonoGatt_notify(MONO_CHAR_DEBUG_LOG, (const uint8_t *)line, (uint16_t)n);
}

/* ---- Settings in NV ------------------------------------------------------ */
static uint16_t crc16(const uint8_t *d, uint16_t n)
{
    uint16_t crc = 0xFFFF;
    while (n--)
    {
        crc ^= (uint16_t)(*d++) << 8;
        for (int i = 0; i < 8; i++)
        {
            crc = (crc & 0x8000) ? (uint16_t)((crc << 1) ^ 0x1021) : (uint16_t)(crc << 1);
        }
    }
    return crc;
}

static void settingsLoad(void)
{
    SettingsNv nv;
    MonoSettings s;
    if (osal_snv_read(MONO_NV_SETTINGS, sizeof(nv), &nv) == SUCCESS &&
        nv.magic == SETTINGS_NV_MAGIC &&
        nv.crc == crc16(nv.data, sizeof(nv.data)) &&
        Mono_parseSettings(nv.data, sizeof(nv.data), &s))
    {
        pack.settings = s;
        monoLog("Settings loaded from flash");
    }
    else
    {
        MonoSettings_defaults(&pack.settings);
        monoLog("Settings: defaults (no valid record)");
    }
}

static void settingsSave(void)
{
    SettingsNv nv;
    nv.magic = SETTINGS_NV_MAGIC;
    Mono_encodeSettings(&pack.settings, nv.data);
    nv.crc = crc16(nv.data, sizeof(nv.data));
    if (osal_snv_write(MONO_NV_SETTINGS, sizeof(nv), &nv) != SUCCESS)
    {
        monoLog("Settings: flash write failed");
    }
}

/* ---- Pairing window (spec 6) --------------------------------------------- */
static uint8_t bondCount(void)
{
    uint8_t n = 0;
    GAPBondMgr_GetParameter(GAPBOND_BOND_COUNT, &n);
    return n;
}

static void pairingUpdate(void)
{
    bool open = (bondCount() == 0) || (pack.uptime_s < pairingUntilS);
    uint8_t mode = open ? GAPBOND_PAIRING_MODE_WAIT_FOR_REQ : GAPBOND_PAIRING_MODE_NO_PAIRING;
    pack.pairing_window = open;
    if (mode != pairingModeSet)
    {
        GAPBondMgr_SetParameter(GAPBOND_PAIRING_MODE, sizeof(mode), &mode);
        pairingModeSet = mode;
        monoLog(open ? "Pairing window open" : "Pairing window closed");
    }
}

/* ---- Publishing ---------------------------------------------------------- */
static void publishStatic(void)
{
    uint8_t buf[MONO_LEN_PACK_LIFE];
    uint16_t n;

    n = Mono_encodeProtocolVersion(buf);
    MonoGatt_setValue(MONO_CHAR_PROTOCOL_VERSION, buf, n);
    n = Mono_encodeGaugeHealth(&pack, buf);
    MonoGatt_setValue(MONO_CHAR_GAUGE_HEALTH, buf, n);
    n = Mono_encodePackLife(&pack, buf);
    MonoGatt_setValue(MONO_CHAR_PACK_LIFE, buf, n);
    n = Mono_encodeSettings(&pack.settings, buf);
    MonoGatt_setValue(MONO_CHAR_SETTINGS, buf, n);
}

static void sendStatus(const uint8_t *s)
{
    MonoGatt_notify(MONO_CHAR_STATUS, s, MONO_LEN_STATUS);
    MonoGatt_notify(MONO_CHAR_BATTERY_LEVEL, &s[0], 1);
    memcpy(lastStatus, s, MONO_LEN_STATUS);
    lastSoc = s[0];
    lastStatusSentS = pack.uptime_s;
    statusEverSent = true;
}

static void sendPorts(const uint8_t *p)
{
    MonoGatt_notify(MONO_CHAR_PORTS, p, MONO_LEN_PORTS);
    memcpy(lastPorts, p, MONO_LEN_PORTS);
}

static void sendTemps(const uint8_t *t)
{
    MonoGatt_notify(MONO_CHAR_TEMPERATURES, t, MONO_LEN_TEMPERATURES);
    memcpy(lastTemps, t, MONO_LEN_TEMPERATURES);
    lastTempsSentS = pack.uptime_s;
    tempsEverSent = true;
}

/*
 * Encode the live records, store them for reads, and notify by the spec's
 * schedule: Status on change at most 1/s and at least every
 * STATUS_HEARTBEAT_S (uptime alone isn't a change); Battery Level and Ports
 * with every Status; Ports also on any change; Temperatures on change at most
 * every 5 s (cable attached) or 60 s (idle), and at once on a fault change.
 */
static void publishLive(bool force)
{
    uint8_t s[MONO_LEN_STATUS], p[MONO_LEN_PORTS], t[MONO_LEN_TEMPERATURES];

    Mono_encodeStatus(&pack, s);
    Mono_encodePorts(&pack, p);
    Mono_encodeTemperatures(&pack, t);

    MonoGatt_setValue(MONO_CHAR_BATTERY_LEVEL, &s[0], 1);
    MonoGatt_setValue(MONO_CHAR_STATUS, s, sizeof(s));
    MonoGatt_setValue(MONO_CHAR_PORTS, p, sizeof(p));
    MonoGatt_setValue(MONO_CHAR_TEMPERATURES, t, sizeof(t));

    if (connHandle == LINKDB_CONNHANDLE_INVALID)
    {
        return;
    }

    uint32_t sinceStatus = pack.uptime_s - lastStatusSentS;
    bool statusChanged = memcmp(s, lastStatus, 32) != 0;     /* bytes 32-35 are uptime */
    if (force || !statusEverSent || sinceStatus >= STATUS_HEARTBEAT_S ||
        (statusChanged && sinceStatus >= 1))
    {
        sendStatus(s);
        sendPorts(p);
    }
    else if (memcmp(p, lastPorts, sizeof(p)) != 0)
    {
        sendPorts(p);
    }

    uint32_t tempsPeriod = (pack.power_state == PS_S2_IDLE) ? TEMPS_PERIOD_IDLE_S : TEMPS_PERIOD_ATTACHED_S;
    bool faultChanged = memcmp(&t[20], &lastTemps[20], 2) != 0;
    bool tempsChanged = memcmp(t, lastTemps, sizeof(t)) != 0;
    if (force || !tempsEverSent || faultChanged ||
        (tempsChanged && pack.uptime_s - lastTempsSentS >= tempsPeriod))
    {
        sendTemps(t);
    }
}

/* ---- Tick ---------------------------------------------------------------- */
static void dropLink(void)
{
    if (connHandle != LINKDB_CONNHANDLE_INVALID)
    {
        GAP_TerminateLinkReq(connHandle, HCI_DISCONNECT_REMOTE_USER_TERM);
    }
}

/* ---- Gauge (MONO_GAUGE builds) -------------------------------------------- */
#if MONO_GAUGE
static uint32_t gaugeSeqSeen;
static uint32_t gaugeLastOkS;
static bool     gaugeEverOk;
static uint32_t gaugeOkSeen, gaugeFailSeen;

/* Cell temperature from DAStatus2 TS1..TS4. A reading outside -40..+125 degC
 * is an open or shorted thermistor (board 2 has none fitted): BROKEN plus the
 * fault-mask bit, which the app shows as a sensor fault. */
static void applyCellTemp(int slot, int16_t dc)
{
    if (dc < -400 || dc > 1250)
    {
        pack.temp_dc[slot] = MONO_S16_BROKEN;
        pack.temp_fault_mask |= (uint16_t)(1u << slot);
    }
    else if (!(pack.temp_fault_mask & (1u << slot)))
    {
        pack.temp_dc[slot] = dc;
    }
}

static uint8_t gaugeStatusBits(const BusSnapshot *g)
{
    uint8_t b = 0;
    uint32_t s = g->safety_status;
    if (!(g->operation_status & GS_OP_CHG))                         b |= 1u << 0;   /* FET_CHG_OFF */
    if (!(g->operation_status & GS_OP_DSG))                         b |= 1u << 1;   /* FET_DSG_OFF */
    if (s & (GS_SAFE_OTC | GS_SAFE_OTD | GS_SAFE_OTF))              b |= 1u << 2;   /* OVERTEMP */
    if (s & (GS_SAFE_UTC | GS_SAFE_UTD))                            b |= 1u << 3;   /* UNDERTEMP */
    if (s & (GS_SAFE_COV | GS_SAFE_COVL))                           b |= 1u << 4;   /* CELL_OV */
    if (s & (GS_SAFE_CUV | GS_SAFE_CUVC))                           b |= 1u << 5;   /* CELL_UV */
    if (s & (GS_SAFE_OCC1 | GS_SAFE_OCC2 | GS_SAFE_OCD1 | GS_SAFE_OCD2 |
             GS_SAFE_AOLD | GS_SAFE_AOLDL | GS_SAFE_ASCC | GS_SAFE_ASCCL |
             GS_SAFE_ASCD | GS_SAFE_ASCDL | GS_SAFE_OCDL))          b |= 1u << 6;   /* OVERCURRENT */
    /* IMPEDANCE_TRACK_NOT_LEARNED: the sealed gauge has no direct "learned"
     * flag, so: IT updates off (GaugingStatus QEN = 0), or the lifetime
     * counters say QMax has never been updated. */
    if (!(g->gauging_status & GS_GAUGE_QEN) || (g->lifeValid && g->life.qmax_updates == 0))
    {
        b |= 1u << 7;
    }
    return b;
}

/* USB-C port state from the TPS25751 registers. power_dw stays 0: nothing on
 * this board measures port power yet (the BQ25756's ADC, behind the TPS25751's
 * I2Cc, is the next step). */
static void applyPort(int i, const BusPort *bp)
{
    MonoPort *mp = &pack.port[i];
    uint8_t before = mp->state;
    uint8_t keep = mp->flags & PF_PRIORITY;

    mp->flags = keep;
    mp->contract_mv = 0;
    mp->contract_ma = 0;
    mp->power_dw = 0;

    if (!bp->online)
    {
        mp->state = PORT_FAULT;     /* not answering, or not in 'APP ' mode (no configuration loaded) */
    }
    else if (!(bp->status & PD_ST_PLUG_PRESENT))
    {
        mp->state = PORT_DETACHED;
    }
    else
    {
        bool source = (bp->status & PD_ST_PORT_SOURCE) != 0;
        bool vbus   = PD_ST_VBUS(bp->status) != 0;
        mp->state = !vbus ? PORT_ATTACHED_NO_POWER : (source ? PORT_SOURCING : PORT_SINKING);

        if (vbus && PD_PS_TYPEC_CURRENT(bp->power_status) == 3)
        {
            uint32_t pdo = source ? bp->src_pdo : bp->active_pdo;
            uint32_t rdo = source ? bp->partner_rdo : bp->active_rdo;
            mp->flags |= PF_PD_CONTRACT;
            if ((pdo >> 30) == 0)       /* fixed supply PDO; fixed RDO */
            {
                mp->contract_mv = (uint16_t)(((pdo >> 10) & 0x3FF) * 50u);
                mp->contract_ma = (uint16_t)(((rdo >> 10) & 0x3FF) * 10u);
            }
            else if ((pdo >> 30) == 3)  /* augmented (PPS) PDO; PPS RDO */
            {
                mp->contract_mv = (uint16_t)(((rdo >> 9) & 0xFFF) * 20u);
                mp->contract_ma = (uint16_t)((rdo & 0x7F) * 50u);
            }
        }
        else if (vbus)
        {
            static const uint16_t typecMa[3] = { 500, 1500, 3000 };
            mp->contract_mv = 5000;
            mp->contract_ma = typecMa[PD_PS_TYPEC_CURRENT(bp->power_status)];
        }
    }

    bool wasOff = (before == PORT_DETACHED || before == PORT_FAULT);
    bool isOn   = (mp->state != PORT_DETACHED && mp->state != PORT_FAULT);
    if (wasOff && isOn && pack.uptime_s > 2)
    {
        /* Spec 6: a cable plugged into either port opens the pairing window. */
        pairingUntilS = pack.uptime_s + PAIRING_WINDOW_S;
        monoLog("Port %d attached: pairing window open", i + 1);
    }
    if (mp->state != before && (mp->state == PORT_FAULT))
    {
        monoLog("Port %d PD controller: mode %08lx, I2C %d", i + 1,
                (unsigned long)bp->mode, bp->lastError);
    }
}

static void applyPorts(const BusSnapshot *g)
{
    for (int i = 0; i < 2; i++)
    {
        applyPort(i, &g->port[i]);
    }
    bool sink = pack.port[0].state == PORT_SINKING || pack.port[1].state == PORT_SINKING;
    bool src  = pack.port[0].state == PORT_SOURCING || pack.port[1].state == PORT_SOURCING;
    pack.power_state = (sink && src) ? PS_S4_PASS_THROUGH :
                       sink ? PS_S0_CHARGING : src ? PS_S1_SOURCING : PS_S2_IDLE;
}

static void applyGauge(void)
{
    /* Static: 212 bytes is too much for the BLEAppUtil task's stack (it
     * overflowed there on board 2). Only this task calls applyGauge. */
    static BusSnapshot g;
    Bus_get(&g);
    if (g.seq == gaugeSeqSeen)
    {
        return;
    }
    gaugeSeqSeen = g.seq;
    applyPorts(&g);

    if (g.online)
    {
        if (!gaugeEverOk)
        {
            if (!(g.statusValid && g.slowValid))
            {
                return;     /* first pass only partly read: wait for a full one */
            }
            monoLog("Gauge online: %u mV, %u %%", g.voltage_mv, g.rsoc_pct);
        }
        gaugeEverOk  = true;
        gaugeLastOkS = pack.uptime_s;

        pack.soc_pct       = (uint8_t)(g.rsoc_pct > 100 ? 100 : g.rsoc_pct);
        pack.pack_mv       = g.voltage_mv;
        pack.pack_ma       = g.current_ma;
        for (int i = 0; i < 4; i++)
        {
            pack.cell_mv[i] = g.cell_mv[i];
        }
        /* RemainingCapacity is mAh (BatteryMode CAPM = 0); energy uses the
         * present pack voltage: mAh x mV / 1e5 = 0.1 Wh. */
        uint32_t dwh = ((uint32_t)g.remaining_mah * g.voltage_mv) / 100000u;
        pack.remaining_dwh     = dwh > 0xFFFE ? 0xFFFE : (uint16_t)dwh;
        pack.time_to_empty_min = g.avg_tte_min;
        pack.full_charge_mah   = g.full_charge_mah;

        /* Time to the active charge limit, not the gauge's time to 100 %. */
        pack.time_to_full_min = MONO_U16_NA;
        if (g.current_ma > 50 && g.full_charge_mah > 0)
        {
            uint8_t limit = pack.full_once_pending ? 100 : pack.settings.max_soc_pct;
            uint32_t target = (uint32_t)g.full_charge_mah * limit / 100u;
            if (target > g.remaining_mah)
            {
                uint32_t mins = (target - g.remaining_mah) * 60u / (uint32_t)g.current_ma;
                pack.time_to_full_min = mins > 0xFFFE ? 0xFFFE : (uint16_t)mins;
            }
            else
            {
                pack.time_to_full_min = 0;
            }
        }

        if (g.statusValid)
        {
            for (int c = 0; c < 4; c++)
            {
                applyCellTemp(T_CELL1 + c, g.temp_dc[1 + c]);
            }
            pack.temp_dc[T_GAUGE_DIE] = g.temp_dc[0];
            pack.gauge_status = gaugeStatusBits(&g);
            if (g.operation_status & GS_OP_CB)
            {
                pack.flags |= SF_BALANCING;
            }
            else
            {
                pack.flags &= (uint16_t)~SF_BALANCING;
            }
        }
        if (g.slowValid)
        {
            pack.cycle_count = g.cycle_count;
            pack.design_mah  = g.design_mah;
            /* SBS 0x4F: low byte is SOH in % of design capacity (TRM 14.41;
             * check the layout on hardware, as firmware-interface.md says). */
            uint8_t soh = (uint8_t)(g.soh_raw & 0xFF);
            pack.soh_pct = soh > 100 ? 100 : soh;
        }
        if (g.lifeValid)
        {
            pack.life = g.life;
        }
        pack.flags &= (uint16_t)~SF_GAUGE_FAULT;
    }

    if (!g.online && !gaugeEverOk && g.failedReads == 1)
    {
        monoLog("Gauge not answering (I2C status %d)", g.lastError);
    }
    if (!g.online && gaugeEverOk && pack.uptime_s - gaugeLastOkS >= GAUGE_FAULT_AFTER_S)
    {
        if (!(pack.flags & SF_GAUGE_FAULT))
        {
            monoLog("Gauge stopped answering (I2C status %d)", g.lastError);
        }
        pack.flags |= SF_GAUGE_FAULT;
    }

    /* Gauge Health and Pack Life are read-only characteristics: keep their
     * values current for the next read. */
    if (g.okReads != gaugeOkSeen || g.failedReads != gaugeFailSeen)
    {
        uint8_t buf[MONO_LEN_PACK_LIFE];
        uint16_t n = Mono_encodeGaugeHealth(&pack, buf);
        MonoGatt_setValue(MONO_CHAR_GAUGE_HEALTH, buf, n);
        n = Mono_encodePackLife(&pack, buf);
        MonoGatt_setValue(MONO_CHAR_PACK_LIFE, buf, n);
        gaugeOkSeen   = g.okReads;
        gaugeFailSeen = g.failedReads;
    }
}
#endif /* MONO_GAUGE */

static void monoTick(char *pData)
{
    (void)pData;
    pack.uptime_s++;

    if (pack.trip_hours_left > 0 && pack.uptime_s % 3600 == 0)
    {
        pack.trip_hours_left--;
    }

    pairingUpdate();
#if MONO_GAUGE
    applyGauge();
#endif

    if (connHandle != LINKDB_CONNHANDLE_INVALID)
    {
        connectedS++;
        unsubscribedS = MonoGatt_anySubscribed() ? 0 : unsubscribedS + 1;
        if (unsubscribedS == IDLE_DROP_S)
        {
            monoLog("No subscriptions for %d s: dropping link", IDLE_DROP_S);
            dropLink();
        }
    }

    publishLive(false);
}

static void tickClockFxn(uintptr_t arg)
{
    (void)arg;
    BLEAppUtil_invokeFunctionNoData(monoTick);
}

static void resetClockFxn(uintptr_t arg)
{
    (void)arg;
    Power_reset();
}

static void dropInTask(char *pData)
{
    (void)pData;
    dropLink();
}

static void dropClockFxn(uintptr_t arg)
{
    (void)arg;
    BLEAppUtil_invokeFunctionNoData(dropInTask);
}

static void clockStartMs(ClockP_Struct *c, uint32_t ms)
{
    ClockP_setTimeout(ClockP_handle(c), (ms * 1000) / ClockP_getSystemTickPeriod());
    ClockP_start(ClockP_handle(c));
}

/* ---- Commands (spec 4.6) ------------------------------------------------- */
static void commandResult(uint8_t opcode, uint8_t result, uint16_t detail)
{
    uint8_t buf[MONO_LEN_COMMAND_RESULT];
    Mono_encodeCommandResult(opcode, result, detail, buf);
    MonoGatt_notify(MONO_CHAR_COMMAND_RESULT, buf, sizeof(buf));
    monoLog("Cmd 0x%02X -> result %d detail %u", opcode, result, detail);
}

static bool cableAttached(void)
{
    return pack.port[0].state != PORT_DETACHED || pack.port[1].state != PORT_DETACHED;
}

void MonoApp_onCommand(char *pMsg)
{
    MonoCommandMsg *m = (MonoCommandMsg *)pMsg;
    uint8_t op = m->data[0];
    uint8_t argc = m->len - 1;
    const uint8_t *arg = &m->data[1];

    switch (op)
    {
        case CMD_CHARGE_TO_100_ONCE:
            pack.full_once_pending = true;
            commandResult(op, RES_OK, 0);
            break;

        case CMD_TRIP_MODE:
            if (argc < 1)
            {
                commandResult(op, RES_BAD_ARG, 0);
                break;
            }
            pack.trip_hours_left = arg[0] ? ((argc > 1 && arg[1]) ? arg[1] : 48) : 0;
            commandResult(op, RES_OK, pack.trip_hours_left);
            break;

        case CMD_CLEAR_BONDS:
            if (argc < 1 || arg[0] != 0xA5)
            {
                commandResult(op, RES_BAD_ARG, 0);
                break;
            }
            commandResult(op, RES_OK, 0);
            /* Erase once the link is down, then advertise again. */
            eraseBondsOnDisconnect = true;
            clockStartMs(&dropClock, DROP_DELAY_MS);
            break;

        case CMD_ENTER_OTA:
            if (argc < 1 || arg[0] != 0x5A)
            {
                commandResult(op, RES_BAD_ARG, 0);
            }
            else if (pack.soc_pct < 20)
            {
                commandResult(op, RES_REFUSED_STATE, DETAIL_SOC_TOO_LOW);
            }
            else if (MonoPack_outputDw(&pack) > 200)
            {
                commandResult(op, RES_REFUSED_STATE, DETAIL_OUTPUT_TOO_HIGH);
            }
            else
            {
                /* No OAD / MCUboot in this build yet (spec 8). */
                commandResult(op, RES_REFUSED_STATE, DETAIL_NOT_IN_BUILD);
            }
            break;

        case CMD_SHIP_MODE:
            if (argc < 1 || arg[0] != 0x3C)
            {
                commandResult(op, RES_BAD_ARG, 0);
            }
            else if (cableAttached())
            {
                commandResult(op, RES_REFUSED_STATE, DETAIL_CABLE_ATTACHED);
            }
            else
            {
                /* Needs the gauge (stage 3). */
                commandResult(op, RES_REFUSED_STATE, DETAIL_NOT_IN_BUILD);
            }
            break;

        case CMD_IDENTIFY:
            /* P0 has no LED; the log line is the only sign for now. */
            commandResult(op, RES_OK, 0);
            monoLog("IDENTIFY: this is the pack");
            break;

        case CMD_RESET_MCU:
            if (argc < 1 || arg[0] != 0x99)
            {
                commandResult(op, RES_BAD_ARG, 0);
                break;
            }
            commandResult(op, RES_OK, 0);
            clockStartMs(&resetClock, RESET_DELAY_MS);
            break;

        case CMD_OPEN_PAIRING:
            /* Command writes need an encrypted link, and this firmware only
             * encrypts with a bond, so the sender is a bonded phone. */
            pairingUntilS = pack.uptime_s + PAIRING_WINDOW_S;
            pairingUpdate();
            commandResult(op, RES_OK, PAIRING_WINDOW_S);
            break;

        case CMD_CLEAR_SENSOR_FAULTS:
            pack.temp_fault_mask = 0;
            commandResult(op, RES_OK, 0);
            break;

        default:
            commandResult(op, RES_UNKNOWN_OPCODE, 0);
            break;
    }

    publishLive(true);
}

/* ---- Settings write (already range-checked by the GATT callback) -------- */
void MonoApp_onSettings(char *pMsg)
{
    MonoSettingsMsg *m = (MonoSettingsMsg *)pMsg;
    MonoSettings s;
    if (Mono_parseSettings(m->data, MONO_LEN_SETTINGS, &s))
    {
        pack.settings = s;
        settingsSave();
        monoLog("Settings: max %u%% fast %u usb2 %u W", s.max_soc_pct, s.fast_charge, s.usb2_min_w);
    }
    uint8_t buf[MONO_LEN_SETTINGS];
    Mono_encodeSettings(&pack.settings, buf);
    MonoGatt_setValue(MONO_CHAR_SETTINGS, buf, sizeof(buf));
}

/* ---- Subscriptions ------------------------------------------------------- */
void MonoApp_onCcc(char *pMsg)
{
    MonoCccMsg *m = (MonoCccMsg *)pMsg;
    if (!m->enabled)
    {
        return;
    }
    uint8_t buf[MONO_LEN_STATUS];
    switch (m->which)
    {
        case MONO_CHAR_STATUS:
        case MONO_CHAR_BATTERY_LEVEL:
            Mono_encodeStatus(&pack, buf);
            sendStatus(buf);
            break;
        case MONO_CHAR_PORTS:
            Mono_encodePorts(&pack, buf);
            sendPorts(buf);
            break;
        case MONO_CHAR_TEMPERATURES:
            Mono_encodeTemperatures(&pack, buf);
            sendTemps(buf);
            break;
        case MONO_CHAR_DEBUG_LOG:
            monoLog("Monolith fw %d.%d.%d, %s", MONO_FW_MAJOR, MONO_FW_MINOR, MONO_FW_PATCH,
                    MONO_GAUGE ? "gauge on I2C" : "stand-in data");
            break;
        default:
            break;
    }
}

/* ---- Connection events --------------------------------------------------- */
static void monoConnEventHandler(uint32 event, BLEAppUtil_msgHdr_t *pMsgData)
{
    switch (event)
    {
        case BLEAPPUTIL_LINK_ESTABLISHED_EVENT:
        {
            gapEstLinkReqEvent_t *e = (gapEstLinkReqEvent_t *)pMsgData;
            connHandle    = e->connectionHandle;
            connectedS    = 0;
            unsubscribedS = 0;
            statusEverSent = false;
            tempsEverSent  = false;
            break;
        }
        case BLEAPPUTIL_LINK_TERMINATED_EVENT:
        {
            connHandle = LINKDB_CONNHANDLE_INVALID;
            if (eraseBondsOnDisconnect)
            {
                eraseBondsOnDisconnect = false;
                GAPBondMgr_SetParameter(GAPBOND_ERASE_ALLBONDS, 0, NULL);
                monoLog("All bonds erased");
            }
            break;
        }
        default:
            break;
    }
}

static BLEAppUtil_EventHandler_t monoConnHandler =
{
    .handlerType   = BLEAPPUTIL_GAP_CONN_TYPE,
    .pEventHandler = monoConnEventHandler,
    .eventMask     = BLEAPPUTIL_LINK_ESTABLISHED_EVENT | BLEAPPUTIL_LINK_TERMINATED_EVENT,
};

/* ---- Start --------------------------------------------------------------- */
bStatus_t Monolith_start(void)
{
    bStatus_t status;
    ClockP_Params cp;

    MonoPack_init(&pack);
    settingsLoad();
#if MONO_GAUGE
    /* GAUGE_FAULT stays set until the first good read, so the app never
     * takes the stand-in values from MonoPack_init for real ones. */
    pack.flags |= SF_GAUGE_FAULT;
    if (!Bus_start())
    {
        monoLog("Gauge task failed to start");
    }
#endif

    status = MonoGatt_addServices();
    if (status != SUCCESS)
    {
        return status;
    }
    publishStatic();
    publishLive(false);

    status = BLEAppUtil_registerEventHandler(&monoConnHandler);
    if (status != SUCCESS)
    {
        return status;
    }

#if MONO_PAIRING_AFTER_BOOT
    pairingUntilS = PAIRING_WINDOW_S;
#endif
    pairingUpdate();

    uint32_t tickPeriod = (TICK_MS * 1000) / ClockP_getSystemTickPeriod();
    ClockP_Params_init(&cp);
    cp.period    = tickPeriod;
    cp.startFlag = true;
    ClockP_construct(&tickClock, tickClockFxn, tickPeriod, &cp);

    ClockP_Params_init(&cp);
    cp.period    = 0;
    cp.startFlag = false;
    ClockP_construct(&resetClock, resetClockFxn, 1, &cp);
    ClockP_construct(&dropClock, dropClockFxn, 1, &cp);

    monoLog("Monolith service up, %u bond(s)", bondCount());
    return SUCCESS;
}
