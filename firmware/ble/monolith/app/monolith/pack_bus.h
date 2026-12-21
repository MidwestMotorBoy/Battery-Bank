/*
 * Everything the firmware reads on the pack's I2C bus (I2C0), in one task of
 * its own so a slow or stuck bus never holds up the BLE stack:
 *
 *  - BQ40Z50-R2 gauge at 0x0B (SMBus). The only writes are the SBS command
 *    byte of each read and the ManufacturerBlockAccess() (0x44) subcommand of
 *    a MAC read, the same accesses tools/gauge/monolith_gauge/bq40z50.py
 *    makes. Nothing here changes the gauge's configuration, FETs or security
 *    mode, and everything read is readable sealed (TRM SLUUBK0 Table 14-1).
 *  - TPS25751 PD controllers at 0x20 (port 1) and 0x21 (port 2), read only:
 *    register-number writes, then reads (TRM SLVUCR8 1.3.1).
 *
 * Opening I2C makes the CC2340 a bus master on the J302 pair: never run a
 * MONO_GAUGE=1 build on a board that has an EV2400 or BQStudio on J302.
 */
#ifndef MONOLITH_PACK_BUS_H
#define MONOLITH_PACK_BUS_H

#include <stdbool.h>
#include <stdint.h>

#include "pack_model.h"

/* Bits of SafetyStatus() (MAC 0x0051), TRM SLUUBK0 14.1 */
#define GS_SAFE_CUV     (1ul << 0)
#define GS_SAFE_COV     (1ul << 1)
#define GS_SAFE_OCC1    (1ul << 2)
#define GS_SAFE_OCC2    (1ul << 3)
#define GS_SAFE_OCD1    (1ul << 4)
#define GS_SAFE_OCD2    (1ul << 5)
#define GS_SAFE_AOLD    (1ul << 6)
#define GS_SAFE_AOLDL   (1ul << 7)
#define GS_SAFE_ASCC    (1ul << 8)
#define GS_SAFE_ASCCL   (1ul << 9)
#define GS_SAFE_ASCD    (1ul << 10)
#define GS_SAFE_ASCDL   (1ul << 11)
#define GS_SAFE_OTC     (1ul << 12)
#define GS_SAFE_OTD     (1ul << 13)
#define GS_SAFE_CUVC    (1ul << 14)
#define GS_SAFE_OTF     (1ul << 16)
#define GS_SAFE_OC      (1ul << 22)
#define GS_SAFE_CHGC    (1ul << 23)
#define GS_SAFE_CHGV    (1ul << 24)
#define GS_SAFE_PCHGC   (1ul << 25)
#define GS_SAFE_UTC     (1ul << 26)
#define GS_SAFE_UTD     (1ul << 27)
#define GS_SAFE_COVL    (1ul << 28)
#define GS_SAFE_OCDL    (1ul << 29)

/* Bits of OperationStatus() (MAC 0x0054) */
#define GS_OP_DSG       (1ul << 1)      /* DSG FET on */
#define GS_OP_CHG       (1ul << 2)      /* CHG FET on */
#define GS_OP_CB        (1ul << 28)     /* cell balancing */

/* Bits of GaugingStatus() (MAC 0x0056) */
#define GS_GAUGE_QEN    (1ul << 12)     /* Impedance Track updates enabled */

/* Bit of ManufacturingStatus() (MAC 0x0057) */
#define GS_MFG_LF_EN    (1ul << 5)

/* One USB-C port as its TPS25751 reports it. */
typedef struct
{
    bool     online;            /* last read worked and Mode was 'APP ' */
    uint32_t mode;              /* register 0x03, ASCII, e.g. 'APP ' */
    uint32_t status;            /* register 0x1A, bits 31-0 */
    uint16_t power_status;      /* register 0x3F */
    uint32_t active_pdo;        /* register 0x34 bits 31-0: the contract PDO (sink role) */
    uint32_t active_rdo;        /* register 0x35 bits 31-0: our request (sink role) */
    uint32_t partner_rdo;       /* register 0x35 bits 127-96: partner's request (source role) */
    uint32_t src_pdo;           /* our TX source PDO the partner picked (source role), 0 if none */
    int16_t  lastError;
    uint32_t okReads, failedReads;
} BusPort;

/* Status (0x1A) fields */
#define PD_ST_PLUG_PRESENT      (1ul << 0)
#define PD_ST_CONN_STATE(s)     (((s) >> 1) & 7u)
#define PD_ST_PORT_SOURCE       (1ul << 5)
#define PD_ST_VBUS(s)           (((s) >> 20) & 3u)  /* 0 vSafe0V, 1 vSafe5V, 2 expected, 3 other */
/* Power Status (0x3F) TypeC Current, bits 3-2: 0 default, 1 1.5 A, 2 3 A, 3 PD contract */
#define PD_PS_TYPEC_CURRENT(p)  (((p) >> 2) & 3u)
#define PD_MODE_APP             0x20505041ul      /* "APP " read little-endian */

typedef struct
{
    uint32_t seq;               /* bumps after every pass, good or bad */
    uint32_t okReads;
    uint32_t failedReads;
    int16_t  lastError;         /* I2C_STATUS_* of the last failure (-100: bad MAC echo) */
    bool     online;            /* the last fast read worked */

    /* SBS, every second */
    uint16_t voltage_mv;
    int16_t  current_ma;        /* + = charging */
    uint16_t rsoc_pct;
    uint16_t remaining_mah;
    uint16_t full_charge_mah;
    uint16_t avg_tte_min;       /* 65535 = n/a */
    uint16_t cell_mv[4];
    uint16_t battery_status;

    /* every 5 s */
    bool     statusValid;
    uint32_t operation_status;
    uint32_t safety_status;
    uint32_t gauging_status;
    int16_t  temp_dc[8];        /* DAStatus2 in deci-degC: int, TS1-TS4, cell, FET, gauging */

    /* every 60 s */
    bool     slowValid;
    uint16_t cycle_count;
    uint16_t design_mah;
    uint16_t soh_raw;           /* SBS 0x4F word as read */
    uint32_t mfg_status;

    bool     lifeValid;
    MonoLife life;

    BusPort  port[2];           /* [0] = port 1 (0x20), [1] = port 2 (0x21) */
} BusSnapshot;

/* Open I2C and start the bus task. False if I2C or the task can't start. */
bool Bus_start(void);

/* Copy the latest readings, taken under a lock so they're consistent. */
void Bus_get(BusSnapshot *out);

#endif /* MONOLITH_PACK_BUS_H */
