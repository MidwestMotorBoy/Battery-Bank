import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from monolith_gauge import config as cfgmod  # noqa: E402
from monolith_gauge.bq40z50 import Gauge  # noqa: E402
from monolith_gauge.runner import Bench, Run  # noqa: E402
from monolith_gauge.sim import SimBench, prepare  # noqa: E402


def make_gauge(sim: SimBench) -> Gauge:
    return Gauge(sim.gauge, sleep=sim.clock.sleep)


@pytest.fixture
def cfg():
    return cfgmod.Config()


@pytest.fixture
def sim():
    return SimBench()


@pytest.fixture
def ready(sim, cfg, tmp_path):
    """A calibrated simulated bench and a Run on it."""
    g = prepare(sim, cfg)
    run = Run(Bench(g, sim.supply, sim.load), cfg, tmp_path / "run", clock=sim.clock, say=lambda *_: None)
    return sim, g, run
