"""Storage charge for pack 1: constant voltage to a target cell voltage, then the safe state.

Uses the runner's own Charge and End steps and its supervisor (every sample logged, every limit
checked, the safe state on any abort); only the numbers are this job's own:

  target      --cell-mv per cell (default 3000), so 4 x that at the cells as the gauge reads them
  current     --ma limit (default 650, C/10); the charge ends once it has tapered to --taper-ma (50)
  stops       any cell over --cell-max-mv (3100), cells more than --spread-mv (100) apart at any
              voltage, a temperature over --temp-max-c (35) or rising over 2 K/min, any SafetyStatus
              or PFStatus bit, the gauge silent 10 s, gauge and supply currents more than 5 % + 50 mA
              apart, more than --max-mah (1500) in, or --max-h (3) hours
  supply      OVP --ovp-v (13.0) and OCP --ocp-a (1.0) for the charge; the end state puts the
              usual run values back (OVP supply_ovp_v, OCP safe_ocp_a from the config)
  end         load off, supply at the cell sum with a 0.1 A limit and left ON, both gauge FETs
              off and FET_EN cleared; then --rest-min (10) minutes of logged rest and a final read

Before anything is switched it proves the board is the one expected (calibration values,
Enabled Protections B, ChemID), the protections are clear and the cells are close together.
Writes nothing to the gauge's data flash: FET_EN on for the charge and off again is all.

    python scripts/storage_charge.py --run-dir runs/board1-storage-3v0           # real bench
    python scripts/storage_charge.py --run-dir runs/sim-storage --sim            # simulator
The real bench needs a live watchdog for the same run dir, as `run` does.
"""
from __future__ import annotations

import argparse
import copy
import csv
import json
import sys
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

from monolith_gauge import config as cfgmod, watchdog  # noqa: E402
from monolith_gauge.runner import Bench, Charge, End, Run, Stop, write_json  # noqa: E402

BOARD1 = {"Cell Gain": 12152, "Pack Gain": 49491, "CC Offset": 159, "Enabled Protections B": 0x3F}
BOARD1_CHEM = 0x1210


class StorageRun(Run):
    """The runner's supervisor plus a spread limit that holds at every cell voltage (the run's own
    spread check stands down under 2900 mV, where a discharge's floor is the check instead)."""
    spread_mv = 100

    def _check(self, mode, i_set_ma, s, sup, ld) -> None:
        super()._check(mode, i_set_ma, s, sup, ld)
        if s.max_cell - s.min_cell > self.spread_mv:
            self.abort(f"cells {s.max_cell - s.min_cell} mV apart, limit {self.spread_mv} mV")


@dataclass
class Setup:
    """Read-only checks, then load off, supply at the cell sum (0.1 A), the job's OVP/OCP."""
    name: str
    expect: dict | None
    expect_chem: int | None
    start_spread_mv: float
    ovp_v: float
    ocp_a: float

    def run(self, r: Run) -> None:
        g = r.gauge
        if (dev := g.device_type()) != 0x4500:
            raise Stop(f"device type {dev:#06x}, expected 0x4500")
        found = {}
        if self.expect:
            for name, want in self.expect.items():
                found[name] = got = g.df_get(name)
                if got != want:
                    raise Stop(f"{name} is {got}, expected {want}: not the board this job is for")
        chem = g.chem_id()
        if self.expect_chem is not None and chem != self.expect_chem:
            raise Stop(f"ChemID {chem:#06x}, expected {self.expect_chem:#06x}")
        if g.safety_status() or g.pf_status():
            raise Stop(f"SafetyStatus {g.safety_status():#010x} PFStatus {g.pf_status():#010x}: not clear")
        mfg = g.mfg_status()
        if mfg["PF_EN"] or mfg["FUSE_EN"]:
            raise Stop("PF_EN or FUSE_EN is set")
        cells = g.cell_voltages_mv()
        if min(cells) < 2500 or max(cells) - min(cells) > self.start_spread_mv:
            raise Stop(f"cells {cells} mV: lowest under 2500 mV or more than {self.start_spread_mv} mV apart")
        r.load.input(False)
        r._hold_v = None
        r._set_supply(sum(cells) / 1000, r.p["safe_limit_a"])       # at the cell sum, 0.1 A, first
        r.supply.protect(self.ovp_v, self.ocp_a)
        r.report["setup"] = {"cells_mv": cells, "chem_id": f"{chem:#06x}", "board": found,
                             "fet_en_before": bool(mfg["FET_EN"]), "ovp_v": self.ovp_v, "ocp_a": self.ocp_a}
        r.tick("rest")


