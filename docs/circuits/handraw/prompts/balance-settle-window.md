---
search: false
slug: balance-settle-window
style: FA-029
colors: [C-03, C-15]
frames: 5
caption: 原理示意 / 非实拍
bans: [no-people, no-cartoon-IP, no-live-photo-claim]
kp_id: measurement-budget
source_svg: null
---

# 观察题

均衡关断时，哪一部分立即消失，哪一部分留下慢尾？先区分欧姆跳变与极化状态，再为测量链确定等待窗口。

# 来源与复现

第9章§9.9教学单RC模型；数值实现 `bms-book/code/balance_settle_window.py`。
确定性源 `tools/gen_balance_settle_storyboard.py`；运行 `python tools/gen_balance_settle_storyboard.py --render` 更新五帧SVG/WebP、动画、首末帧与书稿打印副本。仅本地Playwright/Edge与Pillow渲染，未调用外部图像生成。

# 事实表

假设此前极化为零、180 mA恒定均衡足够久；关断后电流归零。R_Ω=100 mΩ为有效测量回路的合成欧姆电阻；R1=15 mΩ、C1=3000 F。

| 量 | 数值 | 依据 |
|---|---|---|
| 导通欧姆项 | 18 mV | I×R_Ω；理想关断时立即消失 |
| 导通稳态极化 | 2.7 mV | I×R1；有限导通时更小 |
| 关断前总偏低 | 20.7 mV | 18+2.7 |
| 时间常数 | 45 s | R1×C1 |
| 45 s极化残差 | 0.993274 mV | 2.7/e |
| 降至2 mV时间 | 13.504707 s | 45 ln(2.7/2) |
| 关断后压差例 | 27.3 mV | 另一串已静置时30−2.7；不能由欧姆项推出12 mV |

# 帧大纲与视觉契约

左右面板纵轴不同并明确标注。左图画关断附近总偏低：20.7 mV跳到2.7 mV。右图画0–135 s极化尾，纵轴0–3 mV；数据直接调用数值模型。

1. 显示导通时20.7 mV的总偏低与模型假设。
2. 显示18 mV欧姆跳变及关断后的2.7 mV慢尾。
3. 标记45 s残差0.993 mV，说明百分比须结合初值。
4. 标记2 mV阈值和13.50 s交点，红色只用于该阈值提示。
5. 保留前述证据，提醒AFE/滤波、开关稳定、此前包电流的极化另计。

全部帧声明“原理示意 / 非实拍”。不用人物、IP、照片感，不声明产品通用等待时间。保留普鲁士蓝与纸底、轻微手绘线条。

# Prompt (EN)

Five deterministic educational panels, FA-029 geometric narrative style. Two explicitly different vertical scales separate the instantaneous ohmic jump from the polarization tail. With 180 mA balancing, 100 milliohm effective ohmic resistance, R1=15 milliohm and C1=3000 F, the total offset drops from 20.7 to 2.7 mV at switch-off. The remaining polarization is 2.7 exp(-t/45) mV. Mark 0.993 mV at 45 seconds and the 2 mV crossing at 13.50 seconds. Prior polarization is zero before long balancing; AFE filtering and previous pack-current history are excluded. Prussian blue on paper; vermilion only for the tolerance threshold. No people, mascots or photographic claims. Label all panels as a synthetic model, not measured hardware or a universal sampling delay.
