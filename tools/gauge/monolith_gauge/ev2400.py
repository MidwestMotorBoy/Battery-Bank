"""TI EV2400 through bq80xrw.dll, the library BQStudio itself ships.

The DLL is 32-bit, so a 64-bit Python cannot load it. `transport.EV2400` runs
this file as a helper under a 32-bit Python (`python32` in bench.yaml) and talks
to it over stdin/stdout, one JSON object per line. Under a 32-bit Python the
transport loads the DLL in-process instead. Standard library only, so the
helper needs nothing installed.

TI does not publish the DLL's C interface. The signatures below were read from
the DLL's own code (cdecl, every function returns 0 on success):

    int OpenDeviceA(const char *board)
    int CloseDeviceA(void)
    int GetAllFreeBoards(int n, int *count, char *names, int names_size)   NUL-separated
    int ReadSMBusWord(short cmd, short *word, short addr)
    int WriteSMBusWord(short cmd, short word, short addr)
    int ReadSMBusBlock(short cmd, unsigned char *buf, short *len, short addr)
    int WriteSMBusBlock(short cmd, unsigned char *data, short len, short addr)

The address is the 8-bit one: reads go to 0x17 and writes to 0x16 for the gauge
at 7-bit 0x0B, as BQStudio ("Addr: 0x17") and TI's own ActiveX samples do.
I2CPower (adapter VOUT) is never called.
"""
from __future__ import annotations

import ctypes
import json
import os
import struct
import sys

DEFAULT_DLL = r"C:\ti\BatteryManagementStudio\bq80xrw.dll"


class EV2400Error(IOError):
    """A DLL call returned a non-zero status."""

    def __init__(self, what: str, status: int):
        super().__init__(f"EV2400 {what} failed, status {status}")
        self.what, self.status = what, status


def is_32bit() -> bool:
    return struct.calcsize("P") == 4


def load_dll(path: str = DEFAULT_DLL):
    """Load bq80xrw.dll and declare the calls used here."""
    if not is_32bit():
        raise OSError("bq80xrw.dll is 32-bit: load it from a 32-bit Python")
    d = os.path.dirname(path)
    if hasattr(os, "add_dll_directory"):
        os.add_dll_directory(d)  # bq80xrw.dll loads bq80xusb.dll from the same folder
    lib = ctypes.CDLL(path)
    S, I = ctypes.c_short, ctypes.c_int
    PS, PB = ctypes.POINTER(ctypes.c_short), ctypes.POINTER(ctypes.c_ubyte)
    lib.OpenDeviceA.argtypes, lib.OpenDeviceA.restype = [ctypes.c_char_p], I
    lib.CloseDeviceA.argtypes, lib.CloseDeviceA.restype = [], I
    lib.GetAllFreeBoards.argtypes = [I, ctypes.POINTER(I), ctypes.c_char_p, I]
    lib.GetAllFreeBoards.restype = I
    lib.ReadSMBusWord.argtypes, lib.ReadSMBusWord.restype = [S, PS, S], I
    lib.WriteSMBusWord.argtypes, lib.WriteSMBusWord.restype = [S, S, S], I
    lib.ReadSMBusBlock.argtypes, lib.ReadSMBusBlock.restype = [S, PB, PS, S], I
    lib.WriteSMBusBlock.argtypes, lib.WriteSMBusBlock.restype = [S, PB, S, S], I
    return lib


