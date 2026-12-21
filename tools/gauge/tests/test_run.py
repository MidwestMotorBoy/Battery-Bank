"""The whole pack 1 flow and every interlock, against the simulated bench."""
import csv
import json
import zipfile

import pytest

from monolith_gauge import config as cfgmod, gpcchem
from monolith_gauge.runner import (Bench, Charge, Discharge, End, Preflight, Rest, Run, WaitUser, pack1_plan,
                                   rehearsal_plan)
from monolith_gauge.sim import SimBench, prepare

from conftest import make_gauge

HOOKS = lambda sim: {"chemid": lambda r: sim.gauge.program_chemistry(0x3142), "golden": lambda r: None}  # noqa: E731


def rows(run):
    with open(run.dir / "log.csv", newline="") as f:
        return list(csv.DictReader(f))


def off(sim):
    """The safe state: load off, supply ON at the cell sum with a 0.1 A limit, gauge FETs open,
    and nothing flowing (in particular the supply is not sinking from the pack)."""
    sim.advance(5)
    sum_v = sum(sim.cell_mv()) / 1000
    return (not sim.load.is_on() and sim.supply.is_on() and sim.supply._i == pytest.approx(0.1)
            and abs(sim.supply._v - sum_v) < 0.3 and not sim.gauge.chg_on and not sim.gauge.dsg_on
            and abs(sim.i_batt) < 0.002)


def holding(sim):
    """The hold: FETs on, load off, supply ON above the pack with a 1 mA limit."""
    return (not sim.load.is_on() and sim.supply.is_on() and sim.supply._i == pytest.approx(0.001)
            and sim.supply._v > sum(sim.cell_mv()) / 1000 and sim.gauge.chg_on and sim.gauge.dsg_on)


@pytest.fixture(scope="module")
def full(tmp_path_factory):
    cfg = cfgmod.Config()
    sim = SimBench()
    g = prepare(sim, cfg)
    run = Run(Bench(g, sim.supply, sim.load), cfg, tmp_path_factory.mktemp("full"), clock=sim.clock,
              hooks=HOOKS(sim), say=lambda *_: None)
    state = run.execute(pack1_plan(cfg, check_cycle=True))
    return sim, g, run, state


def test_full_run_completes_and_learns(full):
    sim, g, run, state = full
    assert state == "done", run.state["reason"]
    assert run.report["update_status"] == ["0x04", "0x05", "0x06", "0x0e"]
    true_cap = sum(c.capacity_mah for c in sim.cells) / 4
    assert g.df_get("Qmax Pack") == pytest.approx(true_cap, rel=0.015)
    assert g.df_get("Qmax Pack") != 6500                       # the learned value survived the last apply
    assert holding(sim) and not run.fets_opened
    assert 40 * 3600 < sim.t < 60 * 3600                       # about two days with the check cycle


def test_full_run_stays_inside_the_cell_limits(full):
    sim, g, run, _ = full
    log = rows(run)
    cells = [int(r[f"cell{i}_mv"]) for r in log for i in range(1, 5)]
    assert max(cells) <= 4210
    assert min(cells) >= 2450
    assert max(float(r["supply_v"]) for r in log) <= 16.95
    full_rows = [r for r in log if r["step"] == "B2 rest after charge"]
    assert 16700 <= int(full_rows[-1]["pack_mv"]) <= 16810       # rested full pack


def test_full_run_ends_on_production_values_at_storage_level(full):
    sim, g, run, _ = full
    assert cfgmod.diff(g, run.cfg.items("production")) == []
    assert g.df_get("Term Voltage") == 12000 and g.df_get("Protections / CUV / Threshold") == 2800
    assert 0.35 < sim.soc() < 0.60
    assert json.loads((run.dir / "summary.json").read_text())["final"]["update_status"] == "0x0e"


