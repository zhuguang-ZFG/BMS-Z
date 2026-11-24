"""第 15 章的 dQ/dV 取数口径：点采样与段均值重建是两回事。

§15.3 的 1.1995/1.1969/1.1876/1.1518 来自 (Q(V)-Q(V-h))/h 的段均值，
不是 ic_fresh() 逐点取值；E1 的点采样峰高仍是 1.20/0.70。两处一起钉住，
免得有人把段均值的读数写回点采样那张图。
"""
import importlib.util
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1] / "code"


def load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def ic():
    return load("ic_dv")


def test_point_sampling_keeps_the_nominal_peaks(ic):
    """E1 的身份不动：按公式逐点取值，3.40/3.68 V 的峰高是 1.20/0.70。"""
    vs = ic.make_grid()
    fs = [ic.ic_fresh(v) for v in vs]
    peaks = ic.find_peaks(vs, fs)
    assert peaks[0][0] == pytest.approx(ic.MU1, abs=1e-9)
    assert peaks[0][1] == pytest.approx(ic.A1, abs=1e-6)  # 另一座高斯在此处留 ~1e-7
    assert peaks[1][0] == pytest.approx(ic.MU2, abs=1e-9)
    assert peaks[1][1] == pytest.approx(ic.A2, abs=1e-6)


@pytest.mark.parametrize("h_mv, expected", [
    (2, 1.1995),
    (5, 1.1969),
    (10, 1.1876),
    (20, 1.1518),
])
def test_segment_mean_peak_height_matches_chapter_15(ic, h_mv, expected):
    """§15.3 四档步长的峰高：从 3.20 V 起，(Q(V)-Q(V-h))/h 的段均值。"""
    h = h_mv / 1000
    grid = [ic.V_LO + i * h for i in range(round((ic.V_HI - ic.V_LO) / h) + 1)]
    assert max(ic.ic_seg_mean(grid, h)) == pytest.approx(expected, abs=5e-5)


def test_segment_mean_underestimates_and_converges(ic):
    """段均值只会压矮峰，步长越大越矮，细网格回到真值。"""
    peaks = []
    for h in (0.020, 0.010, 0.005, 0.002):
        grid = [ic.V_LO + i * h for i in range(round((ic.V_HI - ic.V_LO) / h) + 1)]
        peaks.append(max(ic.ic_seg_mean(grid, h)))
    assert peaks == sorted(peaks)          # 步长减半，峰高单调回升
    assert peaks[-1] < ic.A1               # 有限步长仍低于真值
    assert ic.A1 - peaks[-1] < 0.001       # 2 mV 已足够接近 1.2000


def test_charge_is_the_analytic_integral_of_ic_fresh(ic):
    """Q 的解析式要等于梯形数值积分，否则段均值那笔账失去依据。"""
    h = 0.001
    lo, hi = ic.V_LO, 3.40
    n = round((hi - lo) / h)
    trap = sum((ic.ic_fresh(lo + i * h) + ic.ic_fresh(lo + (i + 1) * h)) / 2 * h
               for i in range(n))
    assert ic.ic_charge(hi) == pytest.approx(trap, abs=1e-5)