@dataclass
class RestRead:
    """FETs off, supply parked: log the cells for `seconds`, then report them."""
    name: str
    seconds: float

    def run(self, r: Run) -> None:
        t0 = r.clock.now()
        while r.clock.now() - t0 < self.seconds:
            r.wait(min(r.p["rest_poll_s"], max(1.0, self.seconds - (r.clock.now() - t0))))
            r.tick("rest")
        s = r.last
        op = r.gauge.operation_status()
        r.report["rested"] = {
            "minutes": round((r.clock.now() - t0) / 60, 1), "cells_mv": s.cells_mv,
            "cell_sum_mv": sum(s.cells_mv), "temps_c": [round(t, 1) for t in s.temps_c],
            "operation": op.set_names(), "fet_en": bool(r.gauge.mfg_status()["FET_EN"]),
            "safety": f"{s.safety_status:#010x}", "pf": f"{s.pf_status:#010x}",
            "supply_setpoint": r.supply.setpoint(), "supply_on": r.supply.is_on(),
            "supply_reads": r.supply.measure(), "load_on": r.load.is_on()}


def energy_in(log_csv: Path, step: str) -> dict:
    """mAh and Wh into the cells over the charge step (gauge current x cell sum), peak temperature."""
    mah = wh = 0.0
    peak, last = None, None
    with log_csv.open() as f:
        for row in csv.DictReader(f):
            t_c = max(float(row[f"ts{k}_c"]) for k in range(1, 5))
            peak = t_c if peak is None else max(peak, t_c)
            if row["step"] != step:
                last = None
                continue
            t, i = float(row["t"]), float(row["current_ma"])
            v = sum(float(row[f"cell{k}_mv"]) for k in range(1, 5)) / 1000
            if last is not None:
                dt = (t - last) / 3600
                mah += i * dt
                wh += i / 1000 * v * dt
            last = t
    return {"mah_in": round(mah, 1), "wh_in": round(wh, 3), "peak_temp_c": peak}


