"""Runs a plan (a list of steps) on a bench, with a supervisor on every sample.

Three ways a run ends early, on purpose kept apart:
  Abort   a limit was crossed or something stopped answering. The bench goes to its safe
          state (below), then the reason is written down.
  Stop    a check failed (wrong config, learning status not reached). Nothing is
          unsafe; the bench goes to its safe state; the run can be resumed after a fix.
  Paused  the next step needs the person (TI upload, BQStudio). Resume with --confirm.

The supply is never switched off while it is wired to the pack. The UDP6942B sinks about
280 mA from its terminals when its output is off, when its setpoint is below the pack, or
when its current limit is 0 (board 1, 2026-12-20). So the bench has two resting states:

  hold   FETs on, load off, supply ON above the pack (cell sum + hold_above_v, never above
         the charge voltage) with a hold_limit_a (1 mA) limit: rests and discharges.
  safe   load off, supply ON at the cell sum with a safe_limit_a (0.1 A) limit and a
         safe_ocp_a trip, then both gauge FETs off: every abort, stop and crash.
         The board stays powered from the supply; the cells are cut off.

Never a 1 mA limit with the FETs off (hold() refuses), never the supply off.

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


CUVC_BIT = 1 << 14      # SafetyStatus()[CUVC]: expected while charging on the default Ra table


class RealClock:
    now = staticmethod(time.time)
    sleep = staticmethod(time.sleep)


@dataclass
class Bench:
    gauge: Gauge
    supply: Supply
    load: Load


class _Patient:
    """Wraps an instrument or the gauge: a call that fails with `errors` is tried again every
    2 s (re-opening the session if the driver can) for up to `limit_s`, with heartbeats so the
    watchdog does not take a LAN hiccup for a dead runner. Then the last error is raised."""

    def __init__(self, dev, run: "Run", limit_s: float, errors: tuple):
        self._dev, self._run, self._limit, self._errors = dev, run, limit_s, errors

    def __getattr__(self, name):
        attr = getattr(self._dev, name)
        if not callable(attr):
            return attr

        def call(*a, **k):
            t0 = None
            while True:
                try:
                    return getattr(self._dev, name)(*a, **k)
                except self._errors:
                    now = self._run.clock.now()
                    t0 = now if t0 is None else t0
                    if now - t0 >= self._limit:
                        raise
                    reopen = getattr(self._dev, "reopen", None)
                    if reopen:
                        try:
                            reopen()
                        except Exception:  # noqa: BLE001
                            pass
                    self._run._heartbeat(force=False)
                    self._run.wait(2.0)
        return call


def write_json(path: Path, data: dict, tries: int = 40) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=1, default=str))
    # On Windows the replace fails (Access is denied) while another program has the file open,
    # for example a watcher reading status.json. That lasts milliseconds: wait and try again.
    for k in range(tries):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if k == tries - 1:
                raise
            time.sleep(0.05)


class Run:
    def __init__(self, bench: Bench, cfg: cfgmod.Config, run_dir: Path | str, clock=None,
                 confirmed=(), hooks: dict | None = None, say=print):
        self.cfg = cfg
        self.p = cfg.run
        self.lim = cfg.run["limits"]
        # Step code goes through the patient wrappers; safe_state() and the sampling loop use the
        # raw devices, with their own, shorter or mode-dependent, patience.
        self.raw = bench
        self.gauge = _Patient(bench.gauge, self, self.lim["comm_fail_s"], (SMBusError,))
        self.supply = _Patient(bench.supply, self, self.lim["lan_fail_s"], (OSError,))
        self.load = _Patient(bench.load, self, self.lim["lan_fail_s"], (OSError,))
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
        self._hold_v = None            # supply setpoint while holding, None when not holding
        self._charged_at = None        # clock time of the last sample taken in a charge

    # ---- bookkeeping ----
    @property
    def step_t0(self) -> float:
        return self.state["step_t0"]

    def _save(self, state: str, reason: str = "") -> None:
        self.state.update(state=state, reason=reason)
        try:
            write_json(self.dir / "state.json", self.state, tries=200)
        except OSError as e:
            # Keep running: a stale state.json only matters for a resume, an abort would lose the step.
            self.say(f"state.json not written ({e})")
        self._heartbeat()

    def _heartbeat(self, force: bool = True) -> None:
        if not force and time.time() - self._beat < 1.0:   # once a second of real time is plenty
            return
        self._beat = time.time()
        s = self.last
        try:
            self._write_status(s)
        except OSError as e:
            # The heartbeat is for watchers: a write that keeps failing must never stop the run.
            # The watchdog sees the old heartbeat go stale if this goes on.
            self.heartbeat_failures = getattr(self, "heartbeat_failures", 0) + 1
            self.say(f"status.json not written ({e})")

    def _write_status(self, s) -> None:
        write_json(self.dir / "status.json", {
            "state": self.state["state"], "reason": self.state["reason"],
            "step_index": self.state["step"], "step": self.step_name,
            "clock": self.clock.now(), "wall": time.time(), "pid": os.getpid(),
            "pack_mv": s.pack_mv if s else None, "current_ma": s.current_ma if s else None,
            "cells_mv": s.cells_mv if s else None,
            "temps_c": [round(t, 1) for t in s.temps_c] if s else None,
            "rsoc": s.rsoc if s else None,
            # EV2400 bus health: transactions and failed attempts by DLL status (772, 8, ...)
            "smbus_calls": getattr(getattr(self.raw.gauge, "t", None), "calls", None),
            "smbus_failures": {str(k): v for k, v in
                               (getattr(getattr(self.raw.gauge, "t", None), "failures", None) or {}).items()}})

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

    # ---- supply states ----
    def _cell_sum_v(self) -> float | None:
        """The pack's cell sum, fresh from the gauge if it answers, else the last sample, else
        whatever voltage the instruments see at J113."""
        try:
            return sum(self.raw.gauge.cell_voltages_mv()) / 1000
        except Exception:  # noqa: BLE001
            pass
        if self.last is not None:
            return sum(self.last.cells_mv) / 1000
        for dev in (self.raw.load, self.raw.supply):
            try:
                v = dev.measure()[0]
                if v > 5:
                    return v
            except Exception:  # noqa: BLE001
                pass
        return None

    def _set_supply(self, volts: float, amps: float, raw: bool = False) -> float:
        """Set, switch on, and read back (a short settle and one re-read). Raises IOError."""
        sup = self.raw.supply if raw else self.supply
        step = sup.v_step
        volts = round(volts / step) * step
        sup.set(volts, amps)
        sup.output(True)
        got = None
        for settle in (0.5, 1.0):
            self.wait(settle)
            got = sup.setpoint()
            if got is None or (abs(got[0] - volts) <= 0.01 and abs(got[1] - amps) <= max(0.0005, 0.02 * amps)):
                return volts
        raise IOError(f"supply reads back {got[0]:.3f} V {got[1] * 1000:.1f} mA, wanted {volts:.3f} V "
                      f"{amps * 1000:.1f} mA")

    def ensure_fets(self) -> None:
        """A run resumed after a stop or abort finds FET_EN 0 (the safe state opened the FETs).
        Close them again the safe way: supply at the cell sum (0.1 A) first, then FET_EN."""
        if self.gauge.mfg_status()["FET_EN"]:
            return
        self._hold_v = None
        self._set_supply(sum(self.gauge.cell_voltages_mv()) / 1000, self.p["safe_limit_a"])
        self.gauge.set_mfg("FET_EN", True)
        self.wait(2.0)
        op = self.gauge.operation_status()
        if not (op["CHG"] and op["DSG"]):
            raise Stop(f"FET_EN set but the gauge FETs did not close (CHG {op['CHG']}, DSG {op['DSG']})")
        self.fets_opened = False

    def hold(self, s: Sample | None = None) -> None:
        """Load off, supply above the pack with a 1 mA limit. Needs the CHG FET on: it is the
        supply's path to the cells. DSG may be off (CUVC after a charge): then the 1 mA goes
        through its body diode, and nothing can flow out of the pack into the supply anyway."""
        op = self.gauge.operation_status()
        if not op["CHG"]:
            self.abort(f"refusing a {self.p['hold_limit_a'] * 1000:.0f} mA hold with the gauge CHG FET open "
                       f"(CHG {op['CHG']}, DSG {op['DSG']})")
        cells = s.cells_mv if s is not None else self.gauge.cell_voltages_mv()
        v = min(sum(cells) / 1000 + self.p["hold_above_v"], self.p["charge_mv"] / 1000, self.lim["supply_max_v"])
        try:
            self._hold_v = self._set_supply(v, self.p["hold_limit_a"])
        except Exception as e:  # noqa: BLE001
            self.abort(f"supply would not take the hold setting ({e})")

    def _hold_track(self, s: Sample) -> None:
        """A resting pack climbs (hundreds of mV after a long discharge): keep the setpoint above it."""
        cap = min(self.p["charge_mv"] / 1000, self.lim["supply_max_v"])
        if self._hold_v is not None and sum(s.cells_mv) / 1000 + 0.15 > self._hold_v and self._hold_v < cap - 0.002:
            self.hold(s)

    def safe_state(self, why: str = "") -> list[str]:
        """Load off; supply to the cell sum at 0.1 A with a 0.2 A trip; then both gauge FETs off.
        Never raises: everything that went wrong is returned as text."""
        problems = []
        self._hold_v = None
        for _ in range(3):
            try:
                self.raw.load.input(False)
                break
            except Exception as e:  # noqa: BLE001 - anything at all must not stop the shutdown
                err = e
                self.wait(1.0)
        else:
            problems.append(f"load did not accept OFF ({err})")
        v = self._cell_sum_v()
        supply_ok = False
        if v is None:
            problems.append("no idea of the pack voltage: supply left as it was")
        else:
            for attempt in range(3):
                try:
                    self._set_supply(v, self.p["safe_limit_a"], raw=True)
                    supply_ok = True
                    break
                except Exception as e:  # noqa: BLE001
                    err = e
                    self.wait(2.0)
            if not supply_ok:
                problems.append(f"supply did not take {v:.3f} V / {self.p['safe_limit_a'] * 1000:.0f} mA ({err})")
            else:
                # The first reading was taken with current flowing; read again once it has stopped.
                self.wait(3.0)
                v2 = self._cell_sum_v()
                if v2 is not None and abs(v2 - v) > 0.02:
                    try:
                        self._set_supply(v2, self.p["safe_limit_a"], raw=True)
                    except Exception as e:  # noqa: BLE001
                        problems.append(f"supply did not take the second cell-sum setting ({e})")
            for attempt in range(2):
                try:
                    self.raw.supply.protect(self.p["supply_ovp_v"], self.p["safe_ocp_a"])
                    break
                except Exception as e:  # noqa: BLE001
                    err = e
                    self.wait(1.0)
            else:
                problems.append(f"supply OCP not set to {self.p['safe_ocp_a']} A ({err})")
        for attempt in range(3):
            try:
                for bit in ("FET_EN", "CHG_EN", "DSG_EN"):
                    self.raw.gauge.set_mfg(bit, False)
                self.wait(1.0)
                op = self.raw.gauge.operation_status()
                if op["CHG"] or op["DSG"]:
                    problems.append(f"gauge FETs still closed (CHG {op['CHG']}, DSG {op['DSG']})")
                else:
                    self.fets_opened = True
                break
            except Exception as e:  # noqa: BLE001
                err = e
                self.wait(2.0)
        else:
            problems.append(f"could not open the gauge FETs ({err})")
        if not supply_ok and v is not None:
            problems.append("the board may be unpowered if the supply is off")
        return problems

    def abort(self, reason: str):
        problems = self.safe_state(reason)
        if problems:
            reason += " | " + "; ".join(problems)
        raise Abort(reason)

    def tick(self, mode: str, i_set_ma: float = 0.0) -> Sample:
        """Sample everything, log it, write the heartbeat, enforce the limits.
        mode: charge | discharge | rest"""
        # How long the gauge (EV2400) may stay silent depends on what flows. Charging, it is the
        # reference that ends the step: 10 s. Resting on the 1 mA hold nothing can go wrong fast.
        # Discharging, the load's own voltage stands in, with a pack floor that keeps the
        # lowest cell above cell_min even at the abort imbalance.
        L = self.lim
        patience = {"rest": L["gauge_fail_rest_s"], "discharge": L["gauge_fail_discharge_s"]}.get(
            mode, L["comm_fail_s"])
        floor_v = 4 * (self.p["discharge_cell_min_mv"] + L["imbalance_low_mv"]) / 1000
        t_lost = None
        while True:
            try:
                s = self.raw.gauge.sample()
                break
            except SMBusError as e:
                now = self.clock.now()
                t_lost = now if t_lost is None else t_lost
                if now - t_lost >= patience:
                    self.abort(f"gauge not answering for {patience:.0f} s in a {mode} ({e})")
                if mode == "discharge":
                    try:
                        v_load = self.raw.load.measure()[0]
                    except Exception as e2:  # noqa: BLE001
                        self.abort(f"gauge and load both not answering ({e}; {e2})")
                    if v_load < floor_v:
                        self.abort(f"gauge not answering and the pack is at {v_load:.2f} V, under the "
                                   f"{floor_v:.2f} V floor for a discharge without cell readings ({e})")
                self._heartbeat(force=False)
                self.wait(2.0)
        self._last_ok = self.clock.now()
        try:
            sup, ld = self.supply.measure(), self.load.measure()    # patient: rides out lan_fail_s
        except Exception as e:  # noqa: BLE001
            self.abort(f"instrument not answering for {self.lim['lan_fail_s']} s ({e})")
        self.last = s
        self._log(mode, s, sup, ld)
        self._heartbeat(force=False)
        self._check(mode, i_set_ma, s, sup, ld)
        if mode == "charge":
            self._charged_at = self.clock.now()
        if mode == "rest":
            self._hold_track(s)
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
            # CUVC alone is expected while charge current flows on the default Ra table (it uses
            # min cell - Current() x Ra, sign included) and for a while after; it blocks discharge only.
            # Never in a discharge: there it is the real cell-undervoltage protection.
            recent = self._charged_at is not None and self.clock.now() - self._charged_at <= L["cuvc_grace_s"]
            if not (s.safety_status == CUVC_BIT and (mode == "charge" or (mode == "rest" and recent))):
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
                    fresh = self.state.pop("fresh_rest_s", None)
                    if fresh is not None and isinstance(step, Rest):
                        # restart-rest: a rest that is cut short to `fresh` seconds of new, unbroken logging
                        self.state["step_t0"] -= max(0.0, step.seconds - fresh)
                        self.report.setdefault("rests_restarted", []).append(
                            {"step": step.name, "fresh_s": fresh, "at": datetime.now(timezone.utc).isoformat(timespec="seconds")})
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
            problems = self.safe_state()
            self._save("stopped", str(e) + ("".join(" | " + p for p in problems)))
        except OSError as e:
            # An instrument or the EV2400 stayed silent past its patience inside a step.
            problems = self.safe_state()
            self._save("aborted", f"instrument not answering: {type(e).__name__}: {e}"
                       + "".join(" | " + p for p in problems))
        except BaseException as e:
            problems = self.safe_state()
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
    prove_protections: bool = True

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
        r.load.input(False)
        r.load.setup(r.p["load_von_v"], r.p["load_max_a"])
        cells = g.cell_voltages_mv()
        if min(cells) < 2500:
            raise Stop(f"lowest cell is at {min(cells)} mV: too low to start")
        # The board runs from the supply at the cell sum (0.1 A) while the FETs may be open.
        r.supply.protect(r.p["supply_ovp_v"], r.p["supply_ocp_a"])
        r._set_supply(sum(cells) / 1000, r.p["safe_limit_a"])
        r.report["preflight"] = {"fet_en_before": bool(mfg["FET_EN"])}
        if not mfg["FET_EN"]:
            g.set_mfg("FET_EN", True)
            r.wait(2.0)
        s = r.tick("rest")
        self._fets_closed(r, "at the start")
        r.hold(s)
        r.wait(5.0)
        idle = r.tick("rest").current_ma
        if abs(idle) > r.lim["rest_current_ma"]:
            raise Stop(f"{idle} mA flows in the {r.p['hold_limit_a'] * 1000:.0f} mA hold (limit "
                       f"{r.lim['rest_current_ma']} mA). If that is the board's own draw, raise rest_current_ma.")
        r.report["preflight"]["idle_ma"] = idle
        if self.prove_protections:
            r._hold_v = None
            r._set_supply(sum(s.cells_mv) / 1000, r.p["safe_limit_a"])     # FETs will open: no 1 mA hold
            self._prove_protections(r, s)
            r.hold()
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

        r._hold_v = None
        r._set_supply(min(sum(s.cells_mv) / 1000 + 0.5, r.lim["supply_max_v"]), ma / 1000)
        chg, chg_ref = flow("charge")          # an abort inside has already made the bench safe
        r.hold()
        r.wait(3.0)
        r.load.set_current(ma / 1000)
        r.load.input(True)
        dsg, dsg_ref = flow("discharge")
        r.load.input(False)
        r.hold()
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
            raise Stop("current still flows in the hold after the proof")


@dataclass
class CalCurrent:
    """CC Gain against the load's own current reading."""
    name: str
    i_ma: float = 2000

    def run(self, r: Run) -> None:
        r.load.input(False)
        r.ensure_fets()
        r.hold()
        r.wait(3.0)
        idle = sum(r.gauge.current_ma() for _ in range(8)) / 8   # the board's own draw plus the hold
        r.load.set_current(self.i_ma / 1000)
        r.load.input(True)
        r.wait(10.0)
        r.tick("discharge", self.i_ma)
        ref = -r.load.measure()[1] * 1000 + idle
        try:
            res = calibrate.current(r.gauge, ref)
        except calibrate.CalError as e:
            raise Stop(str(e)) from e
        r.load.input(False)
        r.hold()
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
    stop_after_s: float | None = None     # rehearsal: end the step here instead of at taper

    def run(self, r: Run) -> None:
        r.load.input(False)
        r.ensure_fets()
        r._hold_v = None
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
            if self.stop_after_s is not None and now - t0 >= self.stop_after_s:
                break
            if now - t0 > self.max_s:
                r.abort(f"charge not finished after {self.max_s / 3600:.1f} h")
        r.hold()
        r.report.setdefault("charges", []).append({"step": self.name, "mah": round(mah),
                                                   "hours": round((r.clock.now() - t0) / 3600, 2)})
        if self.expect_fc and not r.gauge.gauging_status()["FC"]:
            r.report.setdefault("warnings", []).append(f"{self.name}: gauge did not set FC")


