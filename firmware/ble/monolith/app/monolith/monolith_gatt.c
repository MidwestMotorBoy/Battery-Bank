/*
 * GATT tables for the Monolith pack: Battery Service and Monolith service.
 * See monolith_gatt.h, and docs/app/ble-gatt-spec.md for the contract.
 *
 * Patterned on TI's data_stream_server.c (LPF3 SDK 9.23): attribute tables
 * registered with GATTServApp, CCC tables per notifying characteristic, and
 * writes handed to the application task with BLEAppUtil_invokeFunction().
 */
#include <string.h>

#include <ti/drivers/dpl/HwiP.h>

#include "ti/ble/stack_util/icall/app/icall.h"
#include "ti/ble/stack_util/icall/app/icall_ble_api.h"
#include "ti/ble/app_util/framework/bleapputil_api.h"

#include "monolith_gatt.h"
#include "pack_model.h"

/* Debug Log (DDE70109) is only in dev builds (spec 4.8). This firmware is a
 * dev build until there's a production one; build with MONO_DEBUG_LOG=0 to
 * leave it out. */
#ifndef MONO_DEBUG_LOG
#define MONO_DEBUG_LOG 1
#endif

/* Notification header: opcode + handle. */
#define NOTI_HDR_SIZE   (ATT_OPCODE_SIZE + 2)

/* Application error "value out of range" (spec 4.5). */
#define ATT_ERR_MONO_OUT_OF_RANGE   0x80

/* ---- UUIDs --------------------------------------------------------------- */
/* DDE7xxxx-422D-4970-B281-8D5F2C2119C3, little-endian on the air. */
#define MONO_UUID(id) \
    { 0xC3, 0x19, 0x21, 0x2C, 0x5F, 0x8D, 0x81, 0xB2, \
      0x70, 0x49, 0x2D, 0x42, LO_UINT16(id), HI_UINT16(id), 0xE7, 0xDD }

static const uint8 monoServiceUUID[ATT_UUID_SIZE]  = MONO_UUID(0x0001);
static const uint8 protoVersionUUID[ATT_UUID_SIZE] = MONO_UUID(0x0101);
static const uint8 statusUUID[ATT_UUID_SIZE]       = MONO_UUID(0x0102);
static const uint8 portsUUID[ATT_UUID_SIZE]        = MONO_UUID(0x0103);
static const uint8 tempsUUID[ATT_UUID_SIZE]        = MONO_UUID(0x0104);
static const uint8 settingsUUID[ATT_UUID_SIZE]     = MONO_UUID(0x0105);
static const uint8 commandUUID[ATT_UUID_SIZE]      = MONO_UUID(0x0106);
static const uint8 cmdResultUUID[ATT_UUID_SIZE]    = MONO_UUID(0x0107);
static const uint8 gaugeHealthUUID[ATT_UUID_SIZE]  = MONO_UUID(0x0108);
#if MONO_DEBUG_LOG
static const uint8 debugLogUUID[ATT_UUID_SIZE]     = MONO_UUID(0x0109);
#endif
static const uint8 packLifeUUID[ATT_UUID_SIZE]     = MONO_UUID(0x010A);

static const uint8 battServiceUUID[ATT_BT_UUID_SIZE] = { LO_UINT16(0x180F), HI_UINT16(0x180F) };
static const uint8 battLevelUUID[ATT_BT_UUID_SIZE]   = { LO_UINT16(0x2A19), HI_UINT16(0x2A19) };

static const gattAttrType_t monoService = { ATT_UUID_SIZE, monoServiceUUID };
static const gattAttrType_t battService = { ATT_BT_UUID_SIZE, battServiceUUID };

/* ---- Values -------------------------------------------------------------- */
/* Each characteristic value attribute points at its own byte of valTag[], so
 * the callbacks can tell which characteristic an attribute is. The real
 * value lives in cache[]. */
static uint8 valTag[MONO_CHAR_COUNT];

static uint8    cache[MONO_CHAR_COUNT][MONO_LEN_PACK_LIFE];
static uint16_t cacheLen[MONO_CHAR_COUNT];

