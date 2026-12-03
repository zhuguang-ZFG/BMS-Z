#!/usr/bin/env python3
"""CC-CV：恒流恒压充电的最小可复现实验（对应第 11 章）。

模型（合成教学参数，不是任何真实电芯的规格）：

    V = OCV(s) + I·R0 + v_pol
    OCV(s) = 3.50 + 0.70·s             s ≤ 0.80（中段）
           = 4.06 + 0.887·(s - 0.80)    s > 0.80（顶部抬升：真实电芯顶部更陡）
    dv_pol/dt = (I·R1 - v_pol) / τ

参数：Q = 2 Ah、R0 = 50 mΩ、R1 = 20 mΩ、τ = 30 s。
CC 段 I = 1C = 2 A；CV 段 V 钳 4.20 V；截止 I < 0.05C = 0.1 A。
对照 BMS-Z 详解③ §1 的示意账：恒流约 1.6 Ah、恒压约 0.3 Ah。
口径与全书一致：**充电为正**。
"""
from __future__ import annotations
import math

Q_AH = 2.0                  # 额定容量 (Ah)
I_CC = 2.0                  # 恒流段电流 (A)，1C
V_CV = 4.20                 # 恒压段钳位电压 (V)
I_CUT = 0.05 * Q_AH         # 截止电流 (A)，0.05C
R0 = 0.050                  # 欧姆内阻 (Ω)
R1 = 0.020                  # 极化内阻 (Ω)
TAU = 30.0                  # 极化时间常数 (s)
S_KINK = 0.80               # OCV 折点：转恒压时刻的 SOC
K_MID = 0.70                # 中段斜率 (V / SOC)
K_TOP = 0.887               # 顶部斜率 (V / SOC)
DT = 1.0                    # 仿真步长 (s)


def ocv(s: float) -> float:
    """教学 OCV (V)：中段 0.70 V/SOC，s>0.80 抬到 0.887 V/SOC。"""
    if s <= S_KINK:
        return 3.50 + K_MID * s
    return 3.50 + K_MID * S_KINK + K_TOP * (s - S_KINK)


def ichg_map(t_c: float, soc: float) -> float:
    """充电地图查表 (A)。示意值，出自 BMS-Z stage-4 §4.7/§4.7b（2 Ah 电芯）。

    行 = 温度窗口，列 = SOC 三档；取格不插值；≥55 °C 停充。
    """
    if t_c < 0.0 or t_c >= 55.0:
        return 0.0
    if t_c < 10.0:
        tiers = (0.2, 0.2, 0.1)
    elif t_c <= 45.0:
        tiers = (1.0, 0.5, 0.2)
    else:
        tiers = (0.5, 0.2, 0.0)
    if soc < 0.70:
        rate = tiers[0]
    elif soc < 0.90:
        rate = tiers[1]
    else:
        rate = tiers[2]
    return rate * Q_AH


def simulate_cccv(t_max_s: float = 7200.0) -> dict:
    """前向欧拉跑一次 CC-CV，窗口含末点，最后一步按剩余时间积分。

    t_max_s 须有限且非负，DT 须有限且为正。i_cut 对应返回的末点；
    t_sw_s / t_cut_s 仅在 switched / completed 为真时表示事件时刻。
    """
    if not math.isfinite(t_max_s) or t_max_s < 0:
        raise ValueError("t_max_s 必须是有限非负秒数")
    if not math.isfinite(DT) or DT <= 0:
        raise ValueError("DT 必须是有限正秒数")
    s = 0.0
    v_pol = 0.0
    ah = 0.0
    t = 0.0
    # --- CC 段：恒流，直到端电压碰 4.20 V ---
    switched = False
    while True:
        # 先判定当前点，再检查窗口：恰在末点发生的切换也应记录。
        if ocv(s) + I_CC * R0 + v_pol >= V_CV:
            switched = True
            break
        if t >= t_max_s:
            break
        t_next = min(t + DT, t_max_s)
        step = t_next - t
        s += I_CC * step / (Q_AH * 3600.0)
        v_pol += (I_CC * R1 - v_pol) / TAU * step
        ah += I_CC * step / 3600.0
        t = t_next
    t_sw, s_sw, ah_cc = t, s, ah
    # --- CV 段：钳 V_CV，电流自衰减，直到 <= I_CUT ---
    completed = False
    i = I_CC
    if switched:
        while True:
            i = max(0.0, (V_CV - ocv(s) - v_pol) / R0)
            if i <= I_CUT:
                completed = True
                break
            if t >= t_max_s:
                break
            t_next = min(t + DT, t_max_s)
            step = t_next - t
            s += i * step / (Q_AH * 3600.0)
            v_pol += (i * R1 - v_pol) / TAU * step
            ah += i * step / 3600.0
            t = t_next
    return {
        "t_sw_s": t_sw, "s_sw": s_sw, "ah_cc": ah_cc,
        "t_cut_s": t, "s_cut": s, "ah_cv": ah - ah_cc, "i_cut": i,
        "switched": switched, "completed": completed,
    }


