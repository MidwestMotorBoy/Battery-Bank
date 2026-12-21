/*
 * Pack I2C bus task: see pack_bus.h. Gauge part: Command numbers, layouts and bits are from
 * TI SLUUBK0B (datasheets/bq40z50-r2-trm-sluubk0.pdf) and match
 * tools/gauge/monolith_gauge/bq40z50.py, which has run for days on board 1.
 *
 * Schedule: SBS basics every second, status registers and DAStatus2 every
 * 5 s, capacity/cycle/lifetime data every 60 s. About 20 transactions in the
 * worst second at 100 kHz: a few ms of bus time.
 */
#include <string.h>

#include <FreeRTOS.h>
#include <semphr.h>
#include <task.h>

#include <ti/drivers/I2C.h>
#include <ti/drivers/dpl/ClockP.h>

#include "ti_drivers_config.h"
#include "pack_bus.h"

#define GAUGE_ADDR          0x0B
#define XFER_TIMEOUT_MS     100
#define REOPEN_AFTER_FAILS  5           /* consecutive failed passes before I2C is reopened */

#define STATUS_EVERY_S      5
#define SLOW_EVERY_S        60

/* SBS commands */
#define SBS_TEMPERATURE     0x08
#define SBS_VOLTAGE         0x09
#define SBS_CURRENT         0x0A
#define SBS_RSOC            0x0D
#define SBS_REM_CAP         0x0F
#define SBS_FCC             0x10
#define SBS_AVG_TTE         0x12
#define SBS_BATTERY_STATUS  0x16
#define SBS_CYCLE_COUNT     0x17
#define SBS_DESIGN_CAP      0x18
#define SBS_MFG_DATE        0x1B
#define SBS_CELL_V1         0x3F        /* cell 2 = 0x3E, 3 = 0x3D, 4 = 0x3C */
#define SBS_SOH             0x4F
#define SBS_MAC_BLOCK       0x44

/* ManufacturerBlockAccess() subcommands */
#define MAC_SAFETY_STATUS   0x0051
#define MAC_OPERATION       0x0054
#define MAC_GAUGING         0x0056
#define MAC_MFG_STATUS      0x0057
#define MAC_LIFETIME_1      0x0060      /* .. 0x0064 */
#define MAC_DA_STATUS_2     0x0072

#define ERR_BAD_REPLY       (-100)      /* short count or the MAC echo didn't match */

static I2C_Handle      i2c;
static uint32_t        xferTicks;
static BusSnapshot   shared;          /* read by Bus_get under the lock */
static BusSnapshot   work;            /* only the gauge task touches this */
static SemaphoreHandle_t lock;
static StaticSemaphore_t lockBuf;

#define BUS_STACK_WORDS   384
static StaticTask_t    taskBuf;
static StackType_t     taskStack[BUS_STACK_WORDS];

/* ---- SMBus primitives ----------------------------------------------------- */
static bool openBus(void);

static int16_t xferTo(uint8_t addr, const uint8_t *tx, size_t ntx, uint8_t *rx, size_t nrx)
{
    if (i2c == NULL && !openBus())
    {
        return I2C_STATUS_ERROR;
    }
    I2C_Transaction t;
    memset(&t, 0, sizeof(t));
    t.targetAddress = addr;
    t.writeBuf      = (void *)tx;
    t.writeCount    = ntx;
    t.readBuf       = rx;
    t.readCount     = nrx;
    int_fast16_t st = I2C_transferTimeout(i2c, &t, xferTicks);
    return (int16_t)st;
}

static int16_t xfer(const uint8_t *tx, size_t ntx, uint8_t *rx, size_t nrx)
{
    return xferTo(GAUGE_ADDR, tx, ntx, rx, nrx);
}

static int16_t readWord(uint8_t cmd, uint16_t *out)
{
    uint8_t rx[2];
    int16_t st = xfer(&cmd, 1, rx, 2);
    if (st == I2C_STATUS_SUCCESS)
    {
        *out = (uint16_t)(rx[0] | (rx[1] << 8));
    }
    return st;
}

/* MAC read: block-write the subcommand to 0x44, block-read 0x44 back. The
 * reply is [count][cmd lo][cmd hi][data...]; `len` is the data length the
 * TRM gives for this subcommand. */