@dataclass
class Rest:
    """Load off, supply in the hold, the bench watched. `seconds` is the length, or with
    `until_status` the ceiling: the rest then ends as soon as the gauge's own evidence says it has
    taken the reading the rest is for (Update Status reached one of `until_status` while
    GaugingStatus[REST] is set), but never before `min_s`. Read-only on the gauge."""
    name: str
    seconds: float
    tag: str = ""
    until_status: tuple = ()
    min_s: float = 1800
    check_s: float = 300

    def run(self, r: Run) -> None:
        r.load.input(False)
        r.ensure_fets()
        r.hold()
        next_check = r.step_t0 + self.min_s
        while r.clock.now() - r.step_t0 < self.seconds:   # step_t0 survives a restart
            r.wait(min(r.p["rest_poll_s"], max(1.0, self.seconds - (r.clock.now() - r.step_t0))))
            r.tick("rest")
            if self.until_status and r.clock.now() >= next_check:
                next_check = r.clock.now() + self.check_s
                status = r.gauge.df_get("Update Status")
                gs = r.gauge.gauging_status()
                if status in self.until_status and gs["REST"]:
                    rested = r.clock.now() - r.step_t0
                    early = {"step": self.name, "update_status": f"{status:#04x}",
                             "rested_min": round(rested / 60), "saved_min": round((self.seconds - rested) / 60),
                             "gauging": {k: bool(gs[k]) for k in ("REST", "VOK", "QMAX", "OCVFR")}}
                    r.report.setdefault("rests_ended_early", []).append(early)
                    r.say(f"{self.name}: gauge reports Update Status {status:#04x} with REST set after "
                          f"{early['rested_min']} min; rest ended {early['saved_min']} min before its ceiling")
                    return


