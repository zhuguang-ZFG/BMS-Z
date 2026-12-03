"""Chinese audit output survives inherited Windows console settings."""
import importlib.util
import os
from pathlib import Path
import sys
from unittest.mock import patch

BOOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BOOK))
SPEC = importlib.util.spec_from_file_location("check_output_build", BOOK / "build.py")
build = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(build)


def test_audit_captures_chinese_stdout_stderr_and_keeps_failure_status():
    code = "import sys; print('检查通过'); print('源稿未同步', file=sys.stderr); sys.exit(7)"
    with patch.dict(os.environ, {"PYTHONUTF8": "0", "PYTHONIOENCODING": "ascii"}):
        result = build.capture_check([sys.executable, "-c", code], BOOK)
    assert result.returncode == 7
    assert result.stdout.strip() == "检查通过"
    assert result.stderr.strip() == "源稿未同步"


def test_nested_python_audit_inherits_utf8():
    nested = "print('字体覆盖检查')"
    code = f"import subprocess,sys; subprocess.run([sys.executable, '-c', {nested!r}], check=True)"
    with patch.dict(os.environ, {"PYTHONUTF8": "0", "PYTHONIOENCODING": "ascii"}):
        result = build.capture_check([sys.executable, "-c", code], BOOK)
    assert result.returncode == 0
    assert result.stdout.strip() == "字体覆盖检查"
    assert result.stderr == ""
