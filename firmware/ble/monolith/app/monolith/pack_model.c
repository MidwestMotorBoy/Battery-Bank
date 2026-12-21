/*
 * Monolith pack state and BLE record encoders. See pack_model.h.
 */
#include <string.h>

#include "pack_model.h"

/* ---- Little-endian writer ------------------------------------------------ */
typedef struct
{
    uint8_t *buf;
    uint16_t n;
} Writer;

static void wU8(Writer *w, uint8_t v)   { w->buf[w->n++] = v; }
static void wU16(Writer *w, uint16_t v) { wU8(w, (uint8_t)v); wU8(w, (uint8_t)(v >> 8)); }
static void wS16(Writer *w, int16_t v)  { wU16(w, (uint16_t)v); }
static void wS8(Writer *w, int8_t v)    { wU8(w, (uint8_t)v); }
static void wU32(Writer *w, uint32_t v) { wU16(w, (uint16_t)v); wU16(w, (uint16_t)(v >> 16)); }

/* ---- State --------------------------------------------------------------- */
void MonoSettings_defaults(MonoSettings *s)
{
    s->max_soc_pct           = 95;
    s->fast_charge           = 0;
    s->usb2_min_w            = 20;
    s->led_mode              = 1;
    s->auto_full_charge_days = 30;
}

/*
 * Stand-in values for the BLE bring-up: nothing here is measured yet. They
 * are plausible numbers for a half-charged idle pack so every screen of the
 * app has something to draw. Board 2 has no cell NTCs and P0 has no board
 * sensors in slots 5-9 (the TMP1075s were removed in rev A8), so those
 * slots say "not fitted". Real gauge and port reads replace this in stage 3.
 */
void MonoPack_init(MonoPack *p)
{
    memset(p, 0, sizeof(*p));

    p->soc_pct           = 50;
    p->charge_stage      = STAGE_IDLE;
    p->limit_reason      = LIMIT_NONE;
    p->pack_mv           = 14800;
    p->pack_ma           = 0;
    p->remaining_dwh     = 410;
    p->time_to_empty_min = MONO_U16_NA;
    p->time_to_full_min  = MONO_U16_NA;
    for (int i = 0; i < 4; i++)
    {
        p->cell_mv[i] = 3700;
    }
    p->power_state = PS_S2_IDLE;

    p->port[0].flags = PF_PRIORITY;

    for (int i = 0; i < T_COUNT; i++)
    {
        p->temp_dc[i] = MONO_S16_NOT_FITTED;
    }
    p->temp_dc[T_GAUGE_DIE] = 250;

    p->full_charge_mah = 5600;
    p->design_mah      = 5600;
    p->cycle_count     = 0;
    p->soh_pct         = 100;
    p->gauge_status    = 0x80;      /* IMPEDANCE_TRACK_NOT_LEARNED: true for a new pack */
    p->cell_delta_mv   = 0;

    MonoSettings_defaults(&p->settings);
}

/* ---- Derived values (as FakePack's PackModel derives them) --------------- */
uint16_t MonoPack_outputDw(const MonoPack *p)
{
    uint32_t sum = 0;
    for (int i = 0; i < 2; i++)
    {
        if (p->port[i].power_dw > 0)
        {
            sum += (uint32_t)p->port[i].power_dw;
        }
    }
    return (uint16_t)(sum > 0xFFFF ? 0xFFFF : sum);
}

uint16_t MonoPack_inputDw(const MonoPack *p)
{
    uint32_t sum = 0;
    for (int i = 0; i < 2; i++)
    {
        if (p->port[i].power_dw < 0)
        {
            sum += (uint32_t)(-(int32_t)p->port[i].power_dw);
        }
    }
    return (uint16_t)(sum > 0xFFFF ? 0xFFFF : sum);
}

uint8_t MonoPack_sensorsOkBoard(const MonoPack *p)
{
    uint8_t n = 0;
    for (int i = T_BOARD1; i <= T_BOARD5; i++)
    {
        if (p->temp_dc[i] != MONO_S16_NOT_FITTED && p->temp_dc[i] != MONO_S16_BROKEN &&
            !(p->temp_fault_mask & (1u << i)))
        {
            n++;
        }
    }
    return n;
}

