/*
 * Monolith pack state and the byte encoding of every record in the BLE
 * protocol (docs/app/ble-gatt-spec.md, protocol 1.1).
 *
 * The encoders here are the firmware twin of app/MonolithKit's Records.swift
 * encode(): little-endian, fixed layouts, append-only. Every length below is
 * the spec's; don't change one without changing the spec first.
 *
 * Plain C with no BLE stack calls, so it can also be compiled on a PC for the
 * byte-vector tests in tests/.
 */
#ifndef MONOLITH_PACK_MODEL_H
#define MONOLITH_PACK_MODEL_H

#include <stdbool.h>
#include <stdint.h>

/* ---- Versions ------------------------------------------------------------ */
#define MONO_PROTO_MAJOR    1
#define MONO_PROTO_MINOR    1
#define MONO_FW_MAJOR       0
#define MONO_FW_MINOR       1
#define MONO_FW_PATCH       0
#define MONO_HW_REV_PROD    2       /* spec 4.1: 1 = dev board, 2 = production */
#ifndef MONO_FW_BUILD
#define MONO_FW_BUILD       0
#endif

/* ---- Record lengths (spec section 3) ------------------------------------- */
#define MONO_LEN_PROTOCOL_VERSION   8
#define MONO_LEN_STATUS             36
#define MONO_LEN_PORTS              16
#define MONO_LEN_TEMPERATURES       22
#define MONO_LEN_SETTINGS           8
#define MONO_LEN_COMMAND_MAX        4
#define MONO_LEN_COMMAND_RESULT     4
#define MONO_LEN_GAUGE_HEALTH       16
#define MONO_LEN_PACK_LIFE          48
#define MONO_LEN_DEBUG_LOG_MAX      48

/* ---- Sentinels (spec section 1) ------------------------------------------ */
#define MONO_U16_NA             0xFFFFu
#define MONO_S16_BROKEN         ((int16_t)0x7FFF)
#define MONO_S16_NOT_FITTED     ((int16_t)0x7FFE)

/* ---- Enums (spec section 5) ---------------------------------------------- */
enum { STAGE_IDLE = 0, STAGE_PRECHARGE, STAGE_NORMAL, STAGE_FAST, STAGE_CV,
       STAGE_HOLD, STAGE_INHIBITED, STAGE_FAULT };

enum { LIMIT_NONE = 0, LIMIT_SOURCE_TOO_SMALL, LIMIT_TOO_COLD, LIMIT_TOO_HOT,
       LIMIT_MAX_SOC_REACHED, LIMIT_SOLAR_LIMITED, LIMIT_THERMAL_THROTTLE,
       LIMIT_PACK_FAULT, LIMIT_INPUT_UNDERVOLTAGE, LIMIT_SENSORS_DEGRADED,
       LIMIT_CABLE_LIMITED };

#define SF_CHARGING             (1u << 0)
#define SF_DISCHARGING          (1u << 1)
#define SF_THROTTLE             (1u << 2)
#define SF_SENSORS_DEGRADED     (1u << 3)
#define SF_FAST_ACTIVE          (1u << 4)
#define SF_TRIP_MODE            (1u << 5)
#define SF_FULL_ONCE_PENDING    (1u << 6)
#define SF_BALANCING            (1u << 7)
#define SF_GAUGE_FAULT          (1u << 8)
#define SF_PAIRING_WINDOW       (1u << 9)
#define SF_HARD_SHUTDOWN        (1u << 10)
#define SF_PASS_THROUGH         (1u << 11)
#define SF_SOLAR                (1u << 12)
#define SF_LOW_SOC              (1u << 13)
#define SF_OTA_PENDING          (1u << 14)

enum { PS_S0_CHARGING = 0, PS_S1_SOURCING, PS_S2_IDLE, PS_S3_RESET,
       PS_S4_PASS_THROUGH, PS_S5_SHIP };

enum { PORT_DETACHED = 0, PORT_ATTACHED, PORT_SOURCING, PORT_SINKING,
       PORT_ATTACHED_NO_POWER, PORT_FAULT };

#define PF_PD_CONTRACT          (1u << 0)
#define PF_EMARKED_5A           (1u << 1)
#define PF_SOLAR_SOURCE         (1u << 2)
#define PF_THROTTLED            (1u << 3)
#define PF_PRIORITY             (1u << 4)
#define PF_LOOP_DETECTED        (1u << 5)
#define PF_SOURCE_ONLY          (1u << 6)
#define PF_OVERCURRENT          (1u << 7)

enum { CMD_CHARGE_TO_100_ONCE = 0x01, CMD_TRIP_MODE = 0x02, CMD_CLEAR_BONDS = 0x03,
       CMD_ENTER_OTA = 0x04, CMD_SHIP_MODE = 0x05, CMD_IDENTIFY = 0x06,
       CMD_RESET_MCU = 0x07, CMD_OPEN_PAIRING = 0x08, CMD_CLEAR_SENSOR_FAULTS = 0x09 };

enum { RES_OK = 0, RES_UNKNOWN_OPCODE, RES_BAD_ARG, RES_REFUSED_STATE,
       RES_NOT_BONDED, RES_BUSY };

/* Command Result `detail` codes this firmware uses with RES_REFUSED_STATE. */
#define DETAIL_SOC_TOO_LOW      1       /* ENTER_OTA: SOC < 20 % */
#define DETAIL_OUTPUT_TOO_HIGH  2       /* ENTER_OTA: output > 20 W */
#define DETAIL_CABLE_ATTACHED   1       /* SHIP_MODE: a cable is attached */
#define DETAIL_NOT_IN_BUILD     0xFF00  /* this firmware build doesn't do it yet */

