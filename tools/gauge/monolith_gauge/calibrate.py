"""Voltage, current and temperature calibration from the gauge's raw ADC output.

Method: TRM 12.2 (raw data on ManufacturerData() in CAL mode) with the gain and
offset formulas of TI SLUA734. NOT yet run on hardware: the formulas were taken
from the application note and are checked here only against the simulated gauge.
Every result is range-checked against the factory default before it is written,
so a wrong formula or byte order stops with an error instead of a bad gain.
"""
from __future__ import annotations

from statistics import mean

from .bq40z50 import Gauge

CAPACITY_GAIN_PER_CC_GAIN = 298261.6178   # default Capacity Gain / default CC Gain


class CalError(RuntimeError):
    pass


def _collect(gauge: Gauge, n: int, shorted: bool, byteorder: str) -> dict:
    """Average n fresh raw samples (the gauge refreshes them every 250 ms)."""
    gauge.cal_start(shorted)
    rows, last, waited = [], None, 0.0
    while len(rows) < n:
        row = gauge.cal_read(byteorder)
        if row["shorted"] != shorted:
            raise CalError("gauge is reporting the wrong calibration mode")
        if row["counter"] != last:
            rows.append(row)
            last, waited = row["counter"], 0.0
        else:
            waited += 0.1
            if waited > 3:
                raise CalError("raw ADC counter stopped (another command ended CAL output?)")
        gauge.sleep(0.1)
    gauge.cal_stop()
    return {"cc": mean(r["cc"] for r in rows),
            "cells": [mean(r["cells"][i] for r in rows) for i in range(4)],
            "pack": mean(r["pack"] for r in rows), "bat": mean(r["bat"] for r in rows)}


def detect_byteorder(gauge: Gauge) -> str:
    """The TRM shows the bytes low-first and also says "MSB first". Decide from the data:
    the right order is the one where raw cells times the stored gain match the cell voltages."""
    sbs = gauge.cell_voltages_mv()
    gain = gauge.df_get("Cell Gain")
    gauge.cal_start(False)
    raw = {order: gauge.cal_read(order)["cells"] for order in ("little", "big")}
    gauge.cal_stop()
    err = {order: max(abs(c * gain / 65536 - v) / max(v, 1) for c, v in zip(cells, sbs))
           for order, cells in raw.items()}
    best, other = sorted(err, key=err.get)
    if err[best] > 0.01 or err[other] < 3 * err[best]:
        raise CalError(f"cannot tell the raw data byte order: cell voltages {sbs} mV, raw {raw}")
    return best


def _check(name: str, value: float, nominal: float, tol: float) -> None:
    if not nominal * (1 - tol) <= value <= nominal * (1 + tol):
        raise CalError(f"{name} came out as {value:.5g}, more than {tol:.0%} from the default "
                       f"{nominal:.5g}. Nothing written. Check the reference value and wiring.")


class _CalMode:
    def __init__(self, gauge: Gauge):
        self.g = gauge

    def __enter__(self):
        self.g.cal_mode(True)
        return detect_byteorder(self.g)

    def __exit__(self, *exc):
        try:
            self.g.cal_stop()
        finally:
            self.g.cal_mode(False)


def voltage(gauge: Gauge, cells_mv: list[float], pack_mv: float | None = None,
            bat_mv: float | None = None, n: int = 32) -> dict:
    """cells_mv: the four cell voltages from a trusted meter, cell 1 (bottom) first.
    pack_mv: the voltage on PACK+ (J113) if it is driven, else leave None to skip PACK Gain."""
    if len(cells_mv) != 4 or not all(2000 < v < 4400 for v in cells_mv):
        raise CalError("need four reference cell voltages in mV, each between 2000 and 4400")
    df = gauge.df
    before = gauge.cell_voltages_mv()
    with _CalMode(gauge) as order:
        raw = _collect(gauge, n, False, order)
    out = {"Cell Gain": round(mean(v * 65536 / a for v, a in zip(cells_mv, raw["cells"]))),
           "BAT Gain": round((bat_mv or sum(cells_mv)) * 65536 / raw["bat"])}
    if pack_mv:
        out["PACK Gain"] = round(pack_mv * 65536 / raw["pack"])
    for name, value in out.items():
        _check(name, value, df[name].default, 0.05)
    for name, value in out.items():
        gauge.df_set(name, value)
    gauge.sleep(1.0)
    after = gauge.cell_voltages_mv()
    return {"written": out, "byteorder": order, "reference_mv": list(cells_mv),
            "before_mv": before, "after_mv": after,
            "worst_error_mv": max(abs(a - r) for a, r in zip(after, cells_mv))}


