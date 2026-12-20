import json
import time

import pytest

from monolith_gauge import watchdog
from monolith_gauge.instruments import DL3000, UDP6900, InstrumentError


class FakeVisa:
    """Records writes and answers queries from a table, like a VISA session."""

    def __init__(self, answers):
        self.answers, self.sent = answers, []
        self.timeout = self.read_termination = self.write_termination = None

    def write(self, cmd):
        self.sent.append(cmd)

    def query(self, cmd):
        self.sent.append(cmd)
        return self.answers[cmd]

    def close(self):
        self.sent.append("<closed>")


def test_udp6900_commands_follow_the_manual():
    v = FakeVisa({":SOUR:VOLT:PROT?": "17.200", ":SOUR:CURR:PROT?": "3.500", ":SOUR:VOLT:PROT:STAT?": "1",
                  ":SOUR:CURR:PROT:STAT?": "ON", ":MEAS:ALL?": "16.8003,3.1749,53.338", ":OUTP?": "0",
                  "*IDN?": "Uni-Trend, UDP6942B,0000000000000,1.00.0905"})
    s = UDP6900(v)
    s.protect(17.2, 3.5)
    s.set(16.8, 3.175)
    s.output(True)
    assert s.measure() == (16.8003, 3.1749)
    assert s.is_on() is False and "UDP6942B" in s.idn()
    s.output(False)
    assert v.sent[0] == ":SYST:REM"
    for cmd in (":SOUR:VOLT:PROT 17.200", ":SOUR:VOLT:PROT:STAT ON", ":SOUR:CURR:PROT 3.500",
                ":SOUR:CURR:PROT:STAT ON", ":SOUR:VOLT 16.8000", ":SOUR:CURR 3.1750", ":OUTP ON", ":OUTP OFF"):
        assert cmd in v.sent
    assert v.sent.index(":SOUR:VOLT:PROT 17.200") < v.sent.index(":OUTP ON")


def test_udp6900_refuses_if_protection_does_not_read_back():
    v = FakeVisa({":SOUR:VOLT:PROT?": "62.000", ":SOUR:CURR:PROT?": "3.500", ":SOUR:VOLT:PROT:STAT?": "1",
                  ":SOUR:CURR:PROT:STAT?": "1"})
    with pytest.raises(InstrumentError, match="did not read back"):
        UDP6900(v).protect(17.2, 3.5)


def test_dl3000_commands_follow_the_programming_guide():
    v = FakeVisa({":SOUR:CURR:VON?": "9.800", ":SOUR:FUNC?": "CC", ":MEAS:VOLT?": "14.212", ":MEAS:CURR?": "0.6501",
                  ":SOUR:INP:STAT?": "1"})
    d = DL3000(v)
    d.setup(9.8, 2.5)
    d.set_current(0.65)
    d.input(True)
    assert d.measure() == (14.212, 0.6501) and d.is_on()
    assert v.sent[0] == ":SOUR:INP:STAT OFF"                 # input off before anything is changed
    for cmd in (":SOUR:FUNC CURR", ":SOUR:CURR:RANG 4", ":SOUR:CURR:VON 9.800", ":SOUR:CURR:LEV:IMM 0.6500",
                ":SOUR:INP:STAT ON"):
        assert cmd in v.sent


def test_dl3000_refuses_a_wrong_mode_or_von():
    with pytest.raises(InstrumentError, match="Von"):
        DL3000(FakeVisa({":SOUR:CURR:VON?": "1.000", ":SOUR:FUNC?": "CC"})).setup(9.8, 2.5)
    with pytest.raises(InstrumentError, match="constant-current"):
        DL3000(FakeVisa({":SOUR:CURR:VON?": "9.800", ":SOUR:FUNC?": "CV"})).setup(9.8, 2.5)


# ---------------------------------------------------------------- watchdog

class Dev:
    def __init__(self, log, name, volts=14.0):
        self.log, self.name, self.volts = log, name, volts

    def output(self, on):
        self.log.append((self.name, on))

    input = output

    def set(self, v, a):
        self.log.append((self.name, "set", v, a))

    def setpoint(self):
        return (16.8, 3.175)

    def protect(self, ovp, ocp):
        self.log.append((self.name, "protect", ovp, ocp))

    def measure(self):
        return (self.volts, 0.0)

    def close(self):
        pass


def test_stale_only_when_running_and_quiet():
    now = time.time()
    assert watchdog.is_stale({"state": "running", "wall": now - 300}, now)
    assert not watchdog.is_stale({"state": "running", "wall": now - 30}, now)
    assert not watchdog.is_stale({"state": "paused", "wall": now - 9999}, now)
    assert not watchdog.is_stale({}, now)


def test_watchdog_ends_the_runner_then_load_off_and_supply_to_a_trickle(tmp_path):
    """Never supply off (the UDP6942B would sink 280 mA): limit down first, then the voltage."""
    log, killed = [], []
    status = {"pid": 4242, "cells_mv": [4100, 4100, 4100, 4100], "current_ma": 3100}   # charging
    did = watchdog.act(status, lambda: Dev(log, "supply", 16.75), lambda: Dev(log, "load"),
                       kill=killed.append, pause=lambda s: None)
    assert killed == [4242]
    assert log == [("load", False), ("supply", "set", 16.8, 0.1), ("supply", "set", 16.6, 0.1),
                   ("supply", True), ("supply", "protect", 17.2, 0.2)]
    assert did[:2] == ["ended runner pid 4242", "load off"] and "16.600 V / 100 mA" in did[2]
    assert ("supply", False) not in log


def test_watchdog_sets_the_supply_above_a_pack_that_will_climb():
    assert watchdog.supply_target({"cells_mv": [3300] * 4, "current_ma": -650}, 13.05) == 13.6
    assert watchdog.supply_target({"cells_mv": [4200] * 4, "current_ma": 0}, 16.9) == 16.8
    assert watchdog.supply_target({}, 0.0) is None


def test_watchdog_reports_an_instrument_it_could_not_reach():
    def broken():
        raise IOError("no such device")
    log = []
    did = watchdog.act({}, broken, lambda: Dev(log, "load"), pause=lambda s: None)
    assert log == [("load", False)] and any("supply NOT made safe" in d for d in did)


def test_watch_once_trips_on_a_stale_run_and_leaves_a_fresh_one(tmp_path):
    log = []
    args = (lambda: Dev(log, "supply"), lambda: Dev(log, "load"))
    (tmp_path / "status.json").write_text(json.dumps({"state": "running", "wall": time.time()}))
    watchdog.watch(tmp_path, *args, once=True)
    assert log == [] and watchdog.is_alive(tmp_path)
    (tmp_path / "status.json").write_text(json.dumps({"state": "running", "wall": time.time() - 500,
                                                       "cells_mv": [3450] * 4, "current_ma": 1}))
    watchdog.watch(tmp_path, *args, once=True)
    assert log[0] == ("load", False) and ("supply", "set", 14.4, 0.1) in log and ("supply", False) not in log
    assert json.loads((tmp_path / "status.json").read_text())["state"] == "aborted"
