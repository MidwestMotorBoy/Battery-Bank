"""A simulated bench: 4S pack, BQ40Z50-R2, supply and load, on a virtual clock.

It exists so the whole run can be exercised before any hardware is on the desk,
and so every interlock can be tripped on purpose. It is a test double, not a
model of TI's firmware: the gauge answers the commands this package uses, with
data flash laid out from the same TRM table, hidden calibration errors, the
protections the runner relies on, and a simple version of the Qmax / Ra
learning rules from SLUA903.
"""
from __future__ import annotations

import random
import struct

from . import bq40z50 as bq
from .dfmap import DFMap
from .instruments import Load, Supply
from .transport import SMBusError, Transport

_OCV = [(-0.02, 2.00), (0.0, 2.60), (0.01, 2.90), (0.02, 3.05), (0.05, 3.25), (0.10, 3.38),
        (0.20, 3.50), (0.30, 3.57), (0.40, 3.62), (0.50, 3.68), (0.60, 3.77), (0.70, 3.87),
        (0.80, 3.97), (0.90, 4.07), (1.00, 4.19), (1.03, 4.40)]

SAFETY = {"CUV": 0, "COV": 1, "OCC1": 2, "OCD1": 4, "OTC": 12, "OTD": 13, "CUVC": 14}
DEFAULT_CHEM_ID = 0x1210


def ocv(soc: float) -> float:
    if soc <= _OCV[0][0]:
        return _OCV[0][1]
    for (s0, v0), (s1, v1) in zip(_OCV, _OCV[1:]):
        if soc <= s1:
            return v0 + (v1 - v0) * (soc - s0) / (s1 - s0)
    return _OCV[-1][1]


class SimCell:
    def __init__(self, capacity_mah: float, soc: float):
        self.capacity_mah = capacity_mah
        self.soc = soc
        self.r0, self.r1, self.tau = 0.025, 0.015, 900.0
        self.v1 = 0.0

    def volts(self, amps: float) -> float:
        return ocv(self.soc) + amps * self.r0 + self.v1

    def step(self, amps: float, dt: float) -> None:
        self.soc += amps * dt / 3.6 / self.capacity_mah
        self.v1 += (amps * self.r1 - self.v1) * min(1.0, dt / self.tau)


class SimClock:
    def __init__(self, bench: "SimBench"):
        self.bench = bench

    def now(self) -> float:
        return self.bench.t

    def sleep(self, seconds: float) -> None:
        self.bench.advance(seconds)


