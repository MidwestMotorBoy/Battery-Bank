/*
 * TPS25751A bring-up loader (P0). Built only with PD_LOAD=1 (gmake BOARD=p0
 * PD_LOAD=1), which also links the bundle from pd-config/tps25751a.
 *
 * Per port (0x20 = USB1/U401, then 0x21 = USB2/U501), after a read-only check
 * that BOTH answer:
 *   MODE 'PTCH' (blank EEPROM): PBMs, the Low Region bundle in bursts to 0x30,
 *     PBMc -> 'APP ', then the EEPROM, then GAID.
 *   MODE 'APP ' from the EEPROM with both regions valid and the EEPROM equal to
 *     the image: nothing is written.
 *   MODE 'APP ' otherwise: the EEPROM, then GAID.
 * EEPROM: both region pointers set to 0 first, the full image written with
 * FLad/FLwd (32 bytes per FLwd, TRM 6.5.7) with its pointers still 0, FLvy on
 * both regions, the whole image read back with FLrd, then the two pointers
 * written and read back. A power cut before the pointers leaves the controller
 * in 'PTCH' (patch again), never on a half-written region.
 * GAID then cold-resets it; it must come back 'APP ' with Boot Flags Patch
 * Config Source = 5 (loaded from EEPROM).
 *
 * Results go to g_pdLoad (read it with the debugger) and to the log UART.
 * Port 2 is not touched if port 1 fails. No GPIO is changed here: CHG_INH
 * stays high and EN_5V1/EN_5V2 low as outputsSafe() left them.
 */
#ifdef PD_LOAD

#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

#include <ti/drivers/dpl/ClockP.h>

#include "tps25751_load.h"

/* The bundle, exported by TI's USBCPD tool (firmware/pd-config/tps25751a) */
extern const char tps25750x_fullFlash_i2c_array[];
extern int gSizeFullFlashArray;
extern const char tps25750x_lowRegion_i2c_array[];
extern int gSizeLowRegionArray;

#define REG_MODE      0x03
#define REG_CMD1      0x08
#define REG_DATA1     0x09
#define REG_INT_CLR1  0x18
#define REG_BOOTFLAGS 0x2D
#define REG_IOCONFIG  0x5C

#define PATCH_ADDR    0x30   /* burst target; must differ from 0x20/0x21 (TRM 6.5.1) */
#define PATCH_TIMEOUT 0x32   /* 5 s, 100 ms units (TRM recommends 0x32) */
#define BURST_BYTES   256
#define LOW_START     0x0800u
#define HIGH_START    0x4400u
#define FLWD_BYTES    32
#define FLRD_BYTES    16

volatile PdLoadResult g_pdLoad;

static I2C_Handle bus;
static void (*logf_)(const char *s);
static int flrdOffset = -1;   /* FLrd data starts at DATA1 byte 0 or 1; found on first use */

static void say(const char *s)
{
    if (logf_)
    {
        logf_(s);
    }
}

static uint32_t nowMs(void)
{
    return (uint32_t)((uint64_t)ClockP_getSystemTicks() * ClockP_getSystemTickPeriod() / 1000U);
}

/* ---- I2Ct register access: [reg][count][data] writes, [count][data] reads ---- */
static bool xfer(uint8_t addr, const uint8_t *w, size_t wn, uint8_t *r, size_t rn)
{
    I2C_Transaction t = {0};
    t.targetAddress = addr;
    t.writeBuf = (void *)w;
    t.writeCount = wn;
    t.readBuf = r;
    t.readCount = rn;
    return I2C_transfer(bus, &t);
}

static bool regRead(uint8_t addr, uint8_t reg, uint8_t *out, size_t n)
{
    uint8_t buf[1 + 64];
    if (n > 64 || !xfer(addr, &reg, 1, buf, n + 1))
    {
        return false;
    }
    memcpy(out, &buf[1], n);
    return true;
}

static bool regWrite(uint8_t addr, uint8_t reg, const uint8_t *data, size_t n)
{
    uint8_t buf[2 + 64];
    if (n > 64)
    {
        return false;
    }
    buf[0] = reg;
    buf[1] = (uint8_t)n;
    memcpy(&buf[2], data, n);
    return xfer(addr, buf, n + 2, NULL, 0);
}

