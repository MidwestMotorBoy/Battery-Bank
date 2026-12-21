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

/* ---- Tunables ------------------------------------------------------------ */
#define TICK_MS                     1000
#define STATUS_HEARTBEAT_S          5       /* spec: at least every 10 s; the app gives up at 15 s */
#define TEMPS_PERIOD_ATTACHED_S     5
#define TEMPS_PERIOD_IDLE_S         60
#define IDLE_DROP_S                 60      /* spec 7: no subscriptions for 60 s */
#define PAIRING_WINDOW_S            120     /* spec 6 */
#define RESET_DELAY_MS              300     /* lets the Command Result go out first */
#define DROP_DELAY_MS               300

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

static void monoTick(char *pData)
{
    (void)pData;
    pack.uptime_s++;

    if (pack.trip_hours_left > 0 && pack.uptime_s % 3600 == 0)
    {
        pack.trip_hours_left--;
    }

    pairingUpdate();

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
            monoLog("Monolith fw %d.%d.%d, stand-in data", MONO_FW_MAJOR, MONO_FW_MINOR, MONO_FW_PATCH);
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