def test_gpcchem_zip_is_what_ti_asks_for(full):
    sim, g, run, _ = full
    info = run.report["gpcchem"]
    assert info["problems"] == []
    assert info["rest_after_h"] >= 4.9 and 9 < info["discharge_h"] < 11
    assert -660 <= info["mean_discharge_ma"] <= -640
    with zipfile.ZipFile(info["zip"]) as z:
        assert sorted(z.namelist()) == ["config.txt", "roomtemp_rel_dis_rel.csv"]
        conf = z.read("config.txt").decode()
        data = z.read("roomtemp_rel_dis_rel.csv").decode().splitlines()
    assert "ProcessingType=2" in conf and "NumCellSeries=4" in conf
    first, last = data[0].split(","), data[-1].split(",")
    assert float(first[0]) == 0 and len(first) == 4
    assert 16000 < int(first[1]) < 16900 and float(last[0]) > 16 * 3600
    assert len("\n".join(data)) < gpcchem.MAX_BYTES
    assert 5 <= info["sample_s"][0] and info["sample_s"][1] <= 100


def test_gpcchem_current_is_the_loads_not_the_gauges(full):
    """Board 1's gauge read a 500 mA discharge ~2 % low: TI gets the load's meter, 0 in rests."""
    sim, g, run, _ = full
    chem = [r for r in rows(run) if r["tag"] == "chem"]
    with zipfile.ZipFile(run.report["gpcchem"]["zip"]) as z:
        data = [l.split(",") for l in z.read("roomtemp_rel_dis_rel.csv").decode().splitlines()]
    t0 = float(chem[0]["t"])
    by_t = {round(float(r["t"]) - t0, 1): r for r in chem}
    for t, mv, ma, c in data:
        r = by_t[float(t)]
        if r["mode"] == "discharge":
            assert int(ma) == -round(float(r["load_a"]) * 1000)
        else:
            assert int(ma) == 0
        assert int(mv) == int(r["pack_mv"])


# ---------------------------------------------------------------- pauses and resume

def test_pauses_for_the_chemid_and_resumes(sim, cfg, tmp_path):
    g = prepare(sim, cfg)
    bench = Bench(g, sim.supply, sim.load)
    plan = pack1_plan(cfg)
    run = Run(bench, cfg, tmp_path, clock=sim.clock, say=lambda *_: None)
    assert run.execute(plan) == "paused"
    assert "GPCCHEM" in run.state["reason"] and off(sim)          # unattended wait: FETs off
    at = run.state["step"]

    # confirmed, but nobody programmed the ID: a stop, not a learning cycle on the wrong chemistry
    run = Run(bench, cfg, tmp_path, clock=sim.clock, confirmed={"chemid"}, say=lambda *_: None)
    assert run.execute(plan) == "stopped" and "0x1210" in run.state["reason"]
    assert run.state["step"] == at

    sim.gauge.program_chemistry(0x3142)
    run = Run(bench, cfg, tmp_path, clock=sim.clock, confirmed={"chemid"}, say=lambda *_: None)
    assert run.execute(plan) == "paused"              # now at the golden image step
    assert run.state["step"] == len(plan) - 1
    assert run.report["update_status"][-1] == "0x06"


def test_a_rest_resumes_where_it_was(ready):
    sim, g, run = ready
    g.set_mfg("FET_EN", True)
    plan = [Rest("rest", 3600)]
    run.state.update(step=0, step_t0=sim.t - 3000)     # as if the script died 50 min into the hour
    t = sim.t
    assert run.execute(plan) == "done"
    assert 590 <= sim.t - t <= 640


# ---------------------------------------------------------------- interlocks

def charge_plan(cfg):
    return [Preflight("preflight"), Charge("charge", i_ma=3175, v_mv=16800, taper_ma=100)]


def test_preflight_refuses_wrong_data_flash(ready):
    sim, g, run = ready
    g.df_set("FET Options", 0x20)
    assert run.execute(charge_plan(run.cfg)) == "stopped"
    assert "FET Options" in run.state["reason"] and off(sim)


