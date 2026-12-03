# BMS 核心问题微课

微课不是把八集总课随便截短，而是重新围绕一个问题编排：一个现场、一个贯穿输入、一张逐步生长的图和一次取回练习。总课负责全景，微课负责讲透。

自 2026-12-01 起，完整视频制作按[两卷逐章精讲大合集](../COLLECTION.md)组织：卷一 19 章、卷二 32 章，各自保留先修、概念、推导、实验和练习。旧微课作为章节专题候选，不能以一条短片代表整章或整卷已经精讲。m04 归卷二第 32 章预充专题；大合集开篇从卷一第 0 章开始。

## 目录约定

- `mNN-*.STORYLINES.md`：三种真正不同的故事线，推荐方案排第一。
- `mNN-*.SPEC.md`：数字化导演规格，明确目标、画面、运动、禁用默认和 QA 帧。
- `mNN-*.FACTS.json`：逐条事实、教学示意与出处；每个 beat 用 `facts` 指回这里。
- `mNN-*.json`：现有 Python 出片流水线读取的唯一分镜真源。

微课 JSON 写 `"kind": "microcourse"`。`spec.py` 仍检查它使用的动画必须来自 `stage_doc`，但不会强迫一条微课把该阶段所有动画全部塞进去。主系列 JSON 默认 `kind=series`，继续执行“阶段动画必须完整覆盖”的旧契约。

## KP × 梯子级（W4）

分镜 JSON 直接登记 `kp_id`、`ladder_level`、`through_input`、`retrieve_task`。`spec.py --check` 将前两项对照 `curriculum/concepts.json`，拒绝不存在、未 active 或超过兑现范围的目标；发布文案由同一分镜生成目标、闭卷取回和课程图梯子链接，不再另抄映射。新校验与新增回归待审阅，原有数字、旁白、时长和验收断言不变。

| 微课 | 唯一主 KP / 级别 | 为什么只兑现这一级 |
|---|---|---|
| m01 | [带载掉压 · L3](../../../docs/核心问题地图.md#kp-load-voltage-drop-l3) | 闭卷复算 20 A × 20 mΩ，再分清端电压与 SOC |
| m02 | [OCV 可信度 · L2](../../../docs/核心问题地图.md#kp-ocv-trust-l2) | 解释资格门与平台斜率；不声称已经独立采集 OCV |
| m03 | [保护去抖 · L2](../../../docs/核心问题地图.md#kp-protection-debounce-l2) | 解释误动作/延迟取舍；看完时序不是保护板实测 |
| m04 | [预充证据 · L3](../../../docs/核心问题地图.md#kp-precharge-evidence-l3) | 闭卷复算 RC、3τ、V/R，判定失败时不能合主闸 |
| m05 | [容量与内阻双指标 · L3](../../../docs/核心问题地图.md#kp-soh-dual-indicators-l3) | 复算内阻压降并解释功率先受限；窗口噪声只是边界，不另计第二个主 KP |

## 七段流程与三次确认

项目内的 Claude Code skill 在 [`.claude/skills/bms-knowledge-video/SKILL.md`](../../../.claude/skills/bms-knowledge-video/SKILL.md)。它把一条微课拆成选题、查证、写稿、配音、代码成片、质检和发布包；中间停三次：先定问题与时长，再审事实／旁白／分镜，最后看成片后才出发布包。

这层流程参考了 MIT 项目 `andyhuo520/vibe-knowledge` 的单知识点工作流（审阅提交 `c3a13a85f7cc560e5d396f063baecea4b2748e1e`），但没有复制 cine、MiMo、Renoise 或 OCR 引擎。BMS-Z 继续使用自己的 SVG 与 Python 出片链；吸收的是事实台账、确认点和“发布前量成品”的做法。

## 第一条样板

`m01-load-voltage-drop` 回答“满电一拧把为什么掉两格”：

- 同一个 20 A 输入贯穿全片；
- 20 mΩ 得到 0.40 V，低温教学值 120 mΩ 得到 2.40 V；
- 撤载回弹用来区分端电压变化与 SOC 瞬时变化；
- 只使用阶段 0 已有的 `internal-resistance.svg` 与 `rint-arrhenius.svg`。

检查与离线出片：

```powershell
python tools/video/spec.py --check m01-load-voltage-drop
python tools/video/narrate.py --episode m01-load-voltage-drop --engine sapi
python tools/video/capture.py --episode m01-load-voltage-drop
python tools/video/compose.py --episode m01-load-voltage-drop --both
python tools/video/assemble.py --episode m01-load-voltage-drop --both
python tools/video/audit.py --episode m01-load-voltage-drop --contact-sheet --both
```

成片和中间产物仍落在 `media/`，不入库；JSON、故事线与导演规格入库。

## 第二条样板

`m02-ocv-trust` 回答“电压什么时候能当 SOC 的尺子”：

- 同一个刚撤流样本从 3.450 V、3.490 V 走向 3.620 V；
- 3.660 V 充电支只用来说明滞回不会靠等待消失；
- 结尾固定复答四道资格门：电流、变化率、温度、历史；
- LFP 平台用 `5 mV → 约 6.7 pp` 说明参考合格不等于信息充足。

## 第三条样板

`m03-protection-line` 回答“保护点为什么不是危险点”：

- 同一条证据链分开正常充电截止、保护动作线与化学边界；
- 电压账核算测量误差、容差与工况留量，FTTI 时间账另算采样、确认、判决与执行延迟；
- tick 46 首次越线、tick 48 发命令、tick 49 反馈归零，三拍不互相冒充；
- 20 ms、3 拍、2 ms、15 ms 复算 57/77 ms 与 23 ms 余量；
- 用短路硬件快路径作反例，避免把连续确认讲成所有故障的固定规则。
- Edge 旁白纯语音 161.3 s；横竖版各 4948 帧 / 164.9 s，最终响度 −17.16 LUFS、真峰值 −2.29 dBTP。全片审计与发布包自检通过。
