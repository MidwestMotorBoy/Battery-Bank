"""Runs a plan (a list of steps) on a bench, with a supervisor on every sample.

Three ways a run ends early, on purpose kept apart:
  Abort   a limit was crossed or something stopped answering. Load and supply are
          switched off first, then the reason is written down.
  Stop    a check failed (wrong config, learning status not reached). Nothing is
          unsafe; instruments are off; the run can be resumed after a fix.
  Paused  the next step needs the person (TI upload, BQStudio). Resume with --confirm.

State is saved after every step, so a run continues where it stopped.
"""
from __future__ import annotations

import csv
import json
import os
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from . import calibrate, config as cfgmod
from .bq40z50 import Gauge, Sample
from .instruments import Load, Supply
from .transport import SMBusError

DEFAULT_CHEM_ID = 0x1210
LOG_COLUMNS = ["t", "utc", "step", "tag", "mode", "pack_mv", "current_ma", "cell1_mv", "cell2_mv",
               "cell3_mv", "cell4_mv", "ts1_c", "ts2_c", "ts3_c", "ts4_c", "tint_c", "rsoc",
               "supply_v", "supply_a", "load_v", "load_a", "operation", "gauging", "safety", "pf"]


class Abort(Exception):
    pass


class Stop(Exception):
    pass


class Paused(Exception):
    pass


class RealClock:
    now = staticmethod(time.time)
    sleep = staticmethod(time.sleep)


@dataclass
class Bench:
    gauge: Gauge
    supply: Supply
    load: Load


def write_json(path: Path, data: dict) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=1, default=str))
    os.replace(tmp, path)


