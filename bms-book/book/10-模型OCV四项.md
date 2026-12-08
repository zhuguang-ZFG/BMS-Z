# 第 10 章 模型：一条 OCV 曲线的四项

::: story 现场
均衡解决的是电芯之间的差异；这一章回到单颗电芯，看它的电压能告诉我们什么。BMS-Z 的合成电芯用一行公式定义 OCV 与 SOC 的关系：

```python
3.2 + 0.8*soc + 0.20*tanh((soc-0.05)*30) + 0.05*tanh((soc-0.90)*15)
```

SOC 0.5 时手算 3.7500 V，代码算出的也是 3.7500 V；SOC 0.05 处斜率冲到 **6.800 V/SOC**，中段回落到 **0.800**。同一个 1 mV 噪声，在陡处只换到很少的 SOC，在合成电芯的平台区却能换走一大截。EKF 的观测矩阵 $C=\mathrm{dOCV}/\mathrm{dSOC}$ 要的就是这个数。
:::

模型把内部状态换算成可测端电压。每一项都要能说清来源：平衡电压、欧姆压降、极化动态和路径历史分别由什么数据约束。

> **难度**：L2 进阶
> **先修**：第 5 章的测量链、第 1 章的极化直觉。
> **学完你应能**：指出 OCV 四项各管曲线哪一段，并从残差看出参数写错。

::: chapter-route 阅读路径

- **第一次主线**：先读 §10.1 和 §10.4。看懂四项分别影响曲线哪一段，以及参数写错后残差会怎样暴露。
- **第二遍深挖**：再读 §10.2、§10.3 与 §10.5，补齐 R0、RC、斜率和模型适用边界。
- **动手验证**：运行章内交互与章末代码，只改一项参数，先预测哪一段曲线会变。
:::

**先自己判断**　同样 5 mV 的电压误差，落在 OCV 陡坡和平台区，哪一处造成的 SOC 不确定度更大？

## 10.1 四项各管一段

**表 10-1**　合成 OCV 曲线四项在 SOC 0.5 的贡献（`code/soc/compare.py` 合成电芯口径）

| 项 | 作用 | 在 SOC 0.5 的贡献 |
|---|---|---|
| `3.2` | 基准平台 | 3.2000 V |
| `0.8*soc` | 中段斜率 | 0.4000 V |
| `0.20*tanh((soc-0.05)*30)` | 低 SOC 抬头 | 0.2000 V（已饱和） |
| `0.05*tanh((soc-0.90)*15)` | 高 SOC 抬头 | −0.0500 V |

四项相加为 3.7500 V，但常数 `3.2` 不是 SOC=0 时的电压。此时低端项为 0.20·tanh(−1.5) = −0.1810 V，尚未到 −0.20 V 的极限；高端项约为 −0.0500 V。SOC=0 处的实际 OCV 是 3.2000 − 0.1810 − 0.0500 = **2.9690 V**。

这条合成曲线中段斜率约为 0.800 V/SOC；两个 tanh 项使 SOC 0.05 和 0.90 附近的斜率增大。这是演示用的函数形状，不能据此给真实电芯划定化学安全边界。SOC 0.05 处斜率为 6.800 V/SOC，是中段的 8.5 倍；同样的电压误差，在这里换算出的局部 SOC 误差约为中段的八分之一。EKF 观测矩阵中的 $C=\mathrm{dOCV}/\mathrm{dSOC}$ 用的正是这个局部斜率；实际修正还取决于噪声、极化状态和协方差，见第 27 章。

<figure>
<img src="../assets/ocv-four-terms.svg" alt="左图：合成 OCV 由基准 3.2 V、中段斜率 0.8·soc、低端 tanh 与高端 tanh 四项依次叠出，SOC 0.5 处为 3.7500 V，SOC 0 处为 2.9690 V；右图：斜率 dOCV/dSOC 在 SOC 0.05 冲到 6.8 V/SOC、中段 0.8 V/SOC，同一 5 mV 误差分别换算 0.07 与 0.63 个百分点 SOC">
<figcaption>图 10-1　左图逐项叠加 OCV，右图给出局部斜率。数据来自 <code>code/soc/cell_model.py</code> 的 <code>ocv()</code> 与 <code>docv_dsoc()</code>；5 mV 的局部 SOC 换算量等于 5 mV 除以斜率。比较右图中段与两端，同样的电压误差会换算成多大的 SOC 差？</figcaption>
</figure>

