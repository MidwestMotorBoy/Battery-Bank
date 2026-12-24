"""A second process that switches the instruments off if the runner goes quiet.

The runner writes status.json on every sample. If that file says "running" but has
not changed for `stale_s`, the runner has hung or the PC is in trouble: the watchdog
ends the runner process (it holds the instrument sessions), opens the instruments
itself, turns the load input off and turns the supply down to a 0.1 A trickle.

It never switches the supply off: the UDP6942B sinks about 280 mA from the pack when its
output is off or set below the pack (board 1). It cannot reach the gauge (the EV2400 is
the runner's), so the FETs stay as they were; the supply is set where it cannot pull
current out of the pack and can push at most 0.1 A in:
  after a charge     the last cell sum (or the terminal voltage if lower) + 0.2 V
  otherwise          the higher of the two + 0.4 V (a pack climbs after a discharge)
never above 16.8 V, with OCP 0.2 A.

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


def is_stale(status: dict, now: float, stale_s: float = 60.0) -> bool:
    return status.get("state") == "running" and now - status.get("wall", 0) > stale_s


def kill_process(pid: int) -> None:
    try:
        os.kill(pid, signal.SIGTERM)
    except (OSError, ProcessLookupError):
        pass


V_MAX, TRICKLE_A, OCP_A, OVP_V = 16.8, 0.1, 0.2, 17.2


def supply_target(status: dict, measured_v: float) -> float | None:
    """Where to leave the supply. None: no sane voltage known, leave it as it is."""
    cells = status.get("cells_mv")
    cell_sum = sum(cells) / 1000 if cells else None
    seen = [v for v in (cell_sum, measured_v if measured_v and measured_v > 5 else None) if v]
    if not seen:
        return None
    charging = (status.get("current_ma") or 0) > 50
    v = min(seen) + 0.2 if charging else max(seen) + 0.4
    return round(min(v, V_MAX), 3)


def _supply_trickle(dev, status: dict) -> str:
    v = supply_target(status, dev.measure()[0])
    if v is None:
        return "supply LEFT AS IT WAS: no pack voltage known"
    old = dev.setpoint()
    dev.set(old[0] if old else v, TRICKLE_A)          # limit down first, at the old voltage
    dev.set(v, TRICKLE_A)
    dev.output(True)
    dev.protect(OVP_V, OCP_A)
    return f"supply at {v:.3f} V / {TRICKLE_A * 1000:.0f} mA, OCP {OCP_A} A (not switched off: it would sink)"


def act(status: dict, open_supply, open_load, kill=kill_process, pause=time.sleep) -> list[str]:
    """Stop the runner, switch the load off and turn the supply down to a trickle. Returns what happened."""
    did = []
    if status.get("pid"):
        kill(status["pid"])
        did.append(f"ended runner pid {status['pid']}")
        pause(2.0)
    for name, opener, do in (("load", open_load, lambda d: (d.input(False), "load off")[1]),
                             ("supply", open_supply, lambda d: _supply_trickle(d, status))):
        for attempt in range(3):
            try:
                dev = opener()
                did.append(do(dev))
                dev.close()
                break
            except Exception as e:  # noqa: BLE001 - keep going whatever happens
                if attempt == 2:
                    did.append(f"{name} NOT made safe: {e}")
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


def watch(run_dir: Path | str, open_supply, open_load, stale_s: float = 60.0, period_s: float = 10.0,
          once: bool = False) -> None:
    run_dir = Path(run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    while True:
        try:
            status = json.loads((run_dir / "status.json").read_text())   # the runner retries a replace this blocks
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