class Run:
    def __init__(self, bench: Bench, cfg: cfgmod.Config, run_dir: Path | str, clock=None,
                 confirmed=(), hooks: dict | None = None, say=print):
        self.gauge, self.supply, self.load = bench.gauge, bench.supply, bench.load
        self.cfg = cfg
        self.p = cfg.run
        self.lim = cfg.run["limits"]
        self.dir = Path(run_dir)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.clock = clock or RealClock()
        self.confirmed = set(confirmed)
        self.hooks = hooks or {}
        self.say = say
        self.state = {"step": 0, "step_t0": None, "state": "new", "reason": "", "report": {}}
        if (self.dir / "state.json").exists():
            self.state = json.loads((self.dir / "state.json").read_text())
        self.report: dict = self.state["report"]
        self.step_name = ""
        self.tag = ""
        self.last: Sample | None = None
        self._last_ok = self.clock.now()
        self._mismatch = 0
        self._rest_bad_since = None
        self._temps: list[tuple[float, float]] = []
        self._beat = 0.0
        self._csv = None
        self.fets_opened = False

    # ---- bookkeeping ----
    @property
    def step_t0(self) -> float:
        return self.state["step_t0"]

    def _save(self, state: str, reason: str = "") -> None:
        self.state.update(state=state, reason=reason)
        write_json(self.dir / "state.json", self.state)
        self._heartbeat()

    def _heartbeat(self, force: bool = True) -> None:
        if not force and time.time() - self._beat < 1.0:   # once a second of real time is plenty
            return
        self._beat = time.time()
        s = self.last
        write_json(self.dir / "status.json", {
            "state": self.state["state"], "reason": self.state["reason"],
            "step_index": self.state["step"], "step": self.step_name,
            "clock": self.clock.now(), "wall": time.time(), "pid": os.getpid(),
            "pack_mv": s.pack_mv if s else None, "current_ma": s.current_ma if s else None,
            "cells_mv": s.cells_mv if s else None,
            "temps_c": [round(t, 1) for t in s.temps_c] if s else None,
            "rsoc": s.rsoc if s else None})

    def _log(self, mode: str, s: Sample, sup, ld) -> None:
        if self._csv is None:
            path = self.dir / "log.csv"
            new = not path.exists()
            self._file = path.open("a", newline="")
            self._csv = csv.writer(self._file)
            if new:
                self._csv.writerow(LOG_COLUMNS)
        self._csv.writerow([
            round(self.clock.now(), 1), datetime.now(timezone.utc).isoformat(timespec="seconds"),
            self.step_name, self.tag, mode, s.pack_mv, s.current_ma, *s.cells_mv,
            *[round(t, 2) for t in s.temps_c], round(s.int_temp_c, 1), s.rsoc,
            round(sup[0], 4), round(sup[1], 4), round(ld[0], 4), round(ld[1], 4),
            f"{s.operation.raw:#x}", f"{s.gauging.raw:#x}", f"{s.safety_status:#x}", f"{s.pf_status:#x}"])
        self._file.flush()

    def wait(self, seconds: float) -> None:
        self.clock.sleep(seconds)

    # ---- safety ----
    def safe_off(self) -> list[str]:
        """Load off, supply off. If current still flows, open the gauge FETs as a last resort
        (that drops PACK_P and the board's 3V3, so it is not the first choice)."""
        problems = []
        for name, fn in (("load", lambda: self.load.input(False)), ("supply", lambda: self.supply.output(False))):
            for _ in range(3):
                try:
                    fn()
                    break
                except Exception as e:  # noqa: BLE001 - anything at all must not stop the shutdown
                    err = e
                    self.wait(0.5)
            else:
                problems.append(f"{name} did not accept OFF ({err})")
        self.wait(2.0)
        try:
            ma = self.gauge.current_ma()
        except SMBusError:
            ma = None
        if ma is not None and abs(ma) > 100:
            problems.append(f"{ma} mA still flowing with both instruments commanded off")
            try:
                for bit in ("FET_EN", "CHG_EN", "DSG_EN"):
                    self.gauge.set_mfg(bit, False)
                self.fets_opened = True
                problems.append("gauge FETs opened by command")
            except Exception as e:  # noqa: BLE001
                problems.append(f"could not open the gauge FETs ({e})")
        return problems

    def abort(self, reason: str):
        problems = self.safe_off()
        if problems:
            reason += " | " + "; ".join(problems)
        raise Abort(reason)

    def tick(self, mode: str, i_set_ma: float = 0.0) -> Sample:
        """Sample everything, log it, write the heartbeat, enforce the limits.
        mode: charge | discharge | rest"""
        while True:
            try:
                s = self.gauge.sample()
                break
            except SMBusError as e:
                if self.clock.now() - self._last_ok > self.lim["comm_fail_s"]:
                    self.abort(f"gauge not answering for {self.lim['comm_fail_s']} s ({e})")
                self.wait(2.0)
        self._last_ok = self.clock.now()
        try:
            sup, ld = self.supply.measure(), self.load.measure()
        except Exception as e:  # noqa: BLE001
            self.abort(f"instrument not answering ({e})")
        self.last = s
        self._log(mode, s, sup, ld)
        self._heartbeat(force=False)
        self._check(mode, i_set_ma, s, sup, ld)
        return s

    def _check(self, mode, i_set_ma, s: Sample, sup, ld) -> None:
        L = self.lim
        if s.max_cell > L["cell_max_mv"]:
            self.abort(f"cell at {s.max_cell} mV, limit {L['cell_max_mv']} mV")
        if s.min_cell < L["cell_min_mv"]:
            self.abort(f"cell at {s.min_cell} mV, limit {L['cell_min_mv']} mV")
        # Near empty the curves are so steep that a 1 % capacity difference is hundreds of mV:
        # under 2900 mV the per-cell floor is the check, not the spread.
        spread_limit = L["imbalance_mv"] if s.min_cell > 3300 else L["imbalance_low_mv"]
        if s.min_cell > 2900 and s.max_cell - s.min_cell > spread_limit:
            self.abort(f"cells {s.max_cell - s.min_cell} mV apart, limit {spread_limit} mV")
        t_max = L["temp_max_charge_c"] if mode == "charge" else L["temp_max_discharge_c"]
        if s.max_temp > t_max:
            self.abort(f"cell temperature {s.max_temp:.1f} degC, limit {t_max} degC")
        if s.min_temp < L["temp_min_c"]:
            self.abort(f"cell temperature {s.min_temp:.1f} degC, below {L['temp_min_c']} degC "
                       "(or a thermistor is open)")
        now = self.clock.now()
        self._temps = [(t, c) for t, c in self._temps if now - t <= 90] + [(now, s.max_temp)]
        t_old, c_old = self._temps[0]
        if now - t_old >= 60 and (s.max_temp - c_old) / (now - t_old) * 60 > L["temp_rise_k_per_min"]:
            self.abort(f"cell temperature rising {(s.max_temp - c_old) / (now - t_old) * 60:.1f} K per minute")
        if s.safety_status:
            self.abort(f"gauge protection tripped, SafetyStatus {s.safety_status:#010x}")
        if s.pf_status:
            self.abort(f"gauge permanent failure, PFStatus {s.pf_status:#010x}")
        if sup[0] > L["supply_max_v"] + 0.1:
            self.abort(f"supply at {sup[0]:.2f} V")

        tol = lambda ma: L["current_mismatch_pct"] / 100 * abs(ma) + 50
        if mode == "charge":
            if not s.operation["CHG"]:
                self.abort("gauge CHG FET is open during a charge")
            if s.current_ma > i_set_ma * 1.05 + 150 or s.current_ma < -150:
                self.abort(f"charge current {s.current_ma} mA, set {i_set_ma:.0f} mA")
            bad = abs(sup[1] * 1000 - s.current_ma) > tol(sup[1] * 1000)
        elif mode == "discharge":
            if not s.operation["DSG"]:
                self.abort("gauge DSG FET is open during a discharge")
            if -s.current_ma > i_set_ma * 1.05 + 150 or s.current_ma > 150:
                self.abort(f"discharge current {s.current_ma} mA, set {-i_set_ma:.0f} mA")
            bad = abs(ld[1] * 1000 + s.current_ma) > tol(ld[1] * 1000)
        else:
            bad = False
            if abs(s.current_ma) > L["rest_current_ma"]:
                self._rest_bad_since = self._rest_bad_since or self.clock.now()
                if self.clock.now() - self._rest_bad_since >= 60:
                    self.abort(f"{s.current_ma} mA flowing during a rest")
            else:
                self._rest_bad_since = None
        self._mismatch = self._mismatch + 1 if bad else 0
        if self._mismatch >= 3:
            self.abort(f"gauge reads {s.current_ma} mA but the supply reads {sup[1] * 1000:.0f} mA "
                       f"and the load {ld[1] * 1000:.0f} mA")

    # ---- plan execution ----
    def execute(self, plan: list) -> str:
        if self.state["state"] == "done":
            return "done"
        try:
            while self.state["step"] < len(plan):
                step = plan[self.state["step"]]
                self.step_name, self.tag = step.name, getattr(step, "tag", "")
                if self.state["step_t0"] is None:
                    self.state["step_t0"] = self.clock.now()
                self._save("running")
                self.say(f"[{self.state['step'] + 1}/{len(plan)}] {step.name}")
                step.run(self)
                self.state["step"] += 1
                self.state["step_t0"] = None
                self._rest_bad_since, self._mismatch = None, 0
            self._save("done")
        except Paused as e:
            self._save("paused", str(e))
        except Abort as e:
            self._save("aborted", str(e))
        except Stop as e:
            problems = self.safe_off()
            self._save("stopped", str(e) + ("".join(" | " + p for p in problems)))
        except BaseException as e:
            problems = self.safe_off()
            self._save("aborted", f"{type(e).__name__}: {e}" + "".join(" | " + p for p in problems))
            raise
        if self.state["state"] != "running":
            self.say(f"{self.state['state']}: {self.state['reason']}".rstrip(": "))
        return self.state["state"]


