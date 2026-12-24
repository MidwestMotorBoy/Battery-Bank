import csv

from monolith_gauge import gpcchem


def write_log(path, rows):
    keys = ["t", "tag", "mode", "pack_mv", "load_a", "ts1_c", "ts2_c", "ts3_c", "ts4_c"]
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader()
        for t, mode, mv, a in rows:
            w.writerow({"t": t, "tag": "chem", "mode": mode, "pack_mv": mv, "load_a": a,
                        "ts1_c": 20, "ts2_c": 20, "ts3_c": 20, "ts4_c": 20})


def rest(t0, h):
    return [(t0 + k * 10, "rest", 16700, 0) for k in range(int(h * 360))]


def test_a_rest_restarted_after_a_gap_keeps_only_the_unbroken_stretch(tmp_path):
    dsg = [(30000 + k * 10, "discharge", 15000, 0.65) for k in range(3600)]
    after = rest(30000 + 36000, 5.1)
    log = tmp_path / "log.csv"
    # 1.6 h of rest, a 40 min hole, then a fresh 2.1 h rest straight into the discharge
    write_log(log, rest(0, 1.6) + rest(30000 - int(2.1 * 3600), 2.1) + dsg + after)
    info = gpcchem.check(gpcchem.rows_from_log(log))
    assert info["problems"] == [] and 2.0 <= info["rest_before_h"] <= 2.2


def test_a_gap_that_leaves_too_little_rest_is_still_reported(tmp_path):
    dsg = [(30000 + k * 10, "discharge", 15000, 0.65) for k in range(3600)]
    log = tmp_path / "log.csv"
    write_log(log, rest(0, 1.6) + rest(30000 - int(0.5 * 3600), 0.5) + dsg + rest(66000, 5.1))
    info = gpcchem.check(gpcchem.rows_from_log(log))
    assert any("of rest before the discharge" in p for p in info["problems"])


def test_a_gap_inside_the_discharge_is_still_reported(tmp_path):
    dsg = [(30000 + k * 10, "discharge", 15000, 0.65) for k in range(1800)] + \
          [(50000 + k * 10, "discharge", 14000, 0.65) for k in range(1800)]
    log = tmp_path / "log.csv"
    write_log(log, rest(30000 - int(2.1 * 3600), 2.1) + dsg + rest(68000, 5.1))
    info = gpcchem.check(gpcchem.rows_from_log(log))
    assert any("gap" in p for p in info["problems"])


def test_a_pause_in_the_discharge_is_cut_and_the_charge_kept(tmp_path):
    dsg = [(30000 + k * 10, "discharge", 15000, 0.65) for k in range(1800)] + \
          [(48454 + k * 10, "discharge", 14900, 0.65) for k in range(1800)]
    log = tmp_path / "log.csv"
    write_log(log, rest(30000 - int(2.1 * 3600), 2.1) + dsg + rest(66454, 5.1))
    ctx = {}
    rows = gpcchem.rows_from_log(log, report=ctx, cut_pauses=True)
    info = gpcchem.check(rows)
    assert info["problems"] == []
    assert len(ctx["cuts"]) == 1 and ctx["cuts"][0]["cut_s"] == (48454 - 47990) - 10
    d = [r for r in rows if r[2] < -50]
    assert round(d[-1][0] - d[0][0]) == 3599 * 10      # one 10 s step across the seam
    assert len(rows) == len(gpcchem.rows_from_log(log))  # no row added or dropped


def test_without_cut_the_pause_is_still_reported(tmp_path):
    dsg = [(30000 + k * 10, "discharge", 15000, 0.65) for k in range(1800)] + \
          [(48454 + k * 10, "discharge", 14900, 0.65) for k in range(1800)]
    log = tmp_path / "log.csv"
    write_log(log, rest(30000 - int(2.1 * 3600), 2.1) + dsg + rest(66454, 5.1))
    assert any("gap" in p for p in gpcchem.check(gpcchem.rows_from_log(log))["problems"])
