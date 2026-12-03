"""Independent hand-calculated CAN payloads and malformed-input contracts."""
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

CODE = Path(__file__).resolve().parents[1] / "code"
spec = importlib.util.spec_from_file_location("can_dbc_under_test", CODE / "can_arbitration_dbc.py")
lab = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lab)

STATUS = {"soc": 62, "current": 15.0, "voltage": 400.0,
          "temperature": 35, "fault": 0, "counter": 7}
POSITIVE = bytes.fromhex("3E 96 00 A0 0F 4B 00 07")
NEGATIVE = bytes.fromhex("3E 6A FF A0 0F 4B 00 07")


@pytest.mark.parametrize(("current", "payload"), [(15.0, POSITIVE), (-15.0, NEGATIVE)])
def test_hand_calculated_vectors_in_both_directions(current, payload):
    expected = STATUS | {"current": current}
    assert lab.encode_status(expected) == payload
    assert lab.decode_status(0x180, payload) == pytest.approx(expected)


@pytest.mark.parametrize(("status", "payload"), [
    ({"soc": 0, "current": -3276.8, "voltage": 0, "temperature": -40,
      "fault": 0, "counter": 0}, bytes.fromhex("00 00 80 00 00 00 00 00")),
    ({"soc": 100, "current": 3276.7, "voltage": 6553.5, "temperature": 215,
      "fault": 255, "counter": 255}, bytes.fromhex("64 FF 7F FF FF FF FF FF")),
])
def test_wire_representation_endpoints(status, payload):
    assert lab.encode_status(status) == payload
    assert lab.decode_status(0x180, payload) == pytest.approx(status)


@pytest.mark.parametrize(("field", "value"), [
    ("soc", -1), ("soc", 101), ("soc", 62.5),
    ("current", -3276.9), ("current", 3276.8), ("current", 0.15),
    ("voltage", -0.1), ("voltage", 6553.6), ("voltage", 3.45),
    ("temperature", -41), ("temperature", 216), ("temperature", 35.5),
    ("fault", -1), ("fault", 256), ("counter", 256), ("counter", 1.5),
    ("current", float("nan")), ("voltage", float("inf")),
    ("temperature", float("-inf")), ("soc", True), ("current", "15"),
])
def test_encoder_rejects_range_precision_and_type_errors(field, value):
    with pytest.raises(ValueError, match=field):
        lab.encode_status(STATUS | {field: value})


def test_encoder_requires_exact_signal_set():
    with pytest.raises(ValueError):
        lab.encode_status({key: value for key, value in STATUS.items() if key != "current"})
    with pytest.raises(ValueError):
        lab.encode_status(STATUS | {"typo": 1})


@pytest.mark.parametrize("payload", [b"", POSITIVE[:-1], POSITIVE + b"\x00"])
def test_decoder_requires_exact_length(payload):
    with pytest.raises(ValueError, match="8"):
        lab.decode_status(0x180, payload)


@pytest.mark.parametrize("frame_id", [0x181, -1, 0x800, True, 384.0])
def test_decoder_rejects_unknown_or_malformed_id(frame_id):
    with pytest.raises(ValueError, match="ID"):
        lab.decode_status(frame_id, POSITIVE)


@pytest.mark.parametrize("flag", ["is_extended_id", "is_remote_frame", "is_error_frame", "is_fd"])
def test_decoder_only_accepts_classic_standard_data_frames(flag):
    with pytest.raises(ValueError, match="标准数据帧"):
        lab.decode_status(0x180, POSITIVE, **{flag: True})


def test_decoder_checks_physical_range_after_unpacking():
    with pytest.raises(ValueError, match="soc"):
        lab.decode_status(0x180, bytes([101]) + POSITIVE[1:])


@pytest.mark.parametrize("ids", [[], [-1, 0], [0x800], [True], [1.5]])
def test_arbitration_rejects_non_standard_ids(ids):
    with pytest.raises(ValueError):
        lab.winner(ids)


def test_standard_arbitration_endpoints_and_existing_example():
    assert lab.winner([0x100, 0x200, 0x50]) == 0x50
    assert lab.winner([0x7ff, 0]) == 0


def test_demo_runs_without_site_packages_from_another_directory(tmp_path):
    result = subprocess.run([sys.executable, "-S", str(CODE / "can_arbitration_dbc.py")],
                            cwd=tmp_path, capture_output=True, text=True, encoding="utf-8")
    assert result.returncode == 0, result.stderr
    assert "3E 96 00 A0 0F 4B 00 07" in result.stdout
    assert "3E 6A FF A0 0F 4B 00 07" in result.stdout


def test_requested_crosscheck_fails_clearly_without_dependencies(tmp_path):
    result = subprocess.run([sys.executable, "-S", str(CODE / "can_arbitration_dbc.py"),
                             "--cross-check"], cwd=tmp_path, capture_output=True,
                            text=True, encoding="utf-8")
    assert result.returncode != 0
    assert "requirements-can.txt" in result.stderr
    assert "Traceback" not in result.stderr