@dataclass
class Discharge:
    name: str
    i_ma: float
    cell_min_mv: float = 2500
    pack_min_mv: float | None = None
    max_s: float = 13 * 3600
    tag: str = ""
    stop_after_s: float | None = None     # rehearsal: end the step here instead of at the floor

    def run(self, r: Run) -> None:
        r.load.input(False)
        r.ensure_fets()
        r.hold()
        t_wait = r.clock.now()
        while not r.gauge.operation_status()["DSG"]:     # CUVC from a charge just before
            if r.clock.now() - t_wait > r.lim["cuvc_grace_s"]:
                r.abort(f"gauge DSG FET still open {r.lim['cuvc_grace_s']} s before a discharge, "
                        f"SafetyStatus {r.gauge.safety_status():#010x}")
            r.tick("rest")
            r.wait(r.p["poll_s"])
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
            if self.stop_after_s is not None and now - t0 >= self.stop_after_s:
                break
            if now - t0 > self.max_s:
                r.abort(f"discharge not finished after {self.max_s / 3600:.1f} h")
        r.load.input(False)
        r.wait(2.0)
        r.hold()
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
    safe: bool = False      # leave the bench in the safe state (FETs off) for the wait

    def run(self, r: Run) -> None:
        if self.key in r.hooks:
            r.hooks[self.key](r)
        elif self.key not in r.confirmed:
            if self.safe:
                problems = r.safe_state()
                if problems:
                    r.abort("safe state for the wait not reached: " + "; ".join(problems))
                return_msg = self.message + " Bench in the safe state meanwhile: FETs off, supply at the cell sum (0.1 A)."
                raise Paused(return_msg)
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
        p = r.p
        kw = dict(min_rest_in_file_min=p.get("gpcchem_min_rest_in_file_min", 115),
                  min_rest_since_charge_h=p.get("gpcchem_min_rest_since_charge_h"))
        out = gpcchem.pack(r.dir / "log.csv", r.dir / "gpcchem", **kw)
        r.report["gpcchem"] = out
        if out.get("rest_since_charge_h") is not None and out["hours"] and \
                gpcchem.rows_from_log(r.dir / "log.csv", True, ctx := {}) and ctx.get("filled"):
            # a gap was cut out of the rest: also the variant with the gap filled, for if TI objects to (a)
            r.report["gpcchem_filled"] = gpcchem.pack(r.dir / "log.csv", r.dir / "gpcchem",
                                                      "monolith-p0-gpcchem-filled", fill_gaps=True, **kw)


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


