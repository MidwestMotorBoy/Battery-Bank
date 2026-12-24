"""BQ40Z50-R2 access: SBS readings, manufacturer commands, data flash by name.

Command numbers and bit positions are from TI SLUUBK0B (in datasheets/).
"""
from __future__ import annotations

import time
from dataclasses import dataclass

from .dfmap import DFMap, Param
from .transport import SMBusError, Transport

# SBS commands
TEMPERATURE, VOLTAGE, CURRENT, AVG_CURRENT = 0x08, 0x09, 0x0A, 0x0B
RSOC, REM_CAP, FCC = 0x0D, 0x0F, 0x10
CHARGING_CURRENT, CHARGING_VOLTAGE, BATTERY_STATUS, CYCLE_COUNT = 0x14, 0x15, 0x16, 0x17
CELL_VOLTAGE_1 = 0x3F  # cell 2 = 0x3E, cell 3 = 0x3D, cell 4 = 0x3C
MAC_WORD, MAC_DATA, MAC_BLOCK = 0x00, 0x23, 0x44

# Manufacturer access commands
DEVICE_TYPE, FW_VERSION, CHEM_ID = 0x0001, 0x0002, 0x0006
CHG_FET_TOGGLE, DSG_FET_TOGGLE = 0x001F, 0x0020
GAUGING, FET_CONTROL, LIFETIME, PF_ENABLE, FUSE_ENABLE = 0x0021, 0x0022, 0x0023, 0x0024, 0x0026
LIFETIME_RESET, CAL_MODE, SEAL, DEVICE_RESET = 0x0028, 0x002D, 0x0030, 0x0041
SAFETY_ALERT, SAFETY_STATUS, PF_ALERT, PF_STATUS = 0x0050, 0x0051, 0x0052, 0x0053
OPERATION_STATUS, CHARGING_STATUS, GAUGING_STATUS, MFG_STATUS = 0x0054, 0x0055, 0x0056, 0x0057
DA_STATUS_1, DA_STATUS_2 = 0x0071, 0x0072
CAL_OUT_OFF, CAL_OUT, CAL_OUT_SHORTED = 0xF080, 0xF081, 0xF082

OPERATION_BITS = {"PRES": 0, "DSG": 1, "CHG": 2, "PCHG": 3, "FUSE": 5, "BTP_INT": 7, "SEC0": 8,
                  "SEC1": 9, "SDV": 10, "SS": 11, "PF": 12, "XDSG": 13, "XCHG": 14, "SLEEP": 15,
                  "SDM": 16, "LED": 17, "AUTH": 18, "AUTOCALM": 19, "CAL": 20, "CAL_OFFSET": 21,
                  "XL": 22, "SLEEPM": 23, "INIT": 24, "SMBLCAL": 25, "SLPAD": 26, "SLPCC": 27,
                  "CB": 28, "EMSHUT": 29}
GAUGING_BITS = {"FD": 0, "FC": 1, "TD": 2, "TC": 3, "BAL_EN": 4, "EDV": 5, "DSG": 6, "CF": 7,
                "REST": 8, "R_DIS": 10, "VOK": 11, "QEN": 12, "SLPQMAX": 13, "NSFM": 15,
                "VDQ": 16, "QMAX": 17, "RX": 18, "LDMD": 19, "OCVFR": 20}
MFG_BITS = {"PCHG_EN": 0, "CHG_EN": 1, "DSG_EN": 2, "GAUGE_EN": 3, "FET_EN": 4, "LF_EN": 5,
            "PF_EN": 6, "BBR_EN": 7, "FUSE_EN": 8, "LED_EN": 9, "LT_TEST": 14, "CAL_TEST": 15}
BATTERY_BITS = {"FD": 4, "FC": 5, "DSG": 6, "INIT": 7, "RTA": 8, "RCA": 9, "TDA": 11, "OTA": 12,
                "TCA": 14, "OCA": 15}

# MAC toggle command for each ManufacturingStatus bit
MFG_TOGGLE = {"CHG_EN": CHG_FET_TOGGLE, "DSG_EN": DSG_FET_TOGGLE, "GAUGE_EN": GAUGING,
              "FET_EN": FET_CONTROL, "LF_EN": LIFETIME, "PF_EN": PF_ENABLE, "FUSE_EN": FUSE_ENABLE}