/* Temperature slots (spec 4.4). */
enum { T_CELL1 = 0, T_CELL2, T_CELL3, T_CELL4, T_GAUGE_DIE,
       T_BOARD1, T_BOARD2, T_BOARD3, T_BOARD4, T_BOARD5, T_COUNT };

/* ---- State --------------------------------------------------------------- */
typedef struct
{
    uint8_t  state;
    uint8_t  flags;
    uint16_t contract_mv;
    uint16_t contract_ma;
    int16_t  power_dw;          /* + = out of the pack */
} MonoPort;

typedef struct
{
    uint8_t  max_soc_pct;
    uint8_t  fast_charge;
    uint8_t  usb2_min_w;
    uint8_t  led_mode;
    uint8_t  auto_full_charge_days;
} MonoSettings;

/* Pack Life (spec 4.9), already condensed from the gauge's lifetime blocks. */
typedef struct
{
    uint16_t manufacture_date;
    uint16_t runtime_2h;
    uint16_t band_2h[7];        /* UT, LT, STL, RT, STH, HT, OT */
    uint16_t cell_max_mv;
    uint16_t cell_min_mv;
    uint16_t max_delta_cell_mv;
    int16_t  max_charge_ma;
    int16_t  max_discharge_ma;
    int8_t   max_temp_cell_c;
    int8_t   min_temp_cell_c;
    int8_t   max_temp_fet_c;
    uint8_t  shutdowns;
    uint16_t full_charges;
    uint16_t safety_events;
    uint16_t last_safety_cycle;
    uint16_t qmax_updates;
    uint8_t  max_balance_time_2h;
    uint8_t  life_flags;        /* bit 0 COLLECTING */
} MonoLife;

/* The gauge's own "never measured" values: what the app shows as not recorded. */
void MonoLife_init(MonoLife *l);

typedef struct
{
    /* Status */
    uint8_t  soc_pct;
    uint8_t  charge_stage;
    uint8_t  limit_reason;
    uint16_t flags;             /* bits firmware sets directly; derived bits are added on encode */
    uint16_t pack_mv;
    int16_t  pack_ma;           /* + = into the cells */
    uint16_t remaining_dwh;
    uint16_t time_to_empty_min;
    uint16_t time_to_full_min;
    uint16_t cell_mv[4];
    int16_t  charge_target_ma;
    uint8_t  power_state;
    uint32_t uptime_s;

    MonoPort port[2];

    int16_t  temp_dc[T_COUNT];  /* deci-degC, or a sentinel */
    uint16_t temp_fault_mask;

    /* Gauge Health */
    uint16_t full_charge_mah;
    uint16_t design_mah;
    uint16_t cycle_count;
    uint8_t  soh_pct;
    uint8_t  gauge_status;
    uint16_t cell_delta_mv;

    MonoLife life;

    MonoSettings settings;

    /* Command state */
    bool     full_once_pending;
    uint8_t  trip_hours_left;
    bool     pairing_window;
} MonoPack;

/* Throttle points reported in Gauge Health (spec 4.7). They have to be the
 * constants the throttle code uses. There is no throttle code yet, so these
 * are MonolithKit's GaugeHealth defaults (what FakePack reports); set them
 * from docs/firmware/charge-and-thermal-policy.md when the throttle exists. */
#define MONO_THROTTLE_CELL_DC   450
#define MONO_THROTTLE_BOARD_DC  800
#define MONO_THROTTLE_CONN_DC   650

/* Gauge temperature-range thresholds T1, T2, T5, T6, T3, T4 (spec 4.9). The
 * sealed gauge can't report them, so they are compile-time constants that
 * must match the gauge configuration image. These are the BQ40Z50-R2
 * defaults until the production image is final. */
#define MONO_GAUGE_T_RANGES     { 0, 12, 20, 25, 30, 55 }

/* ---- API ----------------------------------------------------------------- */
void MonoPack_init(MonoPack *p);
void MonoSettings_defaults(MonoSettings *s);

/* Encoders: write the record into buf (at least the record's length) and
 * return the number of bytes written. */
uint16_t Mono_encodeProtocolVersion(uint8_t *buf);
uint16_t Mono_encodeStatus(const MonoPack *p, uint8_t *buf);
uint16_t Mono_encodePorts(const MonoPack *p, uint8_t *buf);
uint16_t Mono_encodeTemperatures(const MonoPack *p, uint8_t *buf);
uint16_t Mono_encodeSettings(const MonoSettings *s, uint8_t *buf);
uint16_t Mono_encodeGaugeHealth(const MonoPack *p, uint8_t *buf);
uint16_t Mono_encodePackLife(const MonoPack *p, uint8_t *buf);
uint16_t Mono_encodeCommandResult(uint8_t opcode, uint8_t result, uint16_t detail, uint8_t *buf);

/* Settings write (spec 4.5): parse and range-check a whole record. Returns
 * true and fills *out only if every field is valid; otherwise *out is left
 * alone, so a rejected write changes nothing. */
bool Mono_parseSettings(const uint8_t *data, uint16_t len, MonoSettings *out);

/* Derived values the encoders use; exposed for the notifier. */
uint16_t MonoPack_outputDw(const MonoPack *p);
uint16_t MonoPack_inputDw(const MonoPack *p);
uint8_t  MonoPack_sensorsOkBoard(const MonoPack *p);
uint16_t MonoPack_statusFlags(const MonoPack *p);

#endif /* MONOLITH_PACK_MODEL_H */
