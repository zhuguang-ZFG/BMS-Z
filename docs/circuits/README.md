---
prev:
  text: '学习路线总纲'
  link: '/bms-resources.html'
---

# 电路与芯片详解（含动画）

> **本篇你会学到**　六篇电路详解各管哪一段，以及 183 张动画按阶段收在哪一张表。
> **预计用时**　当索引用。随阶段翻，不必一次看完。
> **前置**　想先选层，看 [能力地图](../stages/bloom-map.md)。想先看时间过程，看下面的电路动态分析。

> 电路级、芯片级的深度解析，配 SMIL 动画（GitHub 网页端打开自动播放，深浅色随站点主题切换；本地请用浏览器打开 SVG，此时配色跟随系统主题）。
> 详解①③以水路比喻一以贯之：电压=水压、电流=水流、电阻=细管子、电容=蓄水池、MOS=闸门、二极管=单向阀；详解②采样链以芯片手册语言为主。
> 按层进入：[能力地图](../stages/bloom-map.md)。六篇正文的小节标题，以及下面每张动画，都标了布鲁姆层。
> 动画同时嵌入在 [阶段教程](../stages/) 的对应章节中。
> 已经看过原理、只想找公式与调试入口 → [参数速查卡](../参数速查卡.md)。
> 新画或改动画，按 [动画画风规范](动画画风规范.md)：八百宽、字号至少 12、深浅色走类名。

## 本页目录

按层走先看 [能力地图](../stages/bloom-map.md)。标题末尾的 `[记忆]` … `[创造]` 是布鲁姆层级。