class Flags(dict):
    """Decoded status register: flags['FC'] -> bool, flags.raw -> int."""

    def __init__(self, raw: int, bits: dict[str, int]):
        super().__init__({name: bool(raw >> bit & 1) for name, bit in bits.items()})
        self.raw = raw

    def set_names(self) -> list[str]:
        return [k for k, v in self.items() if v]


@dataclass
class Sample:
    """One snapshot of everything the supervisor needs."""
    pack_mv: int
    current_ma: int
    cells_mv: list[int]
    temps_c: list[float]       # TS1..TS4
    int_temp_c: float
    rsoc: int
    operation: Flags
    gauging: Flags
    safety_status: int
    pf_status: int

    @property
    def max_cell(self) -> int:
        return max(self.cells_mv)

    @property
    def min_cell(self) -> int:
        return min(self.cells_mv)

    @property
    def max_temp(self) -> float:
        return max(self.temps_c)

    @property
    def min_temp(self) -> float:
        return min(self.temps_c)


def _s16(v: int) -> int:
    return v - 0x10000 if v & 0x8000 else v


class Gauge:
    def __init__(self, transport: Transport, dfmap: DFMap | None = None, sleep=time.sleep):
        self.t = transport
        self.df = dfmap or DFMap()
        self.sleep = sleep

    # ---- SBS ----
    def voltage_mv(self) -> int:
        return self.t.read_word(VOLTAGE)

    def current_ma(self) -> int:
        return _s16(self.t.read_word(CURRENT))

    def temperature_c(self) -> float:
        return self.t.read_word(TEMPERATURE) / 10 - 273.15

    def rsoc(self) -> int:
        return self.t.read_word(RSOC)

    def cell_voltages_mv(self) -> list[int]:
        return [self.t.read_word(CELL_VOLTAGE_1 - i) for i in range(4)]

    def battery_status(self) -> Flags:
        return Flags(self.t.read_word(BATTERY_STATUS), BATTERY_BITS)

    # ---- manufacturer access ----
    def mac(self, cmd: int) -> None:
        self.t.write_block(MAC_BLOCK, bytes([cmd & 0xFF, cmd >> 8]))

    def mac_read(self, cmd: int) -> bytes:
        self.mac(cmd)
        raw = self.t.read_block(MAC_BLOCK)
        if len(raw) < 2 or raw[0] != cmd & 0xFF or raw[1] != cmd >> 8:
            raise SMBusError(f"MAC {cmd:#06x}: reply does not echo the command")
        return raw[2:]

    def _mac_int(self, cmd: int) -> int:
        return int.from_bytes(self.mac_read(cmd), "little")

    def device_type(self) -> int:
        return self._mac_int(DEVICE_TYPE) & 0xFFFF

    def firmware_version(self) -> bytes:
        return self.mac_read(FW_VERSION)

    def chem_id(self) -> int:
        return self._mac_int(CHEM_ID) & 0xFFFF

    def operation_status(self) -> Flags:
        return Flags(self._mac_int(OPERATION_STATUS), OPERATION_BITS)

    def gauging_status(self) -> Flags:
        return Flags(self._mac_int(GAUGING_STATUS), GAUGING_BITS)

    def mfg_status(self) -> Flags:
        return Flags(self._mac_int(MFG_STATUS), MFG_BITS)

    def safety_status(self) -> int:
        return self._mac_int(SAFETY_STATUS)

    def pf_status(self) -> int:
        return self._mac_int(PF_STATUS)

    def da_status1(self) -> dict:
        raw = self.mac_read(DA_STATUS_1)
        w = [int.from_bytes(raw[i:i + 2], "little") for i in range(0, 32, 2)]
        return {"cells_mv": w[0:4], "bat_mv": w[4], "pack_mv": w[5],
                "cell_currents_ma": [_s16(x) for x in w[6:10]]}

    def da_status2(self) -> dict:
        raw = self.mac_read(DA_STATUS_2)
        w = [int.from_bytes(raw[i:i + 2], "little") / 10 - 273.15 for i in range(0, 16, 2)]
        return {"int_c": w[0], "ts_c": w[1:5], "cell_c": w[5], "fet_c": w[6], "gauging_c": w[7]}

    def sample(self) -> Sample:
        da2 = self.da_status2()
        return Sample(pack_mv=self.voltage_mv(), current_ma=self.current_ma(),
                      cells_mv=self.cell_voltages_mv(), temps_c=da2["ts_c"], int_temp_c=da2["int_c"],
                      rsoc=self.rsoc(), operation=self.operation_status(),
                      gauging=self.gauging_status(), safety_status=self.safety_status(),
                      pf_status=self.pf_status())

    # ---- security ----
    def security(self) -> str:
        op = self.operation_status()
        return {(True, True): "sealed", (True, False): "unsealed",
                (False, True): "full"}.get((op["SEC1"], op["SEC0"]), "unknown")

    def unseal(self, key=(0x0414, 0x3672), full_key=(0xFFFF, 0xFFFF)) -> str:
        if self.security() == "sealed":
            self.t.write_word(MAC_WORD, key[0])
            self.t.write_word(MAC_WORD, key[1])
        if self.security() == "unsealed" and full_key:
            self.t.write_word(MAC_WORD, full_key[0])
            self.t.write_word(MAC_WORD, full_key[1])
        return self.security()

    # ---- manufacturing status bits (each MAC command toggles its bit) ----
    def set_mfg(self, name: str, on: bool) -> None:
        if self.mfg_status()[name] != on:
            self.mac(MFG_TOGGLE[name])
            self.sleep(0.5)
            if self.mfg_status()[name] != on:
                raise RuntimeError(f"ManufacturingStatus[{name}] did not change to {on}")

    def reset(self) -> None:
        self.mac(DEVICE_RESET)
        self.sleep(2.0)

    # ---- data flash ----
    def df_read_raw(self, address: int, length: int) -> bytes:
        out = bytearray()
        while len(out) < length:
            a = address + len(out)
            self.t.write_block(MAC_BLOCK, bytes([a & 0xFF, a >> 8]))
            raw = self.t.read_block(MAC_BLOCK)
            if len(raw) < 3 or raw[0] != a & 0xFF or raw[1] != a >> 8:
                raise SMBusError(f"data flash read at {a:#06x}: reply does not echo the address")
            out += raw[2:]
        return bytes(out[:length])

    def df_write_raw(self, address: int, data: bytes) -> None:
        if not 1 <= len(data) <= 32:
            raise ValueError("data flash writes are 1..32 bytes")
        self.t.write_block(MAC_BLOCK, bytes([address & 0xFF, address >> 8]) + bytes(data))
        self.sleep(0.1)  # flash write time
        back = self.df_read_raw(address, len(data))
        if back != bytes(data):
            raise RuntimeError(f"data flash at {address:#06x} read back {back.hex()} after writing "
                               f"{bytes(data).hex()} (sealed, or value rejected?)")

    def df_get(self, name: str):
        p: Param = self.df[name]
        return p.decode(self.df_read_raw(p.address, p.size))

    def df_set(self, name: str, value) -> None:
        p: Param = self.df[name]
        self.df_write_raw(p.address, p.encode(value))

    def df_dump(self, start: int = 0x4000, end: int = 0x6000) -> bytes:
        """Whole data flash image (auto-increment reads are not relied on)."""
        return self.df_read_raw(start, end - start)

    # ---- calibration raw data (TRM 12.2) ----
    def cal_mode(self, on: bool) -> None:
        """ManufacturingStatus()[CAL] on or off (MAC 0x002D toggles it)."""
        if self.mfg_status()["CAL_TEST"] != on:
            self.mac(CAL_MODE)
            self.sleep(0.5)
            if self.mfg_status()["CAL_TEST"] != on:
                raise RuntimeError("calibration mode did not change")

    def cal_start(self, shorted: bool = False) -> None:
        """Start raw ADC output. Any other manufacturer command stops it again."""
        self.t.write_word(MAC_WORD, CAL_OUT_SHORTED if shorted else CAL_OUT)
        self.sleep(0.5)

    def cal_read(self, byteorder: str = "little") -> dict:
        raw = self.t.read_block(MAC_DATA)
        if len(raw) < 24 or raw[1] not in (1, 2):
            raise SMBusError("no calibration data on ManufacturerData() (is CAL mode on?)")
        w = [int.from_bytes(raw[i:i + 2], byteorder, signed=True) for i in range(2, 24, 2)]
        return {"counter": raw[0], "shorted": raw[1] == 2, "cc": w[0], "cells": w[1:5],
                "pack": w[5], "bat": w[6], "cell_currents": w[7:11]}

    def cal_stop(self) -> None:
        self.t.write_word(MAC_WORD, CAL_OUT_OFF)