# ---------------------------------------------------------------- steps

@dataclass
class Preflight:
    """Prove the bench is what the run assumes before any real current flows."""
    name: str
    profile: str = "training"

    def run(self, r: Run) -> None:
        g = r.gauge
        if (dev := g.device_type()) != 0x4500:
            raise Stop(f"device type {dev:#06x}, expected 0x4500 (BQ40Z50-R2)")
        if g.unseal() == "sealed":
            raise Stop("gauge is sealed and the default keys do not open it")
        wrong = cfgmod.diff(g, r.cfg.items(self.profile))
        if wrong:
            raise Stop(f"data flash differs from the '{self.profile}' profile:\n" + cfgmod.format_diff(wrong))
        mfg = g.mfg_status()
        if mfg["PF_EN"] or mfg["FUSE_EN"]:
            raise Stop("PF_EN or FUSE_EN is set: the training run is done with them off")
        r.supply.output(False)
        r.load.input(False)
        r.supply.protect(r.p["supply_ovp_v"], r.p["supply_ocp_a"])
        r.load.setup(r.p["load_von_v"], r.p["load_max_a"])
        s = r.tick("rest")
        if s.min_cell < 2500:
            raise Stop(f"lowest cell is at {s.min_cell} mV: too low to start")
        if not mfg["FET_EN"]:
            g.set_mfg("FET_EN", True)
            r.wait(2.0)
        self._fets_closed(r, "at the start")
        r.wait(5.0)
        idle = r.tick("rest").current_ma
        if abs(idle) > r.lim["rest_current_ma"]:
            raise Stop(f"{idle} mA flows with both instruments off (limit {r.lim['rest_current_ma']} mA). "
                       "If that is the board's own draw, raise rest_current_ma in the config.")
        r.report["preflight"] = {"idle_ma": idle}
        self._prove_protections(r, s)
        self._prove_current(r, s)

    @staticmethod
    def _fets_closed(r: Run, when: str) -> None:
        op = r.gauge.operation_status()
        if not (op["CHG"] and op["DSG"]):
            raise Stop(f"gauge FETs are not both closed {when} (CHG {op['CHG']}, DSG {op['DSG']})")

    @staticmethod
    def _wait_for(r: Run, test, seconds: float) -> bool:
        t0 = r.clock.now()
        while r.clock.now() - t0 < seconds:
            if test():
                return True
            r.wait(1.0)
        return test()

    def _prove_protections(self, r: Run, s: Sample) -> None:
        """Make the gauge trip on purpose and watch the FETs open: over-voltage for CHG,
        over-temperature for DSG (which also proves FET Options [OTFET] on the real part).
        The thresholds are put back whatever happens."""
        g = r.gauge
        proof = r.report["preflight"]
        cov = [p for p in g.df if p.cls == "Protections" and p.subclass == "COV" and p.name.startswith("Threshold")]
        cov_rec = g.df_get("Protections / COV / Recovery Standard Temp High")
        if s.max_cell > cov_rec - 50:
            proof["cov_proof"] = f"skipped: cells at {s.max_cell} mV are too near the COV recovery level"
        else:
            saved = {p.path: g.df_get(p.path) for p in cov}
            try:
                for p in cov:
                    g.df_set(p.path, s.min_cell - 50)
                opened = self._wait_for(r, lambda: not g.operation_status()["CHG"], 15)
            finally:
                for path, value in saved.items():
                    g.df_set(path, value)
            if not opened:
                raise Stop("the CHG FET did not open when the over-voltage threshold was put below the cells")
            proof["cov_proof"] = "CHG FET opened"
        otd, otd_rec = "Protections / OTD / Threshold", "Protections / OTD / Recovery"
        saved = {otd: g.df_get(otd), otd_rec: g.df_get(otd_rec)}
        now_k = round((s.min_temp + 273.15) * 10)
        try:
            g.df_set(otd_rec, now_k - 100)
            g.df_set(otd, now_k - 50)
            opened = self._wait_for(r, lambda: not g.operation_status()["DSG"], 15)
        finally:
            g.df_set(otd, saved[otd])
            g.df_set(otd_rec, saved[otd_rec])
        if not opened:
            raise Stop("the DSG FET did not open when the over-temperature threshold was put below the "
                       "cell temperature: check FET Options [OTFET]")
        proof["otd_proof"] = "DSG FET opened"
        if not self._wait_for(r, lambda: not g.safety_status() and all(
                g.operation_status()[f] for f in ("CHG", "DSG")), 90):
            raise Stop("the gauge did not recover after the protection proof")

    def _prove_current(self, r: Run, s: Sample) -> None:
        """A little current each way must show at the gauge with the right sign and size."""
        ma, secs = r.p["proof_ma"], r.p["proof_s"]
        ok = lambda got, want: abs(got - want) <= 0.05 * abs(want) + 20

        def flow(mode: str) -> tuple[float, float]:
            t0, reads = r.clock.now(), []
            while r.clock.now() - t0 < secs:
                r.wait(r.p["poll_s"])
                smp = r.tick(mode, ma)
                inst = r.supply.measure()[1] if mode == "charge" else -r.load.measure()[1]
                reads.append((smp.current_ma, inst * 1000))
            tail = reads[len(reads) // 2:]
            return sum(a for a, _ in tail) / len(tail), sum(b for _, b in tail) / len(tail)

        r.supply.set(min(sum(s.cells_mv) / 1000 + 0.5, r.lim["supply_max_v"]), ma / 1000)
        r.supply.output(True)
        try:
            chg, chg_ref = flow("charge")
        finally:
            r.supply.output(False)
        r.wait(3.0)
        r.load.set_current(ma / 1000)
        r.load.input(True)
        try:
            dsg, dsg_ref = flow("discharge")
        finally:
            r.load.input(False)
        r.wait(3.0)
        r.report["preflight"].update(charge_reads_ma=round(chg), supply_reads_ma=round(chg_ref),
                                     discharge_reads_ma=round(dsg), load_reads_ma=round(dsg_ref))
        if not (ok(chg_ref, ma) and ok(chg, chg_ref)):
            raise Stop(f"{ma} mA from the supply (it reads {chg_ref:.0f} mA) shows as {chg:.0f} mA at the gauge: "
                       "check the J113/J114 wiring and polarity")
        if not (ok(dsg_ref, -ma) and ok(dsg, dsg_ref)):
            raise Stop(f"{ma} mA into the load (it reads {-dsg_ref:.0f} mA) shows as {dsg:.0f} mA at the gauge: "
                       "check the load wiring")
        if abs(r.tick("rest").current_ma) > r.lim["rest_current_ma"]:
            raise Stop("current still flows after switching both instruments off")


@dataclass
class CalCurrent:
    """CC Gain against the load's own current reading."""
    name: str
    i_ma: float = 2000

    def run(self, r: Run) -> None:
        r.supply.output(False)
        r.load.input(False)
        r.wait(3.0)
        idle = sum(r.gauge.current_ma() for _ in range(8)) / 8   # the board's own draw
        r.load.set_current(self.i_ma / 1000)
        r.load.input(True)
        r.wait(10.0)
        r.tick("discharge", self.i_ma)
        ref = -r.load.measure()[1] * 1000 + idle
        try:
            res = calibrate.current(r.gauge, ref)
        except calibrate.CalError as e:
            raise Stop(str(e)) from e
        finally:
            r.load.input(False)
        r.report["cal_current"] = res
        if abs(res["error_pct"]) > 0.5:
            raise Stop(f"after current calibration the gauge is still {res['error_pct']:.2f} % off")
        r.wait(3.0)


@dataclass
class Charge:
    name: str
    i_ma: float = 3175
    v_mv: float = 16800
    taper_ma: float = 100
    max_s: float = 5 * 3600
    until_mah: float | None = None
    expect_fc: bool = False
    tag: str = ""

    def run(self, r: Run) -> None:
        r.load.input(False)
        step = r.supply.v_step
        # Start no higher than the highest cell's headroom allows, so a cell that is already
        # near full is not pushed over by the first rush of current.
        s = r.tick("rest")
        vset = min(self.v_mv, sum(s.cells_mv) + 4 * (self.v_mv / 4 - s.max_cell)) / 1000
        vset = round(vset / step) * step
        r.supply.set(vset, self.i_ma / 1000)
        r.supply.output(True)
        t0, last, mah, low_since = r.clock.now(), r.clock.now(), 0.0, None
        while True:
            r.wait(r.p["poll_s"])
            s = r.tick("charge", self.i_ma)
            now = r.clock.now()
            mah += s.current_ma * (now - last) / 3600
            gain = min(1.0, (now - last) / 20)     # half the error every 10 s, whatever the sample rate
            last = now
            # The pack sees the setpoint less the lead and diode drop. Trim the setpoint so the
            # cells, as the gauge reads them, sit at the target; never let one cell lead.
            err_mv = min(self.v_mv - sum(s.cells_mv), (self.v_mv / 4 + 5 - s.max_cell) * 4)
            if s.current_ma < self.i_ma - 100 or err_mv < 0:
                cap = self.v_mv / 1000 + min(0.100, 0.040 + 0.00004 * max(s.current_ma, 0))
                vset = min(cap, r.lim["supply_max_v"], vset + max(-20, min(20, err_mv)) * gain / 1000)
                vset = round(vset / step) * step
                r.supply.set(vset, self.i_ma / 1000)
            if s.current_ma <= self.taper_ma and err_mv < 20:
                low_since = low_since if low_since is not None else now
                if now - low_since >= 30:
                    break
            else:
                low_since = None
            if self.until_mah is not None and mah >= self.until_mah:
                break
            if now - t0 > self.max_s:
                r.abort(f"charge not finished after {self.max_s / 3600:.1f} h")
        r.supply.output(False)
        r.report.setdefault("charges", []).append({"step": self.name, "mah": round(mah),
                                                   "hours": round((r.clock.now() - t0) / 3600, 2)})
        if self.expect_fc and not r.gauge.gauging_status()["FC"]:
            r.report.setdefault("warnings", []).append(f"{self.name}: gauge did not set FC")


@dataclass
class Rest:
    name: str
    seconds: float
    tag: str = ""

    def run(self, r: Run) -> None:
        r.load.input(False)
        r.supply.output(False)
        while r.clock.now() - r.step_t0 < self.seconds:   # step_t0 survives a restart
            r.wait(min(r.p["rest_poll_s"], max(1.0, self.seconds - (r.clock.now() - r.step_t0))))
            r.tick("rest")


@dataclass
class Discharge:
    name: str
    i_ma: float
    cell_min_mv: float = 2500
    pack_min_mv: float | None = None
    max_s: float = 13 * 3600
    tag: str = ""

    def run(self, r: Run) -> None:
        r.supply.output(False)
        r.load.set_current(self.i_ma / 1000)
        r.load.input(True)
        t0, last, mah = r.clock.now(), r.clock.now(), 0.0
        while True:
            r.wait(r.p["poll_s"])
            s = r.tick("discharge", self.i_ma)
            now = r.clock.now()
            mah -= s.current_ma * (now - last) / 3600
            last = now
            if s.min_cell <= self.cell_min_mv or (self.pack_min_mv and s.pack_mv <= self.pack_min_mv):
                break
            if mah > r.p["discharge_max_mah"]:
                r.abort(f"{mah:.0f} mAh taken out and the pack is still not empty")
            if now - t0 > self.max_s:
                r.abort(f"discharge not finished after {self.max_s / 3600:.1f} h")
        r.load.input(False)
        r.report.setdefault("discharges", []).append({"step": self.name, "mah": round(mah),
                                                      "hours": round((r.clock.now() - t0) / 3600, 2)})


@dataclass
class ApplyConfig:
    name: str
    profile: str

    def run(self, r: Run) -> None:
        changed = cfgmod.apply(r.gauge, r.cfg.items(self.profile))
        left = cfgmod.diff(r.gauge, r.cfg.items(self.profile))
        r.report.setdefault("config", []).append(
            {"step": self.name, "profile": self.profile,
             "changed": [f"{p.path}: {p.show(a)} -> {p.show(b)}" for p, a, b in changed]})
        if left:
            raise Stop("data flash did not take:\n" + cfgmod.format_diff(left))


@dataclass
class WaitUser:
    """A step only the person (or Claude on their screen) can do."""
    name: str
    key: str
    message: str
    check: object = None

    def run(self, r: Run) -> None:
        if self.key in r.hooks:
            r.hooks[self.key](r)
        elif self.key not in r.confirmed:
            raise Paused(self.message)
        if self.check:
            self.check(r)


def chem_programmed(r: Run) -> None:
    chem = r.gauge.chem_id()
    r.report["chem_id"] = f"{chem:#06x}"
    if chem == DEFAULT_CHEM_ID:
        raise Stop("ChemID is still the default 0x1210: program the ID from TI's report first")


@dataclass
class EnableGauging:
    name: str

    def run(self, r: Run) -> None:
        g = r.gauge
        g.unseal()
        g.set_mfg("GAUGE_EN", True)
        g.set_mfg("LF_EN", True)
        r.wait(2.0)
        status = g.df_get("Update Status")
        if not status & 0x04:
            raise Stop(f"Update Status is {status:#04x} after enabling gauging, expected 0x04")
        r.report["update_status"] = [f"{status:#04x}"]


@dataclass
class ExpectStatus:
    """The learning cycle is judged by Update Status (SLUA903). Rest longer if needed."""
    name: str
    expected: tuple
    extra_s: float = 2 * 3600
    fallback: tuple = ()      # also fine, but only once the extra rest has not produced `expected`

    def run(self, r: Run) -> None:
        while True:
            status = r.gauge.df_get("Update Status")
            late = r.clock.now() - r.step_t0 >= self.extra_s
            if status in self.expected or (late and status in self.fallback):
                r.report.setdefault("update_status", []).append(f"{status:#04x}")
                return
            if late:
                want = " or ".join(f"{e:#04x}" for e in self.expected)
                raise Stop(f"Update Status is {status:#04x}, expected {want}, "
                           f"even after {self.extra_s / 3600:.0f} h more rest")
            for _ in range(30):
                r.wait(r.p["rest_poll_s"])
                r.tick("rest")


@dataclass
class Gpcchem:
    name: str

    def run(self, r: Run) -> None:
        from . import gpcchem
        out = gpcchem.pack(r.dir / "log.csv", r.dir / "gpcchem")
        r.report["gpcchem"] = out


@dataclass
class Summary:
    name: str

    def run(self, r: Run) -> None:
        g = r.gauge
        r.report["final"] = {
            "update_status": f"{g.df_get('Update Status'):#04x}",
            "qmax_mah": [g.df_get(f"Qmax Cell {i}") for i in range(1, 5)] + [g.df_get("Qmax Pack")],
            "chem_id": f"{g.chem_id():#06x}",
            "cells_mv": g.cell_voltages_mv()}
        write_json(r.dir / "summary.json", r.report)


def pack1_plan(cfg: cfgmod.Config, check_cycle: bool = False) -> list:
    """Stage B of the plan: pack 1 on real cells, supply and load on J113/J114."""
    p = cfg.run
    chg = dict(i_ma=p["charge_ma"], v_mv=p["charge_mv"], taper_ma=p["charge_taper_ma"],
               max_s=p["charge_max_h"] * 3600)
    rest_c, rest_d = p["rest_after_charge_s"], p["rest_after_discharge_s"]
    learn = dict(i_ma=p["learning_discharge_ma"], cell_min_mv=p["discharge_cell_min_mv"],
                 pack_min_mv=p["discharge_pack_min_mv"], max_s=7 * 3600)
    plan = [
        Preflight("B0 preflight"),
        CalCurrent("B0 current calibration", p["cal_current_ma"]),
        Charge("B1 charge to full", **chg),
        Rest("B2 rest after charge", rest_c, tag="chem"),
        Discharge("B3 C/10 discharge for ChemID", p["chemid_discharge_ma"],
                  cell_min_mv=p["discharge_cell_min_mv"], tag="chem"),
        Rest("B4 rest after discharge", rest_d, tag="chem"),
        Gpcchem("B5 pack the ChemID log"),
        WaitUser("B6 ChemID from TI", "chemid",
                 "Upload gpcchem/*.zip to TI's GPCCHEM tool, then program the reported ChemID "
                 "with the BQStudio Chemistry plugin. Resume with --confirm chemid.",
                 check=chem_programmed),
        ApplyConfig("B6 re-check data flash after the ChemID", "training"),
        EnableGauging("B7 enable gauging"),
        Charge("B8 charge to full", expect_fc=True, **chg),
        Rest("B9 rest after charge", rest_c),
        ExpectStatus("B9 Qmax learned", (0x05,)),
        Discharge("B10 C/5 learning discharge", **learn),
        Rest("B11 rest after discharge", rest_d),
        ExpectStatus("B11 resistance learned", (0x06,)),
    ]
    if check_cycle:
        plan += [
            Charge("B12 check cycle: charge", expect_fc=True, **chg),
            Rest("B12 check cycle: rest", rest_c),
            ExpectStatus("B12 check cycle: field update", (0x0E,), fallback=(0x06,)),
            Discharge("B12 check cycle: discharge", **learn),
            Rest("B12 check cycle: rest after discharge", rest_d),
        ]
    plan += [
        Charge("B13 charge to storage level", until_mah=p["storage_charge_mah"], **chg),
        ApplyConfig("B13 production values back", "production"),
        Summary("B13 summary"),
        WaitUser("B14 golden image", "golden",
                 "Learning is done. Export the golden image in BQStudio (Golden Image plugin), "
                 "then resume with --confirm golden."),
    ]
    return plan