class SimBench:
    """Everything on the desk. `faults` lets a test break things:
    comms_dead, supply_stuck (ignores every command), load_stuck_on, heater_w, leak_ma,
    lan_drop_s (instruments refuse to answer for this long), gauge_hang_s (likewise the EV2400).

    The UDP6942B sinks current from its terminals when its output is off (about 280 mA), when
    its setpoint is below the terminal voltage (about 0.56 A per volt, up to 280 mA), and when
    its current limit is 0 (about 146 mA), all measured on board 1, and its own meter shows 0.
    `sink_mah` adds that up so a test can prove the runner never lets it happen."""
    R_LEAD = 0.03    # supply lead + ideal diode, ohm
    R_BOARD = 0.004  # FETs + shunt + copper
    SINK_MAX_A, SINK_ZERO_LIMIT_A, SINK_S_PER_V = 0.28, 0.146, 0.56

    def __init__(self, soc: float = 0.30, capacities=(6380, 6400, 6350, 6420), ambient_c: float = 23.0,
                 seed: int = 1):
        self.t = 0.0
        self.ambient_c = ambient_c
        self.temp_c = ambient_c
        self.cells = [SimCell(c, soc) for c in capacities]
        self.faults: dict = {}
        self.rng = random.Random(seed)
        self.i_batt = 0.0      # A through the shunt, + is charge
        self.v_node = 0.0      # V at J113
        self.i_supply = 0.0
        self.i_load = 0.0
        self.sink_mah = 0.0
        self.max_sink_ma = 0.0
        self.supply = SimSupply(self)
        self.load = SimLoad(self)
        self.gauge = SimGauge(self)
        self.clock = SimClock(self)
        # As the real bench is left between sessions: supply ON at the cell sum, 0.1 A limit
        # (switched off it would sink from the pack, see above).
        self.supply._v, self.supply._i, self.supply._on = sum(c.volts(0.0) for c in self.cells), 0.1, True
        self.solve()

    # ---- electrical state ----
    def solve(self) -> None:
        g = self.gauge
        v_oc = sum(c.volts(0.0) for c in self.cells)
        r_b = sum(c.r0 for c in self.cells) + self.R_BOARD
        sup_on, v_set, i_lim = self.supply._on, self.supply._v, self.supply._i
        want_load = self.load._i if self.load._on else 0.0
        i_load = want_load + self.faults.get("leak_ma", 0.0) / 1000

        v_free = v_oc - i_load * r_b                  # terminal voltage with the supply out of it
        if sup_on and i_lim > 0.0005:
            v_p = (v_set / self.R_LEAD + v_oc / r_b - i_load) / (1 / self.R_LEAD + 1 / r_b)
            i_s = (v_set - v_p) / self.R_LEAD
            if i_s > i_lim:
                i_s = i_lim
            elif i_s < 0:
                i_s = -min(self.SINK_MAX_A, (v_free - v_set) * self.SINK_S_PER_V)
        elif sup_on:
            i_s = -self.SINK_ZERO_LIMIT_A
        else:
            i_s = -self.SINK_MAX_A
        i_b = i_s - i_load
        v_p = v_oc + i_b * r_b

        blocked = (i_b > 0 and not g.chg_on) or (i_b < 0 and not g.dsg_on)
        if blocked:
            i_b = 0.0
            if sup_on and i_lim > 0.0005 and v_set > 0:
                i_s = min(i_load, i_lim)
                v_p = v_set - i_s * self.R_LEAD if i_s >= i_load else 0.0
                i_load = i_s
            else:
                i_s, i_load, v_p = 0.0, 0.0, 0.0
        if self.load._on and v_p < self.load._von:
            # the load's own low-voltage cut-off
            self.load._tripped = True
        self.i_batt, self.v_node, self.i_supply, self.i_load = i_b, v_p, i_s, i_load

    def advance(self, seconds: float) -> None:
        left = seconds
        while left > 1e-9:
            dt = min(left, 5.0)
            self.step(dt)
            left -= dt

    def step(self, dt: float) -> None:
        if self.load._tripped:
            self.load._on = False
        self.solve()
        if self.i_supply < -0.0005:
            self.sink_mah += -self.i_supply * dt / 3.6
            self.max_sink_ma = max(self.max_sink_ma, -self.i_supply * 1000)
        for name in ("lan_drop_s", "gauge_hang_s"):
            if self.faults.get(name, 0) > 0:
                self.faults[name] = max(0.0, self.faults[name] - dt)
        for c in self.cells:
            c.step(self.i_batt, dt)
        heat = self.i_batt ** 2 * sum(c.r0 + c.r1 for c in self.cells) + self.faults.get("heater_w", 0.0)
        self.temp_c += (heat - (self.temp_c - self.ambient_c) / 6.0) / 250.0 * dt
        self.t += dt
        self.gauge.update(dt)
        self.solve()

    def cell_mv(self) -> list[float]:
        return [c.volts(self.i_batt) * 1000 for c in self.cells]

    def soc(self) -> float:
        return sum(c.soc for c in self.cells) / len(self.cells)


