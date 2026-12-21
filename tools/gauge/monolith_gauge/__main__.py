"""Command line: python -m monolith_gauge <command>. See tools/gauge/README.md."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml

from . import calibrate, config as cfgmod, gpcchem, watchdog
from .bq40z50 import Gauge
from .instruments import open_instrument
from .runner import Bench, Run, pack1_plan, rehearsal_plan

HERE = Path(__file__).resolve().parent.parent
DEFAULT_BENCH = HERE / "config" / "bench.yaml"


def load_bench_file(path) -> dict:
    path = Path(path)
    if not path.exists():
        sys.exit(f"{path} not found: copy config/bench.example.yaml to it and fill in the instrument addresses")
    return yaml.safe_load(path.read_text())


NRST_REMINDER = ("EV2400 has no GPIO here: hold the CC2340 in reset by hand (J301/J302 Tag-Connect "
                 "socket pin 3 NRST to pin 5 GND) so it stays off the bus, and close BQStudio.")


def open_gauge(spec: dict) -> Gauge:
    spec = dict(spec.get("gauge") or {})
    kind = spec.get("transport", "cp2112")
    if kind == "ev2400":
        from .transport import EV2400
        return Gauge(EV2400(board=spec.get("board"), python32=spec.get("python32"), dll=spec.get("dll")))
    if kind != "cp2112":
        sys.exit(f"gauge.transport {kind!r}: use cp2112 or ev2400")
    from .transport import CP2112
    t = CP2112(serial=spec.get("serial"))
    hold_low = [spec[k] for k in ("nrst_gpio", "chg_inh_gpio") if spec.get(k) is not None]
    if hold_low:   # J302: MCU held in reset so it stays off the bus, NRST before CHG_INH
        mask = 0
        for pin in hold_low:
            mask |= 1 << pin
            t.gpio_set(0, 1 << pin)
            t.gpio_config(mask)
    return Gauge(t)


def cmd_probe(a):
    spec = load_bench_file(a.bench)
    if (spec.get("gauge") or {}).get("transport") == "ev2400":
        print("REMINDER: " + NRST_REMINDER)
    for name in ("supply", "load"):
        if not spec.get(name):
            print(f"{name}: not in the bench file, skipped")
            continue
        try:
            dev = open_instrument(spec[name])
            print(f"{name}: {dev.idn()}  output/input on: {dev.is_on()}  reads {dev.measure()}")
            dev.close()
        except Exception as e:  # noqa: BLE001
            print(f"{name}: FAILED ({e})")
    try:
        g = open_gauge(spec)
        print(f"gauge: device {g.device_type():#06x}, firmware {g.firmware_version().hex()}, "
              f"ChemID {g.chem_id():#06x}, {g.security()}")
        s = g.sample()
        print(f"  pack {s.pack_mv} mV, {s.current_ma} mA, cells {s.cells_mv} mV, "
              f"TS {[round(t, 1) for t in s.temps_c]} degC, RSOC {s.rsoc} %")
        print(f"  ManufacturingStatus: {g.mfg_status().set_names()}")
        print(f"  OperationStatus:     {s.operation.set_names()}")
        print(f"  SafetyStatus {s.safety_status:#010x}  PFStatus {s.pf_status:#010x}  "
              f"Update Status {g.df_get('Update Status'):#04x}")
    except Exception as e:  # noqa: BLE001
        print(f"gauge: FAILED ({e})")


def cmd_dfcheck(a):
    """On a factory-fresh gauge every value should equal the TRM default: that proves the map."""
    g = open_gauge(load_bench_file(a.bench))
    image = g.df_dump(0x4000, 0x4A92)
    differ = 0
    for p in g.df:
        if p.is_string or p.default is None:
            continue
        got = p.decode(image[p.address - 0x4000:])
        same = abs(got - p.default) <= 1e-4 * abs(p.default) if p.type == "F4" else got == p.default
        if not same:
            differ += 1
            print(f"  {p.address:#06x} {p.path}: {p.show(got)} (TRM default {p.show(p.default)})")
    print(f"{differ} of {len(g.df.params)} parameters differ from the TRM defaults")
    if a.save:
        Path(a.save).write_bytes(image)
        print(f"image 0x4000..0x4A91 saved to {a.save}")


def cmd_config(a):
    cfg = cfgmod.Config(a.file)
    items = cfg.items(a.profile, initial=a.initial)
    g = open_gauge(load_bench_file(a.bench))
    if a.action == "diff":
        print(cfgmod.format_diff(cfgmod.diff(g, items)))
        return
    if a.action == "apply":
        if g.unseal() == "sealed":
            sys.exit("gauge is sealed")
        changed = cfgmod.apply(g, items)
        print("written:\n" + cfgmod.format_diff(changed))
        g.reset()
    left = cfgmod.diff(g, items)
    print("verify: " + cfgmod.format_diff(left))
    sys.exit(1 if left else 0)


def cmd_cal(a):
    g = open_gauge(load_bench_file(a.bench))
    if g.unseal() == "sealed":
        sys.exit("gauge is sealed")
    try:
        if a.what == "voltage":
            res = calibrate.voltage(g, a.cells, pack_mv=a.pack)
        elif a.what == "offset":
            res = calibrate.cc_offset(g)
        elif a.what == "board-offset":
            res = calibrate.board_offset(g)
        elif a.what == "current":
            res = calibrate.current(g, a.ma)
        else:
            res = calibrate.temperature(g, a.ref)
    except calibrate.CalError as e:
        sys.exit(f"calibration stopped: {e}")
    print(json.dumps(res, indent=1))


def cmd_run(a):
    cfg = cfgmod.Config(a.file)
    run_dir = Path(a.run_dir)
    if a.sim:
        from .sim import SimBench, prepare
        sim = SimBench()
        g = prepare(sim, cfg)
        hooks = {"chemid": lambda r: sim.gauge.program_chemistry(0x3142), "golden": lambda r: None}
        run = Run(Bench(g, sim.supply, sim.load), cfg, run_dir, clock=sim.clock, hooks=hooks)
        print("SIMULATED bench: no hardware is touched")
    else:
        if not a.no_watchdog and not watchdog.is_alive(run_dir):
            sys.exit(f"no live watchdog for {run_dir}. Start it first in a second window:\n"
                     f"  python -m monolith_gauge watchdog --run-dir {run_dir}")
        spec = load_bench_file(a.bench)
        bench = Bench(open_gauge(spec), open_instrument(spec["supply"]), open_instrument(spec["load"]))
        run = Run(bench, cfg, run_dir, confirmed=a.confirm or ())
    if a.rehearsal:
        if (run_dir / "state.json").exists() and not (run_dir / "rehearsal.flag").exists():
            sys.exit(f"{run_dir} holds a real run: give the rehearsal its own --run-dir")
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / "rehearsal.flag").write_text("run --rehearsal\n")
        plan = rehearsal_plan(cfg)
    else:
        if (run_dir / "rehearsal.flag").exists():
            sys.exit(f"{run_dir} is a rehearsal's run dir: give the real run its own --run-dir")
        plan = pack1_plan(cfg, check_cycle=a.check_cycle)
    state = run.execute(plan)
    sys.exit(0 if state in ("done", "paused") else 2)


def cmd_status(a):
    print((Path(a.run_dir) / "status.json").read_text())


def cmd_watchdog(a):
    spec = load_bench_file(a.bench)
    watchdog.watch(a.run_dir, lambda: open_instrument(spec["supply"]), lambda: open_instrument(spec["load"]),
                   stale_s=a.stale)


def cmd_off(a):
    """Load off; supply to a 0.1 A trickle above the pack (never off: it would sink). The pack
    voltage comes from the run's last heartbeat if --run-dir is given, else the supply's meter."""
    spec = load_bench_file(a.bench)
    status = {}
    if a.run_dir:
        try:
            status = json.loads((Path(a.run_dir) / "status.json").read_text())
            status.pop("pid", None)
        except (OSError, ValueError):
            pass
    print("; ".join(watchdog.act(status, lambda: open_instrument(spec["supply"]),
                                 lambda: open_instrument(spec["load"]))))


def cmd_gpcchem(a):
    print(json.dumps(gpcchem.pack(a.log, a.out, fill_gaps=a.fill, min_rest_in_file_min=a.min_rest_min,
                                  min_rest_since_charge_h=a.min_rest_since_charge_h,
                                  cut_pauses=a.cut_pauses, name=a.name), indent=1))


def cmd_restart_rest(a):
    """Before a resume: the rest the run stopped in starts again with `minutes` of fresh logging."""
    import shutil
    from datetime import datetime
    run_dir = Path(a.run_dir)
    path = run_dir / "state.json"
    state = json.loads(path.read_text())
    plan = pack1_plan(cfgmod.Config(a.file))
    step = plan[state["step"]]
    if state["state"] == "running":
        sys.exit("the run is marked running: stop it first")
    if type(step).__name__ != "Rest":
        sys.exit(f"step {state['step']} ({step.name}) is not a rest")
    backup = run_dir / f"state.json.bak-{datetime.now():%Y%m%d-%H%M%S}"
    shutil.copy2(path, backup)
    state.update(step_t0=None, fresh_rest_s=a.minutes * 60)
    path.write_text(json.dumps(state, indent=1))
    print(f"{step.name}: restarts with {a.minutes:g} min of fresh rest at the next resume; old state in {backup.name}")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="monolith_gauge", description=__doc__)
    ap.add_argument("--bench", default=DEFAULT_BENCH, help="bench description (instrument addresses)")
    ap.add_argument("--file", default=None, help="gauge config YAML (default config/monolith-p0.yaml)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("probe", help="talk to the supply, the load and the gauge; change nothing").set_defaults(fn=cmd_probe)
    p = sub.add_parser("dfcheck", help="compare the gauge's data flash with the TRM defaults")
    p.add_argument("--save", help="also save the raw image to this file")
    p.set_defaults(fn=cmd_dfcheck)
    p = sub.add_parser("config", help="compare, write or verify the data flash")
    p.add_argument("action", choices=["diff", "apply", "verify"])
    p.add_argument("--profile", default="production")
    p.add_argument("--initial", action="store_true", help="include starting Qmax (fresh gauge only)")
    p.set_defaults(fn=cmd_config)
    p = sub.add_parser("cal", help="calibrate")
    p.add_argument("what", choices=["voltage", "offset", "board-offset", "current", "temp"])
    p.add_argument("--cells", type=float, nargs=4, metavar="MV", help="reference cell voltages, cell 1 first")
    p.add_argument("--pack", type=float, help="reference PACK+ voltage in mV")
    p.add_argument("--ma", type=float, help="reference current in mA, negative for discharge")
    p.add_argument("--ref", type=float, help="reference temperature in degC")
    p.set_defaults(fn=cmd_cal)
    p = sub.add_parser("run", help="run or resume the pack 1 flow")
    p.add_argument("--run-dir", required=True)
    p.add_argument("--sim", action="store_true", help="simulated bench, virtual clock")
    p.add_argument("--check-cycle", action="store_true", help="add the optional second learning cycle")
    p.add_argument("--rehearsal", action="store_true",
                   help="minutes-long charge/rest/discharge/rest with the real code, then the safe end state")
    p.add_argument("--confirm", action="append", help="a manual step is done: chemid, golden")
    p.add_argument("--no-watchdog", action="store_true")
    p.set_defaults(fn=cmd_run)
    p = sub.add_parser("status", help="print the run's last heartbeat")
    p.add_argument("--run-dir", required=True)
    p.set_defaults(fn=cmd_status)
    p = sub.add_parser("watchdog", help="switch everything off if the runner goes quiet")
    p.add_argument("--run-dir", required=True)
    p.add_argument("--stale", type=float, default=60.0)
    p.set_defaults(fn=cmd_watchdog)
    p = sub.add_parser("off", help="load off and the supply down to a 0.1 A trickle above the pack, now")
    p.add_argument("--run-dir")
    p.set_defaults(fn=cmd_off)
    p = sub.add_parser("gpcchem", help="pack a run log for TI's GPCCHEM tool")
    p.add_argument("--log", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--fill", action="store_true", help="fill a gap in the rest with a straight line (listed in a side file)")
    p.add_argument("--min-rest-min", type=float, default=25)
    p.add_argument("--min-rest-since-charge-h", type=float, default=2.0)
    p.add_argument("--cut-pauses", action="store_true",
                   help="cut a pause (load off) out of the discharge and close the time axis (listed in a side file)")
    p.add_argument("--name", default="monolith-p0-gpcchem")
    p.set_defaults(fn=cmd_gpcchem)
    p = sub.add_parser("restart-rest", help="before a resume: restart the rest the run stopped in, for --minutes")
    p.add_argument("--run-dir", required=True)
    p.add_argument("--minutes", type=float, required=True)
    p.set_defaults(fn=cmd_restart_rest)

    a = ap.parse_args(argv)
    if a.cmd == "cal" and ((a.what == "voltage" and not a.cells) or (a.what == "current" and a.ma is None)
                           or (a.what == "temp" and a.ref is None)):
        ap.error("voltage needs --cells, current needs --ma, temp needs --ref")
    a.fn(a)


if __name__ == "__main__":
    main()