/* Characteristics a client can read. */
static const uint16_t readableMask =
    (1u << MONO_CHAR_BATTERY_LEVEL) | (1u << MONO_CHAR_PROTOCOL_VERSION) |
    (1u << MONO_CHAR_STATUS) | (1u << MONO_CHAR_PORTS) |
    (1u << MONO_CHAR_TEMPERATURES) | (1u << MONO_CHAR_SETTINGS) |
    (1u << MONO_CHAR_GAUGE_HEALTH) | (1u << MONO_CHAR_PACK_LIFE);

/* CCC tables, one per notifying characteristic. The attribute table points
 * at the pointer (TI's convention: GATT_CCC_TBL dereferences it). */
#define N_NOTIFY 6
static gattCharCfg_t  cccStore[N_NOTIFY][MAX_NUM_BLE_CONNS];
static gattCharCfg_t *cccPtr[MONO_CHAR_COUNT];

/* Properties */
static uint8 propRead        = GATT_PROP_READ;
static uint8 propReadNotify  = GATT_PROP_READ | GATT_PROP_NOTIFY;
static uint8 propReadWrite   = GATT_PROP_READ | GATT_PROP_WRITE;
static uint8 propWrite       = GATT_PROP_WRITE;
static uint8 propNotify      = GATT_PROP_NOTIFY;

/* ---- Attribute tables ---------------------------------------------------- */
static gattAttribute_t battAttrTbl[] =
{
    GATT_BT_ATT(primaryServiceUUID, GATT_PERMIT_READ, (uint8 *)&battService),
    GATT_BT_ATT(characterUUID,      GATT_PERMIT_READ, &propReadNotify),
    GATT_BT_ATT(battLevelUUID,      GATT_PERMIT_READ, &valTag[MONO_CHAR_BATTERY_LEVEL]),
    GATT_BT_ATT(clientCharCfgUUID,  GATT_PERMIT_READ | GATT_PERMIT_WRITE, (uint8 *)&cccPtr[MONO_CHAR_BATTERY_LEVEL]),
};

static gattAttribute_t monoAttrTbl[] =
{
    GATT_BT_ATT(primaryServiceUUID, GATT_PERMIT_READ, (uint8 *)&monoService),

    /* Protocol Version: read */
    GATT_BT_ATT(characterUUID,      GATT_PERMIT_READ, &propRead),
    GATT_ATT(protoVersionUUID,      GATT_PERMIT_READ, &valTag[MONO_CHAR_PROTOCOL_VERSION]),

    /* Status: read, notify */
    GATT_BT_ATT(characterUUID,      GATT_PERMIT_READ, &propReadNotify),
    GATT_ATT(statusUUID,            GATT_PERMIT_READ, &valTag[MONO_CHAR_STATUS]),
    GATT_BT_ATT(clientCharCfgUUID,  GATT_PERMIT_READ | GATT_PERMIT_WRITE, (uint8 *)&cccPtr[MONO_CHAR_STATUS]),

    /* Ports: read, notify */
    GATT_BT_ATT(characterUUID,      GATT_PERMIT_READ, &propReadNotify),
    GATT_ATT(portsUUID,             GATT_PERMIT_READ, &valTag[MONO_CHAR_PORTS]),
    GATT_BT_ATT(clientCharCfgUUID,  GATT_PERMIT_READ | GATT_PERMIT_WRITE, (uint8 *)&cccPtr[MONO_CHAR_PORTS]),

    /* Temperatures: read, notify */
    GATT_BT_ATT(characterUUID,      GATT_PERMIT_READ, &propReadNotify),
    GATT_ATT(tempsUUID,             GATT_PERMIT_READ, &valTag[MONO_CHAR_TEMPERATURES]),
    GATT_BT_ATT(clientCharCfgUUID,  GATT_PERMIT_READ | GATT_PERMIT_WRITE, (uint8 *)&cccPtr[MONO_CHAR_TEMPERATURES]),

    /* Settings: read open, write needs an encrypted link (spec 6) */
    GATT_BT_ATT(characterUUID,      GATT_PERMIT_READ, &propReadWrite),
    GATT_ATT(settingsUUID,          GATT_PERMIT_READ | GATT_PERMIT_ENCRYPT_WRITE, &valTag[MONO_CHAR_SETTINGS]),

    /* Command: write, encrypted link */
    GATT_BT_ATT(characterUUID,      GATT_PERMIT_READ, &propWrite),
    GATT_ATT(commandUUID,           GATT_PERMIT_ENCRYPT_WRITE, &valTag[MONO_CHAR_COMMAND]),

    /* Command Result: notify */
    GATT_BT_ATT(characterUUID,      GATT_PERMIT_READ, &propNotify),
    GATT_ATT(cmdResultUUID,         0, &valTag[MONO_CHAR_COMMAND_RESULT]),
    GATT_BT_ATT(clientCharCfgUUID,  GATT_PERMIT_READ | GATT_PERMIT_WRITE, (uint8 *)&cccPtr[MONO_CHAR_COMMAND_RESULT]),

    /* Gauge Health: read */
    GATT_BT_ATT(characterUUID,      GATT_PERMIT_READ, &propRead),
    GATT_ATT(gaugeHealthUUID,       GATT_PERMIT_READ, &valTag[MONO_CHAR_GAUGE_HEALTH]),

    /* Pack Life: read */
    GATT_BT_ATT(characterUUID,      GATT_PERMIT_READ, &propRead),
    GATT_ATT(packLifeUUID,          GATT_PERMIT_READ, &valTag[MONO_CHAR_PACK_LIFE]),

#if MONO_DEBUG_LOG
    /* Debug Log: notify, dev builds */
    GATT_BT_ATT(characterUUID,      GATT_PERMIT_READ, &propNotify),
    GATT_ATT(debugLogUUID,          0, &valTag[MONO_CHAR_DEBUG_LOG]),
    GATT_BT_ATT(clientCharCfgUUID,  GATT_PERMIT_READ | GATT_PERMIT_WRITE, (uint8 *)&cccPtr[MONO_CHAR_DEBUG_LOG]),
#endif
};