static int16_t macRead(uint16_t cmd, uint8_t *data, uint8_t len)
{
    uint8_t tx[4] = { SBS_MAC_BLOCK, 2, (uint8_t)cmd, (uint8_t)(cmd >> 8) };
    uint8_t rx[1 + 2 + 32];
    int16_t st;

    if (len > 32)
    {
        return ERR_BAD_REPLY;
    }
    st = xfer(tx, sizeof(tx), NULL, 0);
    if (st != I2C_STATUS_SUCCESS)
    {
        return st;
    }
    uint8_t reg = SBS_MAC_BLOCK;
    st = xfer(&reg, 1, rx, 3u + len);
    if (st != I2C_STATUS_SUCCESS)
    {
        return st;
    }
    if (rx[0] < 2u + len || rx[1] != (uint8_t)cmd || rx[2] != (uint8_t)(cmd >> 8))
    {
        return ERR_BAD_REPLY;
    }
    memcpy(data, &rx[3], len);
    return I2C_STATUS_SUCCESS;
}

static uint32_t le32(const uint8_t *b)
{
    return (uint32_t)b[0] | ((uint32_t)b[1] << 8) | ((uint32_t)b[2] << 16) | ((uint32_t)b[3] << 24);
}

static uint16_t le16(const uint8_t *b)
{
    return (uint16_t)(b[0] | (b[1] << 8));
}

/* ---- Read groups ---------------------------------------------------------- */
#define TRY(x) do { int16_t s_ = (x); if (s_ != I2C_STATUS_SUCCESS) { return s_; } } while (0)

static int16_t readFast(BusSnapshot *g)
{
    uint16_t w;
    TRY(readWord(SBS_VOLTAGE, &g->voltage_mv));
    TRY(readWord(SBS_CURRENT, &w));
    g->current_ma = (int16_t)w;
    TRY(readWord(SBS_RSOC, &g->rsoc_pct));
    TRY(readWord(SBS_REM_CAP, &g->remaining_mah));
    TRY(readWord(SBS_FCC, &g->full_charge_mah));
    TRY(readWord(SBS_AVG_TTE, &g->avg_tte_min));
    TRY(readWord(SBS_BATTERY_STATUS, &g->battery_status));
    for (int i = 0; i < 4; i++)
    {
        TRY(readWord((uint8_t)(SBS_CELL_V1 - i), &g->cell_mv[i]));
    }
    return I2C_STATUS_SUCCESS;
}

static int16_t readStatus(BusSnapshot *g)
{
    uint8_t b[16];
    TRY(macRead(MAC_OPERATION, b, 4));
    g->operation_status = le32(b);
    TRY(macRead(MAC_SAFETY_STATUS, b, 4));
    g->safety_status = le32(b);
    TRY(macRead(MAC_GAUGING, b, 3));
    g->gauging_status = (uint32_t)b[0] | ((uint32_t)b[1] << 8) | ((uint32_t)b[2] << 16);
    TRY(macRead(MAC_DA_STATUS_2, b, 16));
    for (int i = 0; i < 8; i++)
    {
        g->temp_dc[i] = (int16_t)((int32_t)le16(&b[2 * i]) - 2732);     /* 0.1 K -> 0.1 degC */
    }
    g->statusValid = true;
    return I2C_STATUS_SUCCESS;
}

static int16_t readSlow(BusSnapshot *g)
{
    uint8_t b[4];
    TRY(readWord(SBS_CYCLE_COUNT, &g->cycle_count));
    TRY(readWord(SBS_DESIGN_CAP, &g->design_mah));
    TRY(readWord(SBS_SOH, &g->soh_raw));
    TRY(macRead(MAC_MFG_STATUS, b, 2));
    g->mfg_status = le16(b);
    g->slowValid = true;
    return I2C_STATUS_SUCCESS;
}

/* Lifetime Data blocks 1-5 (MAC 0x0060-0x0064) condensed as
 * docs/app/firmware-interface.md "Pack Life" says. */
