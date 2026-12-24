"""EV2400 transport against a fake bq80xrw.dll that wraps the simulated gauge."""
import ctypes
import io
import json

import pytest

from monolith_gauge import ev2400
from monolith_gauge.bq40z50 import Gauge
from monolith_gauge.sim import SimBench
from monolith_gauge.transport import EV2400, SMBusError, _Helper


def _obj(p):
    """The ctypes object behind a byref() argument."""
    return p._obj if hasattr(p, "_obj") else p


class FakeLib:
    """bq80xrw.dll calls with the DLL's argument conventions, on a simulated gauge.
    Reads must use the 8-bit read address 0x17, writes 0x16."""

    def __init__(self, target, fail_next=0, boards=b"EV2400-FAKE1\0"):
        self.t, self.fail_next, self.boards = target, fail_next, boards
        self.opened = None
        self.calls = []
        self.at_rate = 0  # AtRate (0x04) is RAM in the gauge; the simulator does not model it

    def _fail(self):
        if self.fail_next:
            self.fail_next -= 1
            return True
        return False

    def GetAllFreeBoards(self, n, count, names, size):
        _obj(count).value = 1
        ctypes.memmove(names, self.boards, len(self.boards))
        return 0

    def OpenDeviceA(self, name):
        self.opened = name
        return 0

    def CloseDeviceA(self):
        self.opened = None
        return 0

    def ReadSMBusWord(self, cmd, word, addr):
        self.calls.append(("rw", cmd, addr))
        if addr != 0x17 or self._fail():
            return 2
        v = self.at_rate if cmd == 0x04 else self.t.read_word(cmd)
        _obj(word).value = v - 0x10000 if v & 0x8000 else v
        return 0

    def WriteSMBusWord(self, cmd, word, addr):
        self.calls.append(("ww", cmd, word, addr))
        if addr != 0x16 or self._fail():
            return 2
        assert -0x8000 <= word <= 0x7FFF, "a short must reach the DLL"
        if cmd == 0x04:
            self.at_rate = word & 0xFFFF
        else:
            self.t.write_word(cmd, word & 0xFFFF)
        return 0

    def ReadSMBusBlock(self, cmd, buf, n, addr):
        self.calls.append(("rb", cmd, addr))
        if addr != 0x17 or self._fail():
            return 2
        data = self.t.read_block(cmd)
        for i, b in enumerate(data):
            buf[i] = b
        _obj(n).value = len(data)
        return 0

    def WriteSMBusBlock(self, cmd, data, n, addr):
        self.calls.append(("wb", cmd, bytes(data[:n]), addr))
        if addr != 0x16 or self._fail():
            return 2
        self.t.write_block(cmd, bytes(data[:n]))
        return 0


@pytest.fixture
def sim():
    return SimBench()


def ev_on(sim, **kw):
    lib = FakeLib(sim.gauge, **kw)
    return lib, EV2400(backend=ev2400.Bq80xRW(lib), sleep=lambda s: None)


def test_opens_the_first_free_board(sim):
    lib, t = ev_on(sim)
    assert lib.opened == b"EV2400-FAKE1"
    t.close()
    assert lib.opened is None


def test_gauge_reads_match_the_direct_transport(sim):
    lib, t = ev_on(sim)
    direct, via = Gauge(sim.gauge, sleep=sim.clock.sleep), Gauge(t, sleep=sim.clock.sleep)
    assert abs(via.voltage_mv() - direct.voltage_mv()) <= 10  # the simulator adds ADC noise
    assert all(abs(a - b) <= 3 for a, b in zip(via.cell_voltages_mv(), direct.cell_voltages_mv()))
    assert via.device_type() == direct.device_type()
    assert via.firmware_version() == direct.firmware_version()
    assert via.df_get("Design Capacity mAh") == direct.df_get("Design Capacity mAh")
    # MAC goes out as a block write to 0x44 at 0x16, the reply comes from 0x17
    assert ("wb", 0x44, bytes([0x01, 0x00]), 0x16) in lib.calls


