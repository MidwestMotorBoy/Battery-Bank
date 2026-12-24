"""Bench instruments: the supply that charges through J113/J114 and the DC load that discharges.

Drivers here are written from the makers' programming manuals and have NOT yet
been run on the instruments. `python -m monolith_gauge probe` is the first test.

  UDP6900  UNI-T UDP6942B, SCPI over USB / LAN / RS232 (UDP6900 SCPI Programming Manual)
  DL3000   Rigol DL3021 / DL3031, SCPI over USB / LAN (DL3000 Programming Guide)
"""
from __future__ import annotations

import time
from abc import ABC, abstractmethod


class InstrumentError(IOError):
    pass


class Supply(ABC):
    v_step = 0.001     # smallest voltage step worth commanding, V

    @abstractmethod
    def idn(self) -> str: ...

    @abstractmethod
    def protect(self, ovp_v: float, ocp_a: float) -> None:
        """Set the supply's own over-voltage and over-current trips and prove they took."""

    @abstractmethod
    def set(self, volts: float, amps: float) -> None: ...

    @abstractmethod
    def output(self, on: bool) -> None: ...

    @abstractmethod
    def is_on(self) -> bool: ...

    @abstractmethod
    def measure(self) -> tuple[float, float]:
        """(volts, amps) at the output terminals."""

    def setpoint(self) -> tuple[float, float] | None:
        """(volts, amps) as the supply holds them, for readback. None if it cannot say."""
        return None

    def close(self) -> None:
        pass


class Load(ABC):
    @abstractmethod
    def idn(self) -> str: ...

    @abstractmethod
    def setup(self, von_v: float, i_max_a: float) -> None:
        """Constant-current mode, input off, and the load's own low-voltage cut-off (Von)."""

    @abstractmethod
    def set_current(self, amps: float) -> None: ...

    @abstractmethod
    def input(self, on: bool) -> None: ...

    @abstractmethod
    def is_on(self) -> bool: ...

    @abstractmethod
    def measure(self) -> tuple[float, float]:
        """(volts, amps) at the load terminals; amps is positive when sinking."""

    def close(self) -> None:
        pass


class _Scpi:
    """A VISA session. `resource` is any VISA string: USB0::..., TCPIP0::..., ASRL5::INSTR."""

    def __init__(self, resource, baud: int = 9600, timeout_ms: int = 3000):
        self._args = (resource, baud, timeout_ms)
        self._open()

    def _open(self) -> None:
        resource, baud, timeout_ms = self._args
        if isinstance(resource, str):
            import pyvisa  # imported here so the simulation needs no VISA
            self.res = pyvisa.ResourceManager().open_resource(resource)
            if resource.upper().startswith("ASRL"):
                self.res.baud_rate = baud
        else:
            self.res = resource          # a ready session (tests pass a fake)
        self.res.timeout = timeout_ms
        self.res.read_termination = "\n"
        self.res.write_termination = "\n"

    def reopen(self) -> None:
        """After a LAN drop a VISA socket session may stay dead: close it and open a new one."""
        if isinstance(self._args[0], str):
            try:
                self.res.close()
            except Exception:  # noqa: BLE001
                pass
            self._open()

    def write(self, cmd: str) -> None:
        self.res.write(cmd)

    def ask(self, cmd: str) -> str:
        return self.res.query(cmd).strip()

    def ask_float(self, cmd: str) -> float:
        return float(self.ask(cmd).split(",")[0])

    def close(self) -> None:
        self.res.close()


def _is_on(text: str) -> bool:
    return text.strip().upper() in ("1", "ON")