static int16_t readLife(BusSnapshot *g)
{
    static const uint8_t blockLen[5] = { 32, 8, 16, 32, 32 };
    uint8_t blk[5][32];
    MonoLife l;
    uint16_t mfgDate;

    for (int i = 0; i < 5; i++)
    {
        TRY(macRead((uint16_t)(MAC_LIFETIME_1 + i), blk[i], blockLen[i]));
    }
    TRY(readWord(SBS_MFG_DATE, &mfgDate));

    MonoLife_init(&l);
    l.manufacture_date = mfgDate;

    /* Block 1: cell max V x4, cell min V x4, deltas, currents, temps */
    uint16_t cmax = 0, cmin = 0x7FFF;
    for (int c = 0; c < 4; c++)
    {
        uint16_t mx = le16(&blk[0][2 * c]);
        uint16_t mn = le16(&blk[0][8 + 2 * c]);
        cmax = mx > cmax ? mx : cmax;
        cmin = mn < cmin ? mn : cmin;
    }
    l.cell_max_mv       = cmax;
    l.cell_min_mv       = cmin;
    l.max_delta_cell_mv = le16(&blk[0][16]);
    l.max_charge_ma     = (int16_t)le16(&blk[0][18]);
    l.max_discharge_ma  = (int16_t)le16(&blk[0][20]);
    l.max_temp_cell_c   = (int8_t)blk[0][26];
    l.min_temp_cell_c   = (int8_t)blk[0][27];
    l.max_temp_fet_c    = (int8_t)blk[0][31];

    /* Block 2: shutdowns, CB time per cell */
    l.shutdowns = blk[1][0];
    for (int c = 0; c < 4; c++)
    {
        uint8_t t = blk[1][4 + c];
        l.max_balance_time_2h = t > l.max_balance_time_2h ? t : l.max_balance_time_2h;
    }

    /* Block 3: runtime, then the seven temperature-band times */
    l.runtime_2h = le16(&blk[2][0]);
    for (int i = 0; i < 7; i++)
    {
        l.band_2h[i] = le16(&blk[2][2 + 2 * i]);
    }

    /* Blocks 4-5: (count, last cycle) pairs. Safety events are the 8 pairs of
     * block 4 and the first 4 of block 5 (ASCC, OTC, OTD, OTF). */
    uint32_t events = 0;
    uint16_t lastCycle = 0;
    bool any = false;
    for (int i = 0; i < 12; i++)
    {
        const uint8_t *pair = (i < 8) ? &blk[3][4 * i] : &blk[4][4 * (i - 8)];
        uint16_t n = le16(pair), last = le16(pair + 2);
        if (n > 0)
        {
            events += n;
            any = true;
            lastCycle = last > lastCycle ? last : lastCycle;
        }
    }
    l.safety_events     = events > 0xFFFF ? 0xFFFF : (uint16_t)events;
    l.last_safety_cycle = any ? lastCycle : MONO_U16_NA;
    l.full_charges      = le16(&blk[4][16]);        /* Valid Charge Term */
    l.qmax_updates      = le16(&blk[4][20]);        /* Qmax Update */

    l.life_flags = (g->slowValid && (g->mfg_status & GS_MFG_LF_EN)) ? 1 : 0;

    g->life = l;
    g->lifeValid = true;
    return I2C_STATUS_SUCCESS;
}

/* ---- TPS25751 ports ------------------------------------------------------- */
static const uint8_t pdAddr[2] = { 0x20, 0x21 };

/* Register read: write the register number, read [byte count][data...] and
 * stop after `len` data bytes (allowed: TRM SLVUCR8 1.3.1). */
static int16_t pdRead(uint8_t addr, uint8_t reg, uint8_t *data, uint8_t len)
{
    uint8_t rx[1 + 32];
    if (len > 32)
    {
        return ERR_BAD_REPLY;
    }
    int16_t st = xferTo(addr, &reg, 1, rx, 1u + len);
    if (st != I2C_STATUS_SUCCESS)
    {
        return st;
    }
    if (rx[0] < len)
    {
        return ERR_BAD_REPLY;
    }
    memcpy(data, &rx[1], len);
    return I2C_STATUS_SUCCESS;
}

static int16_t readPort(int i, BusPort *p, bool modeDue)
{
    uint8_t a = pdAddr[i];
    uint8_t b[31];

    if (modeDue || p->mode != PD_MODE_APP)
    {
        TRY(pdRead(a, 0x03, b, 4));
        p->mode = le32(b);
    }
    if (p->mode != PD_MODE_APP)
    {
        return I2C_STATUS_SUCCESS;      /* BOOT/PTCH: only Mode is meaningful */
    }
    TRY(pdRead(a, 0x1A, b, 4));
    p->status = le32(b);
    TRY(pdRead(a, 0x3F, b, 2));
    p->power_status = le16(b);

    p->active_pdo = p->active_rdo = p->partner_rdo = p->src_pdo = 0;
    if ((p->status & PD_ST_PLUG_PRESENT) && PD_PS_TYPEC_CURRENT(p->power_status) == 3)
    {
        if (p->status & PD_ST_PORT_SOURCE)
        {
            TRY(pdRead(a, 0x35, b, 16));
            p->partner_rdo = le32(&b[12]);
            uint8_t pos = (uint8_t)(p->partner_rdo >> 28);  /* 1-based object position */
            if (pos >= 1 && pos <= 7)
            {
                /* TX Source Caps: 3-byte header, then PDO 1..7 */
                TRY(pdRead(a, 0x32, b, (uint8_t)(3 + 4 * pos)));
                if ((b[0] & 7u) >= pos)
                {
                    p->src_pdo = le32(&b[3 + 4 * (pos - 1)]);
                }
            }
        }
        else
        {
            TRY(pdRead(a, 0x34, b, 4));
            p->active_pdo = le32(b);
            TRY(pdRead(a, 0x35, b, 4));
            p->active_rdo = le32(b);
        }
    }
    return I2C_STATUS_SUCCESS;
}