- [六篇详解](README.md#六篇详解)
- [电路动态分析](README.md#电路动态分析)
  - [七句口诀](README.md#七句口诀)
  - [走线会把过程做坏](README.md#走线会把过程做坏)
  - [短自测](README.md#短自测)
- [一百八十三张动画与电路图](README.md#一百八十三张动画与电路图)
  - [学习路线](README.md#学习路线)
  - [阶段 0：电池、倍率与采样基础](README.md#阶段-0电池倍率与采样基础)
  - [阶段 1：成组、保护与木桶](README.md#阶段-1成组保护与木桶)
  - [阶段 2：功率、保护与预充](README.md#阶段-2功率保护与预充)
  - [阶段 3：采样链、AFE 与固件节拍](README.md#阶段-3采样链afe-与固件节拍)
  - [阶段 4：充电、均衡与状态估计](README.md#阶段-4充电均衡与状态估计)
  - [阶段 5：通信](README.md#阶段-5通信)
  - [阶段 6：高压、安全与量产](README.md#阶段-6高压安全与量产)
  - [阶段 7：BMS × AI](README.md#阶段-7bms--ai)
  - [电路板：走线对照](README.md#电路板走线对照)
  - [STM32 / ESP32 专题](README.md#stm32--esp32-专题)
- [实物图](README.md#实物图)

## 六篇详解

| 篇目 | 内容 | 主层级 | 配套阶段 |
|---|---|---|---|
| [① 功率回路：MOS、保护与预充](01-功率回路-MOS保护与预充.md) | MOS 结构与背靠背、高边/低边驱动、DW01、预充回路计算 | 理解 / 应用 / 评价 | 阶段 2 / 3 / 6 |
| [② 采样链与 AFE 芯片](02-采样链与AFE芯片.md) | 采样链误差预算、MUX 扫描、开线检测、NTC、BQ769x2 内部、隔离与 isoSPI | 分析为主 | 阶段 3 |
| [③ 充电、均衡与计量](03-充电均衡与计量.md) | CC-CV 物理、被动均衡三笔账、主动均衡拓扑、库仑计与校准 | 理解 / 分析 / 评价 | 阶段 2 / 4 |
| [④ 系统安全与量产](04-系统安全与量产.md) | HVIL/IMD/主动放电三件套、接触器粘连检测、E-Gas 三层监控、看门狗安全态、EOL 产线测试与追溯 | 记忆到评价 | 阶段 5 / 6 |
| [⑤ 电路板绘制与设计要点](05-BMS电路板绘制与设计要点.md) | 分区、采样与开尔文、功率与栅极回流、均衡电阻的热、地与隔离净空、投板检查表 | 应用 | 阶段 3 §3.6 |
| [⑥ KiCad 实操：从空白工程到出片](06-KiCad实操-空白工程到出片.md) | 工程与库纪律、分层原理图与 ERC、开尔文四端符号、网络类与禁布区落⑤的判断、出片四件与审查 | 应用 | 阶段 3 §3.6 |

## 电路动态分析

仓库里原先没有单独的「动态分析」模块。下面七个回路已经按时间在动，正文用同一句式：初始态、扰动、中间态、稳态或保护态。点亮格子不等于看完过程。数量级和示意波形写在各节「算一笔」里，四拍不在那里重复。波形上的数字是示例，不是示波器截图。

| 过程 | 动画 | 看什么在变 |
|---|---|---|
| 预充爬压再合闸 | [预充](assets/precharge.svg) · [和主动放电对照](assets/precharge-vs-discharge.svg) | 母线水位从空爬到接近包压，主闸才合。[详解① §3.2](01-功率回路-MOS保护与预充.md#32-解法与计算-应用) |
| 短路 μs 关断 | [短路时间尺度](assets/short-circuit-timeline.svg) | 电流先冲上去，硬件比较器在软件醒来前关断。[阶段 2 §2.3](../stages/stage-2-保护板实践.md#23-多节保护s-8254a-与多通道芯片-理解) |
| 主动放电泄压 | [主动放电](assets/active-discharge.svg) | 触点分开之后，小电阻把母线电容上的电压拉下来。[详解④ §1.3](04-系统安全与量产.md#13-主动放电碰撞后的-5-秒钟-理解) |
| HVIL 先断信号 | [互锁环](assets/hvil-loop.svg) · [断环顺序](assets/hvil-break-order.svg) | 环先断，接触器再开，母线最后才掉。[阶段 6 §6.1.1](../stages/stage-6-精通与毕业项目.md#611-高压电池系统架构-分析) |
| 均衡能量流动 | [被动](assets/passive-balancing.svg) · [主动](assets/active-balancing.svg) · [去向对照](assets/balance-energy-fate.svg) | 被动让高压电芯经并联电阻放热。主动先把能量存进电感，再送给低压电芯。[详解③ §2](03-充电均衡与计量.md#2-被动均衡电路热与调度-分析) |
| MUX 扫描时序 | [MUX 扫描](assets/mux-scan.svg) | 同一颗 ADC 逐串接通，读数一块一块换，不是同一瞬间。[详解② §2](02-采样链与AFE芯片.md#2-mux-巡逻式测量一颗-adc-测-16-串-理解) |
| 粘连检测 | [粘连检测](assets/contactor-weld-check.svg) | 正常侧按 400·e^{−t} 掉，0.1 s 约 362 V，5 s 约 2.7 V；粘连侧停在 400 V。[详解④ §2.2](04-系统安全与量产.md#22-粘连检测命令断了电断没断-分析) |

七句可以先背。走线把过程做坏的对照在下一节，板级句子在 [详解⑤](05-BMS电路板绘制与设计要点.md#8-五张对照-理解)。

### 七句口诀

- **预充**　先小电流灌满母线电容，再合主闸。看 [预充](assets/precharge.svg)。
- **短路**　短路按微秒关。软件那一拍来不及。看 [短路时间尺度](assets/short-circuit-timeline.svg)。
- **主动放电**　先确认接触器已经断开，再用小电阻把母线拉下来。看 [主动放电](assets/active-discharge.svg)。
- **HVIL**　环先断，闸再开。人碰到端子之前，高压先离开。看 [断环顺序](assets/hvil-break-order.svg)。
- **均衡**　高的那节把水放进电阻，变成热。主动则是高节吸进电感，再倒给低节。看 [去向对照](assets/balance-energy-fate.svg)。
- **MUX**　一颗 ADC 轮流看每一串。这一拍的电压不是同一瞬间。看 [MUX 扫描](assets/mux-scan.svg)。
- **粘连**　命令已经断开，负载侧电压还不掉，就是粘连。看 [粘连检测](assets/contactor-weld-check.svg)。

### 走线会把过程做坏

动画里的四拍，假定铜已经按回路走对了。下面四张对照说明走线一错，时间过程先失败。隔离槽上的铜桥、分区和投板检查表在 [详解⑤](05-BMS电路板绘制与设计要点.md)。

| 走线 | 动画 | 时间过程怎样失败 |
|---|---|---|
| 栅极回路绕远 | [栅极回流](assets/gate-return-loop.svg) | 关断变慢，短路的微秒窗口被回路电感进一步压缩 |
| 采样贴着功率铜 | [采样贴着功率](assets/sense-beside-power.svg) | 读数跟着电流跳，去抖会把噪声当成越线 |
| 电压从螺丝端子取 | [开尔文与两线](assets/kelvin-vs-twowire.svg) | 安时积分按偏大的电流累加 |
| 均衡电阻贴着基准 | [热烤基准](assets/ref-heat-couple.svg) | 误差跟着温度走，常温标定留不住 |

### 短自测

1. 预充电压爬不到接近包压。主闸还合吗？
2. 短路只交给软件的毫秒轮询。示例取 500 A，10 μs 切断和 1 ms 切断，I²t 差几倍？
3. HVIL 的去抖拉到 500 ms。人先碰到的是什么？
4. 粘连检测在线圈断电后 100 ms 就采样。示例 τ = 1 s、包压 400 V，正常断开的负载侧大约还剩多少伏？

<details>
<summary><b>参考答案（先自己想完再展开）</b></summary>

1. 不合。爬不上来就停在故障。空着的母线电容上直接合主闸，触点会打火粘连。
2. 大约 100 倍。10 μs 时 I²t = 500² × 10 μs = 2.5 A²s；1 ms 时是 250 A²s。硬件比较器要在软件醒来前关断。2 μs、10 μs 仍是示意，以保护 IC 手册为准。
3. 还带包压的端子。针脚长短差是第一道：信号针短、先断。去抖是第二道，要远短于拔插头。示例里大约 15 ms 下令开闸、30 ms 母线开始掉；500 ms 时人可以先碰到端子。
4. 大约 362 V（400 × e^{−0.1}）。5 s 时大约 2.7 V。正常侧在 0.1 s 还很高，会把已经断开误判成粘连。要等衰减窗口，或同时看电池侧和负载侧。真实窗口用本包的 Y 电容和泄放电阻重算。

</details>

**练完你会怎样**：预充爬不上来你不合主闸。短路你交给硬件的微秒。HVIL 去抖拉太长，你知道人会先碰到端子。数字都是示例。

## 一百八十三张动画与电路图

每张 SVG 在下面的阶段表里只占一行。四列固定为：动画、演示、层级、出现位置。上面的「电路动态分析」是过程索引，和这张总表不是同一张目录。

下面每张图一行。先看「演示」那一列：它告诉你盯住哪里。曲线上的数字都标着示意，不是实测，也不是某一颗电芯、芯片或标准的摘录。

### 学习路线

| 动画 | 演示 | 层级 | 出现位置 |
|---|---|---|---|
| [BMS 学习路线总览](handraw/exports/bms-roadmap.webp) | 光点逐站巡游七个阶段，终点星闪烁 | 理解 | 根 README 阶段教程节 |

### 阶段 0：电池、倍率与采样基础

| 动画 | 演示 | 层级 | 出现位置 |
|---|---|---|---|
| [锂离子与电子分头行动](assets/li-ion-working.svg) | 充放电时 Li⁺ 走电解液、e⁻ 走外电路 | 理解 | 阶段 0 |
| [液态、固态与结构电池对照](assets/solid-vs-structural-cell.svg) | 示意 1 A：液体 20 mΩ / 1 s，固体界面 80 mΩ / 8 s。不是 LLZO 手册，阈值不能照抄 | 理解 | 阶段 0 §0.1.8 |
| [包级采样与保护](assets/pack-manual-sampling.svg) | 教学直线从 3.0 V 走到 4.2 V。4.25 V 是阶段 1 的三元示例，阈值格留空 | 理解 | [包级手册缺口](../t13-包级手册缺口.md) |
| [钠离子与锂离子电压窗口](assets/na-ion-vs-li-ion.svg) | 锂电 4.2 V 示例和一篇钠电软包实验的 3.80 / 4.00 V。示意图，不是实拍 | 理解 | 阶段 0 §0.1.10 |
| [过放铜溶解](assets/overdischarge-copper.svg) | 保护余量约 2.8–3.0 V。铜溶解一般要到大约 1.5 V 或更低，深放优先报废 | 理解 | 阶段 0 §0.1.3 |
| [过放恢复电流](assets/uv-recovery-005c.svg) | 教学 5 Ah 的 0.05C = 0.25 A，只画在约 2.0–3.0 V。更深的优先报废 | 理解 | 阶段 0 §0.1.3 |
| [内阻压降与回弹](handraw/exports/internal-resistance.webp) | 带载「腿软」I·R、卸载回弹；老化腿更软 | 理解 | 阶段 0 |
| [温度的两副面孔](assets/temperature-two-faces.svg) | 低温充电析锂 vs 高温老化加速 | 理解 | 阶段 0 |
| [C 倍率](assets/c-rate.svg) | 0.5C/1C/2C 三种龙头开度对比 | 理解 | 阶段 0 |
| [ADC 量化与误差](handraw/exports/adc-quantization.webp) | 分辨率 ≠ 精度；基准一偏全偏 | 理解 | 阶段 0 |
| [内阻随温度](assets/rint-arrhenius.svg) | 示意 R(T) 随 1/T 指数变：冷天变大，热天变小 | 理解 | 阶段 0 §0.1.4 |
| [LSB 与平均](assets/adc-lsb-average.svg) | 噪声按 √N 变小；固定偏移平均不掉 | 理解 | 阶段 0 §0.2.2 |
| [能斯特开路电压](assets/nernst-ocv-origin.svg) | $V=3.70+0.080\ln\frac{s}{1-s}$。半满最平，两端变陡 | 理解 | 阶段 0 §0.1.1 |
| [Peukert 容量](assets/peukert-capacity.svg) | $Q=2\,C^{-0.15}$。快放缩水，k=1 是水平线 | 理解 | 阶段 0 §0.1.5b |
| [能量对功率](assets/energy-vs-power.svg) | 端电压和 Peukert 一起算。功率上去，瓦时下来 | 理解 | 阶段 0 §0.1.5b |

### 阶段 1：成组、保护与木桶

| 动画 | 演示 | 层级 | 出现位置 |
|---|---|---|---|
| [木桶效应](handraw/exports/cell-inconsistency-barrel.webp) | 最弱单体锁死整包容量；端电压先撑不住 | 理解 | 阶段 1 |
| [热失控链](handraw/exports/thermal-runaway.webp) | 过充→枝晶→刺穿→起火的四幕剧与 dT/dt 早警 | 理解 | 阶段 1 / 6 |
| [串并联成组](assets/series-parallel-pack.svg) | 4S2P：串联抬压、并联扩容；采样按并联块 | 理解 | 阶段 1 |
| [并联块只有一个电压](assets/parallel-tap-boundary.svg) | 总电流 10 A，按内阻反比分配。示意 20/40 mΩ 时约 6.67 A 与 3.33 A | 理解 | 阶段 1 |
| [保护去抖与回差](handraw/exports/protection-debounce.webp) | 毛刺清零不动作；持续超限才断；回差防颤 | 理解 | 阶段 1 |
| [最弱单体反极](assets/cell-reversal.svg) | 放电末端弱节被同伴电流反向充电，永久损伤 | 理解 | 阶段 1 §1.2 |
| [不均衡与均衡窗](assets/imbalance-balance-window.svg) | 不管它，压差随圈数长大；碰到窗口就拉回来 | 理解 | 阶段 1 §1.2 |
| [信号链时间账](handraw/exports/bms-signal-budget.webp) | 8+3+1+0.2 ms。大头在采样 | 理解 | 阶段 1 §1.3 |
| [扫描时间随节数](assets/topology-scan-time.svg) | 集中式 0.10 ms/节；分布式几乎只加转发 | 理解 | 阶段 1 §1.6 |
| [最弱节的安时](handraw/exports/weakest-cell-ah.webp) | 对称极差下可用 = 平均 − 极差/2 | 理解 | 阶段 1 §1.2 |
| [被动均衡三笔账](handraw/exports/balance-ledger.webp) | 40 mA / 0.16 W / 25 h；单路在 50% 占空比下平均耗散 0.08 W；假设 16 路全部导通，共耗散 2.56 W | 理解 | 阶段 1 §1.8 / 详解④ |
| [均衡有多慢](assets/balance-vs-pack-current.svg) | 示意 5 Ah 的 1%：50 mA 要 1 h，200 mA 要 0.25 h。1C 只要 36 s | 理解 | 阶段 1 §1.8 |

### 阶段 2：功率、保护与预充

| 动画 | 演示 | 层级 | 出现位置 |
|---|---|---|---|
| [背靠背 MOS](assets/mosfet-backtoback.svg) | 为什么一颗 MOS 关不断，两颗才行 | 理解 | ①（阶段 2 链到详解） |
| [过充保护（DW01）](handraw/exports/overcharge-protection.webp) | 电压越线 → OC 拉低 → MOS 断开 → 恢复 | 理解 | ① / 阶段 2 |
| [短路时间尺度](assets/short-circuit-timeline.svg) | μs 级关断：为什么软件保护来不及 | 理解 | 阶段 2 |
| [MOS 导通发热](assets/mos-rdson-heating.svg) | I²R 平方发热 + 正温系数正反馈 | 分析 | 阶段 2 |
| [DW01 保护板电路图](assets/dw01-protection-schematic.svg) | 底栏：短路典型 1.2 V（1.0–1.4 V），过充窗口 80–200 ms | 理解 | ① / 阶段 2 |
| [DW01 丝印位置示意图](assets/dw01-silkscreen-callout.svg) | 六脚保护 IC 与八脚双 MOS 先对印字。示意图，不是实拍 | 应用 | 阶段 2 §2.2 |
| [分压链实测台示意图](assets/divider-testbench.svg) | 一台电源、电阻分压、保护板、万用表。不要用真电池做过充 | 应用 | 阶段 2 §2.6 |
| [同框分压实测台接线](assets/divider-bench-same-frame.svg) | 电源、分压链、保护板、万用表画在同一框。示意图·待实拍 | 应用 | 阶段 2 §2.6 |
| [四线开尔文](assets/shunt-kelvin.svg) | 采样取本体内侧，剔除走线压降 | 分析 | 阶段 2 |
| [短路 I²t 时窗](assets/short-i2t-window.svg) | 500 A 的矩形时窗：10 μs 约 2.5 A²s，1 ms 约 250 A²s | 理解 | 阶段 2 §2.3 |
| [背靠背四拍](assets/mosfet-path-beats.svg) | 走沟道还是被体二极管挡住；示意压降 100 mV / 50 mV | 理解 | 详解① §1.2 |
| [预充同一时间轴](handraw/exports/precharge-sequence-curve.webp) | 400 V、1 mF、170 Ω。约 0.51 s、380 V 才合主闸。刚接通约 2.35 A，储能 80 J | 应用 | 详解① §3.2 |
| [短路分段延时](assets/sc-delay-budget.svg) | 示意 2 µs 比较器、6 µs 栅压、10 µs 电流断 | 理解 | 阶段 2 §2.3 |
| [过充回差与确认](handraw/exports/ov-hysteresis-delay.webp) | 4.28 / 4.18 V，确认 1 s。短毛刺不动作 | 理解 | 阶段 2 §2.2 / 详解① |
| [五计数器同拍](assets/ovp-confirm-counter.svg) | 同一拍里 OVP 数到 3/3 禁充、UVP 才 1/3、SCD 本拍双断不数拍、OT 不亮 | 理解 | [书稿第 7 章](../../bms-book/book/07-保护tick48.md) |
| [过流分档延时](assets/oc-level-delay.svg) | 4000 ms、200 ms、0.2 ms 三级台阶。纵轴对数 | 理解 | 阶段 2 §2.3 / 详解① |
| [温度窗口](assets/temp-window-protect.svg) | 正弦穿过 55/45 °C 和 0/8 °C，确认 0.8 s | 理解 | 阶段 2 §2.5 |

### 阶段 3：采样链、AFE 与固件节拍

| 动画 | 演示 | 层级 | 出现位置 |
|---|---|---|---|
| [高边驱动与自举](assets/highside-gate-drive.svg) | 栅压顶到母线之上；自举不能常开 | 评价 | 阶段 3 |
| [MUX 扫描采样](assets/mux-scan.svg) | 一颗 ADC 分时测 16 串 | 理解 | ② / 阶段 3 |
| [NTC 测温](assets/ntc-temperature.svg) | 分压电路：温度升 → 阻值降 → 中点电压降 | 理解 | ② |
| [共模与隔离](assets/isolation-common-mode.svg) | 300V 电位差：直连冒烟 vs 隔离跳过 | 理解 | ② |
| [BQ769 评估板与 isoSPI 线束](assets/bq769-evb-isospi.svg) | 共模按节数乘大约 3.7 V 升高，差分示意停在 2 V。评估板实拍仍然没有 | 分析 | ② §5 / 阶段 3 §3.3 |
| [AFE 寄存器读取](assets/afe-register-read.svg) | 示意校验：0x12+0x34 的低 8 位是 0x46。第二字节翻成 0x35 就丢掉重读。不是芯片 CRC 多项式 | 应用 | 阶段 3 |
| [采样链误差预算瀑布](handraw/exports/error-budget-waterfall.webp) | 五级误差累加超预算；标定压回 1.8mV | 分析 | ② §1 |
| [状态机巡游](assets/state-machine.svg) | 令牌走遍状态图；底栏写明故障锁存不会自动松开 | 应用 | 阶段 3 / 6 |
| [MUX 扫描时差](assets/mux-time-skew.svg) | 一圈 1.6 ms 的示例里，首尾可以差 50 mV | 理解 | 详解② §2 |
| [滤波还没稳住](assets/mux-adc-filter.svg) | 只等 1τ，读数还带着上一串，示意差约 183.9 mV | 分析 | 详解② §3 |
| [isoSPI 教学帧](assets/isospi-frame.svg) | 唤醒、命令、数据、PEC。不是某颗芯片的手册时序 | 理解 | 详解② §7 |
| [故障锁存](assets/fault-latch.svg) | 电压回到 4.10 V 仍不离开故障，要清除锁存 | 应用 | 阶段 3 §3.4 |
| [NTC β 与直线误差](assets/ntc-beta-error.svg) | Beta 是弯的；只拉两点，标定段外误差变大 | 理解 | 详解② §6 |
| [AFE 扫描预算](assets/afe-scan-budget.svg) | 每节 80+20 µs。16 节 1.60 ms | 分析 | 阶段 3 §3.2 / 详解② |
| [周期剩余时间](assets/mcu-loop-slack.svg) | 剩余 5.1−2n ms。第三次重读穿零 | 应用 | 阶段 3 §3.4 |
| [看门狗锯齿](assets/watchdog-window-saw.svg) | 80 ms 喂狗，100 ms 超时。漏喂后 180 ms 撞线 | 应用 | 阶段 3 §3.4 / 详解④ |
| [调试上电阶梯](assets/bringup-ladder.svg) | 金点走完七级台阶，第七级落在红区。红虚线示范跳步 | 应用 | 阶段 3 §3.7 |
| [均衡关断后读数的回弹](handraw/exports/balance-settle-window.webp) | 18 mV欧姆项在关断时消失；2.7 mV极化尾以45 s衰减，45 s剩0.993 mV，13.50 s到2 mV；AFE及历史另计 | 分析 | 阶段 3 §3.2 / [书稿第 9 章](../../bms-book/book/09-均衡.md) |
| [两条保护路径的独立验证](handraw/exports/protection-proof-matrix.webp) | 联合切断不能证明两路分别有效；分组屏蔽动作路径留证，共用执行器不等于双重硬件冗余。原理示意 / 非实拍 | 评价 | 阶段 3 §3.7 |

### 阶段 4：充电、均衡与状态估计

| 动画 | 演示 | 层级 | 出现位置 |
|---|---|---|---|
| [CC-CV 充电](assets/cc-cv.svg) | 恒流→恒压→截止；底栏拆开示意安时 | 理解 | ③ |
| [被动均衡](assets/passive-balancing.svg) | 高压电芯通过并联电阻放热 | 理解 | ③ |
| [能量去向对照](assets/balance-energy-fate.svg) | 被动进电阻变热；主动交给低节。底栏有示意瓦时，不写效率 | 理解 | ③ |
| [主动均衡](assets/active-balancing.svg) | 电感两拍搬运能量 | 评价 | ③ |
| [均衡拓扑对照](assets/balance-topology-compare.svg) | 被动按 4.2 V、100 Ω 变成热；主动一拍输入 20 μJ。效率不在图上填 | 评价 | ③ §3.1 |
| [同一工作点效率空表](assets/balance-efficiency-blank.svg) | 主动输入按 20 μJ 累加。输出未知，η 留空 | 评价 | ③ §3.1 |
| [库仑计漂移](handraw/exports/coulomb-counting.webp) | 100 Ah 电池：真实电量与零偏错账 | 分析 | ③ / 阶段 4 |
| [锚点权重 vs 锚点间隔](handraw/exports/soc-routes.webp) | 权重 1.0 只清终值，最大误差仍 8.50 pp；拆 7 天静置 9.06→5.07 pp | 分析 | ④ / [书稿第 12 章](../../bms-book/book/12-SOC三条路.md) |
| [OCV-SOC 曲线](assets/ocv-soc-curve.svg) | NCM 斜率 vs LFP 平台区 30mV | 分析 | 阶段 4 |
| [平台区为何不信电压](handraw/exports/ocv-plateau-distrust.webp) | 同一小段毫伏可以对应差很远的荷电。示意图 | 分析 | 阶段 4 |
| [EKF 融合](assets/ekf-estimation.svg) | compare.py 种子 42：金线纯安时偏低，蓝线贴着灰虚线真值 | 分析 | 阶段 4 |
| [卡尔曼增益](assets/kalman-gain.svg) | K=P/(P+R)。蓝线 R=0.001，红线 R=0.020，绿线 Q×4。都收到平台 | 分析 | 阶段 4 |
| [三把诊断尺子](assets/diagnostics-three-gauges.svg) | 单滞后筛查、有限窗相关与 NIS 参考区间：每把尺子都先声明模型和统计量 | 分析 | [书稿第 17 章](../../bms-book/book/17-无真值诊断.md) |
| [裁判分窗 RMSE](assets/referee-window-rmse.svg) | 三扇窗亮数：14.32 / 3.08 / 19.87 mV；回看 R0、R1、τ 各偏多少 | 分析 | [书稿第 23 章](../../bms-book/book/23-PyBaMM.md) |
| [三个时间尺度](handraw/exports/pybamm-scales.webp) | 对数轴上 τ_e≈100 s、τ_s≈2500 s、t_d 1C=3600 s / 10C=360 s；1C 时 τ_e/t_d≈0.03 敢省，10C 时 360/100≈3.6 至少 SPMe | 分析 | [书稿第 23 章](../../bms-book/book/23-PyBaMM.md) |
| [EKF 六矩阵分幕](assets/27-ekf-six-matrices-flow.svg) | 第 0 拍：A、B、C 把 0.700000 推到 0.699861，P、Q、R 让 +84.404 mV 新息只改到 0.802520 | 分析 | [书稿第 27 章](../../bms-book/book/27-EKF的六个矩阵.md) |
| [热账三笔结算](assets/thermal-ledger-flow.svg) | I²R = 4.90 W 恒进账，熵热充 −1.2 W / 放 +1.2 W，散热按温差支出，净流定升降 | 分析 | [书稿第 30 章](../../bms-book/book/30-热的一阶账本.md) |
| [τ 节拍升温](assets/thermal-tau-clock.svg) | 曲线按 τ 生长：120 s 走 63.2%，240 s 走 86.5%，360 s 走 95.0%，稳态 31.1 °C | 分析 | [书稿第 30 章](../../bms-book/book/30-热的一阶账本.md) |
| [SOP 多约束降额](handraw/exports/sop-derating.webp) | 最短板 + 时间窗分级 + 平滑输出 | 分析 | 阶段 4 |
| [SOH 老化双指标](assets/soh-aging.svg) | 容量滑向 80%；底栏用示意安时和毫欧对照压降 | 分析 | 阶段 4 §4.6 |
| [OCV 滞回](assets/ocv-hysteresis.svg) | 同一 SOC 两条电压；底栏用示意 40 mV 估算 SOC 误差 | 分析 | 阶段 4 §4.3 |
| [极化的物理图景](handraw/exports/polarization-physics.webp) | 表面被抽空再扩散回匀；底栏给出示意回弹电压 | 理解 | 阶段 4 §4.3 |
| [一阶 vs 二阶 RC](assets/second-order-rc.svg) | 前段快陷一阶拟合不了；底栏标出立刻的 40 mV | 分析 | 阶段 4 §4.4 |
| [均衡功耗与一拍能量](assets/balance-heat-example.svg) | 被动约 0.18 W；主动一拍约 20 μJ。不写效率百分数 | 分析 | 详解③ §2 |
| [阶跃：R0 与 RC 尾巴](assets/rc-step-r0-tail.svg) | 20 A、2 mΩ，先掉 40 mV，再按示意 τ=8 s 拖尾巴 | 分析 | 阶段 4 §4.4 |
| [库仑计对 EKF](assets/coulomb-ekf-loop.svg) | 1 mA 一天 24 mAh；坡陡才把 SOC 拉回 | 分析 | 阶段 4 §4.5 |
| [卸流回弹时间轴](handraw/exports/ocv-rest-timeline.webp) | 立刻回来的是内阻，慢慢回来的是极化，滞回缝还在 | 分析 | 阶段 4 §4.3 |
| [充电电流随温度](assets/temp-ichg-derate.svg) | 示意 2 Ah：冰点以下 0 A，常温 1C，高温再收到 0 | 分析 | 阶段 4 §4.7 |
| [电感开关周期](assets/flyback-balance-cycle.svg) | 10 µH 爬到 2 A 约 5 µs，½LI²=20 µJ。不写效率 | 评价 | 详解③ §3 |
| [均衡能量账](assets/balance-mwh-ledger.svg) | 被动 1 小时约 0.18 Wh 变热；主动效率留空 | 分析 | 详解③ §2 |
| [SEI 与析锂](assets/sei-sqrt-plating.svg) | SEI 按 √圈数变慢；低温大电流的析锂当量按圈往上堆 | 分析 | 阶段 4 §4.6 |
| [静置时间随温度](assets/ocv-rest-tau-temp.svg) | 同一套示意 τ(T)：常温够的等待，冷天不够 | 分析 | 阶段 4 §4.3 |
| [奈奎斯特图](assets/eis-nyquist.svg) | R0、RC 半圆、Warburg 尾巴；频率点从高频走到低频 | 分析 | 阶段 4 §4.4 |
| [sigma 点穿过开路电压](assets/ukf-sigma-ocv.svg) | 三点穿过铁锂膝部；电压的加权平均低于平均点的电压 | 分析 | 阶段 4 §4.5 |
| [零偏与分流器温漂](assets/shunt-offset-tempco.svg) | 1 mA 零偏按时间斜着爬；温漂在发热那一小时里弯上去 | 分析 | 阶段 4 §4.2 |
| [三种开路电压](assets/ocv-lfp-nmc-na.svg) | 铁锂中段最平；同样 20 mV，换算成的荷电最大 | 分析 | 阶段 4 §4.3 |
| [电压限位下的峰值电流](assets/sop-voltage-limit.svg) | I=(OCV−Vmin)/R；平台上几乎不动，快放空掉到 0 | 分析 | 阶段 4 §4.7 |
| [OCV 折线插值](assets/ocv-linear-interp.svg) | 表点之间的弦，在 s=0.125 低大约 25 mV | 分析 | 阶段 4 §4.3 / 详解③ |
| [局部充电估容量](assets/soh-partial-window.svg) | 不确定度 = 0.02/ΔSOC。0.72/0.40=1.80 Ah | 分析 | 阶段 4 §4.6 / 详解③ |
| [窗宽双曲线](assets/soh-window-hyperbola.svg) | 同一段 0.72 Ah，窗从 0.05 拉到 0.40：不确定度沿 0.02/ΔSOC 从 0.40 Ah 收到 0.05 Ah | 分析 | [书稿第 15 章](../../bms-book/book/15-SOH的两张脸.md) |
| [增量容量峰](assets/ica-dqdv.svg) | 两座示意高斯峰。老化变矮并右移 0.03 V | 分析 | 阶段 4 §4.6 / 详解③ |
| [在线参数辨识闭环](assets/online-identification-loop.svg) | 有激励才计算残差；候选参数经过物理围栏与历史趋势验证后才更新 | 应用 | 阶段 4 §4.4b |
| [日历与循环两只老化时钟](assets/aging-two-clocks-stage4.svg) | 时间、温度与存储 SOC 推动日历支；累计 Ah、倍率与 DOD 推动循环支 | 分析 | 阶段 4 §4.6b |
| [HPPC 脉冲六步解剖](handraw/exports/hppc-pulse.webp) | 预静置 → 注入 → 欧姆跳变 → 极化爬升 → 撤流回弹 → 松弛；40 s 窗只够 1.1τ，窗长决定辨识可信度 | 分析 | [书稿第 28 章](../../bms-book/book/28-HPPC曲线解剖.md) |
| [充电地图四约束取最小](assets/charging-map-min.svg) | 先按温度和 SOC 查格点，再取析锂、温度、电压与 SOP 四项上限的最小值 | 应用 | 阶段 4 §4.7b |
| [I² 的频率成分](handraw/exports/isquared-spectrum.webp) | 正弦给直流 + 2ω；对称双极方波 I² 恒为 A²；0/A 开关保留原频率；带偏置则直流、ω、2ω 三根都在 | 分析 | [书稿第 14 章](../../bms-book/book/14-SOP与热.md) |
| [两道观察窗量出的内阻](handraw/exports/rint-windows.webp) | 五条带横跨 10⁻⁴–10⁷ s 对数轴；10 ms 窗止于双电层，10 s 窗里扩散才刚开始——两窗量出的阻值不是同一个数 | 分析 | [书稿第 1 章](../../bms-book/book/01-电池里在发生什么.md) |

### 阶段 5：通信

| 动画 | 演示 | 层级 | 出现位置 |
|---|---|---|---|
| [Modbus 帧与差分波形](assets/rs485-modbus-frame.svg) | 8 字节各司其职 + A/B 反相 | 应用 | 阶段 5 |
| [CAN 仲裁](assets/can-arbitration.svg) | 显性 0 盖过隐性 1，ID 小者胜 | 理解 | 阶段 5 |
| [GB/T 27930 握手](assets/gbt-27930-handshake.svg) | 四段流程示意：需求跟随，超时停充。秒和安培不是国标摘录 | 分析 | 阶段 5 |
| [UART 字节状态机](assets/uart-byte-machine.svg) | 找帧头、收长度、对 CRC；坏帧计数后重新同步 | 应用 | 阶段 5 §5.2 |
| [Modbus RTU 静默划帧](assets/modbus-rtu-silence.svg) | 帧间 3.5 字符结束一帧；帧内超过 1.5 字符则丢帧 | 理解 | 阶段 5 §5.3 |
| [BLE MTU 与重组](assets/ble-mtu-reassembly.svg) | 默认 MTU 23 把长帧切碎；谈大之后仍要按长度拼回去 | 理解 | 阶段 5 §5.5 |
| [SMBus 命令往返](assets/smbus-sbs-roundtrip.svg) | Voltage()=0x09，低字节在前。示意 0x74+0x0E×256=3700 mV，不是 SOC | 理解 | 阶段 5 §5.5 |
| [协议重同步](handraw/exports/protocol-resync.webp) | 教学帧 AA 55。三个垃圾字节之后仍能认出来；翻一位则坏 CRC 加一 | 应用 | 阶段 5 §5.6 |
| [帧账本五产物](assets/frame-resync-ledger.svg) | 第 13 帧 CRC 坏被丢弃，垃圾字节触发重同步，账面 99/100、缺 13 | 应用 | [书稿第 20 章](../../bms-book/book/20-上位机与数据链.md) |
| [CAN 教学帧](assets/can-bms-frame.svg) | 标识符、SOC、电流、总压。不是厂商 DBC | 理解 | 阶段 5 §5.4 |
| [CAN 位填充](assets/can-bit-stuff.svg) | 独立 64 位从零计数：全同值 12 位 / 152 µs，最坏位型 15 位 / 158 µs。不是整帧 | 理解 | 阶段 5 §5.4 |
| [UDS 安全访问](assets/uds-sec-access.svg) | 27 01 要种子、27 02 回密钥；连错 3 次 0x36，罚等未到 0x37。字节与 10 s 是示意 | 应用 | 阶段 5 §5.6b |
| [CP 占空比](assets/cc-cp-duty.svg) | 10%–85%：I=60×占空比。6 A 到 51 A。不是标准摘录 | 理解 | 阶段 5 §5.4 |
| [菊花链超时](assets/daisy-fault-recover.svg) | t=2.0+0.05k ms。超时是大头。不是手册时序 | 理解 | 阶段 5 §5.1 / 详解② |
| [结构合法与语义可信的分界](handraw/exports/structure-vs-trust.webp) | 头、长度、CRC 三道检查全过之后，缩放、端序、固件版本、滚动计数器和信号新鲜度都还没验；三道检查看不出字节是什么时候采的 | 分析 | [书稿第 29 章](../../bms-book/book/29-帧状态机边界.md) |

### 阶段 6：高压、安全与量产

| 动画 | 演示 | 层级 | 出现位置 |
|---|---|---|---|
| [预充回路](assets/precharge.svg) | 上电时序：预充→爬压→合主闸 | 应用 | ① / 阶段 6 |
| [预充与主动放电时序](assets/precharge-vs-discharge.svg) | 预充在合主闸前；主动放电在触点分开后。示意图 | 理解 | ④ / 阶段 6 |
| [isoSPI 菊花链](assets/isospi-daisy.svg) | 数据接力穿隔离墙 | 理解 | ② / 阶段 6 |
| [高压互锁 HVIL](assets/hvil-loop.svg) | 环在 0 ms 断。对数轴原点标 ≤1 ms。约 15 ms 开闸，约 30 ms 母线开始掉 | 理解 | 阶段 6 |
| [HVIL 断环顺序](assets/hvil-break-order.svg) | 环断开，接触器打开，母线再掉下来。错序对照。示意图 | 理解 | 阶段 6 |
| [主动放电](assets/active-discharge.svg) | 被动泄放很慢；确认断开后再用小电阻在数秒内拉低母线 | 理解 | 详解④ §1.3 |
| [主动放电电阻在接触器旁](assets/active-discharge-beside-contactor.svg) | 200 Ω、τ=0.2 s，到 60 V 约 0.38 s。闸还合着时按 800 W 持续吃功率。实拍仍然没有 | 理解 | 详解④ §1.3 |
| [绝缘检测电桥](assets/imd-bridge.svg) | 两次投切换来两个方程，解出 R_iso± | 分析 | 阶段 6 |
| [并簇环流](assets/parallel-cluster-circulating.svg) | 压差落在毫欧上 → 数百安对冲 | 分析 | 阶段 6 |
| [DTC 故障快照](assets/dtc-snapshot.svg) | 越线一瞬冻结 U/I/T/SOC/时间戳 | 应用 | 阶段 6 §6.2.2 |
| [快照回放](assets/dtc-snapshot-replay.svg) | 过充帧先冻结，随后的短路不覆盖。示意图，不是实验台照片 | 应用 | 阶段 6 §6.2.5 |
| [电池 HIL 实验台场景](assets/hil-bench-scene.svg) | 可编程电源、故障注入、被测 BMS、上位机。示意图·待实拍 | 应用 | 阶段 6 §6.2.5 |
| [云端与包端切断](assets/cloud-vs-pack-protection.svg) | 短路示例 10 μs、过充 80–200 ms，都早于正常存储最多 30 s。不是平台截图 | 评价 | 阶段 6 §6.2.6 |
| [电池云仪表盘](assets/cloud-bms-dashboard.svg) | 正常存储年龄按 30 s 打锯齿，3 级报警不超过 1 s。切断不靠这条记录 | 评价 | 阶段 6 §6.2.6 |
| [被动均衡分时调度](assets/balance-scheduling.svg) | 入口条件门控 → 泄放/关断/复测轮询 → 压差收敛 | 应用 | 阶段 6 §6.3 |
| [HIL 测试台](assets/hil-testbench.svg) | 电芯模拟器 + 故障注入矩阵 + 上位机自动判定 | 评价 | 阶段 6 §6.5 |
| [过充安全路径](assets/asil-overcharge-path.svg) | 先查开线，硬件比较器不经过 MCU。示意图 | 评价 | 阶段 6 §6.4.1 |
| [认证现场三件事](assets/cert-floor-scene.svg) | 教学反应 10 ms 硬件切断，停掉的软件一直不断。100 ms 是示意 FTTI，不是认证结论。实拍仍然没有 | 评价 | 阶段 6 §6.4.1 |
| [电芯追溯链](assets/cell-trace-chain.svg) | 二维码到包序列号；错芯不能靠均衡抹平。示意图 | 评价 | 阶段 6 §6.5.1 |
| [信任根三通道](assets/trust-root-gates.svg) | 改字节被哈希门拦、改行数被计数门拦、两边同改并重算哈希全放行——信任根是人写的元数据 | 评价 | [书稿第 21 章](../../bms-book/book/21-数据准备.md) |
| [热管理三路线](assets/thermal-paths.svg) | 风冷/液冷/直冷散热路径对比，BMS 测温降额职责不变 | 评价 | 阶段 6 §6.1.6 |
| [接触器粘连检测](assets/contactor-weld-check.svg) | 正常侧 400·e^{−t}：0.1 s 约 362 V，5 s 约 2.7 V。粘连侧停在 400 V | 分析 | 详解④ §2.2 |
| [母线仍有电的四种形状](handraw/exports/bus-live-shapes.webp) | 同一个「仍有电」读数，四种候选原因各画一条线：正常指数衰减、贴近包压、慢于预期、读数不动、投入放电后不降；形状分得开，原因仍要证据分 | 分析 | [书稿第 8 章](../../bms-book/book/08-硬件失效与二次保护.md) |
| [看门狗与安全态](assets/watchdog-safestate.svg) | 喂狗停止→复位；硬件钳位让失控=断高压 | 评价 | 详解④ §3.2 |
| [采样线断线检测](assets/open-wire-detection.svg) | 悬空引脚被检测电流推向异常电平，先信线再信数 | 分析 | 详解④ §3.4 |
| [主动放电能量与时间](assets/discharge-energy-time.svg) | 80 J；47 kΩ 约 89 s，200 Ω 约 0.38 s 到 60 V | 理解 | 详解④ §1.3 |
| [HVIL 毫秒时序](assets/hvil-ms-timing.svg) | 环先断，约 15 ms 开闸，约 30 ms 母线开始掉 | 理解 | 阶段 6 §6.1.1 |
| [热传播](assets/thermal-propagation.svg) | 切断外部电流，带不走已经在芯里的热 | 分析 | 阶段 6 §6.1.4 |
| [方波注入绝缘](assets/imd-square-inject.svg) | 尖峰是电容电流；稳态大约 1.9 µA 对 33 µA | 分析 | 阶段 6 §6.1.3 |
| [液冷沿程温差](assets/liquid-cool-spread.svg) | 小流量首尾差大；流量加大，温差收拢 | 评价 | 阶段 6 §6.1.6 |
| [绝缘故障在哪](assets/iso-fault-locate.svg) | 故障远小于采样电阻时，电压沿母线位置近似成直线 | 分析 | 阶段 6 §6.1.3 |
| [休眠与唤醒电流](assets/wake-sleep-budget.svg) | 30 µA 平台上叠着短脉冲；平均比常开的毫安小一截 | 评价 | 阶段 6 §6.5 |
| [静置 K 值](assets/k-value-rest.svg) | 两根示意斜率：72 h 掉 0.72 mV 或 5.76 mV。不是通用红线 | 评价 | 阶段 6 §6.5.1 |
| [FTTI 预算](assets/ftti-time-budget.svg) | 周期上限 = 100−10−去抖。红点是 110 ms 的坏例子 | 评价 | 阶段 6 §6.4 / 详解④ |
| [覆盖率残余](assets/fmea-dc-residual.svg) | 100×(1−DC) FIT。99% 还剩 1。不是认证 | 评价 | 阶段 6 §6.4 / 详解④ |
| [温升速率早警](assets/tr-rate-warning.svg) | 70 s、39 °C 时斜率已是 1.5 °C/s。不是实验 | 分析 | 阶段 6 §6.1.4 / 详解④ |
| [掉线缓冲](assets/cloud-outage-buffer.svg) | n=min(60,t)。90 s 后最早的 30 s 已被盖掉 | 评价 | 阶段 6 §6.2.6 / 详解④ |

<!-- m04-review-assets: 源图与阶段 6 图解伴读共用；不是新增独立知识点。 -->

### 微课 04：预充超时与合闸证据

| 图解 | 读图重点 | 层级 | 伴读 |
|---|---|---|---|
| [母线停住的开场](assets/m04-precharge-question.svg) | 约 40 V 的异常教学观测，先提问 | 理解 | [预充证据](../stages/stage-6-precharge-evidence.md) |
| [理想 RC 与压差](assets/m04-precharge-curve.svg) | 0.509 s 到 380 V，仍差 20 V，不授权 K1 | 应用 | 同上 |
| [许可与动作交接](assets/m04-precharge-permit.svg) | 全部许可、命令、动作确认、断 K2 分开 | 分析 | 同上 |
| [四类证据](assets/m04-precharge-evidence.svg) | 命令、辅助状态、电压电流、来源时间 | 分析 | 同上 |
| [预充能量分账](assets/m04-precharge-energy.svg) | 到 95% 为 152＝79.8＋72.2 J | 应用 | 同上 |
| [超时后禁止合闸](assets/m04-precharge-timeout.svg) | 异常示意不代替独立根因证据 | 分析 | 同上 |

### 阶段 7：BMS × AI

| 动画 | 演示 | 层级 | 出现位置 |
|---|---|---|---|
| [三圈边界](assets/ai-role-map.svg) | 令牌沿闸门下行：能放手 → 要签字 → 别碰，走到第三圈停住不动 | 评价 | 阶段 7 §7.2 |
| [证据与印象](handraw/exports/ai-context-vs-truth.webp) | 左栏是你贴进去的原文，右栏是它凭记忆答的印象；跨界被「打回」挡住 | 分析 | 阶段 7 §7.3 |
| [谁签字](assets/ai-signoff-split.svg) | 蓝点走主链（模型解释 → 程序判定 → 人签字），红点走支路被拦回 | 评价 | 阶段 7 §7.4 |
| [五种失败模式与探针](assets/ai-failure-modes.svg) | 五行依次进场，每行配一个「要证据」的探针；右侧置信度条恒满——语气不是证据 | 评价 | 阶段 7 §7.5 |
| [四种问法过管道](assets/re-ask-pipeline.svg) | 正查哈希绿、反查来源黄、断言被逐条挑错、复问还稳得住才算数 | 分析 | [书稿第 24 章](../../bms-book/book/24-BMS与AI.md) |

### 电路板：走线对照

| 动画 | 演示 | 层级 | 出现位置 |
|---|---|---|---|
| [采样线靠近功率回路](assets/sense-beside-power.svg) | 贴着粗铜走，读数在示例的 3.65 V 与 3.78 V 之间跳 | 应用 | 详解⑤ §2 |
| [开尔文与两线](assets/kelvin-vs-twowire.svg) | 引线 0.4 mΩ 算进去，100 A 读成 180 A | 分析 | 详解② §8 / ⑤ §2 / 阶段 3 §3.6 |
| [栅极回流环](assets/gate-return-loop.svg) | 近环示意 10 μs 把 500 A 降到 0，远环示意 200 μs。I²t 来自线性下降的积分 | 应用 | 详解⑤ §3 |
| [隔离槽上的铜桥](assets/isolation-copper-bridge.svg) | 空槽按示意高通挡住直流；铜桥让 400 V 出现在通信侧。不写爬电毫米 | 应用 | 详解⑤ §5 |
| [热耦合到基准](assets/ref-heat-couple.svg) | 均衡电阻贴着基准，整串读数一起偏 | 应用 | 详解⑤ §4 |
| [TVS 守在门口](assets/tvs-at-the-door.svg) | 同一次静电：门口钳住 vs 芯片脚下先挨一下。格数是比例，不报钳位电压也不报认证距离 | 应用 | 详解⑤ §6 |

### STM32 / ESP32 专题

| 动画 | 演示 | 层级 | 出现位置 |
|---|---|---|---|
| [STM32 ADC 注入组同步采样](assets/stm32-adc-injected.svg) | 定时器触发 I/V 背靠背转换 + DMA，对比软件轮询时差 | 应用 | [STM32 专题](../stm32-bms专题.md) §4 |
| [ESP32 睡眠-唤醒电流剖面](assets/esp32-sleep-current.svg) | 10µA 平台 + 150mA 尖峰，占空比算平均电流 | 分析 | [ESP32 专题](../esp32-bms专题.md) §5 |
| [MQTT 发布订阅与遗嘱](assets/mqtt-pubsub-will.svg) | 教学保活 15 s 之后代发遗嘱。15 s 不是厂商默认。保护切断不走这条链路 | 应用 | [ESP32 专题](../esp32-bms专题.md) §4 |

## 实物图

成品保护板、电芯、万用表、NTC、检流电阻、平衡插头、直流电源、密封接触器、线绕电阻、笔记本气量计、保护 IC 特写、带 DW01A/8205A 的单节充电保护板、和主接触器同框的预充电阻、博物馆里的 Faradion 钠离子电池、锂离子电极涂布设备、LibreSolar BMS C1、DIY BQ76940、OVMS 仪表盘、INL / ORNL / DOE 电池试验室、两张电芯仿真器表征台，以及 EcoMat 的 TL431 均衡电路图，在 [assets/photos/](assets/photos/)，来源与授权写在 [PHOTOS.md](assets/photos/PHOTOS.md)。同框分压实测台、TI 官方 BQ769 评估板、isoSPI 线束、主动放电电阻，以及「被测 BMS 在环」的完整 HIL 和功能安全见证现场，仍没有可转载实拍，正文里用标明「示意图·待实拍」的动画。包级采样那张标「待公开手册」。还缺的实拍记在 [共建任务板](../共建任务板.md) T11。涂布设备不是化成或分选工位。LibreSolar 和 DIY 板不是 TI 官方 EVM。试验室照片不是见证现场。仿真器表征台里没有被测 BMS。

**上一篇**　[学习路线总纲](../bms-resources.md) ｜ **目录**　[阶段教程](../../README.md#阶段教程) ｜ **下一篇**　[① 功率回路](01-功率回路-MOS保护与预充.md) ｜ [术语表](../glossary.md)

## 按知识点与梯子找图解

<!-- kp-animation-targets:start -->
图解服务的知识点与梯子级由 `curriculum/concepts.json` 的 `ladder.media` 生成。只列明确绑定的级别；一张图存在不代表 L3 手算或 L5 交付已经通过。

| 图解 | 知识点与梯子入口 |
|---|---|
| [23-spm-ecm](../../bms-book/assets/23-spm-ecm.svg) | `sim-referee-not-signoff`：[L1](../核心问题地图.md#kp-sim-referee-not-signoff-l1) |
| [hppc-pulse](../../bms-book/assets/print/hppc-pulse.webp) | `param-window-reporting`：[L1](../核心问题地图.md#kp-param-window-reporting-l1) / [L4](../核心问题地图.md#kp-param-window-reporting-l4) |
| [referee-window-rmse](../../bms-book/assets/print/referee-window-rmse.svg) | `sim-referee-not-signoff`：[L2](../核心问题地图.md#kp-sim-referee-not-signoff-l2) / [L4](../核心问题地图.md#kp-sim-referee-not-signoff-l4) |
| [afe-register-read](../circuits/assets/afe-register-read.svg) | `afe-crc-register-read`：[L1](../核心问题地图.md#kp-afe-crc-register-read-l1) / [L2](../核心问题地图.md#kp-afe-crc-register-read-l2) / [L3](../核心问题地图.md#kp-afe-crc-register-read-l3) |
| [afe-scan-budget](../circuits/assets/afe-scan-budget.svg) | `mux-scan-budget`：[L3](../核心问题地图.md#kp-mux-scan-budget-l3) / [L5](../核心问题地图.md#kp-mux-scan-budget-l5) |
| [ai-role-map](../circuits/assets/ai-role-map.svg) | `ai-role-circles`：[L1](../核心问题地图.md#kp-ai-role-circles-l1) / [L2](../核心问题地图.md#kp-ai-role-circles-l2) / [L3](../核心问题地图.md#kp-ai-role-circles-l3) / [L5](../核心问题地图.md#kp-ai-role-circles-l5) |
| [ai-signoff-split](../circuits/assets/ai-signoff-split.svg) | `ai-boundary`：[L1](../核心问题地图.md#kp-ai-boundary-l1) / [L4](../核心问题地图.md#kp-ai-boundary-l4) |
| [asil-overcharge-path](../circuits/assets/asil-overcharge-path.svg) | `overcharge-two-root-causes`：[L1](../核心问题地图.md#kp-overcharge-two-root-causes-l1) / [L2](../核心问题地图.md#kp-overcharge-two-root-causes-l2) / [L3](../核心问题地图.md#kp-overcharge-two-root-causes-l3) / [L5](../核心问题地图.md#kp-overcharge-two-root-causes-l5) |
| [balance-vs-pack-current](../circuits/assets/balance-vs-pack-current.svg) | `balance-current-scale`：[L2](../核心问题地图.md#kp-balance-current-scale-l2) |
| [ble-mtu-reassembly](../circuits/assets/ble-mtu-reassembly.svg) | `smbus-ble-boundaries`：[L2](../核心问题地图.md#kp-smbus-ble-boundaries-l2) / [L3](../核心问题地图.md#kp-smbus-ble-boundaries-l3) / [L4](../核心问题地图.md#kp-smbus-ble-boundaries-l4) |
| [bq769-evb-isospi](../circuits/assets/bq769-evb-isospi.svg) | `hv-daisy-isolation`：[L1](../核心问题地图.md#kp-hv-daisy-isolation-l1) / [L2](../核心问题地图.md#kp-hv-daisy-isolation-l2) / [L3](../核心问题地图.md#kp-hv-daisy-isolation-l3) / [L5](../核心问题地图.md#kp-hv-daisy-isolation-l5) |
| [bringup-ladder](../circuits/assets/bringup-ladder.svg) | `bringup-ladder-openwire`：[L1](../核心问题地图.md#kp-bringup-ladder-openwire-l1) / [L5](../核心问题地图.md#kp-bringup-ladder-openwire-l5) |
| [c-rate](../circuits/assets/c-rate.svg) | `c-rate-current`：[L1](../核心问题地图.md#kp-c-rate-current-l1) / [L2](../核心问题地图.md#kp-c-rate-current-l2) / [L3](../核心问题地图.md#kp-c-rate-current-l3) |
| [can-arbitration](../circuits/assets/can-arbitration.svg) | `can-arbitration-dbc`：[L1](../核心问题地图.md#kp-can-arbitration-dbc-l1) / [L4](../核心问题地图.md#kp-can-arbitration-dbc-l4) |
| [can-bit-stuff](../circuits/assets/can-bit-stuff.svg) | `can-arbitration-dbc`：[L3](../核心问题地图.md#kp-can-arbitration-dbc-l3) |
| [cc-cp-duty](../circuits/assets/cc-cp-duty.svg) | `gbt-27930-handshake`：[L5](../核心问题地图.md#kp-gbt-27930-handshake-l5) |
| [cc-cv](../circuits/assets/cc-cv.svg) | `chemistry-voltage-window`：[L1](../核心问题地图.md#kp-chemistry-voltage-window-l1) / [L2](../核心问题地图.md#kp-chemistry-voltage-window-l2) / [L3](../核心问题地图.md#kp-chemistry-voltage-window-l3)；`charge-termination`：[L1](../核心问题地图.md#kp-charge-termination-l1) / [L2](../核心问题地图.md#kp-charge-termination-l2) / [L3](../核心问题地图.md#kp-charge-termination-l3) |
| [cell-trace-chain](../circuits/assets/cell-trace-chain.svg) | `trace-chain-identity`：[L1](../核心问题地图.md#kp-trace-chain-identity-l1) / [L2](../核心问题地图.md#kp-trace-chain-identity-l2) / [L4](../核心问题地图.md#kp-trace-chain-identity-l4) |
| [coulomb-ekf-loop](../circuits/assets/coulomb-ekf-loop.svg) | `soc-drift`：[L2](../核心问题地图.md#kp-soc-drift-l2) / [L4](../核心问题地图.md#kp-soc-drift-l4) |
| [daisy-fault-recover](../circuits/assets/daisy-fault-recover.svg) | `comm-three-layers`：[L1](../核心问题地图.md#kp-comm-three-layers-l1) / [L2](../核心问题地图.md#kp-comm-three-layers-l2) / [L3](../核心问题地图.md#kp-comm-three-layers-l3) / [L5](../核心问题地图.md#kp-comm-three-layers-l5) |
| [divider-bench-same-frame](../circuits/assets/divider-bench-same-frame.svg) | `protection-bench-record`：[L1](../核心问题地图.md#kp-protection-bench-record-l1) |
| [divider-testbench](../circuits/assets/divider-testbench.svg) | `protection-bench-record`：[L3](../核心问题地图.md#kp-protection-bench-record-l3) / [L5](../核心问题地图.md#kp-protection-bench-record-l5) |
| [dtc-snapshot](../circuits/assets/dtc-snapshot.svg) | `dtc-snapshot-freeze`：[L1](../核心问题地图.md#kp-dtc-snapshot-freeze-l1) / [L3](../核心问题地图.md#kp-dtc-snapshot-freeze-l3) / [L4](../核心问题地图.md#kp-dtc-snapshot-freeze-l4) |
| [dw01-protection-schematic](../circuits/assets/dw01-protection-schematic.svg) | `dw01-three-judgements`：[L1](../核心问题地图.md#kp-dw01-three-judgements-l1) / [L2](../核心问题地图.md#kp-dw01-three-judgements-l2) / [L5](../核心问题地图.md#kp-dw01-three-judgements-l5) |
| [fault-latch](../circuits/assets/fault-latch.svg) | `fault-latch-recovery`：[L2](../核心问题地图.md#kp-fault-latch-recovery-l2) / [L3](../核心问题地图.md#kp-fault-latch-recovery-l3) |
| [gbt-27930-handshake](../circuits/assets/gbt-27930-handshake.svg) | `gbt-27930-handshake`：[L1](../核心问题地图.md#kp-gbt-27930-handshake-l1) / [L2](../核心问题地图.md#kp-gbt-27930-handshake-l2) / [L3](../核心问题地图.md#kp-gbt-27930-handshake-l3) / [L4](../核心问题地图.md#kp-gbt-27930-handshake-l4) |
| [highside-gate-drive](../circuits/assets/highside-gate-drive.svg) | `highside-lowside-choice`：[L1](../核心问题地图.md#kp-highside-lowside-choice-l1) / [L3](../核心问题地图.md#kp-highside-lowside-choice-l3) / [L5](../核心问题地图.md#kp-highside-lowside-choice-l5) |
| [hil-testbench](../circuits/assets/hil-testbench.svg) | `eol-static-current`：[L1](../核心问题地图.md#kp-eol-static-current-l1) / [L4](../核心问题地图.md#kp-eol-static-current-l4) / [L5](../核心问题地图.md#kp-eol-static-current-l5) |
| [hvil-break-order](../circuits/assets/hvil-break-order.svg) | `hv-three-tier-hvil`：[L4](../核心问题地图.md#kp-hv-three-tier-hvil-l4) |
| [ica-dqdv](../circuits/assets/ica-dqdv.svg) | `soh-window-and-dqdv`：[L2](../核心问题地图.md#kp-soh-window-and-dqdv-l2) / [L5](../核心问题地图.md#kp-soh-window-and-dqdv-l5) |
| [imd-bridge](../circuits/assets/imd-bridge.svg) | `imd-two-equations`：[L1](../核心问题地图.md#kp-imd-two-equations-l1) / [L5](../核心问题地图.md#kp-imd-two-equations-l5) |
| [imd-square-inject](../circuits/assets/imd-square-inject.svg) | `imd-two-equations`：[L2](../核心问题地图.md#kp-imd-two-equations-l2) |
| [iso-fault-locate](../circuits/assets/iso-fault-locate.svg) | `imd-two-equations`：[L3](../核心问题地图.md#kp-imd-two-equations-l3) |
| [isospi-daisy](../circuits/assets/isospi-daisy.svg) | `hv-three-tier-hvil`：[L1](../核心问题地图.md#kp-hv-three-tier-hvil-l1) / [L5](../核心问题地图.md#kp-hv-three-tier-hvil-l5) |
| [k-value-rest](../circuits/assets/k-value-rest.svg) | `trace-chain-identity`：[L3](../核心问题地图.md#kp-trace-chain-identity-l3) / [L5](../核心问题地图.md#kp-trace-chain-identity-l5) |
| [kalman-gain](../circuits/assets/kalman-gain.svg) | `ekf-gain-trust`：[L1](../核心问题地图.md#kp-ekf-gain-trust-l1) |
| [kelvin-vs-twowire](../circuits/assets/kelvin-vs-twowire.svg) | `pcb-five-disciplines`：[L1](../核心问题地图.md#kp-pcb-five-disciplines-l1) / [L3](../核心问题地图.md#kp-pcb-five-disciplines-l3) |
| [li-ion-working](../circuits/assets/li-ion-working.svg) | `ion-electron-paths`：[L1](../核心问题地图.md#kp-ion-electron-paths-l1) / [L2](../核心问题地图.md#kp-ion-electron-paths-l2) / [L3](../核心问题地图.md#kp-ion-electron-paths-l3) / [L5](../核心问题地图.md#kp-ion-electron-paths-l5) |
| [mcu-loop-slack](../circuits/assets/mcu-loop-slack.svg) | `loop-slack-watchdog`：[L1](../核心问题地图.md#kp-loop-slack-watchdog-l1) / [L3](../核心问题地图.md#kp-loop-slack-watchdog-l3) / [L5](../核心问题地图.md#kp-loop-slack-watchdog-l5) |
| [modbus-rtu-silence](../circuits/assets/modbus-rtu-silence.svg) | `rs485-modbus-framing`：[L3](../核心问题地图.md#kp-rs485-modbus-framing-l3) / [L4](../核心问题地图.md#kp-rs485-modbus-framing-l4) |
| [mos-rdson-heating](../circuits/assets/mos-rdson-heating.svg) | `mos-drive-and-heat`：[L3](../核心问题地图.md#kp-mos-drive-and-heat-l3) / [L5](../核心问题地图.md#kp-mos-drive-and-heat-l5) |
| [mosfet-backtoback](../circuits/assets/mosfet-backtoback.svg) | `five-protections-table`：[L1](../核心问题地图.md#kp-five-protections-table-l1) / [L2](../核心问题地图.md#kp-five-protections-table-l2)；`terminal-port-topology`：[L1](../核心问题地图.md#kp-terminal-port-topology-l1) / [L2](../核心问题地图.md#kp-terminal-port-topology-l2) / [L5](../核心问题地图.md#kp-terminal-port-topology-l5) |
| [mux-scan](../circuits/assets/mux-scan.svg) | `mux-scan-budget`：[L1](../核心问题地图.md#kp-mux-scan-budget-l1) / [L2](../核心问题地图.md#kp-mux-scan-budget-l2) |
| [oc-level-delay](../circuits/assets/oc-level-delay.svg) | `oc-tiers-i2t`：[L1](../核心问题地图.md#kp-oc-tiers-i2t-l1) / [L5](../核心问题地图.md#kp-oc-tiers-i2t-l5) |
| [ocv-lfp-nmc-na](../circuits/assets/ocv-lfp-nmc-na.svg) | `cathode-family-traits`：[L1](../核心问题地图.md#kp-cathode-family-traits-l1) / [L2](../核心问题地图.md#kp-cathode-family-traits-l2) |
| [open-wire-detection](../circuits/assets/open-wire-detection.svg) | `bringup-ladder-openwire`：[L2](../核心问题地图.md#kp-bringup-ladder-openwire-l2) |
| [overdischarge-copper](../circuits/assets/overdischarge-copper.svg) | `deep-discharge-triage`：[L1](../核心问题地图.md#kp-deep-discharge-triage-l1) / [L2](../核心问题地图.md#kp-deep-discharge-triage-l2) / [L3](../核心问题地图.md#kp-deep-discharge-triage-l3) |
| [precharge](../circuits/assets/precharge.svg) | `precharge-evidence`：[L1](../核心问题地图.md#kp-precharge-evidence-l1) |
| [rc-step-r0-tail](../circuits/assets/rc-step-r0-tail.svg) | `hppc-identification`：[L2](../核心问题地图.md#kp-hppc-identification-l2) / [L4](../核心问题地图.md#kp-hppc-identification-l4)；`param-window-reporting`：[L2](../核心问题地图.md#kp-param-window-reporting-l2) |
| [rs485-modbus-frame](../circuits/assets/rs485-modbus-frame.svg) | `rs485-modbus-framing`：[L1](../核心问题地图.md#kp-rs485-modbus-framing-l1) / [L2](../核心问题地图.md#kp-rs485-modbus-framing-l2) |
| [sei-sqrt-plating](../circuits/assets/sei-sqrt-plating.svg) | `temp-derate-charge`：[L2](../核心问题地图.md#kp-temp-derate-charge-l2) / [L3](../核心问题地图.md#kp-temp-derate-charge-l3) |
| [series-parallel-pack](../circuits/assets/series-parallel-pack.svg) | `series-parallel-taps`：[L1](../核心问题地图.md#kp-series-parallel-taps-l1) / [L5](../核心问题地图.md#kp-series-parallel-taps-l5) |
| [short-circuit-timeline](../circuits/assets/short-circuit-timeline.svg) | `protection-accident-origin`：[L1](../核心问题地图.md#kp-protection-accident-origin-l1) |
| [short-i2t-window](../circuits/assets/short-i2t-window.svg) | `oc-tiers-i2t`：[L3](../核心问题地图.md#kp-oc-tiers-i2t-l3) |
| [shunt-kelvin](../circuits/assets/shunt-kelvin.svg) | `board-parts-id`：[L2](../核心问题地图.md#kp-board-parts-id-l2) / [L3](../核心问题地图.md#kp-board-parts-id-l3) |
| [shunt-offset-tempco](../circuits/assets/shunt-offset-tempco.svg) | `shunt-offset-tempco`：[L1](../核心问题地图.md#kp-shunt-offset-tempco-l1) / [L2](../核心问题地图.md#kp-shunt-offset-tempco-l2) / [L4](../核心问题地图.md#kp-shunt-offset-tempco-l4) / [L5](../核心问题地图.md#kp-shunt-offset-tempco-l5) |
| [smbus-sbs-roundtrip](../circuits/assets/smbus-sbs-roundtrip.svg) | `smbus-ble-boundaries`：[L1](../核心问题地图.md#kp-smbus-ble-boundaries-l1) / [L5](../核心问题地图.md#kp-smbus-ble-boundaries-l5) |
| [soh-aging](../circuits/assets/soh-aging.svg) | `soc-capacity-denominator`：[L1](../核心问题地图.md#kp-soc-capacity-denominator-l1) / [L2](../核心问题地图.md#kp-soc-capacity-denominator-l2) / [L3](../核心问题地图.md#kp-soc-capacity-denominator-l3)；`soh-dual-indicators`：[L1](../核心问题地图.md#kp-soh-dual-indicators-l1) / [L2](../核心问题地图.md#kp-soh-dual-indicators-l2) / [L3](../核心问题地图.md#kp-soh-dual-indicators-l3) / [L5](../核心问题地图.md#kp-soh-dual-indicators-l5) |
| [soh-partial-window](../circuits/assets/soh-partial-window.svg) | `soh-window-and-dqdv`：[L1](../核心问题地图.md#kp-soh-window-and-dqdv-l1) / [L3](../核心问题地图.md#kp-soh-window-and-dqdv-l3) / [L4](../核心问题地图.md#kp-soh-window-and-dqdv-l4) |
| [sop-voltage-limit](../circuits/assets/sop-voltage-limit.svg) | `sop-minimum`：[L1](../核心问题地图.md#kp-sop-minimum-l1) |
| [state-machine](../circuits/assets/state-machine.svg) | `protection-state-machine`：[L1](../核心问题地图.md#kp-protection-state-machine-l1) / [L5](../核心问题地图.md#kp-protection-state-machine-l5)；`fault-latch-recovery`：[L1](../核心问题地图.md#kp-fault-latch-recovery-l1)；`production-state-machine`：[L1](../核心问题地图.md#kp-production-state-machine-l1) / [L2](../核心问题地图.md#kp-production-state-machine-l2) / [L3](../核心问题地图.md#kp-production-state-machine-l3) |
| [temp-ichg-derate](../circuits/assets/temp-ichg-derate.svg) | `temp-derate-charge`：[L1](../核心问题地图.md#kp-temp-derate-charge-l1) / [L4](../核心问题地图.md#kp-temp-derate-charge-l4) / [L5](../核心问题地图.md#kp-temp-derate-charge-l5) |
| [temp-window-protect](../circuits/assets/temp-window-protect.svg) | `ntc-placement-temp-window`：[L3](../核心问题地图.md#kp-ntc-placement-temp-window-l3) / [L5](../核心问题地图.md#kp-ntc-placement-temp-window-l5) |
| [topology-scan-time](../circuits/assets/topology-scan-time.svg) | `bms-three-forms`：[L1](../核心问题地图.md#kp-bms-three-forms-l1) / [L2](../核心问题地图.md#kp-bms-three-forms-l2) / [L3](../核心问题地图.md#kp-bms-three-forms-l3) |
| [uart-byte-machine](../circuits/assets/uart-byte-machine.svg) | `protocol-resync`：[L1](../核心问题地图.md#kp-protocol-resync-l1) |
| [uds-sec-access](../circuits/assets/uds-sec-access.svg) | `comm-write-lockdown`：[L1](../核心问题地图.md#kp-comm-write-lockdown-l1) / [L2](../核心问题地图.md#kp-comm-write-lockdown-l2) / [L3](../核心问题地图.md#kp-comm-write-lockdown-l3) / [L4](../核心问题地图.md#kp-comm-write-lockdown-l4) / [L5](../核心问题地图.md#kp-comm-write-lockdown-l5) |
| [wake-sleep-budget](../circuits/assets/wake-sleep-budget.svg) | `eol-static-current`：[L2](../核心问题地图.md#kp-eol-static-current-l2) / [L3](../核心问题地图.md#kp-eol-static-current-l3) |
| [watchdog-window-saw](../circuits/assets/watchdog-window-saw.svg) | `loop-slack-watchdog`：[L2](../核心问题地图.md#kp-loop-slack-watchdog-l2) / [L4](../核心问题地图.md#kp-loop-slack-watchdog-l4) |
| [adc-quantization](../circuits/handraw/exports/adc-quantization.webp) | `measurement-budget`：[L1](../核心问题地图.md#kp-measurement-budget-l1) / [L2](../核心问题地图.md#kp-measurement-budget-l2)；`sampling-error-budget`：[L1](../核心问题地图.md#kp-sampling-error-budget-l1) |
| [ai-context-vs-truth](../circuits/handraw/exports/ai-context-vs-truth.webp) | `ai-boundary`：[L1](../核心问题地图.md#kp-ai-boundary-l1) / [L2](../核心问题地图.md#kp-ai-boundary-l2)；`ai-signoff-chain`：[L1](../核心问题地图.md#kp-ai-signoff-chain-l1) / [L2](../核心问题地图.md#kp-ai-signoff-chain-l2) / [L3](../核心问题地图.md#kp-ai-signoff-chain-l3) / [L4](../核心问题地图.md#kp-ai-signoff-chain-l4) / [L5](../核心问题地图.md#kp-ai-signoff-chain-l5)；`ai-failure-probes`：[L1](../核心问题地图.md#kp-ai-failure-probes-l1) / [L2](../核心问题地图.md#kp-ai-failure-probes-l2) / [L3](../核心问题地图.md#kp-ai-failure-probes-l3) / [L4](../核心问题地图.md#kp-ai-failure-probes-l4) / [L5](../核心问题地图.md#kp-ai-failure-probes-l5) |
| [balance-settle-window](../circuits/handraw/exports/balance-settle-window.webp) | `balance-settle-window`：[L1](../核心问题地图.md#kp-balance-settle-window-l1) / [L2](../核心问题地图.md#kp-balance-settle-window-l2) / [L3](../核心问题地图.md#kp-balance-settle-window-l3) / [L5](../核心问题地图.md#kp-balance-settle-window-l5) |
| [bms-signal-budget](../circuits/handraw/exports/bms-signal-budget.webp) | `three-probes`：[L1](../核心问题地图.md#kp-three-probes-l1) / [L2](../核心问题地图.md#kp-three-probes-l2) / [L5](../核心问题地图.md#kp-three-probes-l5)；`bms-five-modules`：[L1](../核心问题地图.md#kp-bms-five-modules-l1) / [L2](../核心问题地图.md#kp-bms-five-modules-l2) / [L5](../核心问题地图.md#kp-bms-five-modules-l5) |
| [bus-live-shapes](../circuits/handraw/exports/bus-live-shapes.webp) | `bus-live-shape-diagnosis`：[L1](../核心问题地图.md#kp-bus-live-shape-diagnosis-l1) / [L2](../核心问题地图.md#kp-bus-live-shape-diagnosis-l2) / [L3](../核心问题地图.md#kp-bus-live-shape-diagnosis-l3) / [L4](../核心问题地图.md#kp-bus-live-shape-diagnosis-l4) / [L5](../核心问题地图.md#kp-bus-live-shape-diagnosis-l5) |
| [cell-inconsistency-barrel](../circuits/handraw/exports/cell-inconsistency-barrel.webp) | `weakest-cell`：[L1](../核心问题地图.md#kp-weakest-cell-l1) / [L2](../核心问题地图.md#kp-weakest-cell-l2) |
| [coulomb-counting](../circuits/handraw/exports/coulomb-counting.webp) | `soc-drift`：[L1](../核心问题地图.md#kp-soc-drift-l1) / [L2](../核心问题地图.md#kp-soc-drift-l2)；`shunt-offset-tempco`：[L3](../核心问题地图.md#kp-shunt-offset-tempco-l3) |
| [error-budget-waterfall](../circuits/handraw/exports/error-budget-waterfall.webp) | `measurement-budget`：[L1](../核心问题地图.md#kp-measurement-budget-l1) / [L3](../核心问题地图.md#kp-measurement-budget-l3) / [L4](../核心问题地图.md#kp-measurement-budget-l4)；`sampling-error-budget`：[L2](../核心问题地图.md#kp-sampling-error-budget-l2) / [L3](../核心问题地图.md#kp-sampling-error-budget-l3) |
| [hppc-pulse](../circuits/handraw/exports/hppc-pulse.webp) | `hppc-identification`：[L1](../核心问题地图.md#kp-hppc-identification-l1) / [L2](../核心问题地图.md#kp-hppc-identification-l2) |
| [internal-resistance](../circuits/handraw/exports/internal-resistance.webp) | `load-voltage-drop`：[L1](../核心问题地图.md#kp-load-voltage-drop-l1) / [L2](../核心问题地图.md#kp-load-voltage-drop-l2) / [L3](../核心问题地图.md#kp-load-voltage-drop-l3) |
| [ocv-plateau-distrust](../circuits/handraw/exports/ocv-plateau-distrust.webp) | `ocv-trust`：[L2](../核心问题地图.md#kp-ocv-trust-l2) |
| [ocv-rest-timeline](../circuits/handraw/exports/ocv-rest-timeline.webp) | `ocv-trust`：[L1](../核心问题地图.md#kp-ocv-trust-l1) / [L3](../核心问题地图.md#kp-ocv-trust-l3) |
| [ov-hysteresis-delay](../circuits/handraw/exports/ov-hysteresis-delay.webp) | `protection-debounce`：[L1](../核心问题地图.md#kp-protection-debounce-l1) / [L4](../核心问题地图.md#kp-protection-debounce-l4)；`ov-hysteresis-recovery`：[L1](../核心问题地图.md#kp-ov-hysteresis-recovery-l1) / [L2](../核心问题地图.md#kp-ov-hysteresis-recovery-l2) / [L3](../核心问题地图.md#kp-ov-hysteresis-recovery-l3) / [L5](../核心问题地图.md#kp-ov-hysteresis-recovery-l5) |
| [overcharge-protection](../circuits/handraw/exports/overcharge-protection.webp) | `overcharge-chain`：[L1](../核心问题地图.md#kp-overcharge-chain-l1) / [L2](../核心问题地图.md#kp-overcharge-chain-l2) |
| [polarization-physics](../circuits/handraw/exports/polarization-physics.webp) | `load-voltage-drop`：[L2](../核心问题地图.md#kp-load-voltage-drop-l2) / [L4](../核心问题地图.md#kp-load-voltage-drop-l4) |
| [precharge-sequence-curve](../circuits/handraw/exports/precharge-sequence-curve.webp) | `precharge-evidence`：[L1](../核心问题地图.md#kp-precharge-evidence-l1) / [L2](../核心问题地图.md#kp-precharge-evidence-l2) / [L4](../核心问题地图.md#kp-precharge-evidence-l4) |
| [protection-debounce](../circuits/handraw/exports/protection-debounce.webp) | `protection-debounce`：[L1](../核心问题地图.md#kp-protection-debounce-l1) / [L2](../核心问题地图.md#kp-protection-debounce-l2) |
| [protocol-resync](../circuits/handraw/exports/protocol-resync.webp) | `protocol-resync`：[L1](../核心问题地图.md#kp-protocol-resync-l1) / [L2](../核心问题地图.md#kp-protocol-resync-l2) / [L3](../核心问题地图.md#kp-protocol-resync-l3) / [L4](../核心问题地图.md#kp-protocol-resync-l4)；`field-by-variation`：[L5](../核心问题地图.md#kp-field-by-variation-l5) |
| [soc-routes](../circuits/handraw/exports/soc-routes.webp) | `soc-anchor-conditions`：[L3](../核心问题地图.md#kp-soc-anchor-conditions-l3) / [L4](../核心问题地图.md#kp-soc-anchor-conditions-l4) |
| [sop-derating](../circuits/handraw/exports/sop-derating.webp) | `sop-minimum`：[L1](../核心问题地图.md#kp-sop-minimum-l1) / [L2](../核心问题地图.md#kp-sop-minimum-l2) / [L4](../核心问题地图.md#kp-sop-minimum-l4) |
| [structure-vs-trust](../circuits/handraw/exports/structure-vs-trust.webp) | `frame-structure-vs-trust`：[L3](../核心问题地图.md#kp-frame-structure-vs-trust-l3) / [L4](../核心问题地图.md#kp-frame-structure-vs-trust-l4) / [L5](../核心问题地图.md#kp-frame-structure-vs-trust-l5) |
| [thermal-runaway](../circuits/handraw/exports/thermal-runaway.webp) | `overcharge-chain`：[L1](../核心问题地图.md#kp-overcharge-chain-l1) / [L4](../核心问题地图.md#kp-overcharge-chain-l4)；`dtdt-early-warning`：[L1](../核心问题地图.md#kp-dtdt-early-warning-l1) |
| [weakest-cell-ah](../circuits/handraw/exports/weakest-cell-ah.webp) | `weakest-cell`：[L1](../核心问题地图.md#kp-weakest-cell-l1) / [L4](../核心问题地图.md#kp-weakest-cell-l4) |
| [s2-multicell-reference](../stages/assets/s2-multicell-reference.svg) | `multicell-floating-channels`：[L1](../核心问题地图.md#kp-multicell-floating-channels-l1) / [L2](../核心问题地图.md#kp-multicell-floating-channels-l2) / [L3](../核心问题地图.md#kp-multicell-floating-channels-l3) / [L5](../核心问题地图.md#kp-multicell-floating-channels-l5) |
| [s3-sense-chain](../stages/assets/s3-sense-chain.svg) | `afe-mcu-split`：[L1](../核心问题地图.md#kp-afe-mcu-split-l1) / [L3](../核心问题地图.md#kp-afe-mcu-split-l3) |
| [s3-sense-route](../stages/assets/s3-sense-route.svg) | `pcb-five-disciplines`：[L2](../核心问题地图.md#kp-pcb-five-disciplines-l2) / [L4](../核心问题地图.md#kp-pcb-five-disciplines-l4) / [L5](../核心问题地图.md#kp-pcb-five-disciplines-l5) |
| [s4-ocv-temp-tables](../stages/assets/s4-ocv-temp-tables.svg) | `soc-engineering-landing`：[L1](../核心问题地图.md#kp-soc-engineering-landing-l1) / [L2](../核心问题地图.md#kp-soc-engineering-landing-l2) |
| [s4-soc-denominator](../stages/assets/s4-soc-denominator.svg) | `soc-four-troublemakers`：[L1](../核心问题地图.md#kp-soc-four-troublemakers-l1) / [L2](../核心问题地图.md#kp-soc-four-troublemakers-l2) / [L3](../核心问题地图.md#kp-soc-four-troublemakers-l3) |
| [s5-field-by-variation](../stages/assets/s5-field-by-variation.svg) | `field-by-variation`：[L1](../核心问题地图.md#kp-field-by-variation-l1) / [L2](../核心问题地图.md#kp-field-by-variation-l2) / [L3](../核心问题地图.md#kp-field-by-variation-l3) |
| [s6-common-cause](../stages/assets/s6-common-cause.svg) | `overcharge-two-root-causes`：[L4](../核心问题地图.md#kp-overcharge-two-root-causes-l4) |
| [s6-dtc-maturity](../stages/assets/s6-dtc-maturity.svg) | `dtc-snapshot-freeze`：[L2](../核心问题地图.md#kp-dtc-snapshot-freeze-l2) / [L5](../核心问题地图.md#kp-dtc-snapshot-freeze-l5) |
| [s6-evidence-review](../stages/assets/s6-evidence-review.svg) | `capstone-rubric-evidence`：[L1](../核心问题地图.md#kp-capstone-rubric-evidence-l1) / [L2](../核心问题地图.md#kp-capstone-rubric-evidence-l2) |
| [s6-ota-ab](../stages/assets/s6-ota-ab.svg) | `ota-ab-rollback`：[L1](../核心问题地图.md#kp-ota-ab-rollback-l1) / [L2](../核心问题地图.md#kp-ota-ab-rollback-l2) / [L3](../核心问题地图.md#kp-ota-ab-rollback-l3) / [L4](../核心问题地图.md#kp-ota-ab-rollback-l4) / [L5](../核心问题地图.md#kp-ota-ab-rollback-l5) |
| [s7-known-quantity-diff](../stages/assets/s7-known-quantity-diff.svg) | `ai-evidence-first`：[L1](../核心问题地图.md#kp-ai-evidence-first-l1) / [L2](../核心问题地图.md#kp-ai-evidence-first-l2) / [L3](../核心问题地图.md#kp-ai-evidence-first-l3) / [L4](../核心问题地图.md#kp-ai-evidence-first-l4) / [L5](../核心问题地图.md#kp-ai-evidence-first-l5) |
<!-- kp-animation-targets:end -->
