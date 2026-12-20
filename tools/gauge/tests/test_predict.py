"""The discharge predictor, on a log made from a known cell."""
import csv

from monolith_gauge import predict as P

FIELDS = ["t", "utc", "step", "tag", "mode", "pack_mv", "current_ma", "cell1_mv", "cell2_mv", "cell3_mv",
          "cell4_mv", "ts1_c", "ts2_c", "ts3_c", "ts4_c", "tint_c", "rsoc", "supply_v", "supply_a", "load_v",
          "load_a", "operation", "gauging", "safety", "pf"]
TRUE = [0.90, 5.8, 0.27, 13.0, 0.08, 0.05]   # x_top, Q_neg, y_top, Q_pos, R_dis, R_chg
ANODE = P.Anode(0.0)
FIT = P.Fit(0.0, TRUE, 0.0, 0.0)


def ocv(q):
    return P.cell_ocv(ANODE, TRUE, q)


def write_log(path, q_in=4.4, q_out=2.3):
    rows, t = [], 1000.0

    def row(step, mode, v, sup_a=0.001, load_a=0.0):
        nonlocal t
        mv = round(v * 1000)
        rows.append({"t": t, "utc": "", "step": step, "tag": "", "mode": mode, "pack_mv": 4 * mv,
                     "current_ma": 0, **{f"cell{k}_mv": mv for k in range(1, 5)}, "ts1_c": 20, "ts2_c": 20,
                     "ts3_c": 20, "ts4_c": 20, "tint_c": 20, "rsoc": 0, "supply_v": 4 * v + 0.1,
                     "supply_a": sup_a, "load_v": 4 * v - 0.1, "load_a": load_a, "operation": "", "gauging": "",
                     "safety": "", "pf": ""})

    for _ in range(5):
        row("B0", "rest", ocv(q_in))
        t += 60
    i_c, q = 3.0, q_in               # charge at constant current only (no CV): enough for the test
    while q > 0.0:
        row("B1", "charge", ocv(q) + i_c * TRUE[5], sup_a=i_c + 0.001)
        t += 30
        q -= i_c * 30 / 3600
    for _ in range(5):
        row("B2", "rest", ocv(0.0))
        t += 600
    i_d, q = 0.65, 0.0
    while q < q_out:
        row("B3", "discharge", ocv(q) - i_d * TRUE[4], load_a=i_d)
        t += 60
        q += i_d * 60 / 3600
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, FIELDS)
        w.writeheader()
        w.writerows(rows)


def test_predicts_the_known_cell(tmp_path):
    log = tmp_path / "log.csv"
    write_log(log)
    truth, _ = P.run_down(ANODE, FIT, 0.0, ocv(0.0) - 0.65 * TRUE[4], 0.65, 2.5, 0.0)
    p = P.predict(log, si_shares=(0.0,))
    assert p.step == "B3"
    assert abs(p.charge_in - 4.4) < 0.02
    assert abs(p.q_total - truth) / truth < 0.03
    assert p.e_stack_total > p.e_stack_out > 0
    assert p.end_utc.timestamp() > float(open(log).read().splitlines()[-1].split(",")[0])
    assert "predicted total" in P.report(p)
    assert P.svg(p).startswith("<svg")