def cc_offset(gauge: Gauge, n: int = 64) -> dict:
    """Coulomb-counter offset with the inputs shorted inside the gauge. Any current is fine."""
    samples = gauge.df_get("Coulomb Counter Offset Samples")
    with _CalMode(gauge) as order:
        raw = _collect(gauge, n, True, order)
    value = round(raw["cc"] * samples)
    if abs(value) > 3000:
        raise CalError(f"CC Offset came out as {value}: too large to be real. Nothing written.")
    gauge.df_set("CC Offset", value)
    return {"written": {"CC Offset": value}}


def board_offset(gauge: Gauge, n: int = 64) -> dict:
    """Board offset. Only valid with truly zero current in the shunt: cells or simulator
    connected, FETs off or nothing on J113 drawing from the pack. Run cc_offset first."""
    samples = gauge.df_get("Coulomb Counter Offset Samples")
    cc_off = gauge.df_get("CC Offset")
    with _CalMode(gauge) as order:
        raw = _collect(gauge, n, False, order)
    value = round((raw["cc"] - cc_off / samples) * samples)
    if abs(value) > 3000:
        raise CalError(f"Board Offset came out as {value}: is current flowing? Nothing written.")
    gauge.df_set("Board Offset", value)
    return {"written": {"Board Offset": value}}


def current(gauge: Gauge, true_ma: float, n: int = 64, tol: float = 0.15) -> dict:
    """CC Gain from a known current through the shunt (negative = discharge), at least 1 A."""
    if abs(true_ma) < 1000:
        raise CalError("use a calibration current of at least 1000 mA")
    df = gauge.df
    samples = gauge.df_get("Coulomb Counter Offset Samples")
    offs = (gauge.df_get("CC Offset") + gauge.df_get("Board Offset")) / samples
    with _CalMode(gauge) as order:
        raw = _collect(gauge, n, False, order)
    counts = raw["cc"] - offs
    if counts == 0 or (counts > 0) != (true_ma > 0):
        raise CalError(f"raw current ({counts:.1f} counts) has the wrong sign for {true_ma} mA: "
                       "shunt sense wires swapped, or the current is not going through the shunt")
    gain = true_ma / counts
    _check("CC Gain", gain, df["CC Gain"].default, tol)
    gauge.df_set("CC Gain", gain)
    gauge.df_set("Capacity Gain", gain * CAPACITY_GAIN_PER_CC_GAIN)
    gauge.sleep(1.5)
    after = mean(gauge.current_ma() for _ in range(8))
    return {"written": {"CC Gain": gain, "Capacity Gain": gain * CAPACITY_GAIN_PER_CC_GAIN},
            "reference_ma": true_ma, "after_ma": after,
            "error_pct": 100 * (after - true_ma) / true_ma}


def temperature(gauge: Gauge, ref_c: float, sensors=(1, 2, 3, 4), n: int = 8) -> dict:
    """Offset each external thermistor to a reference thermometer. The pack must have sat
    at room temperature with no current for an hour or so, so everything is at ref_c."""
    reads = [gauge.da_status2()["ts_c"] for _ in range(n)]
    out, before = {}, {}
    for s in sensors:
        name = f"External{s} Temp Offset"
        now = mean(r[s - 1] for r in reads)
        before[f"TS{s}"] = round(now, 2)
        new = gauge.df_get(name) + round((ref_c - now) * 10)
        if not -127 <= new <= 127 or abs(ref_c - now) > 8:
            raise CalError(f"TS{s} reads {now:.1f} degC against a reference of {ref_c} degC: "
                           "too far off for an offset. Check the thermistor. Nothing written.")
        out[name] = new
    for name, value in out.items():
        gauge.df_set(name, value)
    gauge.sleep(1.5)
    after = gauge.da_status2()["ts_c"]
    return {"written": out, "before_c": before,
            "after_c": {f"TS{s}": round(after[s - 1], 2) for s in sensors}}