def test_preflight_catches_a_gauge_that_reads_the_current_wrong(ready):
    sim, g, run = ready
    g.df_set("CC Gain", g.df_get("CC Gain") * 0.5)           # the gauge now reads half the true current
    assert run.execute(charge_plan(run.cfg)) == "aborted"
    assert "supply reads" in run.state["reason"] and off(sim)
    assert max(abs(int(r["current_ma"])) for r in rows(run)) < 300    # never got past the 0.5 A proof


def test_preflight_proves_the_gauge_opens_its_fets(ready):
    sim, g, run = ready
    assert run.execute([Preflight("preflight")]) == "done"
    proof = run.report["preflight"]
    assert proof["cov_proof"] == "CHG FET opened" and proof["otd_proof"] == "DSG FET opened"
    assert abs(proof["charge_reads_ma"] - 500) < 30 and abs(proof["discharge_reads_ma"] + 500) < 30
    assert cfgmod.diff(g, run.cfg.items("training")) == []    # every threshold was put back
    op = g.operation_status()
    assert op["CHG"] and op["DSG"] and g.safety_status() == 0


def test_preflight_fails_if_overtemperature_would_not_open_the_fets(sim, cfg, tmp_path):
    """A gauge left on the default FET Options 0x20 flags OTD but keeps conducting."""
    g = prepare(sim, cfg)
    bad = cfgmod.Config()
    bad.raw["production"]["Settings / Configuration / FET Options"] = 0x20
    g.df_set("FET Options", 0x20)
    run = Run(Bench(g, sim.supply, sim.load), bad, tmp_path, clock=sim.clock, say=lambda *_: None)
    assert run.execute([Preflight("preflight")]) == "stopped"
    assert "OTFET" in run.state["reason"]
    assert cfgmod.diff(g, bad.items("training")) == []         # thresholds restored even on failure


def test_preflight_sets_supply_and_load_backstops(ready):
    sim, g, run = ready
    assert run.execute([Preflight("preflight")]) == "done"
    assert (sim.supply.ovp, sim.supply.ocp) == (17.2, 3.5)
    assert sim.load._von == 9.8
    assert g.mfg_status()["FET_EN"]


def test_overtemperature_aborts_a_charge(ready):
    sim, g, run = ready
    sim.faults["heater_w"] = 6.0
    assert run.execute(charge_plan(run.cfg)) == "aborted"
    assert "temperature" in run.state["reason"] and off(sim)
    assert max(float(r["ts1_c"]) for r in rows(run)) < 45       # stopped before the gauge's own OTC


def test_dead_gauge_aborts_within_the_comm_limit(ready):
    sim, g, run = ready
    assert run.execute([Preflight("preflight")]) == "done"
    run.state.update(state="new", step=0)
    sim.supply.set(16.8, 3.175)

    class DieLater(Charge):
        def run(self, r):
            sim_t = sim.t
            orig = r.tick

            def tick(mode, i=0.0):
                if sim.t - sim_t > 600:
                    sim.faults["comms_dead"] = True
                return orig(mode, i)
            r.tick = tick
            super().run(r)

    t = sim.t
    assert run.execute([DieLater("charge")]) == "aborted"
    # The gauge is gone, so its FETs cannot be opened: the supply holds the pack at its cell sum.
    assert "not answering" in run.state["reason"] and "could not open the gauge FETs" in run.state["reason"]
    assert not sim.load.is_on() and sim.supply._i == pytest.approx(0.1) and sim.sink_mah < 1
    assert sim.t - t < 600 + 60 + 60


def test_stuck_supply_makes_the_runner_open_the_fets(ready):
    sim, g, run = ready
    assert run.execute([Preflight("preflight")]) == "done"
    run.state.update(state="new", step=0)
    sim.faults["heater_w"] = 6.0
    sim.faults["supply_stuck"] = True
    assert run.execute([Charge("charge")]) == "aborted"
    assert run.fets_opened and "supply did not take" in run.state["reason"]
    sim.advance(10)
    assert abs(sim.i_batt) < 0.001