@dataclass
class End:
    """Leave the bench at rest. fets_off: the safe state (supply at the cell sum, 0.1 A, FETs
    off, FET_EN 0). Otherwise the hold (FETs on, supply 1 mA above the pack)."""
    name: str
    fets_off: bool = True

    def run(self, r: Run) -> None:
        if self.fets_off:
            problems = r.safe_state()
            if problems:
                raise Stop("end state not reached: " + "; ".join(problems))
        else:
            r.load.input(False)
            r.hold()
        r.report["end"] = {"fets_off": self.fets_off, "supply_setpoint": r.supply.setpoint()}


def rehearsal_plan(cfg: cfgmod.Config) -> list:
    """Every kind of step of the real run, minutes long, on the real bench: preflight, a charge,
    a rest, a discharge, a rest, then the safe end state. Same code, checks, log and watchdog."""
    p, q = cfg.run, cfg.run["rehearsal"]
    return [
        Preflight("R0 preflight", prove_protections=q["prove_protections"]),
        Charge("R1 charge", i_ma=q["charge_ma"], v_mv=p["charge_mv"], taper_ma=p["charge_taper_ma"],
               max_s=q["step_s"] + 600, stop_after_s=q["step_s"]),
        Rest("R2 rest after charge", q["rest_s"]),
        Discharge("R3 discharge", q["discharge_ma"], cell_min_mv=p["discharge_cell_min_mv"],
                  max_s=q["step_s"] + 600, stop_after_s=q["step_s"]),
        Rest("R4 rest after discharge", q["rest_s"]),
        End("R5 end state", fets_off=True),
    ]


