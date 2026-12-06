import pytest

from monolith_gauge import config as cfgmod
from monolith_gauge.dfmap import DFMap
from conftest import make_gauge


def test_map_matches_the_trm_table():
    df = DFMap()
    assert len(df.params) == 769
    assert df["FET Options"].address == 0x4887 and df["FET Options"].default == 0x20
    assert df["Gas Gauging / IT Cfg / Term Voltage"].address == 0x484A
    assert df["settings/configuration/da configuration"].address == 0x4A7D
    assert df["CC Gain"].type == "F4" and abs(df["CC Gain"].default - 3.58422) < 1e-6


def test_ambiguous_and_unknown_names():
    df = DFMap()
    with pytest.raises(KeyError, match="ambiguous"):
        df["Threshold"]
    with pytest.raises(KeyError, match="no data flash parameter"):
        df["No Such Thing"]


def test_encode_range_and_roundtrip():
    p = DFMap()["Protections / OTC / Threshold"]
    assert p.decode(p.encode(3182)) == 3182
    with pytest.raises(ValueError):
        p.encode(100)   # below the TRM minimum


def test_every_config_name_resolves_and_is_in_range(cfg):
    for profile in cfg.profiles():
        assert cfg.items(profile, initial=True)
    with pytest.raises(KeyError):
        cfg.items("nope")


def test_degc_conversion_and_corrections(cfg):
    prod = {i.param.path: i.value for i in cfg.items("production")}
    assert prod["Protections / OTC / Threshold"] == 3182            # 45 degC in 0.1 K
    assert prod["Protections / UTD / Threshold"] == 2532            # -20 degC
    assert prod["Settings / Configuration / FET Options"] == 0x44   # OTFET set (not 0x24, not default 0x20)
    assert prod["Settings / Configuration / DA Configuration"] & 0x03 == 0x03   # 4 cells
    assert prod["Gas Gauging / IT Cfg / Term Voltage"] == 12000
    covs = [v for k, v in prod.items() if k.startswith("Protections / COV / Threshold")]
    assert covs == [4250] * 5
    temps = [prod[f"Advanced Charge Algorithm / Temperature Ranges / {t} Temp"]
             for t in ("T1", "T2", "T5", "T6", "T3", "T4")]
    assert temps == sorted(temps)
    training = {i.param.path: i.value for i in cfg.items("training")}
    assert training["Gas Gauging / IT Cfg / Term Voltage"] == 10000
    assert training["Protections / CUV / Threshold"] == 2400
    assert training["Settings / Configuration / FET Options"] == 0x44   # base still applies


def test_learned_values_are_never_in_a_normal_apply(cfg):
    for profile in cfg.profiles():
        assert not any("Qmax" in i.param.name for i in cfg.items(profile))
    assert any("Qmax" in i.param.name for i in cfg.items("production", initial=True))


def test_apply_writes_only_differences_and_verifies(sim, cfg):
    g = make_gauge(sim)
    items = cfg.items("training", initial=True)
    first = cfgmod.apply(g, items)
    assert len(first) > 40
    assert cfgmod.diff(g, items) == []
    assert cfgmod.apply(g, items) == []
    assert g.df_get("FET Options") == 0x44


def test_sealed_gauge_refuses_writes(sim, cfg):
    g = make_gauge(sim)
    g.mac(0x0030)
    assert g.security() == "sealed"
    with pytest.raises(RuntimeError, match="read back"):
        g.df_set("FET Options", 0x44)
    assert g.unseal() == "full"
    g.df_set("FET Options", 0x44)


def test_otfet_is_what_makes_overtemperature_open_the_fets(cfg):
    """The reason FET Options must be 0x44: with the default 0x20 an OTD trip only sets a flag."""
    from monolith_gauge.sim import SimBench, prepare
    for fet_options, expect_open in ((0x20, False), (0x44, True)):
        sim = SimBench()
        g = prepare(sim, cfg)
        g.df_set("FET Options", fet_options)
        g.set_mfg("FET_EN", True)
        sim.faults["heater_w"] = 12.0
        sim.advance(3 * 3600)
        assert sim.temp_c > 62
        assert g.safety_status() & (1 << 13)          # OTD flagged either way
        assert g.operation_status()["DSG"] is (not expect_open)
