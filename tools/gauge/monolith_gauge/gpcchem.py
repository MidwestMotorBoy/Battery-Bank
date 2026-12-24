"""Pack the ChemID run log for TI's GPCCHEM tool (SLVA725).

The tool wants a zip holding config.txt and roomtemp_rel_dis_rel.csv: a rest after a
full charge, a C/10 discharge to empty, and the rest after it, as elapsed seconds,
pack voltage in mV, current in mA (discharge negative) and temperature in degC.
The run log rows tagged "chem" are exactly that sequence.

Current comes from the load's own meter, not the gauge: on board 1 the gauge read a
500 mA discharge about 2 % low (Board Offset suspect). Discharge rows get the load's
measured current, negative; rest rows get 0 (the supply's 1 mA hold is not battery
current worth reporting). The full run log keeps the gauge's value.

TI samples between 5 and 100 s apart; the run polls every 2 s while current flows,
so the rows are thinned to one every SAMPLE_S seconds.
"""
from __future__ import annotations

import csv
import io
import zipfile
from pathlib import Path

CONFIG_TXT = """ProcessingType=2
NumCellSeries=4
ElapsedTimeColumn=0
VoltageColumn=1
CurrentColumn=2
TemperatureColumn=3
"""
CSV_NAME = "roomtemp_rel_dis_rel.csv"
MAX_BYTES = 2_000_000
SAMPLE_S = 10.0              # one row per 10 s: inside TI's 5..100 s window
MIN_GAP_S, MAX_GAP_S = 5.0, 100.0


def _read(log_csv: Path) -> tuple[list, float | None]:
    """The chem rows, thinned to SAMPLE_S, as (t, mV, mA, degC) with absolute t; and the time the
    last charge row before the discharge was logged (any tag), for the rest-since-charge check."""
    out, charges = [], []
    with open(log_csv, newline="") as f:
        for row in csv.DictReader(f):
            if row.get("mode") == "charge":
                charges.append(float(row["t"]))
            if row["tag"] != "chem":
                continue
            t = float(row["t"])
            if out and t - out[-1][0] < SAMPLE_S - 0.5:     # 0.5 s slack: a 10 s rest poll is not 20 s
                continue
            temp = max(float(row[k]) for k in ("ts1_c", "ts2_c", "ts3_c", "ts4_c"))
            ma = -round(float(row["load_a"]) * 1000) if row["mode"] == "discharge" else 0
            out.append((t, int(row["pack_mv"]), ma, temp))
    if not out:
        raise ValueError(f"{log_csv} has no rows tagged 'chem'")
    first_dsg = next((r[0] for r in out if r[2] < -50), None)
    before = [t for t in charges if first_dsg is None or t < first_dsg]
    return out, (max(before) if before else None)