把 5 mV 分别除以 6.800 和 0.800 V/SOC，局部换算量约为 0.07 和 0.63 个百分点。斜率越大，这项电压误差对应的 SOC 区间越小；这仍不是滤波器的最终误差界。

::: principle 一句话
四项各有职责：常数给基准，中段斜率控制平台倾角，两个 tanh 描述两端膝区。拟合后仍要逐项核对符号、量级和适用区间。
:::

<figure><img src="../assets/concepts/10-model-stunt-double.svg" alt="手绘示意图：一颗卷绕电芯立在试镜大镜旁，镜内自上而下站着四位替身：带极耳的恒压块、一根短棒、一对之字弹簧、一只储能罐；蓝色虚线把真身、镜面与工程师手里的图纸卷连成一份约定。" width="960" height="560">
<figcaption>图 10-2　模型不是真身，是按约定替真身出场的四位替身：OCV 给基准、R0 管立刻压降、RC 对管拖尾、电容管缓慢漂移。替身只承诺这四条规矩，其余行为一概不负责。用模型之前，先想清楚你让它替的是哪一段。</figcaption>
</figure>

### 第二遍：改变 OCV 参数并比较误差

<section class="book-lab ocv-lab" data-book-lab="ocv" v-book-lab aria-label="OCV 曲线与电压误差交互实验">
<p class="ocv-kicker">亲手试一试 · 一样的误差，两种结果</p>
<h4>同样差 5 mV，SOC 会差多少？</h4>
<p class="ocv-prompt"><strong>先猜：</strong>中段斜率参数为 0.80 V/SOC 时，同样的 5 mV 电压误差，在陡坡（SOC 0.05）与平台（SOC 0.50），哪处换算出的 SOC 差更大？</p>
<div data-lab-interactive hidden>
<div class="ocv-answers" role="group" aria-label="选择你的预测">
<button type="button" data-ocv-answer="steep">陡坡处更大</button><button type="button" data-ocv-answer="plateau">平台处更大</button><button type="button" data-ocv-answer="same">两处一样大</button>
</div>
<p data-ocv-feedback role="status" aria-atomic="true"></p>
<div class="lab-controls">
<label>SOC（0–1）<input type="range" data-param="soc" min="0" max="1" step="0.01" value="0.50" disabled></label>
<label>中段斜率参数（V/SOC）<input type="range" data-param="slope" min="0.05" max="1.20" step="0.05" value="0.80" disabled></label>
</div>
<div class="ocv-presets"><button type="button" data-ocv-soc="0.05">看陡坡 0.05</button><button type="button" data-ocv-soc="0.50">看平台 0.50</button><button type="button" data-lab-reset>重新开始</button></div>
<p class="ocv-live" data-ocv-live aria-live="polite" aria-atomic="true"></p>
</div>
<p>当前 SOC <output data-output="soc">0.50</output> · 中段斜率参数 <output data-output="slope">0.80</output> V/SOC</p>
<div class="ocv-panels">
<div class="ocv-panel">
<p><strong>① 电压走到哪里了</strong></p>
<svg class="ocv-chart" viewBox="0 0 400 280" role="img" aria-label="合成 OCV 曲线，圆圈标出 SOC 0.05，方框标出 SOC 0.50，实心点为当前位置" fill="currentColor" font-size="18">
<desc>横轴 SOC 0 到 1，纵轴电压 2.8 到 4.7 V，坐标范围固定。空心圆和方框标记两个比较位置，实心点随 SOC 移动。</desc>
<path d="M50 44H370M50 134H370M50 224H370" fill="none" stroke="currentColor" stroke-opacity="0.18"/>
<path d="M50 44V224H370" fill="none" stroke="currentColor" stroke-width="1.5"/>
<path d="M66 44V224M210 44V224" fill="none" stroke="currentColor" stroke-dasharray="3 5" stroke-opacity="0.4"/>
<text x="16" y="26">OCV / V</text><text x="8" y="50">4.7</text><text x="2" y="140">3.75</text><text x="8" y="230">2.8</text>
<text x="50" y="249" text-anchor="middle">0</text><text x="210" y="249" text-anchor="middle">0.5</text><text x="370" y="249" text-anchor="middle">1</text><text x="370" y="275" text-anchor="end">SOC →</text>
<polyline class="ocv-curve" data-ocv-curve points="50.000,207.992 53.200,205.880 56.400,202.898 59.600,198.744 62.800,193.330 66.000,187.053 69.200,180.775 72.400,175.361 75.600,171.207 78.800,168.225 82.000,166.113 85.200,164.566 88.400,163.360 91.600,162.351 94.800,161.455 98.000,160.620 101.200,159.820 104.400,159.039 107.600,158.268 110.800,157.503 114.000,156.742 117.200,155.982 120.400,155.222 123.600,154.464 126.800,153.706 130.000,152.948 133.200,152.190 136.400,151.432 139.600,150.674 142.800,149.916 146.000,149.158 149.200,148.400 152.400,147.642 155.600,146.884 158.800,146.126 162.000,145.368 165.200,144.611 168.400,143.853 171.600,143.095 174.800,142.337 178.000,141.579 181.200,140.821 184.400,140.063 187.600,139.305 190.800,138.547 194.000,137.789 197.200,137.032 200.400,136.274 203.600,135.516 206.800,134.758 210.000,134.000 213.200,133.242 216.400,132.484 219.600,131.726 222.800,130.968 226.000,130.210 229.200,129.452 232.400,128.694 235.600,127.936 238.800,127.178 242.000,126.420 245.200,125.662 248.400,124.903 251.600,124.144 254.800,123.386 258.000,122.626 261.200,121.867 264.400,121.106 267.600,120.345 270.800,119.583 274.000,118.819 277.200,118.053 280.400,117.284 283.600,116.511 286.800,115.733 290.000,114.949 293.200,114.155 296.400,113.349 299.600,112.527 302.800,111.684 306.000,110.814 309.200,109.909 312.400,108.959 315.600,107.956 318.800,106.888 322.000,105.745 325.200,104.523 328.400,103.220 331.600,101.843 334.800,100.411 338.000,98.947 341.200,97.484 344.400,96.052 347.600,94.675 350.800,93.372 354.000,92.149 357.200,91.007 360.400,89.939 363.600,88.935 366.800,87.986 370.000,87.081" fill="none" stroke="#216a83" stroke-width="3" stroke-linejoin="round"/>
<circle data-ocv-low-point cx="66" cy="187.053" r="5" fill="none" stroke="currentColor" stroke-width="2"/>
<rect data-ocv-mid-point x="205" y="129.000" width="10" height="10" fill="none" stroke="currentColor" stroke-width="2"/>
<circle data-ocv-cursor cx="210" cy="134.000" r="4" fill="#b56516" stroke="currentColor" stroke-width="1.5"/>
</svg>
<p class="ocv-legend">○ 陡坡 0.05　□ 平台 0.50　● 当前</p>
</div>
<div class="ocv-panel">
<p><strong>② 同样 5 mV，换算多少 SOC</strong></p>
<svg class="ocv-chart" viewBox="0 0 400 200" role="img" aria-label="5 mV 的局部 SOC 换算比较，共用从零起始的百分点刻度" fill="currentColor" font-size="18">
<desc>默认参数下，SOC 0.05 为 0.074 个百分点，SOC 0.50 为 0.625 个百分点。两条条形共用刻度，轴上限随参数调整。</desc>
<text x="16" y="25">○ 陡坡 0.05</text><text data-output="low-error" x="384" y="25" text-anchor="end">0.074</text>
<path d="M16 50H384M16 122H384" stroke="currentColor" stroke-opacity="0.12" stroke-width="16"/>
<rect data-ocv-low-bar x="16" y="42" width="27.058824" height="16" fill="currentColor"/>
<text x="16" y="97">□ 平台 0.50</text><text data-output="mid-error" x="384" y="97" text-anchor="end">0.625</text>
<rect data-ocv-mid-bar x="16" y="114" width="229.994701" height="16" fill="currentColor"/>
<path d="M16 152V158H384V152M200 152V158" fill="none" stroke="currentColor"/>
<text x="16" y="182">0</text><text data-output="axis-mid" x="200" y="182" text-anchor="middle">0.5</text><text data-output="axis-max" x="384" y="182" text-anchor="end">1</text>
</svg>
<p class="lab-note">单位：百分点。同图共用刻度，随参数调整。此时平台换算量约为陡坡的 <output data-output="ratio">8.5</output> 倍。</p>
</div>
</div>
<div class="lab-readouts"><span>当前 OCV<output data-output="voltage">3.7500 V</output></span><span>当前局部斜率<output data-output="derivative">0.800 V/SOC</output></span><span>5 mV 局部换算<output data-output="error">0.625 个百分点</output></span></div>
<p class="ocv-terms">四项相加：<output data-output="terms">3.2000 + 0.4000 + 0.2000 − 0.0500 V</output></p>
<p class="ocv-conclusion"><strong>为什么是平台？</strong>默认斜率参数 0.80 V/SOC 下，两处局部斜率约为 6.800 和 0.800 V/SOC。用 0.005 V 分别除以它们，再乘 100，得到约 0.074 和 0.625 个百分点。同样的电压误差，平台处换算量约大 8.5 倍。</p>
<p class="lab-note">这里是教学合成模型；改中段斜率参数会同时改变中段和端点。5 mV ÷ 局部斜率只是一阶敏感度换算，不是非线性反演的精确区间，也不是滤波器误差界。较平处换算量很大时，尤其不能据此宣称真实 SOC 精度。</p>
</section>