static bool readMode(uint8_t addr, char mode[5])
{
    uint8_t m[4];
    if (!regRead(addr, REG_MODE, m, 4))
    {
        return false;
    }
    memcpy(mode, m, 4);
    mode[4] = '\0';
    return true;
}

/*
 * One 4CC Task: DATA1 input (if any), CMD1, poll CMD1 until 0 (done) or
 * "!CMD" (rejected), then DATA1 output. TRM 5.1.3/5.1.4: the first DATA1
 * byte is the return code where the Task has one.
 */
static int task(PdPort *p, const char *cc, const uint8_t *in, size_t inN,
                uint8_t *out, size_t outN, uint32_t timeoutMs, uint32_t pollUs)
{
    if (inN && !regWrite(p->addr, REG_DATA1, in, inN))
    {
        return PD_ERR_I2C;
    }
    if (!regWrite(p->addr, REG_CMD1, (const uint8_t *)cc, 4))
    {
        return PD_ERR_I2C;
    }
    uint32_t t0 = nowMs();
    for (;;)
    {
        usleep(pollUs);
        uint8_t c[4];
        if (regRead(p->addr, REG_CMD1, c, 4))
        {
            if (!c[0] && !c[1] && !c[2] && !c[3])
            {
                break;
            }
            if (!memcmp(c, "!CMD", 4))
            {
                return PD_ERR_CMD;
            }
        }
        if (nowMs() - t0 > timeoutMs)
        {
            return PD_ERR_TIMEOUT;
        }
    }
    if (outN)
    {
        if (!regRead(p->addr, REG_DATA1, out, outN))
        {
            return PD_ERR_I2C;
        }
        memcpy((void *)p->cmdOut, out, outN < sizeof p->cmdOut ? outN : sizeof p->cmdOut);
    }
    return PD_OK;
}

static int taskStatus(PdPort *p, const char *cc, const uint8_t *in, size_t inN, uint32_t timeoutMs, uint32_t pollUs)
{
    uint8_t out[1];
    int e = task(p, cc, in, inN, out, 1, timeoutMs, pollUs);
    if (e)
    {
        return e;
    }
    return out[0] ? PD_ERR_STATUS : PD_OK;
}

static void le32(uint8_t *b, uint32_t v)
{
    b[0] = (uint8_t)v;
    b[1] = (uint8_t)(v >> 8);
    b[2] = (uint8_t)(v >> 16);
    b[3] = (uint8_t)(v >> 24);
}

/* ---- patch over I2Ct (TRM 6.5.1, 6.5.2, 7.2) ---- */
static int loadPatch(PdPort *p)
{
    const uint8_t *bundle = (const uint8_t *)tps25750x_lowRegion_i2c_array;
    uint32_t size = (uint32_t)gSizeLowRegionArray;
    uint8_t ff[11];
    memset(ff, 0xFF, sizeof ff);
    regWrite(p->addr, REG_INT_CLR1, ff, sizeof ff);

    uint8_t in[6], back[6], out[6];
    le32(in, size);
    in[4] = PATCH_ADDR;
    in[5] = PATCH_TIMEOUT;
    if (!regWrite(p->addr, REG_DATA1, in, 6))
    {
        return PD_ERR_I2C;
    }
    usleep(1000);
    if (!regRead(p->addr, REG_DATA1, back, 6) || memcmp(in, back, 6))
    {
        return PD_ERR_VERIFY;
    }
    int e = task(p, "PBMs", NULL, 0, out, 1, 1000, 10000);
    if (e)
    {
        return e;
    }
    if (out[0])
    {
        return PD_ERR_STATUS;   /* 4 size, 5 address, 6 timeout */
    }

    for (uint32_t off = 0; off < size; off += BURST_BYTES)
    {
        uint32_t n = size - off < BURST_BYTES ? size - off : BURST_BYTES;
        if (!xfer(PATCH_ADDR, bundle + off, n, NULL, 0))
        {
            return PD_ERR_I2C;
        }
        usleep(1000);
    }
    usleep(1000);
    regWrite(p->addr, REG_INT_CLR1, ff, sizeof ff);

    e = task(p, "PBMc", NULL, 0, out, 6, 3000, 10000);
    if (e)
    {
        return e;
    }
    /* TRM 6.5.2: out[0] return nibbles (0x8 = error), out[2] DevicePatchCompleteStatus,
     * out[3] AppConfigPatchCompleteStatus (0x80 = failure). MODE decides below. */
    if ((out[0] & 0x88) || out[3] == 0x80)
    {
        return PD_ERR_STATUS;
    }
    usleep(20000);
    char m[5];
    if (!readMode(p->addr, m) || strcmp(m, "APP "))
    {
        return PD_ERR_MODE;
    }
    return PD_OK;
}