def job_config(cfg: cfgmod.Config, a) -> cfgmod.Config:
    cfg = copy.copy(cfg)
    cfg.run = run = copy.deepcopy(cfg.run)
    lim = run["limits"]
    run["charge_mv"] = 4 * a.cell_mv                   # the hold after the charge never goes above this
    lim.update(cell_max_mv=a.cell_max_mv, imbalance_mv=a.spread_mv, imbalance_low_mv=a.spread_mv,
               temp_max_charge_c=a.temp_max_c, temp_max_discharge_c=a.temp_max_c,
               temp_rise_k_per_min=2, comm_fail_s=10, current_mismatch_pct=5,
               gauge_fail_rest_s=60, supply_max_v=a.ovp_v - 0.1)
    return cfg


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--file", default=None, help="gauge config YAML (default config/monolith-p0.yaml)")
    ap.add_argument("--bench", default=str(HERE / "config" / "bench.yaml"))
    ap.add_argument("--sim", action="store_true", help="simulated bench, virtual clock")
    ap.add_argument("--sim-soc", type=float, default=0.0067, help="simulator start (0.0067 = about 2.80 V)")
    ap.add_argument("--no-watchdog", action="store_true")
    ap.add_argument("--cell-mv", type=float, default=3000)
    ap.add_argument("--ma", type=float, default=650)
    ap.add_argument("--taper-ma", type=float, default=50)
    ap.add_argument("--cell-max-mv", type=float, default=3100)
    ap.add_argument("--spread-mv", type=float, default=100)
    ap.add_argument("--start-spread-mv", type=float, default=30)
    ap.add_argument("--temp-max-c", type=float, default=35)
    ap.add_argument("--max-mah", type=float, default=1500)
    ap.add_argument("--max-h", type=float, default=3)
    ap.add_argument("--ovp-v", type=float, default=13.0)
    ap.add_argument("--ocp-a", type=float, default=1.0)
    ap.add_argument("--rest-min", type=float, default=10)
    ap.add_argument("--finish", action="store_true",
                    help="after an abort the safe state did not complete: only the end state and the logged rest")
    a = ap.parse_args(argv)

    cfg = job_config(cfgmod.Config(a.file), a)
    run_dir = Path(a.run_dir)
    if not a.finish and (run_dir / "state.json").exists() and \
            json.loads((run_dir / "state.json").read_text())["state"] in ("done", "aborted", "stopped"):
        sys.exit(f"{run_dir} already holds a finished job: give a new one its own --run-dir")
    if a.sim:
        from monolith_gauge.sim import SimBench, prepare
        sim = SimBench(soc=a.sim_soc, ambient_c=20.0)
        g = prepare(sim, cfgmod.Config(a.file))
        run = StorageRun(Bench(g, sim.supply, sim.load), cfg, run_dir, clock=sim.clock)
        expect, chem = None, None
        print("SIMULATED bench: no hardware is touched")
    else:
        from monolith_gauge.__main__ import load_bench_file, open_gauge
        from monolith_gauge.instruments import open_instrument
        if not a.no_watchdog and not watchdog.is_alive(run_dir):
            sys.exit(f"no live watchdog for {run_dir}. Start it first in a second window:\n"
                     f"  python -m monolith_gauge watchdog --run-dir {run_dir}")
        spec = load_bench_file(a.bench)
        bench = Bench(open_gauge(spec), open_instrument(spec["supply"]), open_instrument(spec["load"]))
        run = StorageRun(bench, cfg, run_dir)
        expect, chem = BOARD1, BOARD1_CHEM
    run.spread_mv = a.spread_mv
    charge = Charge(f"S1 charge to {a.cell_mv / 1000:.2f} V per cell", i_ma=a.ma, v_mv=4 * a.cell_mv,
                    taper_ma=a.taper_ma, max_s=a.max_h * 3600, until_mah=a.max_mah)
    plan = [
        Setup("S0 checks and supply setup", expect, chem, a.start_spread_mv, a.ovp_v, a.ocp_a),
        charge,
        End("S2 safe state: FETs off, supply at the cell sum", fets_off=True),
        RestRead(f"S3 {a.rest_min:.0f} min rest, FETs off", a.rest_min * 60),
    ]
    if a.finish:
        run.report.setdefault("finish", []).append({"before": run.state["state"], "reason": run.state["reason"]})
        run.state.update(step=0, step_t0=None, state="new")
        plan = [End("S2 safe state: FETs off, supply at the cell sum (finish)", fets_off=True), plan[-1]]
    state = run.execute(plan)
    if (run_dir / "log.csv").exists():
        run.report["energy"] = energy_in(run_dir / "log.csv", charge.name)
        chg = (run.report.get("charges") or [{}])[-1]
        if chg.get("mah", 0) >= a.max_mah:
            run.report.setdefault("warnings", []).append(f"charge ended at the {a.max_mah:.0f} mAh limit")
    write_json(run_dir / "summary.json", run.report)
    print(json.dumps(run.report, indent=1, default=str))
    print(f"{state}: {run.state['reason']}".rstrip(": "))
    return 0 if state == "done" else 2


if __name__ == "__main__":
    sys.exit(main())