看清 OCV 这把尺子后，再给电芯通上电：端电压会立刻多出一笔与电流有关的变化。

## 10.2 R0：电流一加就掉的那一下

端电压：

$$
U = \mathrm{OCV} + I R_0 + U_{rc}
$$

BMS-Z 的电芯 $R_0=20\ \mathrm{m\Omega}$。2 A 充电，台阶 $2 \times 0.020 = 40\ \mathrm{mV}$，手算与代码逐位相同。

在这个等效模型里，$R_0$ 不存储状态：电流台阶一出现，$IR_0$ 压降就跟着跳变；撤流后这项立即消失。它把电解液、隔膜、集流体和连接部位等处的快速阻抗合并在一起。

$R_0$ 随温度、SOC 和老化状态变化。参数写错会直接改变电流台阶处的端电压，§10.4 给出合成对照；第 28 章用脉冲起点的电压跳变估计它，前提是采样速度足以分开快速跳变与极化。

## 10.3 RC：拖尾巴的那一段

一阶 RC 的离散递推：

$$
U_{rc,k+1} = e^{-\Delta t/\tau} U_{rc,k} + R_1\left(1-e^{-\Delta t/\tau}\right) I_k, \quad \tau=R_1C_1
$$

系数 $e^{-\Delta t/\tau}$ 来自零阶保持下的精确积分：一个采样周期内把电流视为常数，RC 状态按指数变化。撤流后经过 **3–4 个 $\tau$**，这项极化约剩初值的 5%–2%。