def test_a_leading_cell_is_held_at_its_limit(ready):
    """The charge voltage is trimmed on the highest cell, not only on the pack sum."""
    sim, g, run = ready
    for c in sim.cells:
        c.soc = 0.90
    sim.cells[2].soc = 0.965
    assert run.execute(charge_plan(run.cfg)) == "done"
    log = rows(run)
    assert max(int(r["cell3_mv"]) for r in log) <= 4212
    assert int(log[-1]["pack_mv"]) < 16780 and holding(sim)


def test_cells_far_apart_abort(ready):
    sim, g, run = ready
    sim.cells[2].soc = 0.60                                  # the others are at 0.30
    assert run.execute(charge_plan(run.cfg)) == "aborted"
    assert "apart" in run.state["reason"] and off(sim)


def test_a_gauge_protection_trip_aborts(ready):
    sim, g, run = ready
    assert run.execute([Preflight("preflight")]) == "done"
    run.state.update(state="new", step=0)
    g.df_set("Protections / OCC1 / Threshold", 2000)         # the gauge will trip on the 3.175 A charge
    assert run.execute([Charge("charge")]) == "aborted"
    assert ("protection tripped" in run.state["reason"] or "CHG FET" in run.state["reason"]) and off(sim)


def test_gauge_and_supply_disagreeing_aborts(ready):
    sim, g, run = ready
    assert run.execute([Preflight("preflight")]) == "done"
    run.state.update(state="new", step=0)
    sim.faults["leak_ma"] = 600.0                            # current leaving the supply but not via the shunt
    assert run.execute([Charge("charge")]) == "aborted"
    assert "supply reads" in run.state["reason"] and off(sim)


def test_current_during_a_rest_aborts(ready):
    sim, g, run = ready
    assert run.execute([Preflight("preflight")]) == "done"
    run.state.update(state="new", step=0)
    sim.faults["load_stuck_on"] = True
    sim.load.set_current(0.5)
    sim.load.input(True)
    assert run.execute([Rest("rest", 3600)]) == "aborted"
    assert "during a rest" in run.state["reason"] and run.fets_opened


def test_discharge_stops_at_the_cell_floor_not_the_pack_average(ready):
    sim, g, run = ready
    for c in sim.cells:
        c.soc = 0.06
    sim.cells[0].soc = 0.03                                  # weak cell
    assert run.execute([Preflight("preflight"), Discharge("dsg", 1300, pack_min_mv=10000)]) == "done"
    last = rows(run)[-1]
    assert 2450 <= int(last["cell1_mv"]) <= 2500 and int(last["pack_mv"]) > 10000
    assert holding(sim)


def test_discharge_stops_on_charge_taken_out(ready):
    sim, g, run = ready
    run.p["discharge_max_mah"] = 500
    assert run.execute([Preflight("preflight"), Discharge("dsg", 1300)]) == "aborted"
    assert "still not empty" in run.state["reason"] and off(sim)


def test_fast_temperature_rise_aborts_long_before_the_limit(ready):
    sim, g, run = ready
    assert run.execute([Preflight("preflight")]) == "done"
    run.state.update(state="new", step=0)
    sim.faults["heater_w"] = 15.0                            # about 3.6 K per minute
    assert run.execute([Charge("charge")]) == "aborted"
    assert "rising" in run.state["reason"] and off(sim)
    assert sim.temp_c < 32


def test_load_von_backstop_if_the_pc_dies(ready):
    """Nobody is sampling: the load's own Von must end the discharge."""
    sim, g, run = ready
    assert run.execute([Preflight("preflight")]) == "done"
    for c in sim.cells:
        c.soc = 0.05
    sim.load.set_current(1.3)
    sim.load.input(True)
    sim.advance(3 * 3600)
    assert not sim.load.is_on()
    assert min(sim.cell_mv()) > 2400 and not sim.gauge.shutdown