def main(t_max_s: float | None = None) -> int:
    if t_max_s is None:
        t_max_s = 7200.0
        if I_CC > 0:
            t_max_s = max(t_max_s, 3.0 * Q_AH * 3600.0 / I_CC)
    r = simulate_cccv(t_max_s=t_max_s)
    t_sw_min = r["t_sw_s"] / 60.0
    t_cv_min = (r["t_cut_s"] - r["t_sw_s"]) / 60.0
    frac_cv_time = t_cv_min / (r["t_cut_s"] / 60.0) if r["t_cut_s"] else 0.0
    total_ah = r["ah_cc"] + r["ah_cv"]
    frac_cv_ah = r["ah_cv"] / total_ah if total_ah else 0.0
    print("== CC-CV：恒流恒压充电（合成教学值）==")
    print(f"Q = {Q_AH:g} Ah；CC 段 {I_CC:g} A（{I_CC / Q_AH:g}C）；CV 段 {V_CV:.2f} V；"
          f"截止 {I_CUT:.2f} A（{I_CUT / Q_AH:.2f}C）")

    if not r["switched"]:
        print(f"\n[E1 恒流段] {t_sw_min:.0f} min 内未到 {V_CV:.2f} V；"
              "不能把仿真上限当作转恒压时刻")
    else:
        print(f"\n[E1 恒流段] {t_sw_min:.0f} min 时端电压碰 {V_CV:.2f} V："
              f"SOC 才到 {r['s_sw']:.2f}，灌入 {r['ah_cc']:.2f} Ah——"
              f"电压到 {V_CV:.2f} V 远不等于充满")
        status = "" if r["completed"] else "（尚未截止）"
        print(f"[E2 恒压段] 再花 {t_cv_min:.0f} min{status}，电流从 {I_CC:g} A 衰到 "
              f"{r['i_cut']:.2f} A，只多收 {r['ah_cv']:.2f} Ah——"
              f"占总充入的 {100 * frac_cv_ah:.0f}%，却占总时间的 "
              f"{100 * frac_cv_time:.0f}%——最后一安时最贵")
        if r["completed"]:
            s_wrong = r["s_sw"]
            print(f"[E3 判据] 若把「电压到 {V_CV:.2f} V」当满充：SOC 锚在 {s_wrong:.2f}，"
                  f"少记 {r['ah_cv']:.2f} Ah（{100 * (r['s_cut'] - s_wrong):.0f} 个百分点）；"
                  f"正确判据是 CV 段电流 < {I_CUT / Q_AH:.2f}C（stage-4 §4.8），"
                  f"触发时物理 SOC 真值 {r['s_cut']:.2f}；BMS 按协议把显示 SOC 锚到 100%，"
                  "不是把物理 SOC 改成 1")
        else:
            print("[E3 判据] CV 段尚未达到截止电流；"
                  f"当前物理 SOC {r['s_cut']:.2f} 只是仿真末点，不是满充真值；"
                  "不能按协议把显示 SOC 锚到 100%")

    wall = (V_CV - ocv(0.95)) / (R0 + R1)
    allowed = min(ichg_map(25.0, 0.95), wall)
    print(f"[E4 充电地图] 查表示意（{Q_AH:g} Ah，stage-4 §4.7b）："
          f"-5 °C → {ichg_map(-5.0, 0.30):.1f} A；5 °C → {ichg_map(5.0, 0.30):.1f} A；"
          f"25 °C/50% → {ichg_map(25.0, 0.50):.1f} A；50 °C/50% → "
          f"{ichg_map(50.0, 0.50):.1f} A；60 °C → {ichg_map(60.0, 0.30):.1f} A")
    print(f"          25 °C、SOC 0.95：地图给 {ichg_map(25.0, 0.95):.1f} A，"
          f"电压墙给 {wall:.2f} A——四个约束取最小，这一拍 {allowed:.2f} A，"
          f"被电压墙咬住")

    cutoff_tolerance = max(1e-6, abs(I_CUT) * 0.05)
    checks = [
        ("事件完整", r["switched"] and r["completed"]),
        ("CC 时间-安时账", math.isclose(r["ah_cc"], I_CC * r["t_sw_s"] / 3600.0, abs_tol=1e-9)),
        ("CC SOC-安时账", math.isclose(r["s_sw"] * Q_AH, r["ah_cc"], abs_tol=1e-9)),
        ("CV SOC-安时账", math.isclose((r["s_cut"] - r["s_sw"]) * Q_AH, r["ah_cv"], abs_tol=1e-9)),
        ("截止电流达到当前倍率", abs(r["i_cut"] - I_CUT) <= cutoff_tolerance),
        ("CV 段用时为正", r["completed"] and r["t_cut_s"] > r["t_sw_s"]),
        ("满充附近被电压墙咬住", math.isclose(allowed, wall) and wall < ichg_map(25.0, 0.95)),
        ("地图：冰点以下 0", ichg_map(-5.0, 0.30) == 0.0),
        ("地图：0–10 °C 是 0.2C", abs(ichg_map(5.0, 0.30) - 0.40) < 1e-9),
        ("地图：常温满档 1C", abs(ichg_map(25.0, 0.50) - 2.00) < 1e-9),
        ("地图：高温降档 0.5C", abs(ichg_map(50.0, 0.50) - 1.00) < 1e-9),
        ("地图：55 °C 停充", ichg_map(60.0, 0.30) == 0.0),
    ]
    for name, ok in checks:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}")
    return 0 if all(ok for _, ok in checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