def test_word_write_reaches_the_dll_as_a_signed_short(sim):
    lib, t = ev_on(sim)
    t.write_word(0x04, 0xFFF6)  # AtRate -10 mA
    assert ("ww", 0x04, -10, 0x16) in lib.calls
    assert t.read_word(0x04) == 0xFFF6


def test_data_flash_write_round_trips(sim):
    _, t = ev_on(sim)
    g = Gauge(t, sleep=sim.clock.sleep)
    g.df_set("Design Capacity mAh", 6500)
    assert g.df_get("Design Capacity mAh") == 6500


def test_retries_then_succeeds(sim):
    lib, t = ev_on(sim, fail_next=2)
    assert abs(t.read_word(0x09) - sim.gauge.read_word(0x09)) <= 10


def test_gives_up_after_three_tries(sim):
    lib, t = ev_on(sim, fail_next=5)
    with pytest.raises(SMBusError, match="ReadSMBusWord"):
        t.read_word(0x09)


def test_no_free_board_is_a_clear_error(sim):
    with pytest.raises(ev2400.EV2400Error, match="BQStudio closed"):
        ev2400.Bq80xRW(FakeLib(sim.gauge, boards=b"\0"))


def test_block_write_length_is_checked(sim):
    _, t = ev_on(sim)
    with pytest.raises(ValueError):
        t.write_block(0x44, bytes(33))


def test_helper_protocol_round_trip(sim):
    lib = FakeLib(sim.gauge, fail_next=1)
    dev = ev2400.Bq80xRW(lib)
    reqs = [{"op": "read_word", "cmd": 0x09}, {"op": "read_word", "cmd": 0x09},
            {"op": "write_block", "cmd": 0x44, "data": "0100"}, {"op": "read_block", "cmd": 0x44},
            {"op": "nope"}, {"op": "close"}]
    out = io.StringIO()
    ev2400.serve(dev, io.StringIO("".join(json.dumps(r) + "\n" for r in reqs)), out)
    reps = [json.loads(x) for x in out.getvalue().splitlines()]
    assert reps[0] == {"ready": "EV2400-FAKE1"}
    assert reps[1]["status"] == 2 and "ReadSMBusWord" in reps[1]["error"]
    assert abs(reps[2]["ok"] - sim.gauge.read_word(0x09)) <= 10
    assert reps[3] == {"ok": None}
    assert bytes.fromhex(reps[4]["ok"])[:2] == bytes([0x01, 0x00])
    assert reps[5]["fatal"]
    assert lib.opened is None  # closed on "close"


class _FakePopen:
    """Stands in for the 32-bit helper process: runs ev2400.handle in-process."""

    def __init__(self, dev):
        self.dev, self.replies = dev, [json.dumps({"ready": dev.board}) + "\n"]
        outer = self

        class In:
            def write(self, s):
                req = json.loads(s)
                if req["op"] != "close":
                    outer.replies.append(json.dumps(ev2400.handle(outer.dev, req)) + "\n")

            def flush(self):
                pass

        class Out:
            def readline(self):
                return outer.replies.pop(0) if outer.replies else ""

        self.stdin, self.stdout = In(), Out()

    def wait(self, timeout=None):
        return 0

    def kill(self):
        pass


def test_helper_transport_with_retry(sim, monkeypatch):
    import subprocess
    lib = FakeLib(sim.gauge, fail_next=1)
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **k: _FakePopen(ev2400.Bq80xRW(lib)))
    t = EV2400(backend=_Helper("python32.exe", 0x0B, None, None), sleep=lambda s: None)
    g = Gauge(t, sleep=sim.clock.sleep)
    assert abs(g.voltage_mv() - sim.gauge.read_word(0x09)) <= 10
    assert g.device_type() == Gauge(sim.gauge).device_type()


def test_64bit_python_without_python32_is_refused(monkeypatch):
    monkeypatch.setattr(ev2400, "is_32bit", lambda: False)
    with pytest.raises(SMBusError, match="python32"):
        EV2400()
