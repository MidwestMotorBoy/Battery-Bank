"""A second process that switches the instruments off if the runner goes quiet.

The runner writes status.json on every sample. If that file says "running" but has
not changed for `stale_s`, the runner has hung or the PC is in trouble: the watchdog
ends the runner process (it holds the instrument sessions), opens the instruments
itself and turns the load input and the supply output off.

It writes watchdog.json every pass; a live run refuses to start without a fresh one.
The supply's own OVP/OCP, the load's Von and the gauge's protections stay as the
backstops for a PC that has died completely.
"""
from __future__ import annotations

import json
import os
import signal
import time
from pathlib import Path


def is_stale(status: dict, now: float, stale_s: float = 120.0) -> bool:
    return status.get("state") == "running" and now - status.get("wall", 0) > stale_s


def kill_process(pid: int) -> None:
    try:
        os.kill(pid, signal.SIGTERM)
    except (OSError, ProcessLookupError):
        pass


def act(status: dict, open_supply, open_load, kill=kill_process, pause=time.sleep) -> list[str]:
    """Stop the runner and switch both instruments off. Returns what happened."""
    did = []
    if status.get("pid"):
        kill(status["pid"])
        did.append(f"ended runner pid {status['pid']}")
        pause(2.0)
    for name, opener, off in (("load", open_load, lambda d: d.input(False)),
                              ("supply", open_supply, lambda d: d.output(False))):
        for attempt in range(3):
            try:
                dev = opener()
                off(dev)
                dev.close()
                did.append(f"{name} off")
                break
            except Exception as e:  # noqa: BLE001 - keep going whatever happens
                if attempt == 2:
                    did.append(f"{name} NOT switched off: {e}")
                pause(1.0)
    return did


def beat(run_dir: Path, **extra) -> None:
    tmp = run_dir / "watchdog.json.tmp"
    tmp.write_text(json.dumps({"wall": time.time(), "pid": os.getpid(), **extra}))
    os.replace(tmp, run_dir / "watchdog.json")


def is_alive(run_dir: Path, max_age_s: float = 60.0) -> bool:
    try:
        return time.time() - json.loads((run_dir / "watchdog.json").read_text())["wall"] < max_age_s
    except (OSError, ValueError, KeyError):
        return False


def watch(run_dir: Path | str, open_supply, open_load, stale_s: float = 120.0, period_s: float = 10.0,
          once: bool = False) -> None:
    run_dir = Path(run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    while True:
        try:
            status = json.loads((run_dir / "status.json").read_text())
        except (OSError, ValueError):
            status = {}
        if is_stale(status, time.time(), stale_s):
            did = act(status, open_supply, open_load)
            status.update(state="aborted", reason="watchdog: runner went quiet | " + "; ".join(did))
            (run_dir / "status.json").write_text(json.dumps(status, indent=1))
            beat(run_dir, tripped=did)
            print("WATCHDOG TRIPPED:", "; ".join(did))
        else:
            beat(run_dir)
        if once:
            return
        time.sleep(period_s)
