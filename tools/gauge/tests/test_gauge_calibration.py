import pytest

from monolith_gauge import calibrate
from monolith_gauge.transport import SMBusError
from conftest import make_gauge


def test_identity_and_status(sim):
    g = make_gauge(sim)
    assert g.device_type() == 0x4500
    assert g.chem_id() == 0x1210
    assert g.security() == "unsealed"
    s = g.sample()
    assert len(s.cells_mv) == 4 and len(s.temps_c) == 4
    assert not s.operation["CHG"] and not s.operation["DSG"]     # fresh gauge: FET_EN = 0


def test_mfg_bits_toggle_and_persist(sim):
    g = make_gauge(sim)
    g.set_mfg("FET_EN", True)
    assert g.df_get("Mfg Status init") & (1 << 4)
    g.reset()
    assert g.mfg_status()["FET_EN"]
    sim.advance(5)
    op = g.operation_status()
    assert op["CHG"] and op["DSG"]


def test_voltage_calibration_finds_the_hidden_gains(sim):
    g = make_gauge(sim)
    g.df_set("DA Configuration", 0x1F)
    truth = sim.cell_mv()
    assert max(abs(a - b) for a, b in zip(g.cell_voltages_mv(), truth)) > 5    # off before
    res = calibrate.voltage(g, truth, pack_mv=None)
    assert res["byteorder"] == "little"
    assert res["worst_error_mv"] <= 2
    assert abs(g.voltage_mv() - sum(truth)) <= 4
    assert not g.mfg_status()["CAL_TEST"]                                      # CAL mode left off


def test_voltage_calibration_refuses_a_wrong_reference(sim):
    g = make_gauge(sim)
    before = g.df_get("Cell Gain")
    wrong = [v * 1.2 for v in sim.cell_mv()]
    with pytest.raises(calibrate.CalError, match="Nothing written"):
        calibrate.voltage(g, wrong)
    assert g.df_get("Cell Gain") == before
    assert not g.mfg_status()["CAL_TEST"]


def test_offsets_then_current_gain(sim):
    g = make_gauge(sim)
    g.set_mfg("FET_EN", True)
    assert calibrate.cc_offset(g)["written"]["CC Offset"] == pytest.approx(sim.gauge.true_cc_offset, abs=8)
    assert calibrate.board_offset(g)["written"]["Board Offset"] == pytest.approx(sim.gauge.true_board_offset, abs=8)
    sim.supply.set(sum(sim.cell_mv()) / 1000 + 0.3, 0.001)   # the hold: no sink, 1 mA at most
    sim.load.setup(9.8, 2.5)
    sim.load.set_current(2.0)
    sim.load.input(True)
    sim.advance(10)
    assert abs(g.current_ma() + 2000) > 10          # about 1 % off before
    res = calibrate.current(g, -2000)
    assert abs(res["error_pct"]) < 0.15
    assert g.df_get("CC Gain") == pytest.approx(sim.gauge.true_cc_gain, rel=2e-3)
    assert g.df_get("Capacity Gain") == pytest.approx(g.df_get("CC Gain") * 298261.6178, rel=1e-5)


def test_current_calibration_catches_reversed_sense(sim):
    g = make_gauge(sim)
    g.set_mfg("FET_EN", True)
    sim.supply.set(sum(sim.cell_mv()) / 1000 + 0.3, 0.001)   # the hold: no sink, 1 mA at most
    sim.load.setup(9.8, 2.5)
    sim.load.set_current(2.0)
    sim.load.input(True)
    sim.advance(10)
    with pytest.raises(calibrate.CalError, match="wrong sign"):
        calibrate.current(g, +2000)


def test_temperature_calibration(sim):
    g = make_gauge(sim)
    res = calibrate.temperature(g, sim.temp_c)
    assert all(abs(v - sim.temp_c) <= 0.15 for v in res["after_c"].values())
    with pytest.raises(calibrate.CalError, match="thermistor"):
        calibrate.temperature(g, sim.temp_c + 20)


def test_another_command_ends_raw_output(sim):
    """TRM 12.2: any other manufacturer command stops the raw data. The code must not interleave."""
    g = make_gauge(sim)
    g.cal_mode(True)
    g.cal_start()
    assert g.cal_read()["cells"][0] > 10000
    g.mfg_status()
    with pytest.raises(SMBusError):
        g.cal_read()