class UDP6900(Supply):
    """UNI-T UDP6900 series (UDP6942B: 60 V, 15 A, 360 W). Sets in 0.1 mV / 0.1 mA steps."""
    v_step = 0.001

    def __init__(self, resource, baud: int = 9600):
        self.io = _Scpi(resource, baud)
        self.io.write(":SYST:REM")

    def reopen(self):
        self.io.reopen()
        self.io.write(":SYST:REM")

    def idn(self) -> str:
        return self.io.ask("*IDN?")

    def protect(self, ovp_v, ocp_a):
        self.io.write(f":SOUR:VOLT:PROT {ovp_v:.3f}")
        self.io.write(":SOUR:VOLT:PROT:STAT ON")
        self.io.write(f":SOUR:CURR:PROT {ocp_a:.3f}")
        self.io.write(":SOUR:CURR:PROT:STAT ON")
        for settle in (0.5, 1.0):        # board 1: read at once, OCP still showed the old value
            time.sleep(settle)
            got_v = self.io.ask_float(":SOUR:VOLT:PROT?")
            got_i = self.io.ask_float(":SOUR:CURR:PROT?")
            on_v = _is_on(self.io.ask(":SOUR:VOLT:PROT:STAT?"))
            on_i = _is_on(self.io.ask(":SOUR:CURR:PROT:STAT?"))
            if abs(got_v - ovp_v) <= 0.01 and abs(got_i - ocp_a) <= 0.01 and on_v and on_i:
                return
        if True:
            raise InstrumentError(f"supply protection did not read back: OVP {got_v} V "
                                  f"({'on' if on_v else 'off'}), OCP {got_i} A ({'on' if on_i else 'off'})")

    def set(self, volts, amps):
        self.io.write(f":SOUR:VOLT {volts:.4f}")
        self.io.write(f":SOUR:CURR {amps:.4f}")

    def output(self, on):
        self.io.write(f":OUTP {'ON' if on else 'OFF'}")

    def is_on(self):
        return _is_on(self.io.ask(":OUTP?"))

    def measure(self):
        v, i = self.io.ask(":MEAS:ALL?").split(",")[:2]
        return float(v), float(i)

    def setpoint(self):
        return self.io.ask_float(":SOUR:VOLT?"), self.io.ask_float(":SOUR:CURR?")

    def close(self):
        try:
            self.io.write(":SYST:LOC")
        finally:
            self.io.close()


class DL3000(Load):
    """Rigol DL3021 / DL3031 in plain constant-current mode. The runner decides when to stop;
    Von is the load's own backstop if the PC dies mid-discharge."""

    def __init__(self, resource):
        self.io = _Scpi(resource)

    def reopen(self):
        self.io.reopen()

    def idn(self) -> str:
        return self.io.ask("*IDN?")

    def setup(self, von_v, i_max_a):
        self.io.write(":SOUR:INP:STAT OFF")
        self.io.write(":SOUR:FUNC CURR")
        self.io.write(f":SOUR:CURR:RANG {4 if i_max_a <= 4 else 40}")
        self.io.write(f":SOUR:CURR:VON {von_v:.3f}")
        self.io.write(f":SOUR:CURR:ILIM {i_max_a:.3f}")
        self.io.write(":SOUR:CURR:LEV:IMM 0")
        got = self.io.ask_float(":SOUR:CURR:VON?")
        if abs(got - von_v) > 0.02:
            raise InstrumentError(f"load Von read back {got} V, wanted {von_v} V")
        mode = self.io.ask(":SOUR:FUNC?").upper()
        if not mode.startswith(("CC", "CURR")):
            raise InstrumentError(f"load is not in constant-current mode (reports {mode})")

    def set_current(self, amps):
        self.io.write(f":SOUR:CURR:LEV:IMM {amps:.4f}")

    def input(self, on):
        self.io.write(f":SOUR:INP:STAT {'ON' if on else 'OFF'}")

    def is_on(self):
        return _is_on(self.io.ask(":SOUR:INP:STAT?"))

    def measure(self):
        return self.io.ask_float(":MEAS:VOLT?"), self.io.ask_float(":MEAS:CURR?")

    def close(self):
        self.io.close()


DRIVERS = {"udp6900": UDP6900, "dl3000": DL3000}


def open_instrument(spec: dict):
    """spec: {driver: udp6900, resource: "USB0::...::INSTR", baud: 9600}"""
    spec = dict(spec)
    cls = DRIVERS[spec.pop("driver").lower()]
    return cls(**spec)
