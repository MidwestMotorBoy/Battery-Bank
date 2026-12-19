/*
 * TPS25751A bring-up loader (P0, build with PD_LOAD=1): patch each controller
 * over I2Ct, write its EEPROM, verify, reboot it from the EEPROM.
 * Method: docs/firmware/tps25751-eeprom-programming.md, checked against TI's
 * TPS25751A TRM (SPMU379A, July 2026) sections 5.1, 6.5 and 7.2.
 */
#ifndef TPS25751_LOAD_H
#define TPS25751_LOAD_H

#include <stdbool.h>
#include <stdint.h>
#include <ti/drivers/I2C.h>

/* Where each port got to (PdPort.step) */
enum
{
    PD_STEP_NONE = 0,
    PD_STEP_CHECK,       /* read-only: MODE, Boot Flags on both ports */
    PD_STEP_PBM,         /* PBMs, bundle bursts, PBMc -> 'APP ' */
    PD_STEP_EE_INVAL,    /* both region pointers set to 0 */
    PD_STEP_EE_WRITE,    /* FLad / FLwd the full image, pointers left 0 */
    PD_STEP_EE_VERIFY,   /* FLvy both regions, FLrd the whole image back */
    PD_STEP_EE_POINTERS, /* region pointers written and read back */
    PD_STEP_GAID,        /* cold reset: must come back 'APP ' from the EEPROM */
    PD_STEP_DONE,
};

enum
{
    PD_OK = 0,
    PD_ERR_ABSENT = -1,     /* no ACK at the I2Ct address */
    PD_ERR_I2C = -2,        /* bus error during a transfer */
    PD_ERR_MODE = -3,       /* MODE is not what this step needs */
    PD_ERR_CMD = -4,        /* 4CC came back "!CMD" */
    PD_ERR_TIMEOUT = -5,    /* 4CC never completed */
    PD_ERR_STATUS = -6,     /* 4CC completed with a failing return code */
    PD_ERR_VERIFY = -7,     /* EEPROM read-back or FLvy mismatch */
    PD_ERR_BOOT = -8,       /* after GAID: not 'APP ' from the EEPROM */
};

typedef struct
{
    uint8_t  addr;           /* 7-bit I2Ct address */
    int8_t   err;            /* PD_OK or PD_ERR_* */
    uint8_t  step;           /* PD_STEP_* reached */
    uint8_t  eeWritten;      /* 1 if this run wrote the EEPROM */
    char     modeStart[5];   /* MODE before anything was done, e.g. "PTCH" */
    char     modeEnd[5];     /* MODE at the end, expect "APP " */
    uint8_t  bootStart[5];   /* Boot Flags (0x2D) before */
    uint8_t  bootEnd[5];     /* Boot Flags after GAID: Patch Config Source 5 = EEPROM */
    uint8_t  cmdOut[8];      /* DATA1 of the failing (or last) 4CC */
    uint32_t badAddr;        /* EEPROM address of a read-back mismatch */
    uint32_t bytesWritten;   /* EEPROM bytes written */
    uint32_t ms;             /* time taken */
    uint8_t  ioConfig[8];    /* IO Config (0x5C), first 8 bytes, read in APP mode */
} PdPort;

typedef struct
{
    uint32_t magic;          /* 0x50444C44 'PDLD' once the run has started */
    uint32_t done;           /* 1 when the run is over (good or bad) */
    int32_t  result;         /* 0 = both ports done, else the first error */
    PdPort   port[2];
} PdLoadResult;

/* Results stay in RAM for the debugger (symbol g_pdLoad). */
extern volatile PdLoadResult g_pdLoad;

/*
 * Handles 0x20 (USB1, U401) then 0x21 (USB2, U501). log may be NULL.
 * write = false: the read-only check alone (MODE, Boot Flags of both).
 */
int pdLoadAll(I2C_Handle i2c, void (*log)(const char *s), bool write);

#endif