RC 项近似电极和电解液中的慢过程，包括浓度分布的建立与松弛。一个指数环节只能描述一段时间尺度；脉冲前段若拟合不上，须同时检查测量与模型阶数，不能直接认定数据坏了。第 1 章介绍了固相扩散的时间尺度，第 28 章再用 HPPC 曲线检验 RC 拟合。

<figure class="book-motion" data-animation="rc-step-r0-tail.svg" data-mode="static">
<img src="../assets/print/rc-step-r0-tail.svg" alt="电压阶跃分解：20 A、2 mΩ 产生 40 mV 立刻压降，RC 拖尾再发展；该动画参数与本章 2 A 示例不同。" data-motion-src="../../docs/circuits/assets/rc-step-r0-tail.svg">
<button type="button" data-book-motion v-book-motion aria-pressed="false" hidden>播放动画</button>
<figcaption>图 10-3　电压阶跃分解：20 A、2 mΩ 产生 40 mV 立刻压降，RC 拖尾再发展；该动画参数与本章 2 A 示例不同。盯住开始和撤流两次竖直跳变，再看中间弯曲拖尾：R0 与 RC 不住在同一个时间位置。撤流后立刻跳回的幅值应如何与开始阶跃对账？为什么末端总压差不能全叫 R0？</figcaption>
</figure>

## 10.4 参数写错，谁会当场崩

> 先自己判断：R0 和 C1 都写大 10 倍。两个都是电芯参数、都错同一个倍数，SOC 误差会差几倍，两三倍，还是四十倍？

BMS-Z 的合成对照中，把 R0 写大 10 倍，SOC RMSE 为 **41.51%**；把 C1 写大 10 倍，为 **1.00%**。这些是该工况下的 SOC 估计误差，不是电压 RMSE。复现：`cd code/soc && python compare.py --sweep`（真值电芯保持标称，只把 EKF 侧参数写错；同 seed 42、同 4.7 h 工况、同传感器缺陷），仓库回归测试钉住这张表。

