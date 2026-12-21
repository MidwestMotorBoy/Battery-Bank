/******************************************************************************

@file  app_dev_info.c

@brief This file contains the device info application functionality

Group: WCS, BTS
Target Device: cc23xx

******************************************************************************

 Copyright (c) 2022-2026, Texas Instruments Incorporated
 All rights reserved.

 Redistribution and use in source and binary forms, with or without
 modification, are permitted provided that the following conditions
 are met:

 *  Redistributions of source code must retain the above copyright
    notice, this list of conditions and the following disclaimer.

 *  Redistributions in binary form must reproduce the above copyright
    notice, this list of conditions and the following disclaimer in the
    documentation and/or other materials provided with the distribution.

 *  Neither the name of Texas Instruments Incorporated nor the names of
    its contributors may be used to endorse or promote products derived
    from this software without specific prior written permission.

 THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
 AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO,
 THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR
 PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT OWNER OR
 CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL,
 EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO,
 PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS;
 OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY,
 WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR
 OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE,
 EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.

******************************************************************************


*****************************************************************************/

//*****************************************************************************
//! Includes
//*****************************************************************************
#include <string.h>
#include "ti/ble/app_util/framework/bleapputil_api.h"
#include <ti/ble/services/dev_info/dev_info_service.h>
#include <stdio.h>
#include "monolith/pack_model.h"

//*****************************************************************************
//! Defines
//*****************************************************************************

//*****************************************************************************
//! Globals
//*****************************************************************************

//*****************************************************************************
//! Functions
//*****************************************************************************

/*********************************************************************
 * @fn      DevInfo_start
 *
 * @brief   This function is called after stack initialization,
 *          the purpose of this function is to initialize and
 *          register the Device Info service.
 *
 * @return  SUCCESS or stack call status
 */
bStatus_t DevInfo_start(void)
{
  bStatus_t status = SUCCESS;
  uint8_t  *devAddr = NULL;
  uint8_t systemId[DEVINFO_SYSTEM_ID_LEN] = {0};

  // Device Information Service
  status = DevInfo_addService();
  if ( status != SUCCESS )
  {
    // Return status value
    return( status );
  }

  devAddr = GAP_GetDevAddress( TRUE );

  memcpy( &systemId[0], &devAddr[0], 3 );   // Use 6 bytes of device address for 8 bytes of system ID value
  systemId[3] = 0xFF; // Set middle bytes to 0xFFFE
  systemId[4] = 0xFE; // Set middle bytes to 0xFFFE
  memcpy( &systemId[5], &devAddr[3], 3 );   // Shift three bytes up

  // Set Device Info Service System ID Parameter
  status = DevInfo_setParameter( DEVINFO_SYSTEM_ID, DEVINFO_SYSTEM_ID_LEN, systemId );
  if ( status != SUCCESS )
  {
    // Return status value
    return ( status );
  }

  // Monolith strings (docs/app/ble-gatt-spec.md section 3). The serial is the
  // BLE address until the pack serial is programmed into the gauge.
  {
    static char fwRev[DEVINFO_STR_ATTR_LEN + 1];
    static char serial[DEVINFO_STR_ATTR_LEN + 1];
    static const char hex[] = "0123456789ABCDEF";
    int n = 0;

    if (MONO_FW_BUILD != 0)
    {
      snprintf( fwRev, sizeof(fwRev), "%d.%d.%d+%u", MONO_FW_MAJOR, MONO_FW_MINOR, MONO_FW_PATCH, (unsigned)MONO_FW_BUILD );
    }
    else
    {
      snprintf( fwRev, sizeof(fwRev), "%d.%d.%d", MONO_FW_MAJOR, MONO_FW_MINOR, MONO_FW_PATCH );
    }
    serial[n++] = 'M';
    serial[n++] = '-';
    for ( int i = B_ADDR_LEN - 1; i >= 0; i-- )
    {
      serial[n++] = hex[devAddr[i] >> 4];
      serial[n++] = hex[devAddr[i] & 0xF];
    }
    serial[n] = '\0';

    DevInfo_setParameter( DEVINFO_MANUFACTURER_NAME, sizeof("Monolith"), "Monolith" );
    DevInfo_setParameter( DEVINFO_MODEL_NUMBER, sizeof("MONO-4S-P0"), "MONO-4S-P0" );
    DevInfo_setParameter( DEVINFO_FIRMWARE_REV, strlen(fwRev) + 1, fwRev );
    DevInfo_setParameter( DEVINFO_HARDWARE_REV, sizeof("P0"), "P0" );
    status = DevInfo_setParameter( DEVINFO_SERIAL_NUMBER, n + 1, serial );
  }

  // Return status value
  return ( status );
}
