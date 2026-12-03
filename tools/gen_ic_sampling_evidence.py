"""Render chapter 15's synthetic IC experiment with Matplotlib."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "bms-book/code"))
from ic_sampling_evidence import build_report  # noqa: E402


def render(report, out):
    palette = json.loads((ROOT / "tools/visual_palette.json").read_text(encoding="utf-8"))["light"]
    colors = [palette["muted"], palette["accent"], palette["technical"]["red"]]
    available = {font.name for font in font_manager.fontManager.ttflist}
    fonts = [name for name in ("Microsoft YaHei", "Noto Sans CJK SC", "SimHei") if name in available]
    if not fonts:
        raise RuntimeError("Install a CJK font before rendering the publication figure")
    settings = {
        "font.family": [fonts[0], "DejaVu Sans"],
        "font.size": 12, "svg.fonttype": "none", "svg.hashsalt": "ic-sampling-evidence-v1",
        "axes.unicode_minus": False, "text.color": palette["ink"],
        "axes.labelcolor": palette["ink"], "xtick.color": palette["ink"],
        "ytick.color": palette["ink"], "axes.edgecolor": palette["line_strong"],
    }
    with plt.rc_context(settings):
        fig, ax = plt.subplots(figsize=(9.6, 7.4))
        fig.patch.set_facecolor(palette["paper"])
        ax.set_facecolor(palette["paper"])
        fig.subplots_adjust(left=.11, right=.96, top=.82, bottom=.43)
        fig.text(.06, .94, "平滑能稳住峰位，也会改变峰高", fontsize=21, weight="bold")
        fig.text(.06, .89, "5 mV 网格 · 容量端点噪声 0.2 mAh · 固定首条样本与 2000 次配对试验", fontsize=11)
        voltage = np.asarray(report["voltage_v"])
        selected = (voltage >= 3.28) & (voltage <= 3.52)
        ax.plot(voltage[selected], np.asarray(report["point_truth_ah_per_v"])[selected],
                color=palette["ink"], lw=2, ls="--", label="点值真值", gid="point-truth")
        for row, color in zip(report["smoothing"], colors, strict=True):
            window = row["window_points"]
            curve = np.asarray(report["curves"][str(window)]["noisy"])
            label = "未平滑" if not window else f"{window} 点 / {row['span_mv']:g} mV"
            ax.plot(voltage[selected], curve[selected], color=color, lw=1.5,
                    label=label, gid=f"noisy-window-{window}")
        ax.set(xlabel="电压 / V", ylabel="dQ/dV / (Ah/V)", xlim=(3.28, 3.52), ylim=(-.10, 1.42))
        ax.grid(axis="y", alpha=.25)
        ax.legend(loc="upper right", fontsize=10, frameon=False)
        ax.spines[["top", "right"]].set_visible(False)
        columns = [.07, .43, .65, .82]
        for x, label in zip(columns, ["处理方式", "峰位偏差", "峰位标准差", "无噪声峰高误差"], strict=True):
            fig.text(x, .325, label, fontsize=11, weight="bold")
        for index, (row, color) in enumerate(zip(report["smoothing"], colors, strict=True)):
            y = .275 - index * .055
            label = "段均值，未平滑" if not row["window_points"] else f"三阶 SG，{row['window_points']} 点"
            for x, value in zip(columns, [label, f"{row['peak_bias_mv']:+.2f} mV",
                                         f"{row['peak_std_mv']:.2f} mV",
                                         f"{row['noiseless_height_error_pct']:+.2f}%"], strict=True):
                fig.text(x, y, value, fontsize=12, color=color)
        fig.text(.06, .09, "峰位统计包含三点抛物线定位；峰高误差来自无噪声对照，单独显示处理偏差。", fontsize=10)
        fig.text(.06, .045, "合成教学实验 · 固定搜索窗 3.30–3.50 V · seed=1515 · 非真实电芯精度", fontsize=10)
        out.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(out, format="svg", metadata={"Date": None, "Title": "增量容量的平滑取舍",
                    "Description": "同一容量噪声样本，比较未平滑、50mV与200mV平滑窗。更宽窗口降低峰位散布，但压低峰高。"})
        plt.close(fig)
    # Standalone accessible title; the numerical figure is generated above.
    svg = out.read_text(encoding="utf-8")
    medium, wide = report["smoothing"][1:]
    svg = svg.replace('version="1.1">', 'version="1.1" role="img" aria-labelledby="ic-title ic-desc">\n'
                      '<title id="ic-title">平滑能稳住峰位，也会改变峰高</title>\n'
                      f'<desc id="ic-desc">配对合成试验。{medium["span_mv"]:g}mV窗峰位标准差约'
                      f'{medium["peak_std_mv"]:.2f}mV；{wide["span_mv"]:g}mV窗的无噪声峰高误差'
                      f'{wide["noiseless_height_error_pct"]:.2f}%。噪声模型和处理配置见正文。</desc>', 1)
    out.write_text(svg, encoding="utf-8", newline="\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "bms-book/assets/ic-sampling-evidence.svg")
    parser.add_argument("--report", type=Path, help="复用已保存的实验 JSON")
    args = parser.parse_args()
    report = json.loads(args.report.read_text(encoding="utf-8")) if args.report else build_report()
    render(report, args.out)
    print(args.out)


if __name__ == "__main__":
    main()