/* ---- EEPROM through the controller (TRM 6.5.5 - 6.5.8), APP mode ---- */
static int flAd(PdPort *p, uint32_t a)
{
    uint8_t in[4];
    le32(in, a);
    return taskStatus(p, "FLad", in, 4, 200, 1000);
}

static int flWd(PdPort *p, const uint8_t *d, size_t n)
{
    return taskStatus(p, "FLwd", d, n, 300, 1000);
}

static int flVy(PdPort *p, uint32_t a)
{
    uint8_t in[4];
    le32(in, a);
    return taskStatus(p, "FLvy", in, 4, 500, 2000) ? PD_ERR_VERIFY : PD_OK;
}

/*
 * 16 bytes of EEPROM at a. TRM 6.5.5 shows FLrd's output as the data alone;
 * TI's SLVAFL1 example reads a status byte first. 17 bytes are read, and the
 * first call with known contents (`expect`) settles which layout this part uses.
 */
static int flRd(PdPort *p, uint32_t a, uint8_t data[FLRD_BYTES], const uint8_t *expect)
{
    uint8_t in[4], out[FLRD_BYTES + 1];
    le32(in, a);
    int e = task(p, "FLrd", in, 4, out, sizeof out, 200, 1000);
    if (e)
    {
        return e;
    }
    if (flrdOffset < 0 && expect)
    {
        if (!memcmp(out, expect, FLRD_BYTES))
        {
            flrdOffset = 0;
        }
        else if (!memcmp(out + 1, expect, FLRD_BYTES))
        {
            flrdOffset = 1;
        }
    }
    memcpy(data, out + (flrdOffset > 0 ? 1 : 0), FLRD_BYTES);
    return PD_OK;
}

/* Image byte at i, with the two region pointers held at 0 until the end */
static uint8_t imageByte(uint32_t i, bool withPointers)
{
    if (!withPointers && (i < 4 || (i >= 0x400 && i < 0x404)))
    {
        return 0;
    }
    return (uint8_t)tps25750x_fullFlash_i2c_array[i];
}

static int writePointers(PdPort *p, bool valid)
{
    static const uint32_t at[2] = {0x0000, 0x0400};
    for (int r = 0; r < 2; r++)
    {
        uint8_t v[4], got[FLRD_BYTES], exp[FLRD_BYTES];
        for (int i = 0; i < 4; i++)
        {
            v[i] = valid ? (uint8_t)tps25750x_fullFlash_i2c_array[at[r] + i] : 0;
        }
        int e = flAd(p, at[r]);
        if (!e)
        {
            e = flWd(p, v, 4);
        }
        if (e)
        {
            return e;
        }
        p->bytesWritten += 4;
        for (int i = 0; i < FLRD_BYTES; i++)
        {
            exp[i] = i < 4 ? v[i] : 0xFF;
        }
        e = flRd(p, at[r], got, exp);
        if (e)
        {
            return e;
        }
        if (memcmp(got, v, 4))
        {
            p->badAddr = at[r];
            return PD_ERR_VERIFY;
        }
    }
    return PD_OK;
}

/* Does the EEPROM already hold exactly this image? (read only) */
static bool eepromMatches(PdPort *p)
{
    uint32_t size = (uint32_t)gSizeFullFlashArray;
    for (uint32_t a = 0; a < size; a += FLRD_BYTES)
    {
        uint8_t exp[FLRD_BYTES], got[FLRD_BYTES];
        uint32_t n = size - a < FLRD_BYTES ? size - a : FLRD_BYTES;
        for (uint32_t i = 0; i < FLRD_BYTES; i++)
        {
            exp[i] = i < n ? imageByte(a + i, true) : 0xFF;
        }
        if (flRd(p, a, got, exp) || memcmp(got, exp, n))
        {
            return false;
        }
    }
    return true;
}

