---
search: false
---

# GitHub 对照：固件缺测输入的独立故障与安全停机

核对日期：2026-12-03。本轮针对本仓库 `code/firmware/` 的教学状态机边界，不把 PC 模型说成量产 BMS。

## 固定版本与实际核对内容

| 项目与许可证 | 固定版本 | 阅读文件 | 对照目的 |
|---|---|---|---|
| [LibreSolar bms-firmware](https://github.com/LibreSolar/bms-firmware/tree/beba3d32eaa007a2e5165d5ae236133312946208)，Apache-2.0 | `beba3d32eaa007a2e5165d5ae236133312946208` | [`app/src/bms_common.c`](https://github.com/LibreSolar/bms-firmware/blob/beba3d32eaa007a2e5165d5ae236133312946208/app/src/bms_common.c)、[`tests/bms/src/state_machine.c`](https://github.com/LibreSolar/bms-firmware/blob/beba3d32eaa007a2e5165d5ae236133312946208/tests/bms/src/state_machine.c)、[`include/bms/bms.h`](https://github.com/LibreSolar/bms-firmware/blob/beba3d32eaa007a2e5165d5ae236133312946208/include/bms/bms.h) | 对照保护错误如何阻止充/放状态转移，以及用测试逐一覆盖两方向许可和常见故障 |

该上游项目使用 Zephyr、AFE 驱动和硬件错误标志；其 `bms_chg_allowed` / `bms_dis_allowed` 把错误映射到充、放许可，状态机测试分别检查错误存在时不能进入相应状态。当前改动只借鉴“把故障身份与状态转移门控明确分开，并用状态场景固定行为”的工程原则，没有复制代码或假设两套故障模型等价。开线和电芯故障在上游有硬件相关的错误位；本仓仍没有 AFE，也不能据此宣称实现了开线诊断。

## 本地缺口与改动

- 旧 `bms_tick` 在读取 `cell_mv[0]` 前没有验证输入指针或串数。`cell_count=0` 会把数组第 0 项错当有效测量，且缺采样没有显式 API 行为。
- 现在 `NULL` 输入或运行期串数不在 1–16 时会设置独立 `FM_INPUT`、进入 `ST_FAULT`、双断充放并停止均衡；此分支不读取电芯或评估/清除其他物理故障，但会清零未确认的 OVP/UVP/OCD 连续去抖计数，避免缺测前后的样本拼接。
- 第一现场仍只记一次。若它来自缺测，`measurements_valid=false` 使结构体占位零值不能被误读为零伏实测；有效测量形成的旧快照仍完整保留。
- 下一次有效输入清除可恢复的 `FM_INPUT`，并在同一拍继续评估 OVP/UVP/OCD/SCD/OT。其余故障仍由自身恢复条件控制。所有故障清除时先回待机，下拍再做正常状态决策。
- `FM_INPUT` 使用既有遥测 fault mask 的 bit5；bit0–4 与 24 字节 payload 布局保持不变，bit6 以后保留。旧解码器可能拒收带 bit5 的帧，消费者需更新后再接入；PC JSON 快照增加 `snapshot_measurements_valid`。

## 验证记录

- RED：新增 C 回归测试先编译成功，`./test_bms.exe` 在零串数应进入 `ST_FAULT` 的断言以退出码 1 失败；Python 遥测位测试也因旧解码器拒绝 bit5 而失败。
- GREEN：`gcc -std=c99 -Wall -Wextra -Werror` 下 32 个 C 状态机场景通过；固件和协议 Python 测试 **44 passed**。
- HIL 回放 `hil_replay.exe` 通过。
- GCC 16.1.0 coverage：160 条可执行行中 156 条命中（97.50%）；106 条分支中 104 条所在的判定被执行（98.11%），95 条路径至少被走过一次（89.62%）。没有新增硬件或整车覆盖声明。

## 明确边界

该接口只能在调用方明确传入 `NULL` 或串数损坏时报告 `INPUT`。采样任务卡死但仍传入旧指针、单体电压漂移/开线、ADC 新鲜度、AFE 诊断、实际 MOS 反馈和功能安全完整性均不在本变更范围内。它是教学状态机的 fail-safe 软件行为，不可作为真实电池包保护的安全论证。