class SimSupply(Supply):
    def __init__(self, bench: SimBench):
        self.b = bench
        self._v, self._i, self._on = 0.0, 0.0, False
        self.ovp = self.ocp = None

    def idn(self):
        return "Sim,SUPPLY,0,0"

    def _lan(self):
        if self.b.faults.get("lan_drop_s", 0) > 0:
            raise IOError("sim: supply not answering on the LAN")

    def protect(self, ovp_v, ocp_a):
        self._lan()
        if not self.b.faults.get("supply_stuck"):
            self.ovp, self.ocp = ovp_v, ocp_a

    def set(self, volts, amps):
        self._lan()
        if self.ovp is not None and volts > self.ovp:
            raise IOError("setpoint above the supply's OVP")
        if self.b.faults.get("supply_stuck"):
            return
        self._v, self._i = volts, amps
        self.b.solve()

    def output(self, on):
        self._lan()
        if self.b.faults.get("supply_stuck"):
            return
        self._on = on
        self.b.solve()

    def is_on(self):
        self._lan()
        return self._on

    def setpoint(self):
        self._lan()
        return self._v, self._i

    def measure(self):
        self._lan()
        b = self.b
        v = b.v_node + max(b.i_supply, 0.0) * b.R_LEAD if self._on else b.v_node
        return v, max(b.i_supply, 0.0)          # like the real one, it never shows the current it sinks


class SimLoad(Load):
    def __init__(self, bench: SimBench):
        self.b = bench
        self._i, self._on, self._von, self._tripped = 0.0, False, 0.0, False

    def idn(self):
        return "Sim,LOAD,0,0"

    def _lan(self):
        if self.b.faults.get("lan_drop_s", 0) > 0:
            raise IOError("sim: load not answering on the LAN")

    def setup(self, von_v, i_max_a):
        self._lan()
        self._von, self._on, self._i = von_v, False, 0.0
        self.b.solve()

    def set_current(self, amps):
        self._lan()
        self._i = amps
        self.b.solve()

    def input(self, on):
        self._lan()
        if not on and self.b.faults.get("load_stuck_on"):
            return
        self._on, self._tripped = on, False
        self.b.solve()

    def is_on(self):
        return self._on

    def measure(self):
        self._lan()
        return self.b.v_node, (self.b.i_load if self._on else 0.0)