static int writeEeprom(PdPort *p)
{
    uint32_t size = (uint32_t)gSizeFullFlashArray;
    int e;

    p->step = PD_STEP_EE_INVAL;
    say("  EEPROM: region pointers to 0\r\n");
    if ((e = writePointers(p, false)))
    {
        return e;
    }
    p->eeWritten = 1;

    p->step = PD_STEP_EE_WRITE;
    say("  EEPROM: writing the image\r\n");
    if ((e = flAd(p, 0)))
    {
        return e;
    }
    for (uint32_t a = 0; a < size; a += FLWD_BYTES)
    {
        uint8_t d[FLWD_BYTES];
        uint32_t n = size - a < FLWD_BYTES ? size - a : FLWD_BYTES;
        for (uint32_t i = 0; i < n; i++)
        {
            d[i] = imageByte(a + i, false);
        }
        if ((e = flWd(p, d, n)))
        {
            p->badAddr = a;
            return e;
        }
        p->bytesWritten += n;
    }

    p->step = PD_STEP_EE_VERIFY;
    say("  EEPROM: FLvy both regions, read back\r\n");
    if ((e = flVy(p, LOW_START)) || (e = flVy(p, HIGH_START)))
    {
        return e;
    }
    for (uint32_t a = 0; a < size; a += FLRD_BYTES)
    {
        uint8_t exp[FLRD_BYTES], got[FLRD_BYTES];
        uint32_t n = size - a < FLRD_BYTES ? size - a : FLRD_BYTES;
        for (uint32_t i = 0; i < FLRD_BYTES; i++)
        {
            exp[i] = i < n ? imageByte(a + i, false) : 0xFF;
        }
        if ((e = flRd(p, a, got, exp)))
        {
            return e;
        }
        if (memcmp(got, exp, n))
        {
            p->badAddr = a;
            return PD_ERR_VERIFY;
        }
    }

    p->step = PD_STEP_EE_POINTERS;
    say("  EEPROM: region pointers 0x0800 / 0x4400\r\n");
    return writePointers(p, true);
}

static int rebootFromEeprom(PdPort *p)
{
    p->step = PD_STEP_GAID;
    say("  GAID: cold reset, expect 'APP ' from the EEPROM\r\n");
    regWrite(p->addr, REG_CMD1, (const uint8_t *)"GAID", 4);
    usleep(1500000);   /* TRM 6.2: error recovery, ~1 s, then the cold restart */
    uint32_t t0 = nowMs();
    char m[5] = "";
    while (nowMs() - t0 < 6000)
    {
        if (readMode(p->addr, m) && !strcmp(m, "APP "))
        {
            break;
        }
        usleep(100000);
    }
    memcpy((void *)p->modeEnd, m, 5);
    if (strcmp(m, "APP "))
    {
        return PD_ERR_BOOT;
    }
    if (!regRead(p->addr, REG_BOOTFLAGS, (uint8_t *)p->bootEnd, 5))
    {
        return PD_ERR_I2C;
    }
    /* Boot Flags bits 31:29 Patch Config Source, 5 = EEPROM (TRM 5.1.14) */
    return (p->bootEnd[3] >> 5) == 5 ? PD_OK : PD_ERR_BOOT;
}

static void logPort(const PdPort *p, const char *what)
{
    char line[160];
    snprintf(line, sizeof line,
             "PD 0x%02X: %s, err %d, step %u, MODE '%s' -> '%s', Boot Flags %02X%02X%02X%02X%02X -> %02X%02X%02X%02X%02X, "
             "%lu B written, %lu ms\r\n",
             p->addr, what, p->err, p->step, p->modeStart, p->modeEnd,
             p->bootStart[4], p->bootStart[3], p->bootStart[2], p->bootStart[1], p->bootStart[0],
             p->bootEnd[4], p->bootEnd[3], p->bootEnd[2], p->bootEnd[1], p->bootEnd[0],
             (unsigned long)p->bytesWritten, (unsigned long)p->ms);
    say(line);
}