class Bq80xRW:
    """The four SMBus calls on one opened EV2400. `lib` is the loaded DLL (or a fake)."""

    def __init__(self, lib, addr7: int = 0x0B, board: str | None = None):
        self.lib = lib
        self.rd, self.wr = (addr7 << 1) | 1, addr7 << 1
        self.board = board or self.free_boards()[0]
        st = lib.OpenDeviceA(self.board.encode())
        if st:
            raise EV2400Error(f"OpenDeviceA({self.board!r})", st)

    def free_boards(self) -> list[str]:
        count = ctypes.c_int(0)
        buf = ctypes.create_string_buffer(4096)
        st = self.lib.GetAllFreeBoards(8, ctypes.byref(count), buf, len(buf))
        names = [n.decode(errors="replace") for n in buf.raw.split(b"\0") if n.strip()]
        if st or not names:
            raise EV2400Error("GetAllFreeBoards (no free EV2400: plugged in? BQStudio closed?)", st or -1)
        return names

    def read_word(self, cmd: int) -> int:
        w = ctypes.c_short(0)
        st = self.lib.ReadSMBusWord(cmd, ctypes.byref(w), self.rd)
        if st:
            raise EV2400Error(f"ReadSMBusWord({cmd:#04x})", st)
        return w.value & 0xFFFF

    def write_word(self, cmd: int, value: int) -> None:
        v = value & 0xFFFF
        st = self.lib.WriteSMBusWord(cmd, v - 0x10000 if v & 0x8000 else v, self.wr)
        if st:
            raise EV2400Error(f"WriteSMBusWord({cmd:#04x})", st)

    def read_block(self, cmd: int) -> bytes:
        buf = (ctypes.c_ubyte * 512)()
        n = ctypes.c_short(0)
        st = self.lib.ReadSMBusBlock(cmd, buf, ctypes.byref(n), self.rd)
        if st:
            raise EV2400Error(f"ReadSMBusBlock({cmd:#04x})", st)
        if not 0 <= n.value <= 512:
            raise EV2400Error(f"ReadSMBusBlock({cmd:#04x}) length {n.value}", -1)
        return bytes(buf[: n.value])

    def write_block(self, cmd: int, data: bytes) -> None:
        if not 1 <= len(data) <= 32:
            raise ValueError("SMBus block writes are 1..32 bytes")
        buf = (ctypes.c_ubyte * len(data))(*data)
        st = self.lib.WriteSMBusBlock(cmd, buf, len(data), self.wr)
        if st:
            raise EV2400Error(f"WriteSMBusBlock({cmd:#04x})", st)

    def close(self) -> None:
        self.lib.CloseDeviceA()


# ---- helper process: one JSON request per line in, one reply per line out ----
OPS = ("read_word", "write_word", "read_block", "write_block")


def handle(dev: Bq80xRW, req: dict) -> dict:
    op = req.get("op")
    try:
        if op == "read_word":
            return {"ok": dev.read_word(req["cmd"])}
        if op == "write_word":
            dev.write_word(req["cmd"], req["value"])
            return {"ok": None}
        if op == "read_block":
            return {"ok": dev.read_block(req["cmd"]).hex()}
        if op == "write_block":
            dev.write_block(req["cmd"], bytes.fromhex(req["data"]))
            return {"ok": None}
        return {"error": f"unknown op {op!r}", "fatal": True}
    except EV2400Error as e:
        return {"error": e.what, "status": e.status}
    except (KeyError, ValueError, TypeError) as e:
        return {"error": f"bad request: {e}", "fatal": True}


def serve(dev: Bq80xRW, inp, out) -> None:
    out.write(json.dumps({"ready": dev.board}) + "\n")
    out.flush()
    for line in inp:
        if not line.strip():
            continue
        req = json.loads(line)
        if req.get("op") == "close":
            break
        out.write(json.dumps(handle(dev, req)) + "\n")
        out.flush()
    dev.close()


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="EV2400 helper for monolith_gauge (32-bit Python)")
    ap.add_argument("--dll", default=DEFAULT_DLL)
    ap.add_argument("--board", default=None)
    ap.add_argument("--addr", type=lambda s: int(s, 0), default=0x0B, help="7-bit target address")
    a = ap.parse_args(argv)
    try:
        dev = Bq80xRW(load_dll(a.dll), a.addr, a.board)
    except (OSError, EV2400Error) as e:
        print(json.dumps({"error": str(e), "fatal": True}), flush=True)
        return 1
    serve(dev, sys.stdin, sys.stdout)
    return 0


if __name__ == "__main__":
    sys.exit(main())
