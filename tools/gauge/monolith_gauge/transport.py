"""SMBus transports. The gauge code only needs four calls.

`CP2112` drives a Silicon Labs CP2112 USB-HID-to-SMBus bridge through `hidapi`
(report formats from Silicon Labs AN495). It has NOT been run against hardware
yet: `monolith-gauge probe` is the first thing to run when the adapter arrives.
"""
from __future__ import annotations

import time
from abc import ABC, abstractmethod

GAUGE_ADDR = 0x0B  # 7-bit SMBus address of the BQ40Z50


class SMBusError(IOError):
    pass


class Transport(ABC):
    @abstractmethod
    def read_word(self, cmd: int) -> int: ...

    @abstractmethod
    def write_word(self, cmd: int, value: int) -> None: ...

    @abstractmethod
    def read_block(self, cmd: int) -> bytes: ...

    @abstractmethod
    def write_block(self, cmd: int, data: bytes) -> None: ...

    def close(self) -> None:
        pass


class CP2112(Transport):
    VID, PID = 0x10C4, 0xEA90

    def __init__(self, addr: int = GAUGE_ADDR, speed_hz: int = 100_000, serial: str | None = None,
                 retries: int = 3):
        import hid  # hidapi; imported here so the simulator needs no USB libraries

        self.addr8 = addr << 1
        self.retries = retries
        self.dev = hid.device()
        self.dev.open(self.VID, self.PID, serial)
        # SMBus config (feature 0x06): clock, own address, auto-send-read off,
        # write/read timeouts 100 ms, SCL-low timeout on, 3 retries.
        self.dev.send_feature_report([0x06, *speed_hz.to_bytes(4, "big"), 0x02, 0x00,
                                      0x00, 100, 0x00, 100, 0x01, 0x00, 0x03])

    # ---- GPIO: lets the script hold NRST and CHG_INH low on J302 ----
    def gpio_config(self, output_mask: int, push_pull_mask: int = 0) -> None:
        """Bits set in output_mask are outputs (open-drain unless in push_pull_mask)."""
        self.dev.send_feature_report([0x02, output_mask & 0xFF, push_pull_mask & 0xFF, 0x00, 0x00])

    def gpio_set(self, values: int, mask: int) -> None:
        self.dev.send_feature_report([0x04, values & 0xFF, mask & 0xFF])

    # ---- transfers ----
    def _wait(self, timeout_s: float = 0.5) -> int:
        """Poll transfer status until done; return number of bytes read."""
        end = time.monotonic() + timeout_s
        while time.monotonic() < end:
            self.dev.write([0x15, 0x01])
            rep = self.dev.read(64, 100)
            if not rep or rep[0] != 0x16:
                continue
            status = rep[1]
            if status == 0x02:  # complete
                return (rep[5] << 8) | rep[6]
            if status == 0x03:  # error
                raise SMBusError(f"CP2112 transfer error code {rep[2]:#04x}")
            time.sleep(0.002)
        self.dev.write([0x17, 0x01])  # cancel
        raise SMBusError("CP2112 transfer timed out")

    def _write(self, payload: bytes) -> None:
        if not 1 <= len(payload) <= 61:
            raise ValueError("SMBus write must be 1..61 bytes")
        self.dev.write([0x14, self.addr8, len(payload), *payload])
        self._wait()

    def _write_read(self, cmd: int, n: int) -> bytes:
        self.dev.write([0x11, self.addr8, (n >> 8) & 0xFF, n & 0xFF, 0x01, cmd])
        got = self._wait()
        out = bytearray()
        while len(out) < got:
            self.dev.write([0x12, (got >> 8) & 0xFF, got & 0xFF])  # force read response
            rep = self.dev.read(64, 200)
            if not rep or rep[0] != 0x13:
                raise SMBusError("CP2112 gave no read response")
            out += bytes(rep[3 : 3 + rep[2]])
        return bytes(out[:got])

    def _retry(self, fn, *args):
        last = None
        for _ in range(self.retries):
            try:
                return fn(*args)
            except SMBusError as exc:
                last = exc
                time.sleep(0.02)
        raise last

    def read_word(self, cmd):
        raw = self._retry(self._write_read, cmd, 2)
        if len(raw) != 2:
            raise SMBusError("short word read")
        return raw[0] | (raw[1] << 8)

    def write_word(self, cmd, value):
        self._retry(self._write, bytes([cmd, value & 0xFF, (value >> 8) & 0xFF]))

    def read_block(self, cmd):
        raw = self._retry(self._write_read, cmd, 34)  # count byte + up to 32 + slack
        if not raw or raw[0] > len(raw) - 1:
            raise SMBusError("bad block read")
        return bytes(raw[1 : 1 + raw[0]])

    def write_block(self, cmd, data):
        self._retry(self._write, bytes([cmd, len(data), *data]))

    def close(self):
        self.dev.close()