/* ---- Helpers ------------------------------------------------------------- */
/* Which characteristic a value attribute belongs to, or -1. */
static int charOfValue(const gattAttribute_t *pAttr)
{
    if (pAttr->pValue >= &valTag[0] && pAttr->pValue < &valTag[MONO_CHAR_COUNT])
    {
        return (int)(pAttr->pValue - &valTag[0]);
    }
    return -1;
}

/* Which characteristic a CCC attribute belongs to, or -1. */
static int charOfCcc(const gattAttribute_t *pAttr)
{
    const uint8 *p = pAttr->pValue;
    if (p >= (const uint8 *)&cccPtr[0] && p < (const uint8 *)&cccPtr[MONO_CHAR_COUNT])
    {
        return (int)(((gattCharCfg_t *const *)p) - &cccPtr[0]);
    }
    return -1;
}

static gattAttribute_t *findValueAttr(MonoChar c)
{
    gattAttribute_t *a = GATTServApp_FindAttr(monoAttrTbl, GATT_NUM_ATTRS(monoAttrTbl), &valTag[c]);
    if (a == NULL)
    {
        a = GATTServApp_FindAttr(battAttrTbl, GATT_NUM_ATTRS(battAttrTbl), &valTag[c]);
    }
    return a;
}

/* ---- Callbacks (run in the BLE stack's context) -------------------------- */
static bStatus_t monoReadAttrCB(uint16 connHandle, gattAttribute_t *pAttr,
                                uint8 *pValue, uint16 *pLen, uint16 offset,
                                uint16 maxLen, uint8 method)
{
    (void)connHandle;
    (void)method;
    int c = charOfValue(pAttr);
    if (c < 0)
    {
        *pLen = 0;
        return ATT_ERR_ATTR_NOT_FOUND;
    }
    if (!(readableMask & (1u << c)))
    {
        *pLen = 0;
        return ATT_ERR_READ_NOT_PERMITTED;
    }

    uintptr_t key = HwiP_disable();
    uint16_t len = cacheLen[c];
    if (offset > len)
    {
        HwiP_restore(key);
        *pLen = 0;
        return ATT_ERR_INVALID_OFFSET;
    }
    uint16_t n = len - offset;
    if (n > maxLen)
    {
        n = maxLen;
    }
    memcpy(pValue, &cache[c][offset], n);
    HwiP_restore(key);

    *pLen = n;
    return SUCCESS;
}