/* True if either controller answered. */
static bool readPorts(BusSnapshot *g, bool modeDue)
{
    bool any = false;
    for (int i = 0; i < 2; i++)
    {
        BusPort *p = &g->port[i];
        int16_t st = readPort(i, p, modeDue);
        if (st == I2C_STATUS_SUCCESS)
        {
            p->okReads++;
            p->online = (p->mode == PD_MODE_APP);
            any = true;
        }
        else
        {
            p->failedReads++;
            p->lastError = st;
            p->online = false;
        }
    }
    return any;
}

/* ---- Task ----------------------------------------------------------------- */
static bool openBus(void)
{
    I2C_Params p;
    I2C_Params_init(&p);
    p.bitRate = I2C_100kHz;                         /* SMBus */
    i2c = I2C_open(CONFIG_I2C_BUS, &p);
    return i2c != NULL;
}

static void publish(void)
{
    xSemaphoreTake(lock, portMAX_DELAY);
    shared = work;
    xSemaphoreGive(lock);
}

static void busTask(void *arg)
{
    (void)arg;
    TickType_t wake = xTaskGetTickCount();
    uint32_t pass = 0;
    uint32_t fails = 0;
    bool statusDue = true, slowDue = true, lifeDue = true;

    for (;;)
    {
        int16_t st = readFast(&work);

        if (st == I2C_STATUS_SUCCESS && (statusDue || pass % STATUS_EVERY_S == 0))
        {
            st = readStatus(&work);
            statusDue = (st != I2C_STATUS_SUCCESS);
        }
        if (st == I2C_STATUS_SUCCESS && (slowDue || pass % SLOW_EVERY_S == 0))
        {
            st = readSlow(&work);
            slowDue = (st != I2C_STATUS_SUCCESS);
            lifeDue = lifeDue || !slowDue;
        }
        if (st == I2C_STATUS_SUCCESS && lifeDue)
        {
            st = readLife(&work);
            lifeDue = (st != I2C_STATUS_SUCCESS);
        }

        bool portsOk = readPorts(&work, pass % STATUS_EVERY_S == 0);

        work.seq++;
        if (st == I2C_STATUS_SUCCESS)
        {
            work.okReads++;
            work.online = true;
        }
        else
        {
            work.failedReads++;
            work.lastError = st;
            work.online = false;
        }
        /* Nobody on the bus answering at all for several passes: reset the
         * controller in case the bus or driver is wedged. */
        if (st == I2C_STATUS_SUCCESS || portsOk)
        {
            fails = 0;
        }
        else
        {
            if (++fails == REOPEN_AFTER_FAILS)
            {
                I2C_close(i2c);
                i2c = NULL;             /* xferTo reopens it */
                fails = 0;
            }
        }
        publish();

        pass++;
        vTaskDelayUntil(&wake, pdMS_TO_TICKS(1000));
    }
}

bool Bus_start(void)
{
    xferTicks = (XFER_TIMEOUT_MS * 1000u) / ClockP_getSystemTickPeriod();
    if (xferTicks == 0)
    {
        xferTicks = 1;
    }
    memset(&work, 0, sizeof(work));
    MonoLife_init(&work.life);
    shared = work;

    lock = xSemaphoreCreateMutexStatic(&lockBuf);
    if (lock == NULL)
    {
        return false;
    }
    I2C_init();
    if (!openBus())
    {
        return false;
    }
    /* Priority 1, the same as the BLEAppUtil task; the stack's own tasks
     * are higher, so a slow bus never delays the radio. */
    return xTaskCreateStatic(busTask, "i2cbus", BUS_STACK_WORDS, NULL, 1,
                             taskStack, &taskBuf) != NULL;
}

void Bus_get(BusSnapshot *out)
{
    xSemaphoreTake(lock, portMAX_DELAY);
    *out = shared;
    xSemaphoreGive(lock);
}
