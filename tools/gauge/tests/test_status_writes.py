"""A watcher holding status.json open must never stop the run (board 1, 2026-12-20 17:22)."""
import json
import os
import threading
import time

import pytest

from monolith_gauge import runner
from monolith_gauge.runner import write_json


def test_replace_waits_for_a_reader_that_blocks_it(tmp_path):
    path = tmp_path / "status.json"
    write_json(path, {"n": 1})
    f = open(path)                                # an ordinary reader: blocks the replace on Windows
    threading.Timer(0.3, f.close).start()
    write_json(path, {"n": 2})
    assert json.loads(path.read_text())["n"] == 2


def test_replace_gives_up_after_its_tries(tmp_path, monkeypatch):
    def deny(a, b):
        raise PermissionError(5, "Access is denied")
    monkeypatch.setattr(runner.os, "replace", deny)
    monkeypatch.setattr(runner.time, "sleep", lambda s: None)
    with pytest.raises(PermissionError):
        write_json(tmp_path / "x.json", {}, tries=3)


def test_a_failing_status_write_does_not_stop_a_discharge(ready, monkeypatch):
    sim, g, run = ready
    real = runner.write_json

    def flaky(path, data, tries=40):
        if path.name == "status.json":
            raise PermissionError(5, "Access is denied")
        return real(path, data, tries)
    monkeypatch.setattr(runner, "write_json", flaky)
    g.set_mfg("FET_EN", True)
    assert run.execute([runner.Discharge("B3 test discharge", 650, stop_after_s=120)]) == "done"
    assert run.heartbeat_failures > 0


def test_a_failing_state_write_does_not_stop_the_run(ready, monkeypatch):
    sim, g, run = ready
    monkeypatch.setattr(runner, "write_json", lambda *a, **k: (_ for _ in ()).throw(PermissionError(5, "denied")))
    g.set_mfg("FET_EN", True)
    assert run.execute([runner.Rest("short rest", 60)]) == "done"