static int doPort(PdPort *p)
{
    int e;
    char m[5];
    if (!strcmp((const char *)p->modeStart, "PTCH"))
    {
        p->step = PD_STEP_PBM;
        say("  PTCH: loading the patch bundle over I2C\r\n");
        if ((e = loadPatch(p)))
        {
            return e;
        }
    }
    else if (!strcmp((const char *)p->modeStart, "APP "))
    {
        bool fromEeprom = (p->bootStart[3] >> 5) == 5;
        p->step = PD_STEP_EE_VERIFY;
        if (fromEeprom && !flVy(p, LOW_START) && !flVy(p, HIGH_START) && eepromMatches(p))
        {
            say("  APP from EEPROM, EEPROM equals the image: nothing written\r\n");
            memcpy((void *)p->modeEnd, (const void *)p->modeStart, 5);
            memcpy((void *)p->bootEnd, (const void *)p->bootStart, 5);
            p->step = PD_STEP_DONE;
            regRead(p->addr, REG_IOCONFIG, (uint8_t *)p->ioConfig, 8);
            return PD_OK;
        }
    }
    else
    {
        return PD_ERR_MODE;
    }
    if (!readMode(p->addr, m) || strcmp(m, "APP "))
    {
        return PD_ERR_MODE;
    }
    if ((e = writeEeprom(p)) || (e = rebootFromEeprom(p)))
    {
        return e;
    }
    regRead(p->addr, REG_IOCONFIG, (uint8_t *)p->ioConfig, 8);
    p->step = PD_STEP_DONE;
    return PD_OK;
}

int pdLoadAll(I2C_Handle i2c, void (*log)(const char *s), bool write)
{
    static const uint8_t addrs[2] = {0x20, 0x21};
    bus = i2c;
    logf_ = log;
    memset((void *)&g_pdLoad, 0, sizeof g_pdLoad);
    g_pdLoad.magic = 0x50444C44;

    /* The bundle must be the one this loader expects: pointers 0x0800 / 0x4400,
     * and the Low Region copy in both regions */
    const uint8_t *img = (const uint8_t *)tps25750x_fullFlash_i2c_array;
    uint32_t low = (uint32_t)gSizeLowRegionArray;
    if ((uint32_t)gSizeFullFlashArray < HIGH_START + low ||
        img[0] != 0x00 || img[1] != 0x08 || img[2] || img[3] ||
        img[0x400] != 0x00 || img[0x401] != 0x44 || img[0x402] || img[0x403] ||
        memcmp(img + LOW_START, tps25750x_lowRegion_i2c_array, low) ||
        memcmp(img + HIGH_START, tps25750x_lowRegion_i2c_array, low))
    {
        say("PD load: the linked bundle is not laid out as expected; nothing done\r\n");
        g_pdLoad.result = PD_ERR_VERIFY;
        g_pdLoad.done = 1;
        return PD_ERR_VERIFY;
    }

    /* Read-only first: both controllers must answer before anything is written */
    say("PD load: read-only check of 0x20 and 0x21\r\n");
    int result = PD_OK;
    for (int i = 0; i < 2; i++)
    {
        PdPort *p = (PdPort *)&g_pdLoad.port[i];
        char m[5] = "????";
        p->addr = addrs[i];
        p->step = PD_STEP_CHECK;
        if (!readMode(p->addr, m))
        {
            p->err = PD_ERR_ABSENT;
        }
        else
        {
            regRead(p->addr, REG_BOOTFLAGS, p->bootStart, 5);
        }
        memcpy(p->modeStart, m, 5);
        logPort(p, p->err ? "NOT ANSWERING" : "found");
        if (p->err && !result)
        {
            result = p->err;
        }
    }
    if (!result && !write)
    {
        say("PD load: check-only build, nothing written\r\n");
        g_pdLoad.done = 1;
        return PD_OK;
    }
    if (result)
    {
        say("PD load: a controller is missing; nothing written\r\n");
        g_pdLoad.result = result;
        g_pdLoad.done = 1;
        return result;
    }

    for (int i = 0; i < 2; i++)
    {
        PdPort *p = (PdPort *)&g_pdLoad.port[i];
        uint32_t t0 = nowMs();
        int e = doPort(p);
        p->err = (int8_t)e;
        p->ms = nowMs() - t0;
        logPort(p, e ? "FAILED" : "done");
        if (e)
        {
            g_pdLoad.result = e;
            break;
        }
    }
    say(g_pdLoad.result ? "PD load: STOPPED, see above\r\n" : "PD load: both ports done\r\n");
    g_pdLoad.done = 1;
    return g_pdLoad.result;
}

#endif /* PD_LOAD */
