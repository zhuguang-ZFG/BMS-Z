"""Optional real-tool checks; CI installs requirements-can and also runs the CLI."""
import importlib.util
from pathlib import Path
import random
import subprocess
import sys

import pytest

CODE = Path(__file__).resolve().parents[1] / "code"
spec = importlib.util.spec_from_file_location("can_dbc_tools_under_test", CODE / "can_arbitration_dbc.py")
lab = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lab)


@pytest.fixture
def message():
    cantools = pytest.importorskip("cantools", reason="可选工具；安装 bms-book/requirements-can.txt")
    return cantools.database.load_file(str(lab.DBC_PATH), strict=True).get_message_by_name("TeachingStatus")


def test_independent_tool_agrees_across_quantized_inputs(message):
    rng = random.Random(20261203)
    for _ in range(128):
        signals = {"soc": rng.randrange(101), "current": rng.randrange(-32768, 32768) / 10,
                   "voltage": rng.randrange(65536) / 10, "temperature": rng.randrange(-40, 216),
                   "fault": rng.randrange(256), "counter": rng.randrange(256)}
        wire = message.encode(signals, strict=True)
        assert lab.encode_status(signals) == wire
        assert lab.decode_status(0x180, wire) == pytest.approx(signals)
        assert message.decode(wire, allow_excess=False, allow_truncated=False) == pytest.approx(signals)


@pytest.mark.parametrize("payload", [b"", bytes(7), bytes(9)])
def test_external_decoder_rejects_wrong_lengths(message, payload):
    from cantools.database.errors import DecodeError

    with pytest.raises(DecodeError):
        message.decode(payload, allow_excess=False, allow_truncated=False)


@pytest.mark.parametrize(("field", "value"), [("soc", 101), ("current", -3276.9),
                                               ("voltage", 6553.6), ("temperature", -41)])
def test_dbc_itself_declares_the_signal_ranges(message, field, value):
    from cantools.database.errors import EncodeError

    with pytest.raises(EncodeError):
        message.encode(lab.EXAMPLE | {field: value}, strict=True)


def test_real_virtual_bus_crosscheck_and_cleanup(message):
    from can.interfaces.virtual import channels

    before = set(channels)
    result = lab.cross_check()
    assert result["vectors"] == 4
    assert result["cantools"] and result["python-can"]
    assert set(channels) == before


def test_changed_dbc_is_detected_and_virtual_buses_are_closed(message, tmp_path, monkeypatch):
    from can.interfaces.virtual import channels

    changed = tmp_path / "changed.dbc"
    changed.write_text(lab.DBC_PATH.read_text(encoding="utf-8").replace("(1,-40)", "(1,-39)"),
                       encoding="utf-8")
    monkeypatch.setattr(lab, "DBC_PATH", changed)
    before = set(channels)
    with pytest.raises(RuntimeError, match="手算字节"):
        lab.cross_check()
    assert set(channels) == before


def test_crosscheck_cli_uses_file_relative_dbc_path(message, tmp_path):
    result = subprocess.run([sys.executable, str(CODE / "can_arbitration_dbc.py"), "--cross-check"],
                            cwd=tmp_path, capture_output=True, text=True, encoding="utf-8")
    assert result.returncode == 0, result.stderr
    assert "[PASS] 4 hand vectors + DBC + virtual bus" in result.stdout
