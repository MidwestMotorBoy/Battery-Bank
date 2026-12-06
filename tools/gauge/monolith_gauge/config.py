"""Data flash configuration from a YAML file: resolve names, compare, write, verify."""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from .bq40z50 import Gauge
from .dfmap import DFMap, Param

DEFAULT_FILE = Path(__file__).resolve().parent.parent / "config" / "monolith-p0.yaml"
_DEGC = re.compile(r"^\s*(-?\d+(?:\.\d+)?)\s*deg\s*C\s*$", re.I)


def _convert(p: Param, value):
    """'45 degC' -> the parameter's own units (0.1 K or 0.1 degC)."""
    if isinstance(value, str) and (m := _DEGC.match(value)):
        c = float(m.group(1))
        units = (p.units or "").replace(" ", "")
        if "K" in units:
            return round((c + 273.15) * 10)
        if "C" in units:
            return round(c * 10)
        raise ValueError(f"{p.path}: given in degC but its units are {p.units!r}")
    return value


@dataclass(frozen=True)
class Item:
    param: Param
    value: object

    def matches(self, got) -> bool:
        if self.param.type == "F4":
            return abs(float(got) - float(self.value)) <= 1e-6 * max(1.0, abs(float(self.value)))
        return got == self.value


class Config:
    def __init__(self, path: Path | str | None = None, dfmap: DFMap | None = None):
        self.path = Path(path or DEFAULT_FILE)
        self.df = dfmap or DFMap()
        self.raw = yaml.safe_load(self.path.read_text())
        self.run = self.raw.get("run", {})

    def profiles(self) -> list[str]:
        return [k for k in self.raw if k not in ("run", "initial")]

    def items(self, profile: str = "production", initial: bool = False) -> list[Item]:
        """production is the base; any other profile is laid over it. initial=True adds the
        starting values the gauge later learns (Qmax): only for a fresh gauge."""
        if profile not in self.profiles():
            raise KeyError(f"no profile {profile!r} in {self.path.name}")
        merged: dict[int, Item] = {}
        layers = (["initial"] if initial else []) + ["production"] + ([] if profile == "production" else [profile])
        for layer in layers:
            for name, value in (self.raw.get(layer) or {}).items():
                p = self.df[name]
                value = _convert(p, value)
                p.encode(value)  # range check now, not at the bench
                merged[p.address] = Item(p, value)
        return sorted(merged.values(), key=lambda i: i.param.address)


def diff(gauge: Gauge, items: list[Item]) -> list[tuple[Param, object, object]]:
    """[(param, value in the gauge, wanted value)] for everything that differs."""
    out = []
    for it in items:
        got = gauge.df_get(it.param.path)
        if not it.matches(got):
            out.append((it.param, got, it.value))
    return out


def apply(gauge: Gauge, items: list[Item]) -> list[tuple[Param, object, object]]:
    """Write only what differs (each write is read back). Returns what was changed."""
    changes = diff(gauge, items)
    for p, _, want in changes:
        gauge.df_set(p.path, want)
    return changes


def format_diff(rows) -> str:
    if not rows:
        return "no differences"
    return "\n".join(f"  {p.path}: {p.show(got)} -> {p.show(want)}" for p, got, want in rows)