def rows_from_log(log_csv: Path | str, fill_gaps: bool = False, report: dict | None = None,
                  cut_pauses: bool = False):
    """Rows for TI as (elapsed s, mV, mA, degC).

    A gap (> MAX_GAP_S) in the rest before the discharge, from an EV2400 or PC stop, breaks TI's
    100 s rule. By default only the unbroken stretch that leads into the discharge is kept: every
    row measured. With fill_gaps the rest from before the gap is kept and the gap is filled by a
    straight line between the rows either side, one row per SAMPLE_S; those rows are listed in
    `report["filled"]`. Gaps in or after the discharge are never filled: check() reports them.

    With cut_pauses, a gap inside the discharge (the run stopped with the load off, then resumed)
    is cut out: every later row moves earlier so the seam is one SAMPLE_S step. No current flowed in
    the pause, so the charge TI integrates is unchanged and every row in the file is measured; the
    seams are listed in `report["cuts"]`."""
    out, charge_end = _read(Path(log_csv))
    first_dsg = next((k for k, r in enumerate(out) if r[2] < -50), None)
    filled, filled_s = [], 0.0
    if first_dsg is not None:
        if not fill_gaps:
            start = 0
            for k in range(1, first_dsg + 1):
                if out[k][0] - out[k - 1][0] > MAX_GAP_S:
                    start = k
            out = out[start:]
        else:
            new = [out[0]]
            for k in range(1, len(out)):
                a, b = out[k - 1], out[k]
                if k <= first_dsg and b[0] - a[0] > MAX_GAP_S and a[2] == 0 and b[2] == 0:
                    n = int((b[0] - a[0]) // SAMPLE_S)
                    for j in range(1, n):
                        f_ = j * SAMPLE_S / (b[0] - a[0])
                        r = (a[0] + j * SAMPLE_S, round(a[1] + (b[1] - a[1]) * f_), 0, round(a[3] + (b[3] - a[3]) * f_, 1))
                        new.append(r); filled.append(r)
                    filled_s += b[0] - a[0]
                new.append(b)
            out = new
    cuts = []
    if cut_pauses and first_dsg is not None:
        new, shift = [out[0]], 0.0
        for k in range(1, len(out)):
            a, b = out[k - 1], out[k]
            gap = b[0] - a[0]
            if a[2] < -50 and b[2] < -50 and gap > MAX_GAP_S:
                cut = gap - SAMPLE_S
                shift += cut
                cuts.append({"run_t_before": a[0], "run_t_after": b[0], "cut_s": round(cut, 1),
                             "mv_before": a[1], "mv_after": b[1]})
            new.append((b[0] - shift, b[1], b[2], b[3]))
        out = new
    if report is not None:
        report["cuts"] = cuts
        report["filled"] = filled
        report["filled_s"] = round(filled_s)
        report["charge_end_t"] = charge_end
        report["t0"] = out[0][0]
    t0 = out[0][0]
    return [(round(t - t0, 1), v, i, round(c, 1)) for t, v, i, c in out]


def check(rows, min_rest_in_file_min: float = 115, min_rest_since_charge_h: float | None = None,
          ctx: dict | None = None) -> dict:
    """The things TI's tool rejects, checked before upload. `ctx` is the report from rows_from_log:
    with it, the measured and filled seconds and the full rest since the charge are reported too."""
    dsg = [r for r in rows if r[2] < -50]
    if not dsg:
        raise ValueError("no discharge in the log")
    first, last = rows.index(dsg[0]), rows.index(dsg[-1])
    info = {"rows": len(rows), "hours": round(rows[-1][0] / 3600, 2),
            "rest_before_h": round(rows[first][0] / 3600, 2),
            "discharge_h": round((rows[last][0] - rows[first][0]) / 3600, 2),
            "rest_after_h": round((rows[-1][0] - rows[last][0]) / 3600, 2),
            "start_mv": rows[0][1], "end_of_discharge_mv": rows[last][1],
            "mean_discharge_ma": round(sum(r[2] for r in dsg) / len(dsg)),
            "temp_c": [min(r[3] for r in rows), max(r[3] for r in rows)]}
    steps = [b[0] - a[0] for a, b in zip(rows, rows[1:])]
    info["sample_s"] = [round(min(steps), 1), round(max(steps), 1)]
    problems = []
    if max(steps) > MAX_GAP_S:
        problems.append(f"a gap of {max(steps):.0f} s between samples (TI wants {MAX_GAP_S:.0f} s or less)")
    if min(steps) < MIN_GAP_S:
        problems.append(f"samples {min(steps):.1f} s apart (TI wants {MIN_GAP_S:.0f} s or more)")
    if info["rest_before_h"] * 60 < min_rest_in_file_min:
        problems.append(f"less than {min_rest_in_file_min:.0f} min of rest before the discharge in the file")
    if info["rest_after_h"] < 4.9:
        problems.append("less than 5 h of rest after the discharge")
    if ctx is not None:
        info["filled_s"] = ctx.get("filled_s", 0)
        info["measured_s"] = round(rows[-1][0] - info["filled_s"])
        info["filled_rows"] = len(ctx.get("filled", []))
        ce = ctx.get("charge_end_t")
        if ce is not None:
            info["rest_since_charge_h"] = round((ctx["t0"] + rows[first][0] - ce) / 3600, 2)
            if min_rest_since_charge_h is not None and info["rest_since_charge_h"] < min_rest_since_charge_h:
                problems.append(f"only {info['rest_since_charge_h']} h from the end of the charge to the "
                                f"discharge (want {min_rest_since_charge_h} h)")
    info["problems"] = problems
    return info


def pack(log_csv: Path | str, out_dir: Path | str, name: str = "monolith-p0-gpcchem", fill_gaps: bool = False,
         min_rest_in_file_min: float = 115, min_rest_since_charge_h: float | None = None,
         cut_pauses: bool = False) -> dict:
    ctx: dict = {}
    rows = rows_from_log(Path(log_csv), fill_gaps, ctx, cut_pauses)
    info = check(rows, min_rest_in_file_min, min_rest_since_charge_h, ctx)
    step = 1
    while True:   # thin the rows if the file would pass TI's 2 MB limit
        buf = io.StringIO()
        csv.writer(buf, lineterminator="\n").writerows(rows[::step])
        if len(buf.getvalue()) <= MAX_BYTES:
            break
        step += 1
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{name}.zip"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("config.txt", CONFIG_TXT)
        z.writestr(CSV_NAME, buf.getvalue())
    info["zip"] = str(path)
    if ctx.get("filled"):
        note = out_dir / f"{name}-filled-rows.csv"
        with open(note, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["elapsed_s_in_file", "run_clock_t", "pack_mv", "temp_c", "note"])
            for t, v, _, c in ctx["filled"]:
                w.writerow([round(t - ctx["t0"], 1), round(t, 1), v, c, "estimated: straight line across a gap"])
        info["filled_note"] = str(note)
    if ctx.get("cuts"):
        note = out_dir / f"{name}-cut-pauses.csv"
        with open(note, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(ctx["cuts"][0]) + ["note"])
            w.writeheader()
            for c in ctx["cuts"]:
                w.writerow({**c, "note": "pause in the discharge (load off) cut out; later rows moved earlier"})
        info["cuts"] = ctx["cuts"]
        info["cut_note"] = str(note)
    return info
