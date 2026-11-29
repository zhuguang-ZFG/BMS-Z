# BMS-Z

[English](README.en.md) | **中文**

电池管理系统（BMS）的中文开源学习手册。从电芯与保护板开始，逐步学习采样、状态估算、通信和工程验证。教程配有动画、原创伴读书和可在电脑上运行的实验。

[![tests](https://github.com/zhuguang-ZFG/BMS-Z/actions/workflows/tests.yml/badge.svg)](https://github.com/zhuguang-ZFG/BMS-Z/actions/workflows/tests.yml)
[![links](https://github.com/zhuguang-ZFG/BMS-Z/actions/workflows/links.yml/badge.svg)](https://github.com/zhuguang-ZFG/BMS-Z/actions/workflows/links.yml)
[![许可：文档 CC BY-SA 4.0 · 代码 MIT](https://img.shields.io/badge/%E8%AE%B8%E5%8F%AF-CC%20BY--SA%204.0%20%C2%B7%20MIT-blue)](#许可)
[![最近更新](https://img.shields.io/github/last-commit/zhuguang-ZFG/BMS-Z)](https://github.com/zhuguang-ZFG/BMS-Z/commits/main)

⚠️ **锂电池实验有真实火灾风险。** 碰真电池前先备护目镜与防火垫；安全纪律与器材见 [预算清单](docs/budget.md) 与 [阶段 2](docs/stages/stage-2-主线-单节保护板.md)。本仓库是学习材料，不构成安全认证依据；阈值为示例值，设计以电芯/芯片 datasheet 与强制标准为准。

## 两卷结构

本仓库是**《从模拟电路到 BMS》**两卷本的成书源与站点源：一条从器件原理走到电池管理系统的硬件自学路线。

- **卷一《通往模拟电路之路》**从欧姆定律与 RC 走到运放、基准、PCB 与排故（19 章，第 0–18 章；正文、动画与成书管线在 [`analog/`](analog/README.md)）；
- **卷二《BMS 实战：从一颗电芯到一套证据链》**是本页以下的部分（32 章 + 附录 A–E）。

两卷共享系列扉页、阅读指南、两卷总目录与合并术语表（72 条）；统一从 [`book/build.py`](book/build.py) 构建站点、单文件 HTML、A4/16K PDF、EPUB、两卷合订的 A4 PDF 与 EPUB，以及两卷下载目录。在线阅读走[文档站](https://zhuguang-zfg.github.io/BMS-Z/)，离线阅读走[下载页](https://zhuguang-zfg.github.io/BMS-Z/downloads/)（两卷 HTML/PDF/EPUB、两卷合集 PDF/EPUB + SHA-256）。合并设计见 [合并 spec](docs/superpowers/specs/2026-11-11-merge-analog-into-bms-design.md)。

## 从这里开始（零基础）

先做[第 1 课：电压、电流与电量](docs/course/01-units.md)，用纸笔算清一节电芯的电量和能量。接着按 [24 课连续路线](docs/course/index.md)，给同一个虚拟 4S 电池包逐步加入采样、保护、电量估算、充电均衡与通信。前三课只需四则运算，第 4 课再准备电脑；全程默认不操作真实电池。

每三课留下一件自己的作品：计算单、采样记录、动作日志，最后接成可重跑的故障回放项目。用[五个能力阶段](docs/stages/能力阶段.md)检查从入门到工程交付还缺哪一步；完成 PC 课程后，再按[第 24 课](docs/course/24-mastery.md)选择测量、模型或系统方向继续。

想先试一道题，可以从[四组对照实验](docs/course/practice.md)的纸笔题开始：电流翻倍，掉压和发热各变几倍？电脑练习支持固定题目、分级提示和手动揭晓推演。

主线教程和推荐的入门视频都是中文，英文资料在总纲里标为可选。已有基础可以先做能力阶段页的自检，再[按目标查专题](docs/stages/按目标选路线.md)。

### 备选入口

学习中需要查阅或继续练习时，用下面这些入口。

| 你要做什么 | 去哪里 |
|---|---|
| 选择进度与路线 | [24 课连续课程](docs/course/index.md) · [项目使用说明](docs/course/project.md) · [按目标查专题](docs/stages/按目标选路线.md) |
| 查资料 | [全图导航](docs/bms-resources.md) · [参数速查](docs/参数速查卡.md) · [术语表](docs/glossary.md) · [基石阅读](docs/基石阅读.md) · [比喻地图](docs/比喻地图.md) · [口诀速查](docs/口诀速查.md) |
| 读书、选择教材 | [书籍与阅读路线](docs/reading.md) · [视频伴读路线](docs/视频伴读路线.md) · 丛书《从模拟电路到 BMS》：[卷一](analog/README.md) · [卷二](bms-book/README.md)（[下载两卷 HTML/PDF/EPUB 与两卷合集 PDF/EPUB](https://zhuguang-zfg.github.io/BMS-Z/downloads/)，版本以下载页为准） · [完整书籍清单](BMS书籍清单.md) |
| 动手 | [电路动画](docs/circuits/README.md) · [配套代码](#配套代码pc-即可运行ci-守护) · [工具箱](docs/工具箱.md) · [AI 陪练](docs/AI陪练卡.md) |
| 和别人一起学 | [共学](docs/共学/README.md) · [擂台](docs/擂台.md) · [作品墙](docs/作品墙.md) · [讨论区](https://github.com/zhuguang-ZFG/BMS-Z/discussions) |
| 准备器材、排障或参与 | [预算清单](docs/budget.md) · [常见问题](#常见问题faq) · [最近更新](docs/更新动态.md) · [参与共建](#参与共建) |

<details>
<summary><strong>📣 最近更新</strong>　《从模拟电路到 BMS》两卷本首发（[v2.0.0](https://github.com/zhuguang-ZFG/BMS-Z/releases/tag/v2.0.0) 2026-11-12 发布）——HTML、PDF、EPUB 三种阅读版本</summary>

- [AI 陪练卡](docs/AI陪练卡.md)扩成一套可执行的陪练系统：18 组 × 6 条 = 108 条提示，新增阶段 7 卡、六个陪练角色、六种提示、15 分钟流程、取证单与停手规则、错题本与一页速查；「写代码」单独成组，配需求单→最小改动→跑真门→差异审查→人签字五关、代码交付单与「改宽断言不算修好」的返工现场。每张卡直链对应正文。阈值仍不能上板，合并仍要人签字。
- 陪练系统补齐三个出口：[打印版速查卡](docs/AI陪练速查卡.md)把三圈、六种提示、五探针与写代码五关收成 A4 双面卡；[第 3 练 · AI diff 审查](challenges/03-ai-review/README.md)用一份「可见测试全绿、五类问题都在」的夹具练关卡 4，配 `verify.py` 自检；代码交付单另有 GitHub [Issue 模板](.github/ISSUE_TEMPLATE/06-code-delivery.md)与 PR 模板。
- 视频系列**八集出片 + 三条核心问题微课已出片**：正片 7 集 + 续集 1 集，每集横屏与竖屏两版；另有 8 条抖音切片。三条 2:45–2:49 微课分别讲“满电为何掉两格”、“电流归零为何不能立刻查 SOC”和“保护点为什么不是危险点”，全部经过事实台账、实测时间轴与全片审计。成片在 `media/`（不入库）。
- 共学第 8 期 [PC 全链路五天](docs/共学/08-pc全链路五天.md)：从采样到判故一次跑通——100 拍里 99 帧到、1 帧坏 CRC、4 次重同步、8 项自检全过；过压在 tick 48 判定，比电流归零早一拍。
- 共学第 9 期 [电芯建模五天](docs/共学/09-电芯建模五天.md)：一条 OCV 曲线背后是方程不是查表——两端斜率 6.800 V/SOC、中段 0.800 V/SOC；R0 十倍误差把 RMSE 顶到 41.51%，C1 十倍只到 1.00%。
- 共学第 10 期 [无真值诊断五天](docs/共学/10-无真值诊断五天.md)：没有参考 SOC 也能看出模型坏没坏——参数错跟着电流走（相关 −0.288）；恒定的电压偏置却会被滤波器吸收进 SOC，残差安静到 SOC 撞上 100% 才露馅；NASA 回放报告里 `independent_soc_truth` 仍是 `false`。
- 共学第 11 期 [数据准备五天](docs/共学/11-数据准备五天.md)：外部数据先验身份再用——25461 行按用途切四段、三处 SHA-256 对得上，改 1 个字节就被拦；负控也证明哈希不负责「选对了行」。
- 月度外链复查第二轮：当时被排除的域名逐个点过，0 确认死链，`catarc.org.cn` 恢复后移出排除（17→16）、重新受 CI 巡检。
- 真值门不再把 `gh` 的分钟级网络抖动当成「发布记录对不上」：取数加退避重试，重试完仍失败照样报错。
- 共学第 5、6 期：[SOP 五天](docs/共学/05-sop五天.md)学三约束取最小与闭式为什么偏乐观，[热五天](docs/共学/06-热五天.md)从欧姆火平方律走到温度的低通；两份演示仓库根直接跑：`python code/soc/sop_demo.py`、`python code/soc/thermal_demo.py`。
- 共学第 7 期 [HPPC 五天](docs/共学/07-hppc五天.md)：一条脉冲反推 R0/R1/C1 的三步、渐近线为什么要等 3–4 个 τ、40 s 窗与末段均值两种当场骗人的拟合；演示 `python code/soc/hppc_demo.py`（附 6 个回归测试）。
- 新增 [code/soc/thermal_demo.py](code/soc/thermal_demo.py)：集总热模型，六项自验收加 10 个契约测试；配套深读 [ECE5710 Notes07 中文导读](docs/ece5710-notes07-中文导读.md)。
- 站点页脚不再双轨打架：13 页精选链与主题页脚逐向对账，`check_pages.py` 新增门逐向全对（现 34 页 68 向，加一篇共学就多两向）。
- 站点第一次有自己的皮肤（此前仓库里一份 CSS 都没有）：强调色对到动画同源的 Primer 蓝、正文加宽到 46rem、首屏加路线动画；9 张视频封面补上实测宽高，`check_pages.py` 的宽高对账不再对外链放行。深底色的对比数改在构建产物上量：正文 12.81:1、链接 5.54:1。
- 动画目录是 **177** 张，总表在 [动画索引](docs/circuits/README.md#一百七十七张动画与电路图)。
- 只有电脑也能练：[共学快闪](docs/共学/README.md) 十一期五天，[仿真擂台](docs/擂台.md) 第 1 期正在进行。

大白话分批写在 [更新动态](docs/更新动态.md)。原句在 [CHANGELOG](CHANGELOG.md)。

</details>

## 阶段教程

![BMS 学习路线图：七个阶段从入门到产品级，光点逐站巡游](docs/circuits/handraw/exports/bms-roadmap.webp)

> **看图**　从一颗电芯到产品级系统隔着七站，盯着那个游标往前挪：哪两站占掉的时间最长，走完之后底栏递到你手里的又是哪三样东西。

| 阶段 | 你会学到 | 本章动画 | 建议用时 |
|---|---|---:|---|
| [阶段 0 主线](docs/stages/stage-0-主线-电池.md) | 电芯保护、充电与剩余电量；电路和嵌入式另列选读 | 17 | 主线 2–4 天 |
| [阶段 1 认识 BMS](docs/stages/stage-1-认识BMS.md) | 功能模块、五大保护、均衡 | 12 | 1 周 |
| [阶段 2 主线：单节保护板](docs/stages/stage-2-主线-单节保护板.md) | 单节保护 → [多节与接口](docs/stages/stage-2-主线-多节与接口.md) → [实测与验收](docs/stages/stage-2-主线-实测与验收.md) | 13 | 2–4 周 |
| [阶段 3 主线：AFE 与采样](docs/stages/stage-3-主线-AFE与采样.md) | AFE → [固件与功率开关](docs/stages/stage-3-主线-固件与功率开关.md) → [PCB 调试与验收](docs/stages/stage-3-主线-PCB调试与验收.md) | 16 | 1–2 个月 |
| [阶段 4 主线：SOC 估算](docs/stages/stage-4-主线-SOC估算.md) | SOC → [模型与校正](docs/stages/stage-4-主线-模型与校正.md) → [SOH 与 SOP](docs/stages/stage-4-主线-SOH与SOP.md) | 29 | 1–3 个月 |
| [阶段 5 主线：串口与 Modbus](docs/stages/stage-5-主线-串口与Modbus.md) | 串口 → [CAN 与外部接口](docs/stages/stage-5-主线-CAN与外部接口.md) → [协议逆向与安全](docs/stages/stage-5-主线-协议逆向与安全.md) | 14 | 2–4 周 |
| [阶段 6 主线：高压与安全](docs/stages/stage-6-主线-高压与安全.md) | 高压与安全 → [量产与毕业](docs/stages/stage-6-主线-量产与毕业.md)；旁支另列选读 | 29 | 持续 |

- **续集**　[阶段 7 · BMS × AI](docs/stages/stage-7-BMS与AI.md) —— 大模型边界、证据与判定链、失败模式；动画 **4 张**，边用边学。

「本章动画」按各阶段完整讲义中嵌入的 `docs/circuits/assets/*.svg` 与 `docs/circuits/handraw/exports/*.webp` 动画按 slug 去重统计，`-start`／`-end` 静态帧归并到同一动画；阶段页自带的静态手绘机制图（`docs/stages/assets/s<N>-*.svg`）不计入。七篇合计 130；续集阶段 7 另有 4 张。仓库里一共 177 张，其余在电路详解和专题里，总表见 [动画索引](docs/circuits/README.md#一百七十七张动画与电路图)。

## 视频系列

阶段 0–7 各一集（正片 7 集 + 续集 1 集），每集有横屏 1920×1080 与竖屏 1080×1920 两条成片；另按 beat 边界切出 8 条抖音竖屏切片（60–90 秒正片 + 4 秒片尾卡）。分镜 [`tools/video/specs/`](tools/video/specs/) 是唯一真源——旁白、动画引用、音效、BGM 与 B 站 / 小红书 / 抖音 / 知乎的发布文案都从它和实测时间轴生成；成片是可重算产物，落在 `media/`（不入库）。

| 集 | 阶段 | 时长 |
|---|---|---:|
| 第 1 集 · 前置知识 | 0 | 15:27 |
| 第 2 集 · 认识 BMS | 1 | 11:25 |
| 第 3 集 · 保护板实践 | 2 | 12:39 |
| 第 4 集 · AFE + MCU | 3 | 11:19 |
| 第 5 集 · SOC / SOH / SOP | 4 | 15:07 |
| 第 6 集 · 通信与集成 | 5 | 11:12 |
| 第 7 集 · 精通与毕业项目 | 6 | 15:22 |
| 第 8 集 · BMS × AI（续集） | 7 | 6:29 |

流水线、验收命令与不变量见 [tools/README.md](tools/README.md#视频系列toolsvideo)。

**核心问题微课 01 · 满电一拧把为什么掉两格**：横竖两版各 2:49；同一个 20 A 输入贯穿室温 `20 mΩ → 0.40 V`、低温教学值 `120 mΩ → 2.40 V` 与撤载回弹。分镜、三种故事线和导演规格见 [`tools/video/microcourses/`](tools/video/microcourses/README.md)。

**核心问题微课 02 · 电流归零，为什么还不能查 SOC**：横竖两版各 2:45；同一撤流样本从 3.450 V、3.490 V 走向 3.620 V，3.660 V 充电支说明滞回，最后用 `5 mV → 约 6.7 pp` 验证平台区的信息边界。

**核心问题微课 03 · 保护点为什么不是危险点**：横竖两版各 2:45；先把测量误差、容差与工况留量放进电压账，再把采样、确认、判决与执行延迟放进 FTTI 时间账。tick 46 首次越线、tick 48 发命令、tick 49 反馈归零；短路硬件快路径说明连续确认不能套给所有故障。

## 快速入口

- [电路详解六篇](docs/circuits/README.md#六篇详解) — 功率、采样、均衡计量、系统安全、电路板、KiCad 实操
- [动画索引](docs/circuits/README.md#一百七十七张动画与电路图) — 177 张，按阶段各表一行
- [视频系列](tools/README.md#视频系列toolsvideo) — 8 集总课横竖两版 + 8 条抖音切片 + 3 条已出片微课
- [配套代码](code/README.md) — PC 上就能跑的三份参考实现
- [预算清单](docs/budget.md) — 分档买，入门档够用
- [术语表](docs/glossary.md)
- [参与共建](CONTRIBUTING.md) · [任务板](docs/共建任务板.md)
- [核心问题地图](docs/核心问题地图.md) · [项目改造计划](docs/项目改造计划.md) · [教学设计规范](docs/教学设计规范.md)
- [车辆应用分流](docs/车辆应用分流.md) · [开源原理图与 PCB 剖析](docs/开源硬件剖析.md)
- [参数速查卡](docs/参数速查卡.md) · [导读索引](docs/导读索引.md) · [用 Obsidian 打开](docs/obsidian.md)
- [共学快闪](docs/共学/README.md) · [擂台](docs/擂台.md) · [工具箱](docs/工具箱.md) · [AI 陪练卡](docs/AI陪练卡.md) · [基石阅读](docs/基石阅读.md)
- [更新动态](docs/更新动态.md) · [作品墙](docs/作品墙.md) · [讨论区](https://github.com/zhuguang-ZFG/BMS-Z/discussions)

## 项目一览

| 项目 | 数量 |
|---|---|
| 阶段教程 | 7 |
| 卷一教程（`analog/`） | 19 章（第 0–18 章）· 63 页 |
| 电路详解 | 6 |
| SMIL 动画与电路图 | 177 |
| 视频系列 | 8 集 × 横竖两版 + 8 条抖音切片 + 3 条已出片微课 |
| 可在 PC 上跑的代码包 | 3（`soc` / `protocol` / `firmware`） |
| 在线文档站 | [zhuguang-zfg.github.io/BMS-Z](https://zhuguang-zfg.github.io/BMS-Z/)（VitePress：卷一 63 页 + 卷二全部 + 合并术语表，全文检索、深色；[BMS学习路径.html](BMS学习路径.html) 单页入口也在站上） |

## 配套代码（PC 即可运行，CI 守护）

[code/](code/README.md) — 可 PC 化动手任务的参考实现（不是全部硬件任务都有代码）：

- `code/soc/` — Thevenin 电池模型 + 三种 SOC 估算器对比，以及 NASA RW3 实测标定与独立工况回放（Python）
- `code/protocol/` — CRC 校验 + UART 帧状态机解析器（Python）
- `code/firmware/` — BMS 主状态机骨架：保护去抖/故障快照/均衡/休眠（C99）

三个进阶入口：[PC 综合实验](docs/PC综合实验专题.md)把采样、SOC、C 状态机与通信串起来；[SOC 真实数据实验](docs/SOC真实数据专题.md)用随库实测记录检查参数失配；[扩散与常相位实验](docs/扩散与常相位专题.md)把活性颗粒当成球算一遍扩散，量出「一阶拟合不上前段」到底差多少、奈奎斯特尾巴上的 0.94 是谁的数。三篇都提供运行命令、结果解释和修改题。

## 常见问题（FAQ）

**Q1 完全零基础、英文也不好，能学吗？** 从 [24 课中文连续课程](docs/course/index.md)开始，前三课只需四则运算，电脑基础在第 4 课补上；英文资料作为选读。

**Q2 要不要先买一堆器材？** 连续课程默认使用纸笔与电脑，不需要电池或板卡；决定进入真实硬件任务时再按 [预算清单](docs/budget.md)和安全条件准备。

**Q3 没有电池、不敢碰真电池，能动手吗？** 能。[配套代码](code/README.md)三个项目全部在 PC 上跑（SOC 仿真、协议解析、固件状态机）；保护板实验先读[阶段 2 实测与验收](docs/stages/stage-2-主线-实测与验收.md)的安全条件。

**Q4 动画打不开或不动？** 教程内嵌的动画在 GitHub 网页端与 Obsidian 阅读视图直接播放；[收录页](docs/circuits/README.md)里是链接，点击后由浏览器打开即播。每张动画在正文都有独立文字描述，不看动画不影响理解。

**Q5 走完整个路线要多久？** 各阶段建议用时见[上表](#阶段教程)：业余每天 1–2 小时，到毕业项目约 4–8 个月。

**Q6 发现错误、想补充内容？** 提 Issue（[选一个模板](https://github.com/zhuguang-ZFG/BMS-Z/issues/new/choose)：纠错、建议、读者贡献、共学打卡、晒作品），或读 [CONTRIBUTING.md](CONTRIBUTING.md) 直接提 PR。

**Q7 做实物时，保护板和智能 BMS 怎么选？** 看串数与通信需求：≤4 串、只要保护不要数据 → 硬件保护板就够（[阶段 2](docs/stages/stage-2-主线-单节保护板.md)）；要 SOC 显示、均衡控制、上位机通信 → AFE+MCU 智能 BMS（[阶段 3](docs/stages/stage-3-主线-AFE与采样.md)）。两者的分工对照见[阶段 1 §1.6](docs/stages/stage-1-认识BMS.md#16-bms-的三种形态-理解)。

**Q8 学到一半卡住或中断了怎么办？** 回 [课程目录](docs/course/index.md)按最后能独立完成的作品定位；错在单位、时间或符号时只重做对应课。保留题目、自己的计算或代码、完整报错和预期结果，再到 [讨论区](https://github.com/zhuguang-ZFG/BMS-Z/discussions)或 [Issue](https://github.com/zhuguang-ZFG/BMS-Z/issues/new/choose)提问。

## 参与共建

- **不知道从哪下手**：[共建任务板](docs/共建任务板.md)。维护者待办只剩 T2（月度外链复查）。T1、T8、T11、T13 和两处照片洞（HIL 同框、功能安全见证）是「欢迎读者贡献」，不再算维护者待办。T3 术语漏补、T6 价位复核本轮已写入正文，不再认领；T4 十四章已齐，不算待认领。照片洞不另开任务号。
- **内容纠错**：[纠错模板](https://github.com/zhuguang-ZFG/BMS-Z/issues/new/choose)——注明文件+小节、原文、应为、依据
- **内容建议**：同上入口选「内容建议」——想看的主题、资料或呈现方式
- **直接提 PR**：先读 [CONTRIBUTING.md](CONTRIBUTING.md)（风格约定 / 外链纪律 / 本地门禁）；错别字、死链这类小改动直接提即可
- **晒作品**：先到[讨论区](https://github.com/zhuguang-ZFG/BMS-Z/discussions)发帖，分类选「作品展示」。[作品墙](docs/作品墙.md)现在是空的。也可以用「晒作品」Issue 模板。必须是你自己的，并署名、附截图或仿真输出

## 许可

- **文档**（docs/、README）：[CC BY-SA 4.0](LICENSE)
- **代码**（`code/` 与 `challenges/`）：[MIT](LICENSE)
- **卷一内容**（`analog/docs/` 正文、`analog/assets/` 动画与插图）：随原 analog-circuit-roadmap 仓库按 CC BY-SA 4.0 迁入；第三方照片与软件清单见 [analog/CREDITS.md](analog/CREDITS.md)

## 维护

外链由 [lychee 月度巡检](.github/workflows/links.yml)（反爬站点按 `.lychee.toml` 配置豁免）；代码测试、ruff 静态检查，以及文档一致性检查（SVG 数量与画风、README 阶段表动画张数对账、动画索引与 assets 清单双向对账、相对链接与锚点）随 PR 运行；文档站的构建与产物对账也随 PR 跑（tests.yml 的 site-build job），站点坏在 PR 上就拦，不等合并。文档站（在线版）由 [deploy-pages](.github/workflows/deploy-pages.yml) 在 push 到 main 时构建发布：统一成书链 `python book/build.py all`（VitePress 站点、两卷单文件 HTML、A4/16K PDF、EPUB、两卷下载目录）先过总审计，发布前再对最终产物跑三轮对账——站内链接/锚点、以及「每一页都得被别处链到」和图片懒加载/宽高的反向对账（[check_pages.py](.github/scripts/check_pages.py)），加上「正文里有的词，搜索必须翻到」的中文检索对账（[check_search.mjs](.github/scripts/check_search.mjs)），不过不发版。发现错误欢迎提 Issue。

**质量边界**：上述门禁证明的是构建、链接、结构约定和配套代码测试，不等于每章技术结论都经过第三方复现或认证。章节内容依靠来源锚点、勘误与读者反馈持续校对；用于真实设计前，请按电芯/芯片 datasheet 与适用标准独立验证。

版本基线见 [Releases](https://github.com/zhuguang-ZFG/BMS-Z/releases)；变更记录见 [CHANGELOG.md](CHANGELOG.md)。

被巡检整站排除的 24 个域名、为什么排除、以及 CI 只抓错误不做格式化的理由，写在 [维护说明](docs/维护说明.md)。月度复查仍按那一页人手点开。

## 共建者

名单以 [贡献者图](https://github.com/zhuguang-ZFG/BMS-Z/graphs/contributors) 为准，这里不预写还没出现的人。

- [zhuguang-ZFG](https://github.com/zhuguang-ZFG)
- 卷一共建者墙：[`analog/CONTRIBUTORS.md`](analog/CONTRIBUTORS.md)

2026-10-06 查询贡献者接口，图上是这个账号。有的提交说明里另有 Co-authored-by 行，那一行不在这里改写成另一位作者。图上以后多了谁，就补一行。