**表 10-2**　参数写大 10 倍对 SOC RMSE 的影响（demo 输出：`compare.py --sweep`）

| 参数 | 写大 10 倍后的 SOC RMSE | 说明 |
|---|---:|---|
| R0 | 41.51% | 每一拍的台阶都错，误差立刻显形 |
| R1 | 36.14% | 同样是电阻、同样乘在瞬态电流上，权重低一档 |
| C1 | 1.00% | 只改变弛豫时间，短窗内影响小 |
| 容量（5.0 / 11 Ah 两档） | 0.20% | 只影响长期漂移，每拍观测都把它拉回来 |

在这组回放中，$R_0$ 写错会让每个电流台阶的预测电压偏离真值，EKF 可能把残差误归给 SOC；$C_1$ 写错主要改变松弛速度，因此这一工况下的 SOC RMSE 小得多。容量误差改变库仑积分的长期斜率，但电压观测在本工况中能不断修正 SOC。换工况或换 OCV 斜率后，表中的排序可能改变。

这组脉冲数据应先核对 $R_0$，再看 $R_1$、$C_1$ 的松弛拟合；这不等于说 $C_1$ 在其他工况也不重要。第 13 章会看到，短窗口里不同的 $K$、$A$、$\tau$ 组合可能得到相近的拟合误差。

## 10.5 这条曲线的三个边界

用到这页账之前，有三条边界要预先说清，免得日后把它们当漂移“修好”。

第一条是滞回。真实电芯的充放电 OCV 不重合：放完电静置后测到的电压，比充完电静置后测到的低，LFP 尤其明显。本模型一条曲线走天下，是工程近似；需要更较真时，把充放两条曲线和它们的“准稳态”条件一起写进参数表。第 3 章化学家族里各体系的窗口差异，就是这类表的第一列。

第二条是温度。OCV 本身是温度的函数（每度零点几毫伏，不同化学体系连符号都可能不同）。BMS 在高温或低温里若仍用 25 °C 的表，估出来的 SOC 带着一个系统偏移。车载的常规做法是锁定几条等温线、在表内插值，而不是全温区建表；加上第 30 章那笔可逆热的提醒：带载电压里本来就有温度项的影子。

第三条是“四项”之外的机制。本模型不包含析锂、副反应和 SEI 生长；在正常工况下可暂不计入，一旦越过适用边界，就必须转向第 15、16 章讨论的老化与失效模型。模型边界与模型精度同样重要：只有说明它不覆盖什么，才能判断现有结论可以支持到哪里。

::: trap 坑
用一条“看起来很顺”的拟合曲线代替参数辨识。曲线能对上，参数可能全错；换一个工况，误差立刻爆炸。**拟合优度不是参数正确性。**
:::

::: lab 动手
去 BMS-Z 跑“电芯建模五天”第 1 天的命令，把 OCV 拆成四项；再把中段斜率从 0.8 改成 0.4，算 SOC 0.5 的 OCV。然后跑第 5 天“把模型改坏”，观察 R0 与 C1 的差异。
:::

四项拆完，还要装回去用。下一章看它第一次上岗：充电时电流与电压怎样在恒流、恒压两段之间交接班。

## 10.6 跟做实验：把四项公式逐位复算一遍

不用装任何库，五行 Python 就是 §10.1 那台合成电芯。存为 `ocv_terms.py` 运行：

```python
import math

def ocv(soc, slope=0.8):
    return (3.2 + slope * soc + 0.20 * math.tanh((soc - 0.05) * 30)
            + 0.05 * math.tanh((soc - 0.90) * 15))

for s in (0.0, 0.05, 0.5):
    print(f"OCV({s:.2f}) = {ocv(s):.4f} V")
for s in (0.05, 0.5):                      # 数值微分取局部斜率
    k = (ocv(s + 1e-4) - ocv(s - 1e-4)) / 2e-4
    print(f"斜率({s:.2f}) = {k:.3f} V/SOC，5 mV 换算 {0.005 / k * 100:.3f} pp")
print(f"中段斜率 0.8→0.4：OCV(0.5) = {ocv(0.5, 0.4):.4f} V")
```