def test_unexpected_error_still_switches_everything_off(ready):
    sim, g, run = ready

    class Boom(Charge):
        def run(self, r):
            r.supply.set(16.0, 1.0)
            r.supply.output(True)
            raise ZeroDivisionError("bug")

    with pytest.raises(ZeroDivisionError):
        run.execute([Preflight("preflight"), Boom("boom")])
    assert run.state["state"] == "aborted" and off(sim)


def test_wait_user_without_confirmation_pauses(ready):
    sim, g, run = ready
    assert run.execute([WaitUser("ask", "k", "please do the thing")]) == "paused"
    assert run.state["reason"] == "please do the thing"


# ---------------------------------------------------------------- the supply never sinks

def test_the_whole_run_never_lets_the_supply_sink(full):
    """The UDP6942B sinks ~280 mA when off, below the pack or at 0 A. Not one mAh of that."""
    sim = full[0]
    assert sim.sink_mah == 0.0 and sim.max_sink_ma == 0.0


def test_the_sim_does_sink_like_the_real_supply(sim):
    """So the test above means something: the sim reproduces what board 1 showed."""
    make_gauge(sim).set_mfg("FET_EN", True)
    sim.supply.output(False)
    sim.advance(10)
    assert sim.max_sink_ma == pytest.approx(280, abs=5)
    sim.max_sink_ma = 0
    sim.supply.set(sum(sim.cell_mv()) / 1000 + 0.3, 0.0)
    sim.supply.output(True)
    sim.advance(10)
    assert sim.max_sink_ma == pytest.approx(146, abs=5)
    sim.max_sink_ma = 0
    sim.supply.set(sum(sim.cell_mv()) / 1000 + 0.3, 0.001)
    sim.advance(10)
    assert sim.max_sink_ma == 0 and 0 < sim.i_batt * 1000 <= 1.01


def test_rests_hold_the_supply_above_a_climbing_pack(ready):
    sim, g, run = ready
    assert run.execute([Preflight("preflight"), Discharge("dsg", 1300, pack_min_mv=10000),
                        Rest("rest", 3 * 3600)]) == "done"
    assert holding(sim) and sim.sink_mah == 0
    rest = [r for r in rows(run) if r["mode"] == "rest"]
    assert all(abs(int(r["current_ma"])) <= run.lim["rest_current_ma"] for r in rest[3:])


def test_hold_refuses_a_1_ma_limit_with_the_fets_open(ready):
    sim, g, run = ready
    assert run.execute([Preflight("preflight")]) == "done"
    g.set_mfg("FET_EN", False)
    with pytest.raises(Exception, match="refusing"):
        run.hold()
    assert off(sim)


def test_abort_leaves_the_supply_at_the_cell_sum_with_the_fets_open(ready):
    sim, g, run = ready
    sim.faults["heater_w"] = 15.0
    assert run.execute([Preflight("preflight"), Charge("charge")]) == "aborted"
    assert off(sim) and sim.supply.ocp == pytest.approx(run.p["safe_ocp_a"]) and sim.sink_mah == 0
    assert not g.mfg_status()["FET_EN"]


def test_a_stopped_run_resumes_and_closes_the_fets_the_safe_way(ready):
    sim, g, run = ready
    sim.faults["heater_w"] = 15.0
    assert run.execute([Preflight("preflight"), Charge("charge")]) == "aborted"
    sim.faults["heater_w"] = 0.0
    sim.advance(3600)                            # cooled down
    run.state.update(state="new", step=1)
    assert run.execute([Preflight("preflight"), Rest("rest", 300)]) == "done"
    assert holding(sim) and sim.sink_mah == 0


# ---------------------------------------------------------------- CUVC

def cuvc_on(sim):
    """Enabled Protections B back to the default 0x7F (the training profile has CUVC off)."""
    sim.gauge._poke(sim.gauge.map["Settings / Protection / Enabled Protections B"], 0x7F)


