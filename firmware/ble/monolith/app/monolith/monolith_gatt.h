/*
 * GATT tables for the Monolith pack (docs/app/ble-gatt-spec.md section 3):
 * the Battery Service (0x180F) and the Monolith service (DDE70001-...).
 * The Device Information Service is TI's, set up in Profiles/app_dev_info.c.
 *
 * The service keeps a copy of every readable record. The application task
 * encodes a record and stores it with MonoGatt_setValue(); reads from the
 * phone are answered from that copy, so they always get the current value
 * and never a half-updated one. Writes and subscriptions are handed to the
 * application task through the callbacks below.
 */
#ifndef MONOLITH_GATT_H
#define MONOLITH_GATT_H

#include <stdbool.h>
#include <stdint.h>

#include "ti/ble/stack_util/bcomdef.h"

typedef enum
{
    MONO_CHAR_BATTERY_LEVEL = 0,
    MONO_CHAR_PROTOCOL_VERSION,
    MONO_CHAR_STATUS,
    MONO_CHAR_PORTS,
    MONO_CHAR_TEMPERATURES,
    MONO_CHAR_SETTINGS,
    MONO_CHAR_COMMAND,
    MONO_CHAR_COMMAND_RESULT,
    MONO_CHAR_GAUGE_HEALTH,
    MONO_CHAR_DEBUG_LOG,
    MONO_CHAR_PACK_LIFE,
    MONO_CHAR_COUNT
} MonoChar;

/* A Command write, handed to the application task (freed by BLEAppUtil). */
typedef struct
{
    uint16_t connHandle;
    uint8_t  len;
    uint8_t  data[4];
} MonoCommandMsg;

/* A Settings write that passed the range check (freed by BLEAppUtil). */
typedef struct
{
    uint16_t connHandle;
    uint8_t  data[8];
} MonoSettingsMsg;

/* A client turned notifications on or off (freed by BLEAppUtil). */
typedef struct
{
    uint16_t connHandle;
    uint8_t  which;     /* MonoChar */
    uint8_t  enabled;
} MonoCccMsg;

/* Implemented by the application (app_monolith.c); run in its task. */
void MonoApp_onCommand(char *pMsg);     /* MonoCommandMsg */
void MonoApp_onSettings(char *pMsg);    /* MonoSettingsMsg */
void MonoApp_onCcc(char *pMsg);         /* MonoCccMsg */

bStatus_t MonoGatt_addServices(void);

/* Store the current value of a readable characteristic. */
void MonoGatt_setValue(MonoChar c, const uint8_t *data, uint16_t len);

/* Notify every subscribed client. A value longer than the link's MTU - 3 is
 * cut to fit (spec section 1: a short record is read as "fields not
 * available"), so the heartbeat continues at the default MTU. Returns true
 * if at least one client was sent the value. */
bool MonoGatt_notify(MonoChar c, const uint8_t *data, uint16_t len);

/* True if any connected client has notifications on for c. */
bool MonoGatt_isSubscribed(MonoChar c);
bool MonoGatt_anySubscribed(void);

#endif /* MONOLITH_GATT_H */