**成功判据**：三个电压应看到 2.9690 / 3.1900 / 3.7500 V。SOC 0 处低端项只有 −0.1810 V，所以常数 3.2 不等于零电量电压。斜率应看到 6.800 与 0.800 V/SOC，5 mV 换算 0.074 与 0.625 pp（章内取 0.07 与 0.63）；最后一行 3.5500 V 可在本章交互实验中复核：把 SOC 设为 0.50、中段斜率参数设为 0.40。
<figure class="reading-sketch">
<img src="../assets/reading-sketches/ocv.svg" alt="同一 SOC 轴上，充电后静置和放电后静置画成实线与虚线两条曲线；同一竖线与两条曲线相交于不同电压。" width="960" height="720">
<figcaption>图 10-4　查表之前先检查温度、松弛条件和充放电历史。把两条参考关系压成一条，是模型选择，不能把差异都归罪于采样漂移。 原理示意 / 非实拍。</figcaption>
<p class="visual-question"><strong>看图追问：</strong>同一 SOC 的两个电压不同，为什么不能立即判断其中一只表坏了？</p>
</figure>

## 10.7 翻车对照：模型参数写错后的七种症状

素材全部出自本章，第三列是先在纸面或合成数据上做的对照。

**表 10-3**　模型参数写错后的七种症状

| 症状 | 可能原因 | 排查或对照 |
|---|---|---|
| SOC=0 的 OCV 报 3.2 V | 把常数项当零电量电压（§10.1） | 代入公式：3.2 − 0.1810 − 0.0500 = 2.9690 V |
| 平台区报出很高的 SOC 精度 | 5 mV 在中段值 0.625 pp，陡处才 0.074 pp（§10.1） | 除以局部斜率，不除以 1 V |
| 拟合曲线很顺，就宣布参数正确 | 拟合优度不是参数正确性（§10.5） | 换工况重放；短窗内多个 K/A/τ 都能拟上 |
| R0 写大 10 倍，SOC RMSE 41.51% | 每一拍电流台阶都错，残差被误归 SOC（§10.4） | 先核脉冲起点的 IR0 跳变 |
| C1 写大 10 倍也去修 SOC | 短窗内只改变弛豫速度，RMSE 仅 1.00%（§10.4） | 看撤流后的拖尾，不动 SOC 环 |
| 高低温里沿用 25 °C 的 OCV 表 | OCV 随温度漂，估出系统偏移（§10.5） | 锁几条等温线，表内插值 |
| 脉冲前段拟不上就认定数据坏 | 单指数只管一段尺度，可能欠阶（§10.3） | 先查采样与阶数，再怪数据 |

> **同构点**　一阶 RC 的 $e^{-\Delta t/\tau}$ 递推与卷 I 第 1 章《无源元件的真实面目》的 RC 充放电是同一副数学骨架：同一个 τ，等 3–4 个才谈得上“稳定”；“拟合优度不是参数正确性”这条，又与卷 I 第 14 章《电路设计方法论》“把假设当成结果”的十一条反例同课。

## 本讲服务知识点

<!-- kp-backlink:start -->
下面用 1 个问题检查本章的理解；需要补课时，可从[核心问题地图](../../docs/核心问题地图.md)查找对应讲解与实验。

**表 10-4**　本章服务的知识点与其梯子入口