def test_training_profile_has_cuvc_off_so_a_charge_does_not_trip_it(ready):
    sim, g, run = ready
    for c in sim.cells:
        c.soc = 0.02
    assert g.df_get("Settings / Protection / Enabled Protections B") == 0x3F
    assert run.execute([Preflight("preflight"), Charge("charge", i_ma=2000, stop_after_s=300, max_s=900)]) == "done"
    assert not any(int(r["safety"], 16) for r in rows(run))


def test_cuvc_trips_on_charge_and_is_tolerated(ready):
    """Board 1: 2 A charge at ~3.45 V tripped CUVC (min cell - I x 658 mOhm < 2400 mV)."""
    sim, g, run = ready
    for c in sim.cells:
        c.soc = 0.02
    assert run.execute([Preflight("preflight")]) == "done"
    cuvc_on(sim)
    run.state.update(state="new", step=0)
    assert run.execute([Charge("charge", i_ma=2000, stop_after_s=300, max_s=900), Rest("rest", 300)]) == "done"
    assert any(int(r["safety"], 16) == 0x4000 for r in rows(run) if r["mode"] == "charge")


def test_cuvc_in_a_discharge_still_aborts(ready):
    """In a discharge CUVC is the real protection: never tolerated there."""
    sim, g, run = ready
    assert run.execute([Preflight("preflight")]) == "done"
    cuvc_on(sim)
    p = sim.gauge.map["Protections / CUVC / Threshold"]
    sim.gauge.df[p.address - 0x4000: p.address - 0x4000 + p.size] = p.encode(4400)   # trips at once
    run.state.update(state="new", step=0)
    assert run.execute([Discharge("dsg", 650)]) == "aborted"
    assert "0x00004000" in run.state["reason"] or "DSG FET still open" in run.state["reason"]
    assert off(sim)


# ---------------------------------------------------------------- rehearsal, LAN, EV2400

def test_rehearsal_runs_every_step_kind_and_ends_safe(sim, cfg, tmp_path):
    g = prepare(sim, cfg)
    run = Run(Bench(g, sim.supply, sim.load), cfg, tmp_path, clock=sim.clock, say=lambda *_: None)
    t0 = sim.t
    assert run.execute(rehearsal_plan(cfg)) == "done"
    assert off(sim) and sim.sink_mah == 0
    assert {r["mode"] for r in rows(run)} >= {"charge", "rest", "discharge"}
    assert sim.t - t0 < 30 * 60
    assert "cal_current" not in run.report


def test_no_current_calibration_in_the_real_plan(cfg):
    assert not [s for s in pack1_plan(cfg) if type(s).__name__ == "CalCurrent"]


def test_a_short_lan_drop_is_ridden_out(ready):
    sim, g, run = ready
    assert run.execute([Preflight("preflight")]) == "done"
    run.state.update(state="new", step=0)

    class DropLater(Discharge):
        def run(self, r):
            sim.faults["lan_drop_s"] = 20
            super().run(r)

    assert run.execute([DropLater("dsg", 650, stop_after_s=300)]) == "done"
    assert holding(sim)


def test_a_long_lan_drop_aborts(ready):
    sim, g, run = ready
    assert run.execute([Preflight("preflight")]) == "done"
    run.state.update(state="new", step=0)

    class DropLater(Rest):
        def run(self, r):
            sim.faults["lan_drop_s"] = 400
            super().run(r)

    assert run.execute([DropLater("rest", 600)]) == "aborted"
    assert "instrument not answering" in run.state["reason"]
    assert not sim.gauge.chg_on and not sim.gauge.dsg_on     # the gauge still answers: FETs opened


def test_a_short_ev2400_hang_in_a_rest_is_ridden_out(ready):
    sim, g, run = ready
    assert run.execute([Preflight("preflight")]) == "done"
    run.state.update(state="new", step=0)

    class HangLater(Rest):
        def run(self, r):
            sim.faults["gauge_hang_s"] = 6
            super().run(r)

    assert run.execute([HangLater("rest", 300)]) == "done"
    assert holding(sim)


# ---------------------------------------------------------------- learning-cycle rests end on the gauge's word

