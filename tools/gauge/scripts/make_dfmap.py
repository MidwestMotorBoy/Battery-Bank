#!/usr/bin/env python3
"""Build monolith_gauge/df_map.json from TI's BQ40Z50-R2 reference manual.

Reads Table 15-1 "Data Flash Table" (SLUUBK0B section 15.16) with pdfplumber
and writes one entry per data flash parameter: class, subclass, name, address,
type, min, max, default and units.

    python3 tools/gauge/scripts/make_dfmap.py datasheets/bq40z50-r2-trm-sluubk0.pdf

The result is a transcription of a PDF table. `monolith-gauge dfcheck` compares
it against a factory-fresh gauge (every value should read back as its default),
which is the real proof that addresses and types are right.
"""
import json
import re
import sys
from pathlib import Path

import pdfplumber

TYPES = re.compile(r"^(I1|I2|I4|U1|U2|U4|F4|H1|H2|H4|S\d+(\+1)?)$")


def clean(cell):
    return " ".join((cell or "").replace("–", "-").replace("—", "-").split())


def number(text, typ):
    t = text.replace(" ", "")
    if t in ("", "-"):
        return None
    try:
        if typ.startswith("H") or t.lower().startswith("0x"):
            return int(t, 16)
        if typ == "F4":
            return float(t)
        return int(t)
    except ValueError:
        try:
            return float(t)
        except ValueError:
            return text


def main(pdf_path, out_path):
    entries = []
    settings = {"text_x_tolerance": 1.5}
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages[240:]:
            text = (page.extract_text() or "").replace(" ", "")
            if "DataFlashSummary" not in text or "Address" not in text:
                continue
            for table in page.extract_tables(settings):
                for row in table:
                    row = [clean(c) for c in row]
                    if len(row) != 9 or not re.match(r"^0x[0-9A-Fa-f]{4}$", row[2]):
                        continue
                    cls, sub, addr, name, typ, lo, hi, default, units = row
                    typ = typ.replace(" ", "")
                    if not TYPES.match(typ):
                        raise SystemExit(f"unknown type {typ!r} at {addr} {name}")
                    entries.append({
                        "class": cls, "subclass": sub, "name": name,
                        "address": int(addr, 16), "type": typ,
                        "min": number(lo, typ), "max": number(hi, typ),
                        "default": default if typ.startswith("S") else number(default, typ),
                        "units": None if units == "-" else units,
                    })
    entries.sort(key=lambda e: e["address"])
    seen = {}
    for e in entries:
        if e["address"] in seen:
            raise SystemExit(f"address {e['address']:#06x} listed twice")
        seen[e["address"]] = e
    Path(out_path).write_text(json.dumps(
        {"source": "TI SLUUBK0B (BQ40Z50-R2 TRM) Table 15-1", "entries": entries}, indent=1) + "\n")
    print(f"{len(entries)} parameters -> {out_path}")


if __name__ == "__main__":
    here = Path(__file__).resolve().parent
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else here.parent / "monolith_gauge" / "df_map.json")