| 知识点 ID | 标题 | 阶段 | 学习层级 | 提交记录 |
|---|---|---:|---|---|
| [`ocv-trust`](../../docs/核心问题地图.md#kp-ocv-trust) | OCV 可信度 | 4 | L5 | 日志 / 仿真输出 |

**OCV 可信度：电压什么时候能当 SOC 的尺子，什么时候会骗人？**

端电压同时含有电池状态、内阻压降和内部尚未消退的浓度差。撤掉电流，欧姆压降先消失，后面的松弛却还没结束；同一个 SOC 从充电还是放电走来，也可能落在不同电压支路。等状态适用后再查 OCV 表，仍要看曲线斜率：平台越平，几毫伏误差对应的电量区间越宽。

**推演**

1. 同一教学样本带载 3.450 V，撤流立即到 3.490 V；这 40 mV 的跳变不等于已到平衡。
2. 放电支参考为 3.620 V，充电支为 3.660 V；等待不能自动抹掉 40 mV 的路径差异。
3. 平台示例斜率约 0.75 mV/百分点，5 mV÷0.75≈6.7 个百分点。电压很稳定，也不代表 SOC 很确定。

**边界与反例**　静置多久、用哪张温度表、怎样处理历史，都必须按电芯和数据条件确定。不能把一个教学时间常数写成通用等待阈值。

**看图任务**　先分开瞬时跳变和慢尾，再用同一个电压误差带比较平台与陡坡覆盖的 SOC 范围。

**对应图解**　[ocv-rest-timeline](../../docs/circuits/handraw/exports/ocv-rest-timeline.webp) · [ocv-plateau-distrust](../../docs/circuits/handraw/exports/ocv-plateau-distrust.webp)

**先自己判断**　合上页面，用页内时间点（带载 3.450 V、撤流 3.490 V、静置 3.620 V）写出「哪一刻才能取 OCV」。

<details class="kp-retrieval-check">
<summary>核对通过标准</summary>

指出撤流瞬间与静置后取到的不是同一个数，静置后才可作 OCV。

</details>

<!-- kp-backlink:end -->

## 练习

1. 写出 OCV 公式在 SOC=0、0.05、0.5、1.0 的值，并解释每一段的主导项。
2. 为什么 `exp(-dt/τ)` 能与连续世界严格等价？用一句话说明“零阶保持”。
3. R0 与 C1 各写大 10 倍，为什么误差差这么多？从“每一拍”与“时间常数”两个角度解释。

## 参考资料

- BMS-Z 电芯建模五天：https://github.com/zhuguang-ZFG/BMS-Z/blob/main/docs/共学/09-电芯建模五天.md
- BMS-Z `cell_model.py`：https://github.com/zhuguang-ZFG/BMS-Z/blob/main/code/soc/cell_model.py
- BMS-Z 阶段 4：https://github.com/zhuguang-ZFG/BMS-Z/blob/main/docs/stages/stage-4-SOC-SOH算法.md
- Chen & Rinçón-Mora《Accurate Electrical Battery Model Capable of Predicting Runtime and I–V Performance》（IEEE Transactions on Energy Conversion, 21(2), 2006）：能同时预测续航与 I–V 特性的电模型经典论文，本章模型四项的参考蓝本

<details class="term-reference">
<summary>本页术语速查（需要时展开）</summary>

<!-- newcomer-defs -->

**BMS** 电池管理系统：监测、状态估计、保护、协调（包括均衡与热管理）、通信和运行记录。

**EKF** 预测+修正，谁可信多听谁，本页按此定义使用。

**HPPC** 打电流脉冲辨识 R0/R1/C1 的标准方法。

**LFP** 磷酸铁锂电芯体系；其电压平台和允许窗口与其他化学体系不同，具体参数须查型号规格书。

**OCV** 开路电压：电芯在规定静置条件下的端电压；可结合该型号的 OCV–SOC 曲线作为荷电状态估算依据。

**SEI** 负极表面的固体电解质界面膜；其形成和持续生长会影响活性锂、阻抗与老化。

**SOC** 荷电状态：还剩多少电（分母是**当前**满充容量）。

**SOH** 健康状态：用容量、功率或阻抗等指标描述相对初始状态的变化；使用时要注明口径。

**内阻** 电流通过电芯时造成端电压变化的等效量；估算 SOC 时须与可用容量分开考虑。

**可逆热** Π·I，Π=T·∂U/∂T；在相同温度与荷电状态下，充放电换向会改变可逆热的符号，欧姆热仍为非负。

**平台区** 电压随 SOC 变化较小的区间；仅凭电压估算 SOC 的不确定度会较大，铁锂电芯尤需注意。

**极化** 电流引起的动态电压偏移；撤流后不会立即消失，使用 OCV 表前应满足规定的静置条件。

**析锂** 金属锂在负极表面沉积；低温或高倍率充电等条件会提高风险，具体取决于电芯和工况。

**残差** 实测值减预测值；持续偏大提示模型、测量链、输入/工况或时序假设可能失配，应结合创新序列、传感器诊断和滤波器一致性检查定位。

**电解液** 离子走的那一滩液体，它得挡住电子，否则电芯自己就把电放掉，固态换掉的是这一滩。

**隔膜** 允许离子通过、阻隔电子的多孔层；若被枝晶或异物破坏，可能形成内部短路，而 BMS 无法直接切断短路点。
<!-- /newcomer-defs -->

</details>