def learn(sim, cfg, tmp_path, after_charge_s, after_discharge_s):
    sim.gauge.ocv_after_charge_s, sim.gauge.ocv_after_discharge_s = after_charge_s, after_discharge_s
    g = prepare(sim, cfg)
    run = Run(Bench(g, sim.supply, sim.load), cfg, tmp_path, clock=sim.clock, hooks=HOOKS(sim), say=lambda *_: None)
    return run, run.execute(pack1_plan(cfg))


def rest_minutes(run, name):
    ts = [float(r["t"]) for r in rows(run) if r["step"] == name]
    return (max(ts) - min(ts)) / 60


def test_learning_rests_end_when_the_gauge_reports_early(sim, cfg, tmp_path):
    run, state = learn(sim, cfg, tmp_path, 2700, 2700)            # gauge relaxed after 45 min
    assert state == "done" and run.report["update_status"][-1] == "0x06"
    early = {e["step"]: e for e in run.report["rests_ended_early"]}
    assert set(early) == {"B9 rest after charge", "B11 rest after discharge"}
    assert early["B9 rest after charge"]["update_status"] == "0x05"
    assert early["B11 rest after discharge"]["update_status"] == "0x06"
    for e in early.values():
        assert e["gauging"]["REST"] and 45 <= e["rested_min"] <= 51       # first check after the reading
    assert rest_minutes(run, "B9 rest after charge") < 52
    assert rest_minutes(run, "B11 rest after discharge") < 52
    assert early["B11 rest after discharge"]["saved_min"] >= 250
    # the ChemID-stage rests (B2, B4) are TI's fixed times, never shortened
    assert rest_minutes(run, "B2 rest after charge") >= cfg.run["rest_after_charge_s"] / 60 - 1
    assert rest_minutes(run, "B4 rest after discharge") >= cfg.run["rest_after_discharge_s"] / 60 - 1


def test_learning_rests_never_end_before_the_minimum(sim, cfg, tmp_path):
    run, state = learn(sim, cfg, tmp_path, 600, 600)              # gauge ready after only 10 min
    assert state == "done"
    for e in run.report["rests_ended_early"]:
        assert 30 <= e["rested_min"] <= 31


def test_learning_rests_run_to_the_ceiling_when_the_gauge_is_late(sim, cfg, tmp_path):
    run, state = learn(sim, cfg, tmp_path, 8000, 19000)           # later than both ceilings
    assert state == "done" and run.report["update_status"][-1] == "0x06"
    assert not run.report.get("rests_ended_early")
    assert rest_minutes(run, "B9 rest after charge") >= cfg.run["rest_after_charge_s"] / 60 - 1
    assert rest_minutes(run, "B11 rest after discharge") >= cfg.run["rest_after_discharge_s"] / 60 - 1


def test_learning_rest_that_never_reports_stops_the_run(sim, cfg, tmp_path):
    run, state = learn(sim, cfg, tmp_path, 10 ** 7, 10 ** 7)      # the gauge never calls it relaxed
    assert state == "stopped" and "Update Status is 0x04" in run.state["reason"]
    assert not run.report.get("rests_ended_early")


def test_a_restarted_rest_runs_only_its_fresh_minutes(ready):
    sim, g, run = ready
    g.set_mfg("FET_EN", True)
    run.state.update(step=0, step_t0=None, state="aborted", fresh_rest_s=1800)
    t = sim.t
    assert run.execute([Rest("B2 rest after charge", 7500, tag="chem")]) == "done"
    assert 1790 <= sim.t - t <= 1850
    assert "fresh_rest_s" not in run.state and run.report["rests_restarted"][0]["fresh_s"] == 1800
    assert holding(sim)


def test_a_fresh_rest_flag_is_used_once(ready):
    sim, g, run = ready
    g.set_mfg("FET_EN", True)
    run.state.update(step=0, step_t0=None, fresh_rest_s=60)
    t = sim.t
    assert run.execute([Rest("first", 300), Rest("second", 300)]) == "done"
    assert 350 <= sim.t - t <= 400
