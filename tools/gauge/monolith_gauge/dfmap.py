"""Data flash parameter map for the BQ40Z50-R2 (from TI SLUUBK0B Table 15-1).

A parameter is named "Class / Subclass / Name". Lookup ignores case, spaces
and punctuation, and accepts a bare name when it is unique.
"""
from __future__ import annotations

import json
import re
import struct
from dataclasses import dataclass
from pathlib import Path

_FMT = {"I1": "<b", "U1": "<B", "H1": "<B", "I2": "<h", "U2": "<H", "H2": "<H",
        "I4": "<i", "U4": "<I", "H4": "<I", "F4": "<f"}


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


@dataclass(frozen=True)
class Param:
    cls: str
    subclass: str
    name: str
    address: int
    type: str
    min: object
    max: object
    default: object
    units: str | None

    @property
    def path(self) -> str:
        return f"{self.cls} / {self.subclass} / {self.name}"

    @property
    def size(self) -> int:
        if self.type.startswith("S"):
            return int(self.type[1:].split("+")[0]) + 1
        return struct.calcsize(_FMT[self.type])

    @property
    def is_string(self) -> bool:
        return self.type.startswith("S")

    def encode(self, value) -> bytes:
        if self.is_string:
            raw = str(value).encode("ascii")
            if len(raw) > self.size - 1:
                raise ValueError(f"{self.path}: string longer than {self.size - 1}")
            return bytes([len(raw)]) + raw.ljust(self.size - 1, b"\x00")
        if self.type == "F4":
            return struct.pack("<f", float(value))
        value = int(value)
        for bound, bad in ((self.min, lambda v, b: v < b), (self.max, lambda v, b: v > b)):
            if isinstance(bound, (int, float)) and bad(value, bound):
                raise ValueError(f"{self.path}: {value} outside {self.min}..{self.max}")
        return struct.pack(_FMT[self.type], value)

    def decode(self, raw: bytes):
        raw = bytes(raw[: self.size])
        if self.is_string:
            return raw[1 : 1 + raw[0]].decode("ascii", "replace")
        return struct.unpack(_FMT[self.type], raw)[0]

    def show(self, value) -> str:
        if self.type.startswith("H"):
            return f"0x{int(value):0{self.size * 2}X}"
        return str(value)


class DFMap:
    def __init__(self, path: Path | None = None):
        path = path or Path(__file__).with_name("df_map.json")
        self.params = [Param(e["class"], e["subclass"], e["name"], e["address"], e["type"],
                             e["min"], e["max"], e["default"], e["units"])
                       for e in json.loads(Path(path).read_text())["entries"]]
        self._by_path = {_norm(p.path): p for p in self.params}
        self._by_name: dict[str, list[Param]] = {}
        for p in self.params:
            self._by_name.setdefault(_norm(p.name), []).append(p)
        self.by_address = {p.address: p for p in self.params}

    def __getitem__(self, key: str) -> Param:
        k = _norm(key)
        if k in self._by_path:
            return self._by_path[k]
        hits = self._by_name.get(k, [])
        if len(hits) == 1:
            return hits[0]
        if not hits:
            raise KeyError(f"no data flash parameter named {key!r}")
        raise KeyError(f"{key!r} is ambiguous: " + "; ".join(p.path for p in hits))

    def __iter__(self):
        return iter(self.params)