uint16_t MonoPack_statusFlags(const MonoPack *p)
{
    uint16_t f = p->flags & ~(SF_CHARGING | SF_DISCHARGING | SF_SENSORS_DEGRADED |
                              SF_TRIP_MODE | SF_FULL_ONCE_PENDING | SF_PAIRING_WINDOW |
                              SF_LOW_SOC);
    if (p->pack_ma > 50)                   f |= SF_CHARGING;
    if (p->pack_ma < -50)                  f |= SF_DISCHARGING;
    if (MonoPack_sensorsOkBoard(p) < 3)    f |= SF_SENSORS_DEGRADED;
    if (p->trip_hours_left > 0)            f |= SF_TRIP_MODE;
    if (p->full_once_pending)              f |= SF_FULL_ONCE_PENDING;
    if (p->pairing_window)                 f |= SF_PAIRING_WINDOW;
    if (p->soc_pct <= 10)                  f |= SF_LOW_SOC;
    return f;
}

/* ---- Encoders ------------------------------------------------------------ */
uint16_t Mono_encodeProtocolVersion(uint8_t *buf)
{
    Writer w = { buf, 0 };
    wU8(&w, MONO_PROTO_MAJOR);
    wU8(&w, MONO_PROTO_MINOR);
    wU8(&w, MONO_FW_MAJOR);
    wU8(&w, MONO_FW_MINOR);
    wU8(&w, MONO_FW_PATCH);
    wU8(&w, MONO_HW_REV_PROD);
    wU16(&w, MONO_FW_BUILD);
    return w.n;
}

uint16_t Mono_encodeStatus(const MonoPack *p, uint8_t *buf)
{
    Writer w = { buf, 0 };
    wU8(&w, p->soc_pct);
    wU8(&w, p->charge_stage);
    wU8(&w, p->limit_reason);
    wU8(&w, 0);
    wU16(&w, MonoPack_statusFlags(p));
    wU16(&w, p->pack_mv);
    wS16(&w, p->pack_ma);
    wU16(&w, p->remaining_dwh);
    wU16(&w, p->time_to_empty_min);
    wU16(&w, p->time_to_full_min);
    for (int i = 0; i < 4; i++)
    {
        wU16(&w, p->cell_mv[i]);
    }
    wS16(&w, p->charge_target_ma);
    wU16(&w, MonoPack_outputDw(p));
    wU16(&w, MonoPack_inputDw(p));
    wU8(&w, p->power_state);
    wU8(&w, MonoPack_sensorsOkBoard(p));
    wU32(&w, p->uptime_s);
    return w.n;
}

uint16_t Mono_encodePorts(const MonoPack *p, uint8_t *buf)
{
    Writer w = { buf, 0 };
    for (int i = 0; i < 2; i++)
    {
        const MonoPort *q = &p->port[i];
        wU8(&w, q->state);
        wU8(&w, (uint8_t)(q->flags | (i == 0 ? PF_PRIORITY : 0)));
        wU16(&w, q->contract_mv);
        wU16(&w, q->contract_ma);
        wS16(&w, q->power_dw);
    }
    return w.n;
}

uint16_t Mono_encodeTemperatures(const MonoPack *p, uint8_t *buf)
{
    Writer w = { buf, 0 };
    for (int i = 0; i < T_COUNT; i++)
    {
        int16_t v = p->temp_dc[i];
        if ((p->temp_fault_mask & (1u << i)) && v != MONO_S16_NOT_FITTED)
        {
            v = MONO_S16_BROKEN;
        }
        wS16(&w, v);
    }
    wU16(&w, p->temp_fault_mask);
    return w.n;
}