def pack1_plan(cfg: cfgmod.Config, check_cycle: bool = False) -> list:
    """Stage B of the plan: pack 1 on real cells, supply and load on J113/J114."""
    p = cfg.run
    chg = dict(i_ma=p["charge_ma"], v_mv=p["charge_mv"], taper_ma=p["charge_taper_ma"],
               max_s=p["charge_max_h"] * 3600)
    rest_c, rest_d = p["rest_after_charge_s"], p["rest_after_discharge_s"]
    learn = dict(i_ma=p["learning_discharge_ma"], cell_min_mv=p["discharge_cell_min_mv"],
                 pack_min_mv=p["discharge_pack_min_mv"], max_s=7 * 3600)
    plan = [
        # No current calibration here: on board 1 `cal current` came out 0.5 % below what
        # Current() needs and the factory CC Gain was within 0.05 % (README).
        Preflight("B0 preflight", prove_protections=p.get("prove_protections", True)),
        Charge("B1 charge to full", **chg),
        Rest("B2 rest after charge", rest_c, tag="chem"),
        Discharge("B3 C/10 discharge for ChemID", p["chemid_discharge_ma"],
                  cell_min_mv=p["discharge_cell_min_mv"], tag="chem"),
        Rest("B4 rest after discharge", rest_d, tag="chem"),
        Gpcchem("B5 pack the ChemID log"),
        WaitUser("B6 ChemID from TI", "chemid",
                 "Upload gpcchem/*.zip to TI's GPCCHEM tool, then program the reported ChemID "
                 "with the BQStudio Chemistry plugin. Resume with --confirm chemid.",
                 check=chem_programmed, safe=True),
        ApplyConfig("B6 re-check data flash after the ChemID", "training"),
        EnableGauging("B7 enable gauging"),
        Charge("B8 charge to full", expect_fc=True, **chg),
        Rest("B9 rest after charge", rest_c, until_status=(0x05,), min_s=p["rest_min_s"], check_s=p["rest_check_s"]),
        ExpectStatus("B9 Qmax learned", (0x05,)),
        Discharge("B10 C/5 learning discharge", **learn),
        Rest("B11 rest after discharge", rest_d, until_status=(0x06,), min_s=p["rest_min_s"], check_s=p["rest_check_s"]),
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
        End("B13 bench at rest", fets_off=False),
        WaitUser("B14 golden image", "golden",
                 "Learning is done. Export the golden image in BQStudio (Golden Image plugin), "
                 "then resume with --confirm golden."),
    ]
    return plan
