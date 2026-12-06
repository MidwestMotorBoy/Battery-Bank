"""Pack the ChemID run log for TI's GPCCHEM tool (SLVA725).

The tool wants a zip holding config.txt and roomtemp_rel_dis_rel.csv: a rest after a
full charge, a C/10 discharge to empty, and the rest after it, as elapsed seconds,
pack voltage in mV, current in mA (discharge negative) and temperature in degC.
The run log rows tagged "chem" are exactly that sequence.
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


def rows_from_log(log_csv: Path) -> list[tuple[float, int, int, float]]:
    out = []
    with open(log_csv, newline="") as f:
        for row in csv.DictReader(f):
            if row["tag"] != "chem":
                continue
            temp = max(float(row[k]) for k in ("ts1_c", "ts2_c", "ts3_c", "ts4_c"))
            out.append((float(row["t"]), int(row["pack_mv"]), int(row["current_ma"]), temp))
    if not out:
        raise ValueError(f"{log_csv} has no rows tagged 'chem'")
    t0 = out[0][0]
    return [(round(t - t0, 1), v, i, round(c, 1)) for t, v, i, c in out]


def check(rows) -> dict:
    """The things TI's tool rejects, checked before upload."""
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
    gaps = max(b[0] - a[0] for a, b in zip(rows, rows[1:]))
    problems = []
    if gaps > 100:
        problems.append(f"a gap of {gaps:.0f} s between samples (TI wants 100 s or less)")
    if info["rest_before_h"] < 1.9:
        problems.append("less than 2 h of rest before the discharge")
    if info["rest_after_h"] < 4.9:
        problems.append("less than 5 h of rest after the discharge")
    info["problems"] = problems
    return info


def pack(log_csv: Path | str, out_dir: Path | str, name: str = "monolith-p0-gpcchem") -> dict:
    rows = rows_from_log(Path(log_csv))
    info = check(rows)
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
    return info