uint16_t Mono_encodeSettings(const MonoSettings *s, uint8_t *buf)
{
    Writer w = { buf, 0 };
    wU8(&w, s->max_soc_pct);
    wU8(&w, s->fast_charge);
    wU8(&w, s->usb2_min_w);
    wU8(&w, s->led_mode);
    wU8(&w, s->auto_full_charge_days);
    wU8(&w, 0);
    wU8(&w, 0);
    wU8(&w, 0);
    return w.n;
}

uint16_t Mono_encodeGaugeHealth(const MonoPack *p, uint8_t *buf)
{
    Writer w = { buf, 0 };
    wU16(&w, p->full_charge_mah);
    wU16(&w, p->design_mah);
    wU16(&w, p->cycle_count);
    wU8(&w, p->soh_pct);
    wU8(&w, p->gauge_status);
    wU16(&w, p->cell_delta_mv);
    wS16(&w, MONO_THROTTLE_CELL_DC);
    wS16(&w, MONO_THROTTLE_BOARD_DC);
    wS16(&w, MONO_THROTTLE_CONN_DC);
    return w.n;
}

/*
 * Pack Life (spec 4.9). Until the gauge's lifetime blocks are read (stage 3)
 * this says "not recorded": life_flags bit 0 clear, every field at the
 * gauge's own "never measured" default, so the app shows no made-up history.
 */
uint16_t Mono_encodePackLife(const MonoPack *p, uint8_t *buf)
{
    static const int8_t tRanges[6] = MONO_GAUGE_T_RANGES;
    (void)p;
    Writer w = { buf, 0 };
    wU16(&w, 0);                    /* manufacture_date: not set */
    wU16(&w, 0);                    /* runtime_2h */
    for (int i = 0; i < 7; i++)
    {
        wU16(&w, 0);                /* band times */
    }
    for (int i = 0; i < 6; i++)
    {
        wS8(&w, tRanges[i]);
    }
    wU16(&w, 0);                    /* cell_max_mv: never measured */
    wU16(&w, 0x7FFF);               /* cell_min_mv: never measured */
    wU16(&w, 0);                    /* max_delta_cell_mv */
    wS16(&w, 0);                    /* max_charge_ma */
    wS16(&w, 0);                    /* max_discharge_ma */
    wS8(&w, -128);                  /* max_temp_cell_c: never measured */
    wS8(&w, 127);                   /* min_temp_cell_c: never measured */
    wS8(&w, -128);                  /* max_temp_fet_c */
    wU8(&w, 0);                     /* shutdowns */
    wU16(&w, 0);                    /* full_charges */
    wU16(&w, 0);                    /* safety_events */
    wU16(&w, MONO_U16_NA);          /* last_safety_cycle: none */
    wU16(&w, 0);                    /* qmax_updates */
    wU8(&w, 0);                     /* max_balance_time_2h */
    wU8(&w, 0);                     /* life_flags: COLLECTING clear */
    return w.n;
}

uint16_t Mono_encodeCommandResult(uint8_t opcode, uint8_t result, uint16_t detail, uint8_t *buf)
{
    Writer w = { buf, 0 };
    wU8(&w, opcode);
    wU8(&w, result);
    wU16(&w, detail);
    return w.n;
}

/* ---- Settings write ------------------------------------------------------ */
bool Mono_parseSettings(const uint8_t *data, uint16_t len, MonoSettings *out)
{
    /* Whole-record writes: the app always sends all 8 bytes. */
    if (len != MONO_LEN_SETTINGS)
    {
        return false;
    }
    MonoSettings s;
    s.max_soc_pct           = data[0];
    s.fast_charge           = data[1];
    s.usb2_min_w            = data[2];
    s.led_mode              = data[3];
    s.auto_full_charge_days = data[4];

    if (s.max_soc_pct < 60 || s.max_soc_pct > 100) return false;
    if (s.fast_charge > 1)                         return false;
    if (s.usb2_min_w < 10 || s.usb2_min_w > 30)    return false;
    if (s.led_mode > 2)                            return false;
    if (data[5] != 0 || data[6] != 0 || data[7] != 0) return false;   /* reserved */

    *out = s;
    return true;
}