static bStatus_t monoWriteAttrCB(uint16 connHandle, gattAttribute_t *pAttr,
                                 uint8 *pValue, uint16 len, uint16 offset,
                                 uint8 method)
{
    (void)method;

    /* Client Characteristic Configuration */
    if (pAttr->type.len == ATT_BT_UUID_SIZE &&
        !memcmp(pAttr->type.uuid, clientCharCfgUUID, ATT_BT_UUID_SIZE))
    {
        bStatus_t status = GATTServApp_ProcessCCCWriteReq(connHandle, pAttr, pValue, len,
                                                          offset, GATT_CLIENT_CFG_NOTIFY);
        int c = charOfCcc(pAttr);
        if (status == SUCCESS && c >= 0)
        {
            MonoCccMsg *m = (MonoCccMsg *)ICall_malloc(sizeof(MonoCccMsg));
            if (m != NULL)
            {
                m->connHandle = connHandle;
                m->which      = (uint8_t)c;
                m->enabled    = (BUILD_UINT16(pValue[0], pValue[1]) & GATT_CLIENT_CFG_NOTIFY) ? 1 : 0;
                if (BLEAppUtil_invokeFunction(MonoApp_onCcc, (char *)m) != SUCCESS)
                {
                    ICall_free(m);
                }
            }
        }
        return status;
    }

    int c = charOfValue(pAttr);

    /* Settings: whole record, range-checked here so a bad write is refused
     * before anything changes (spec 4.5). */
    if (c == MONO_CHAR_SETTINGS)
    {
        MonoSettings s;
        if (offset != 0)
        {
            return ATT_ERR_ATTR_NOT_LONG;
        }
        if (!Mono_parseSettings(pValue, len, &s))
        {
            return ATT_ERR_MONO_OUT_OF_RANGE;
        }
        MonoSettingsMsg *m = (MonoSettingsMsg *)ICall_malloc(sizeof(MonoSettingsMsg));
        if (m == NULL)
        {
            return bleMemAllocError;
        }
        m->connHandle = connHandle;
        memcpy(m->data, pValue, MONO_LEN_SETTINGS);
        /* The app re-reads Settings right after a write: answer with the new
         * value even if the application task hasn't run yet. */
        MonoGatt_setValue(MONO_CHAR_SETTINGS, pValue, MONO_LEN_SETTINGS);
        if (BLEAppUtil_invokeFunction(MonoApp_onSettings, (char *)m) != SUCCESS)
        {
            ICall_free(m);
            return bleNoResources;
        }
        return SUCCESS;
    }

    /* Command: 1-4 bytes, answered with a Command Result notification. */
    if (c == MONO_CHAR_COMMAND)
    {
        if (offset != 0)
        {
            return ATT_ERR_ATTR_NOT_LONG;
        }
        if (len < 1 || len > MONO_LEN_COMMAND_MAX)
        {
            return ATT_ERR_INVALID_VALUE_SIZE;
        }
        MonoCommandMsg *m = (MonoCommandMsg *)ICall_malloc(sizeof(MonoCommandMsg));
        if (m == NULL)
        {
            return bleMemAllocError;
        }
        m->connHandle = connHandle;
        m->len        = (uint8_t)len;
        memset(m->data, 0, sizeof(m->data));
        memcpy(m->data, pValue, len);
        if (BLEAppUtil_invokeFunction(MonoApp_onCommand, (char *)m) != SUCCESS)
        {
            ICall_free(m);
            return bleNoResources;
        }
        return SUCCESS;
    }

    return ATT_ERR_WRITE_NOT_PERMITTED;
}

static const gattServiceCBs_t monoServCBs =
{
    monoReadAttrCB,
    monoWriteAttrCB,
    NULL
};