class SimGauge(Transport):
    """Speaks SMBus like the BQ40Z50-R2 as far as this package needs."""

    def __init__(self, bench: SimBench):
        self.b = bench
        self.map = DFMap()
        self.df = bytearray(0x2000)
        for p in self.map:
            try:
                self._poke(p, p.default)
            except (ValueError, TypeError, struct.error):
                pass
        self.mfg = self._dfv("Mfg Status init")
        self.security = "unsealed"
        self.chem_id = DEFAULT_CHEM_ID
        self.safety = 0
        self.pf = 0
        self.shutdown = False
        self.chg_on = False
        self.dsg_on = False
        self.fc = self.fd = False
        self._key = []
        self._resp = b""
        self._cal = None            # None | "cc" | "short"
        self._cal_count = 0
        self._low_s = 0.0
        self._recover: dict = {}
        # hidden truths the calibration has to find
        self.true_cell_gain = [12128, 12134, 12122, 12131]
        self.true_bat_gain, self.true_pack_gain = 49110, 49480
        self.true_cc_gain = 3.6204
        self.true_cc_offset, self.true_board_offset = -90, 150   # in counts x 64
        self.true_ts_err = [0.8, -0.5, 0.3, -1.1]                 # degC
        self.true_int_err = 1.6
        # learning
        self.rest_s = 0.0
        self.ocv_fresh = False
        self.ocv_after_charge_s = 2 * 3600       # how long the simulated gauge needs to call a rest relaxed
        self.ocv_after_discharge_s = 5 * 3600
        self.ocv_soc = None
        self.passed_mah = 0.0
        self.ra_done = False
        self._dsg_start_soc = None
        self.transactions = 0

    # ---- data flash helpers ----
    def _poke(self, p, value) -> None:
        raw = p.encode(value)
        self.df[p.address - 0x4000: p.address - 0x4000 + len(raw)] = raw

    def _dfv(self, name: str):
        p = self.map[name]
        return p.decode(self.df[p.address - 0x4000: p.address - 0x4000 + p.size])

    def _dfset(self, name: str, value) -> None:
        self._poke(self.map[name], value)

    # ---- measurements with calibration error ----
    def _noise(self) -> float:
        return self.b.rng.gauss(0.0, 1.2)

    def _raw_cells(self) -> list[float]:
        return [mv * 65536 / g + self._noise() for mv, g in zip(self.b.cell_mv(), self.true_cell_gain)]

    def _raw_bat(self) -> float:
        return sum(self.b.cell_mv()) * 65536 / self.true_bat_gain + self._noise()

    def _raw_pack(self) -> float:
        return self.b.v_node * 1000 * 65536 / self.true_pack_gain + self._noise()

    def _raw_cc(self, shorted: bool = False) -> float:
        ma = 0.0 if shorted else self.b.i_batt * 1000
        off = self.true_cc_offset + (0 if shorted else self.true_board_offset)
        return ma / self.true_cc_gain + off / 64 + self._noise() * 0.3

    def cells_mv(self) -> list[int]:
        gain = self._dfv("Cell Gain")
        return [round(r * gain / 65536) for r in self._raw_cells()]

    def pack_mv(self) -> int:
        return round(self._raw_bat() * self._dfv("BAT Gain") / 65536)

    def current_ma(self, quiet: bool = False) -> int:
        samples = self._dfv("Coulomb Counter Offset Samples") or 64
        raw = self.b.i_batt * 1000 / self.true_cc_gain + (self.true_cc_offset + self.true_board_offset) / 64
        if not quiet:
            raw += self._noise() * 0.3
        ma = (raw - (self._dfv("CC Offset") + self._dfv("Board Offset")) / samples) * self._dfv("CC Gain")
        return 0 if abs(ma) < self._dfv("Calibration / Current Deadband / Deadband") else round(ma)

    def temps_c(self) -> list[float]:
        offs = [self._dfv(f"External{i} Temp Offset") / 10 for i in range(1, 5)]
        return [self.b.temp_c + e + o for e, o in zip(self.true_ts_err, offs)]

    def int_temp_c(self) -> float:
        return self.b.temp_c + 2.0 + self.true_int_err + self._dfv("Internal Temp Offset") / 10

    # ---- firmware behaviour, once per simulation step ----
    def update(self, dt: float) -> None:
        if self.shutdown:
            return
        b = self.b
        cells = b.cell_mv()
        ma = self.current_ma(quiet=True)
        t_k = round((max(self.temps_c()) + 273.15) * 10)

        def trip(name, on, off):
            # a trip latches at once; it clears only after the recovery condition has held a while
            bit = 1 << SAFETY[name]
            if on:
                self.safety |= bit
                self._recover[name] = 0.0
            elif off and self.safety & bit:
                self._recover[name] = self._recover.get(name, 0.0) + dt
                if self._recover[name] >= 20.0:
                    self.safety &= ~bit

        trip("CUV", min(cells) < self._dfv("Protections / CUV / Threshold"),
             min(cells) > self._dfv("Protections / CUV / Recovery"))
        # CUVC: min cell - Current() x cell resistance, with the resistance from the Ra table at
        # this depth of discharge. The sign is not limited to discharge, so a big charge current
        # at low charge trips it (seen on board 1 at 2 A).
        if self._dfv("Enabled Protections B") & 0x40:
            grid = min(14, max(0, int((1.0 - b.soc()) * 15)))
            r_ohm = self._dfv(f"Ra Table / R_a0 / Cell 0 R_a {grid}") / 1000
            comp = min(cells) - ma * r_ohm
            trip("CUVC", comp <= self._dfv("Protections / CUVC / Threshold"),
                 comp > self._dfv("Protections / CUVC / Recovery"))
        trip("COV", max(cells) > self._dfv("Protections / COV / Threshold Standard Temp High"),
             max(cells) < self._dfv("Protections / COV / Recovery Standard Temp High"))
        trip("OCC1", ma > self._dfv("Protections / OCC1 / Threshold"), ma <= 0)
        trip("OCD1", ma < self._dfv("Protections / OCD1 / Threshold"), ma >= 0)
        trip("OTC", t_k > self._dfv("Protections / OTC / Threshold"),
             t_k < self._dfv("Protections / OTC / Recovery"))
        trip("OTD", t_k > self._dfv("Protections / OTD / Threshold"),
             t_k < self._dfv("Protections / OTD / Recovery"))

        fet_en = bool(self.mfg >> bq.MFG_BITS["FET_EN"] & 1)
        otfet = bool(self._dfv("FET Options") & 0x04)
        s = lambda n: bool(self.safety >> SAFETY[n] & 1)
        if fet_en:
            self.chg_on = not (s("COV") or s("OCC1") or (s("OTC") and otfet))
            self.dsg_on = not (s("CUV") or s("CUVC") or s("OCD1") or (s("OTD") and otfet))
        else:
            self.chg_on = bool(self.mfg >> bq.MFG_BITS["CHG_EN"] & 1)
            self.dsg_on = bool(self.mfg >> bq.MFG_BITS["DSG_EN"] & 1)

        # shutdown on a deeply discharged pack
        if min(cells) < self._dfv("Shutdown Voltage") and b.i_batt <= 0:
            self._low_s += dt
            if self._low_s >= self._dfv("Shutdown Time"):
                self.shutdown, self.chg_on, self.dsg_on = True, False, False
                return
        else:
            self._low_s = 0.0

        # full / empty flags
        pack = sum(cells)
        taper = self._dfv("Charge Term Taper Current")
        if 0 < ma < taper and pack >= 4 * (4200 - self._dfv("Charge Term Voltage")):
            self.fc = True
        elif b.soc() < 0.95:
            self.fc = False
        self.fd = pack <= self._dfv("Term Voltage") or (self.fd and b.soc() < 0.05)

        self._learn(ma, dt)

    def _learn(self, ma: int, dt: float) -> None:
        quit_ma = self._dfv("Quit Current")
        gauging = bool(self.mfg >> bq.MFG_BITS["GAUGE_EN"] & 1) and self._dfv("Update Status") & 0x04
        soc = self.b.soc()
        if abs(ma) <= quit_ma:
            self.rest_s += dt
        else:
            self.rest_s, self.ocv_fresh = 0.0, False
            self.passed_mah += ma * dt / 3600
        # a discharge that spans nearly the whole range updates the Ra table
        if ma < -self._dfv("Dsg Current Threshold"):
            if self._dsg_start_soc is None:
                self._dsg_start_soc = soc
        elif self._dsg_start_soc is not None:
            if gauging and self._dsg_start_soc >= 0.9 and soc <= 0.1:
                self.ra_done = True
            self._dsg_start_soc = None
        if not gauging:
            return
        need = self.ocv_after_charge_s if soc > 0.9 else self.ocv_after_discharge_s
        if self.rest_s >= need and not self.ocv_fresh:
            self._take_ocv(soc)

    def _take_ocv(self, soc: float) -> None:
        self.ocv_fresh = True
        status = self._dfv("Update Status")
        if self.ocv_soc is not None:
            span = abs(soc - self.ocv_soc)
            if span >= (0.9 if status == 0x04 else 0.37):
                qmax = round(abs(self.passed_mah) / span)
                for name in ("Qmax Cell 1", "Qmax Cell 2", "Qmax Cell 3", "Qmax Cell 4", "Qmax Pack"):
                    self._dfset(name, qmax)
                if status == 0x04:
                    status = 0x05
                elif status == 0x05 and self.ra_done:
                    status = 0x06
                elif status == 0x06:
                    status = 0x0E
                self._dfset("Update Status", status)
        self.ocv_soc, self.passed_mah = soc, 0.0

    # ---- things BQStudio does in real life ----
    def program_chemistry(self, chem_id: int) -> None:
        """What the Chemistry plugin does: new ChemID, learning state cleared."""
        self.chem_id = chem_id
        gauge_en = self.mfg >> bq.MFG_BITS["GAUGE_EN"] & 1
        self._dfset("Update Status", 0x04 if gauge_en else 0x00)
        self.ocv_soc, self.passed_mah, self.ra_done = None, 0.0, False

    # ---- manufacturer access ----
    def _status_op(self) -> int:
        v = 1 | self.dsg_on << 1 | self.chg_on << 2
        v |= {"sealed": 3, "unsealed": 2, "full": 1}[self.security] << 8
        v |= (not self.dsg_on) << 13 | (not self.chg_on) << 14
        v |= (self._cal is not None) << 20 | (self._cal == "short") << 21
        return v

    def _status_gauging(self) -> int:
        b = bq.GAUGING_BITS
        qen = bool(self.mfg >> bq.MFG_BITS["GAUGE_EN"] & 1)
        return (self.fd << b["FD"] | self.fc << b["FC"] | (self.rest_s > 60) << b["REST"]
                | qen << b["QEN"] | (qen and not self.ocv_fresh) << b["VOK"])

    def _command(self, cmd: int) -> None:
        if cmd not in (bq.CAL_OUT, bq.CAL_OUT_SHORTED):
            self._cal = None
        data = b""
        le = lambda v, n: int(v).to_bytes(n, "little")
        if cmd == bq.DEVICE_TYPE:
            data = le(0x4500, 2)
        elif cmd == bq.FW_VERSION:
            data = bytes.fromhex("4500020600270003850200")
        elif cmd == bq.CHEM_ID:
            data = le(self.chem_id, 2)
        elif cmd in bq.MFG_TOGGLE.values() and self.security != "sealed":
            name = next(n for n, c in bq.MFG_TOGGLE.items() if c == cmd)
            self.mfg ^= 1 << bq.MFG_BITS[name]
            self._dfset("Mfg Status init", self.mfg & 0x7FFF)
            if name == "GAUGE_EN" and self.mfg >> bq.MFG_BITS["GAUGE_EN"] & 1:
                self._dfset("Update Status", self._dfv("Update Status") | 0x04)
                if self.rest_s >= 1800:
                    self._take_ocv(self.b.soc())
        elif cmd == bq.CAL_MODE and self.security != "sealed":
            self.mfg ^= 1 << bq.MFG_BITS["CAL_TEST"]
        elif cmd == bq.SEAL:
            self.security = "sealed"
        elif cmd == bq.DEVICE_RESET:
            self.mfg = self._dfv("Mfg Status init")
            self.safety = 0
        elif cmd == bq.SAFETY_STATUS or cmd == bq.SAFETY_ALERT:
            data = le(self.safety, 4)
        elif cmd == bq.PF_STATUS or cmd == bq.PF_ALERT:
            data = le(self.pf, 4)
        elif cmd == bq.OPERATION_STATUS:
            data = le(self._status_op(), 4)
        elif cmd == bq.GAUGING_STATUS:
            data = le(self._status_gauging(), 3)
        elif cmd == bq.MFG_STATUS:
            data = le(self.mfg, 2)
        elif cmd == bq.DA_STATUS_1:
            words = self.cells_mv() + [self.pack_mv(), round(self.b.v_node * 1000)] + [self.current_ma() & 0xFFFF] * 4
            data = b"".join(le(w & 0xFFFF, 2) for w in words).ljust(32, b"\x00")
        elif cmd == bq.DA_STATUS_2:
            temps = [self.int_temp_c()] + self.temps_c() + [max(self.temps_c()), self.int_temp_c(), max(self.temps_c())]
            data = b"".join(le(round((t + 273.15) * 10), 2) for t in temps)
        elif cmd in (bq.CAL_OUT, bq.CAL_OUT_SHORTED):
            if self.mfg >> bq.MFG_BITS["CAL_TEST"] & 1:
                self._cal = "short" if cmd == bq.CAL_OUT_SHORTED else "cc"
        elif cmd == bq.CAL_OUT_OFF:
            self._cal = None
        self._resp = le(cmd, 2) + data

    def _cal_block(self) -> bytes:
        self._cal_count = (self._cal_count + 1) & 0xFF
        s16 = lambda v: (round(v) & 0xFFFF).to_bytes(2, "little")
        cc = self._raw_cc(self._cal == "short")
        vals = [cc] + self._raw_cells() + [self._raw_pack(), self._raw_bat()] + [cc] * 4
        return bytes([self._cal_count, 2 if self._cal == "short" else 1]) + b"".join(s16(v) for v in vals)

    # ---- Transport ----
    def _alive(self) -> None:
        self.transactions += 1
        if self.shutdown or self.b.faults.get("comms_dead") or self.b.faults.get("gauge_hang_s", 0) > 0:
            raise SMBusError("no answer from the gauge")

    def read_word(self, cmd):
        self._alive()
        if cmd == bq.TEMPERATURE:
            return round((max(self.temps_c()) + 273.15) * 10)
        if cmd == bq.VOLTAGE:
            return self.pack_mv()
        if cmd == bq.CURRENT:
            return self.current_ma() & 0xFFFF
        if cmd == bq.RSOC:
            return max(0, min(100, round(self.b.soc() * 100)))
        if cmd == bq.BATTERY_STATUS:
            return self.fd << 4 | self.fc << 5 | (self.b.i_batt <= 0) << 6
        if bq.CELL_VOLTAGE_1 - 3 <= cmd <= bq.CELL_VOLTAGE_1:
            return self.cells_mv()[bq.CELL_VOLTAGE_1 - cmd]
        raise SMBusError(f"sim: SBS command {cmd:#04x} not modelled")

    def write_word(self, cmd, value):
        self._alive()
        if cmd != bq.MAC_WORD:
            raise SMBusError(f"sim: word write to {cmd:#04x} not modelled")
        self._key = (self._key + [value])[-2:]
        if self._key == [0x0414, 0x3672] and self.security == "sealed":
            self.security = "unsealed"
        elif self._key == [0xFFFF, 0xFFFF] and self.security == "unsealed":
            self.security = "full"
        else:
            self._command(value)

    def write_block(self, cmd, data):
        self._alive()
        if cmd != bq.MAC_BLOCK or len(data) < 2:
            raise SMBusError("sim: only ManufacturerBlockAccess block writes are modelled")
        word = data[0] | data[1] << 8
        if 0x4000 <= word < 0x6000:
            off = word - 0x4000
            if len(data) > 2 and self.security != "sealed":
                self.df[off: off + len(data) - 2] = data[2:]
            self._cal = None
            self._resp = bytes(data[:2]) + bytes(self.df[off: off + 32])
        else:
            self._command(word)

    def read_block(self, cmd):
        self._alive()
        if cmd == bq.MAC_BLOCK:
            return self._resp
        if cmd == bq.MAC_DATA:
            return self._cal_block() if self._cal else self._resp[2:]
        raise SMBusError(f"sim: block read of {cmd:#04x} not modelled")


def prepare(sim: SimBench, cfg, profile: str = "training"):
    """Do on the simulated bench what stage A does on the cell simulator: write the
    data flash, then calibrate voltage, offsets and temperature. Returns the Gauge."""
    from . import calibrate, config as cfgmod
    from .bq40z50 import Gauge

    g = Gauge(sim.gauge, sleep=sim.clock.sleep)
    g.unseal()
    cfgmod.apply(g, cfg.items(profile, initial=True))
    g.reset()
    calibrate.voltage(g, sim.cell_mv())
    calibrate.cc_offset(g)
    calibrate.board_offset(g)
    calibrate.temperature(g, sim.temp_c)
    return g
