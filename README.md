# BMS-Z

[English](README.en.md) | **中文**

电池管理系统（BMS）的中文开源学习手册。从电芯与保护板开始，逐步学习采样、状态估算、通信和工程验证。教程配有动画、原创伴读书和可在电脑上运行的实验。

[![tests](https://github.com/zhuguang-ZFG/BMS-Z/actions/workflows/tests.yml/badge.svg)](https://github.com/zhuguang-ZFG/BMS-Z/actions/workflows/tests.yml)
[![links](https://github.com/zhuguang-ZFG/BMS-Z/actions/workflows/links.yml/badge.svg)](https://github.com/zhuguang-ZFG/BMS-Z/actions/workflows/links.yml)
[![许可：文档 CC BY-SA 4.0 · 代码 MIT](https://img.shields.io/badge/%E8%AE%B8%E5%8F%AF-CC%20BY--SA%204.0%20%C2%B7%20MIT-blue)](#许可)
[![最近更新](https://img.shields.io/github/last-commit/zhuguang-ZFG/BMS-Z)](https://github.com/zhuguang-ZFG/BMS-Z/commits/main)

**关注更新**：[B 站 · 小电讲电路](https://space.bilibili.com/409227896)（60 秒一集电路动画与逐章精讲）· 公众号 **SiAi小宇宙**（微信搜一搜，回复「路线」取学习路线）

⚠️ **锂电池实验有真实火灾风险。** 碰真电池前先备护目镜与防火垫；安全纪律与器材见 [预算清单](docs/budget.md) 与 [阶段 2](docs/stages/stage-2-主线-单节保护板.md)。本仓库是学习材料，不构成安全认证依据；阈值为示例值，设计以电芯/芯片 datasheet 与强制标准为准。

## 两卷结构

本仓库是**《从模拟电路到 BMS》**两卷本的成书源与文档站源：一条从器件原理走到电池管理系统的硬件自学路线。

| 卷 | 内容 | 源目录 |
|---|---|---|
| **卷一《通往模拟电路之路》** | 19 章（第 0–18 章）：从欧姆定律、RC 与无源器件，到二极管、BJT/MOSFET、运放、基准、PCB 与排故 | [`analog/`](analog/README.md) |
| **卷二《BMS 实战：从一颗电芯到一套证据链》** | 32 章 + 附录 A–E：电芯与保护板、AFE 采样、SOC/SOH/SOP、均衡、通信、诊断、高压安全与功能安全 | [`bms-book/`](bms-book/README.md) |

两卷共享系列扉页、阅读指南、两卷总目录与合并术语表（72 条），统一由 [`book/build.py`](book/build.py) 构建文档站、单文件 HTML、A4/16K PDF、EPUB、两卷合订本和两卷下载目录。

- 在线阅读：[文档站](https://zhuguang-zfg.github.io/BMS-Z/)（VitePress：卷一、卷二、阶段教程与资料页，支持全文检索和深色模式）
- 离线阅读：[下载页](https://zhuguang-zfg.github.io/BMS-Z/downloads/)（两卷 HTML/PDF/EPUB、两卷合集 PDF/EPUB + SHA-256）
- 单页导览：[BMS 学习路径](BMS学习路径.html)

## 从这里开始（零基础）

先做[第 1 课：电压、电流与电量](docs/course/01-units.md)，用纸笔算清一节电芯的电量和能量。接着按 [24 课连续路线](docs/course/index.md)，给同一个虚拟 4S 电池包逐步加入采样、保护、电量估算、充电均衡与通信。前三课只需四则运算，第 4 课再准备电脑；全程默认不操作真实电池。

每三课留下一件自己的作品：计算单、采样记录、动作日志，最后接成可重跑的故障回放项目。用[五个能力阶段](docs/stages/能力阶段.md)检查从入门到工程交付还缺哪一步；完成 PC 课程后，再按[第 24 课](docs/course/24-mastery.md)选择测量、模型或系统方向继续。

想先试一道题，可以从[四组对照实验](docs/course/practice.md)的纸笔题开始：电流翻倍，掉压和发热各变几倍？电脑练习支持固定题目、分级提示和手动揭晓推演。主线教程和推荐的入门视频都是中文，英文资料在总纲里标为可选；已有基础可以先做能力阶段页的自检，再[按目标查专题](docs/stages/按目标选路线.md)。

### 备选入口

学习中需要查阅或继续练习时，用下面这些入口。

| 你要做什么 | 去哪里 |
|---|---|
| 选择进度与路线 | [24 课连续课程](docs/course/index.md) · [项目使用说明](docs/course/project.md) · [按目标查专题](docs/stages/按目标选路线.md) |
| 读书、选择教材 | [书籍与阅读路线](docs/reading.md) · [视频伴读路线](docs/视频伴读路线.md) · 丛书《从模拟电路到 BMS》：[卷一](analog/README.md) · [卷二](bms-book/README.md) · [完整书籍清单](BMS书籍清单.md) |
| 查资料 | [全图导航](docs/bms-resources.md) · [参数速查](docs/参数速查卡.md) · [术语表](docs/glossary.md) · [基石阅读](docs/基石阅读.md) · [比喻地图](docs/比喻地图.md) · [口诀速查](docs/口诀速查.md) |
| 动手 | [电路详解六篇](docs/circuits/README.md#六篇详解) · [动画索引](docs/circuits/README.md#一百八十三张动画与电路图)（183 张，按阶段各表一行）· [配套代码](#配套代码pc-即可运行ci-守护) · [工具箱](docs/工具箱.md) · [AI 陪练](docs/AI陪练卡.md) · [视频系列](#视频系列) |
| 和别人一起学 | [共学](docs/共学/README.md) · [擂台](docs/擂台.md) · [作品墙](docs/作品墙.md) · [讨论区](https://github.com/zhuguang-ZFG/BMS-Z/discussions) |
| 准备器材、排障或参与 | [预算清单](docs/budget.md) · [常见问题](#常见问题faq) · [最近更新](docs/更新动态.md) · [参与共建](#参与共建) |

更多入口：[核心问题地图](docs/核心问题地图.md) · [车辆应用分流](docs/车辆应用分流.md) · [开源原理图与 PCB 剖析](docs/开源硬件剖析.md) · [导读索引](docs/导读索引.md) · [用 Obsidian 打开](docs/obsidian.md) · [项目改造计划](docs/项目改造计划.md) · [教学设计规范](docs/教学设计规范.md)

## 最近更新

**最近更新**：[v2.0.0](https://github.com/zhuguang-ZFG/BMS-Z/releases/tag/v2.0.0)（2026-11-12）发布《从模拟电路到 BMS》两卷本，提供 HTML、PDF、EPUB 与两卷合订本。逐条变化见[更新动态](docs/更新动态.md)，原句见 [CHANGELOG](CHANGELOG.md)。

- **视频**：阶段 0–7 八集总课与三条核心问题微课已出片；B 站另发布模拟电路动画课与卷一逐章精讲（见[视频系列](#视频系列)）。
- **共学**：[共学快闪](docs/共学/README.md)已办十一期五天，覆盖 SOC、协议、固件、真实数据、HPPC、PC 全链路与电芯建模。
- **AI 陪练**：[AI 陪练卡](docs/AI陪练卡.md)与[打印版速查卡](docs/AI陪练速查卡.md)把提示、取证与写代码五关收成一套可执行流程。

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

「本章动画」按各阶段完整讲义中嵌入的 `docs/circuits/assets/*.svg` 与 `docs/circuits/handraw/exports/*.webp` 动画按 slug 去重统计，`-start`／`-end` 静态帧归并到同一动画；阶段页自带的静态手绘机制图（`docs/stages/assets/s<N>-*.svg`）不计入。七篇合计 130；续集阶段 7 另有 4 张。仓库里一共 183 张，其余在电路详解和专题里，总表见 [动画索引](docs/circuits/README.md#一百八十三张动画与电路图)。

## 视频系列

主阵地是 [B 站 · 小电讲电路](https://space.bilibili.com/409227896)，课堂笔记与学习路线同步在公众号 **SiAi小宇宙**（微信搜一搜，回复「路线」）。B 站合集里有 8 集阶段总课、20 集模拟电路动画课与逐章精讲；逐章精讲的进度与课单见 [`tools/video/COLLECTION.md`](tools/video/COLLECTION.md)。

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

**核心问题微课**（横竖两版）：

- **01 · 满电一拧把为什么掉两格**（2:49）：同一个 20 A 输入贯穿室温 `20 mΩ → 0.40 V`、低温教学值 `120 mΩ → 2.40 V` 与撤载回弹。分镜与导演规格见 [`tools/video/microcourses/`](tools/video/microcourses/README.md)。
- **02 · 电流归零，为什么还不能查 SOC**（2:45）：同一撤流样本从 3.450 V、3.490 V 走向 3.620 V，3.660 V 充电支说明滞回，最后用 `5 mV → 约 6.7 pp` 验证平台区的信息边界。
- **03 · 保护点为什么不是危险点**（2:45）：先把测量误差、容差与工况留量放进电压账，再把采样、确认、判决与执行延迟放进 FTTI 时间账。tick 46 首次越线、tick 48 发命令、tick 49 反馈归零；短路硬件快路径说明连续确认不能套给所有故障。

## 项目一览

| 项目 | 数量 |
|---|---|
| 阶段教程 | 7 |
| 卷一教程（`analog/`） | 19 章（第 0–18 章）· 63 页 |
| 电路详解 | 6 |
| SMIL 动画与电路图 | 183 |
| 视频系列 | 8 集 × 横竖两版 + 8 条抖音切片 + 3 条已出片微课 |
| 可在 PC 上跑的代码包 | 3（`soc` / `protocol` / `firmware`） |
| 在线文档站 | [zhuguang-zfg.github.io/BMS-Z](https://zhuguang-zfg.github.io/BMS-Z/)（VitePress：卷一 63 页 + 卷二全部 + 合并术语表，全文检索、深色；[BMS学习路径.html](BMS学习路径.html) 单页入口也在站上） |

动画目录是 **183** 张，总表在 [动画索引](docs/circuits/README.md#一百八十三张动画与电路图)。

## 配套代码（PC 即可运行，CI 守护）

[code/](code/README.md) — 可 PC 化动手任务的参考实现（不是全部硬件任务都有代码）：

- `code/soc/` — Thevenin 电池模型 + 三种 SOC 估算器对比，以及 NASA RW3 实测标定与独立工况回放（Python）
- `code/protocol/` — CRC 校验 + UART 帧状态机解析器（Python）
- `code/firmware/` — BMS 主状态机骨架：保护去抖/故障快照/均衡/休眠（C99）

三个进阶入口：[PC 综合实验](docs/PC综合实验专题.md)把采样、SOC、C 状态机与通信串起来；[SOC 真实数据实验](docs/SOC真实数据专题.md)用随库实测记录检查参数失配；[扩散与常相位实验](docs/扩散与常相位专题.md)把活性颗粒当成球算一遍扩散，量出一阶拟合不上前段差多少、奈奎斯特尾巴上的 0.94 是谁的数。三篇都提供运行命令、结果解释和修改题。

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

- **不知道从哪下手**：[共建任务板](docs/共建任务板.md)列出欢迎读者认领的任务；错别字、死链与表述问题可以直接提 PR。
- **内容纠错 / 建议**：[Issue 模板](https://github.com/zhuguang-ZFG/BMS-Z/issues/new/choose)——纠错、内容建议、读者贡献、共学打卡、晒作品与代码交付单。
- **直接提 PR**：先读 [CONTRIBUTING.md](CONTRIBUTING.md)（风格约定 / 外链纪律 / 本地门禁）。
- **晒作品**：到[讨论区](https://github.com/zhuguang-ZFG/BMS-Z/discussions)「作品展示」分类发帖，或使用「晒作品」Issue 模板；必须是你自己的，并署名、附截图或仿真输出。[作品墙](docs/作品墙.md)收录核对后的投稿。

## 许可

- **文档**（docs/、README）：[CC BY-SA 4.0](LICENSE)
- **代码**（`code/` 与 `challenges/`）：[MIT](LICENSE)
- **卷一内容**（`analog/docs/` 正文、`analog/assets/` 动画与插图）：随原 analog-circuit-roadmap 仓库按 CC BY-SA 4.0 迁入；第三方照片与软件清单见 [analog/CREDITS.md](analog/CREDITS.md)

## 维护

外链由 [lychee 月度巡检](.github/workflows/links.yml)（反爬站点按 [.lychee.toml](.lychee.toml) 配置豁免）；代码测试、ruff 静态检查与文档一致性检查随 PR 运行，文档站的构建与产物对账见 [tests.yml](.github/workflows/tests.yml)。合并到 `main` 后由 [deploy-pages](.github/workflows/deploy-pages.yml) 用 `python book/build.py all` 统一构建站点、两卷单文件 HTML、A4/16K PDF、EPUB 与下载目录，发布前再对站内链接/锚点、孤儿页、图片懒加载与宽高、中文检索做对账，不过不发版。发现错误欢迎提 Issue。

**质量边界**：上述门禁证明的是构建、链接、结构约定和配套代码测试，不等于每章技术结论都经过第三方复现或认证。章节内容依靠来源锚点、勘误与读者反馈持续校对；用于真实设计前，请按电芯/芯片 datasheet 与适用标准独立验证。

维护细节、被巡检整站排除的域名及排除依据见 [维护说明](docs/维护说明.md)；版本基线见 [Releases](https://github.com/zhuguang-ZFG/BMS-Z/releases)，变更记录见 [CHANGELOG.md](CHANGELOG.md)。

## 共建者

- [zhuguang-ZFG](https://github.com/zhuguang-ZFG)
- 卷一原仓库共建者墙：[`analog/CONTRIBUTORS.md`](analog/CONTRIBUTORS.md)

完整名单以 [贡献者图](https://github.com/zhuguang-ZFG/BMS-Z/graphs/contributors) 为准，图上有新账号后再在这里补一行。