/* ---- Public -------------------------------------------------------------- */
bStatus_t MonoGatt_addServices(void)
{
    static const MonoChar notifying[N_NOTIFY] =
    {
        MONO_CHAR_BATTERY_LEVEL, MONO_CHAR_STATUS, MONO_CHAR_PORTS,
        MONO_CHAR_TEMPERATURES, MONO_CHAR_COMMAND_RESULT, MONO_CHAR_DEBUG_LOG
    };
    for (int i = 0; i < N_NOTIFY; i++)
    {
        cccPtr[notifying[i]] = cccStore[i];
        GATTServApp_InitCharCfg(LINKDB_CONNHANDLE_INVALID, cccStore[i]);
    }

    bStatus_t status = GATTServApp_RegisterService(battAttrTbl, GATT_NUM_ATTRS(battAttrTbl),
                                                   GATT_MAX_ENCRYPT_KEY_SIZE, &monoServCBs);
    if (status != SUCCESS)
    {
        return status;
    }
    return GATTServApp_RegisterService(monoAttrTbl, GATT_NUM_ATTRS(monoAttrTbl),
                                       GATT_MAX_ENCRYPT_KEY_SIZE, &monoServCBs);
}

void MonoGatt_setValue(MonoChar c, const uint8_t *data, uint16_t len)
{
    if (c >= MONO_CHAR_COUNT)
    {
        return;
    }
    if (len > sizeof(cache[0]))
    {
        len = sizeof(cache[0]);
    }
    uintptr_t key = HwiP_disable();
    memcpy(cache[c], data, len);
    cacheLen[c] = len;
    HwiP_restore(key);
}

bool MonoGatt_isSubscribed(MonoChar c)
{
    gattCharCfg_t *cfg = (c < MONO_CHAR_COUNT) ? cccPtr[c] : NULL;
    if (cfg == NULL)
    {
        return false;
    }
    for (int i = 0; i < MAX_NUM_BLE_CONNS; i++)
    {
        if (cfg[i].connHandle != LINKDB_CONNHANDLE_INVALID &&
            (cfg[i].value & GATT_CLIENT_CFG_NOTIFY))
        {
            return true;
        }
    }
    return false;
}

bool MonoGatt_anySubscribed(void)
{
    for (int c = 0; c < MONO_CHAR_COUNT; c++)
    {
        if (MonoGatt_isSubscribed((MonoChar)c))
        {
            return true;
        }
    }
    return false;
}

bool MonoGatt_notify(MonoChar c, const uint8_t *data, uint16_t len)
{
    gattCharCfg_t *cfg = (c < MONO_CHAR_COUNT) ? cccPtr[c] : NULL;
    gattAttribute_t *pAttr;
    bool sent = false;

    if (cfg == NULL || (pAttr = findValueAttr(c)) == NULL)
    {
        return false;
    }

    for (int i = 0; i < MAX_NUM_BLE_CONNS; i++)
    {
        uint16 connHandle = cfg[i].connHandle;
        if (connHandle == LINKDB_CONNHANDLE_INVALID || !(cfg[i].value & GATT_CLIENT_CFG_NOTIFY))
        {
            continue;
        }

        linkDBInfo_t info;
        if (linkDB_GetInfo(connHandle, &info) != SUCCESS)
        {
            continue;
        }
        uint16_t n = len;
        if (info.MTU > NOTI_HDR_SIZE && n > info.MTU - NOTI_HDR_SIZE)
        {
            n = info.MTU - NOTI_HDR_SIZE;
        }

        attHandleValueNoti_t noti;
        noti.pValue = (uint8 *)GATT_bm_alloc(connHandle, ATT_HANDLE_VALUE_NOTI, n, NULL);
        if (noti.pValue == NULL)
        {
            continue;
        }
        memcpy(noti.pValue, data, n);
        noti.handle = pAttr->handle;
        noti.len    = n;
        if (GATT_Notification(connHandle, &noti, FALSE) != SUCCESS)
        {
            GATT_bm_free((gattMsg_t *)&noti, ATT_HANDLE_VALUE_NOTI);
        }
        else
        {
            sent = true;
        }
    }
    return sent;
}
