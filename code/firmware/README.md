# firmware：BMS 主状态机骨架 [应用]

主层级是 **应用**：保护去抖、故障快照、均衡和休眠怎样落成一次 `bms_tick`。高边还是低边、功能安全定级，是 [评价]，不在这几份 C 文件里做决定。

> **先读/后读**：先 `gcc` 编过并跑 `./test_bms`（应用），再跑快照回放，然后读 [逐行走读](../README.md#firmware五条纪律的代码落点对应阶段-3--6-应用)。预充、充电过流、欠温和开线诊断没有实现，见 `bms.h` 顶部，不要把骨架当成量产固件。

```bash
gcc -std=c99 -Wall -Wextra -Werror -o test_bms bms.c test_bms.c && ./test_bms
gcc -std=c99 -Wall -Wextra -Werror -o hil_replay bms.c hil_replay.c && ./hil_replay
```

`hil_replay` 不改 `bms.c`。它演示过充快照不被随后的短路覆盖，以及 0 mV 在这个骨架里会变成欠压。开线检测不在这里。讲解在 [阶段 6 §6.2.5](../../docs/stages/stage-6-精通与毕业项目.md#625-故障注入与快照回放-应用)。

`bms_tick(&b, NULL)` 明确表示本拍没有可用采样；有效串数为 1–16。`bms_init` 传 0 会在首次 tick 触发 INPUT，传入大于 16 仍按既有接口行为钳为 16；运行期发现 0 或大于 16 则触发 INPUT。缺测会双断 MOS 并关闭均衡，不把缺失值伪装为 0 mV 后误诊为欠压。`INPUT` 不会清除其他已确认保护或短路锁存；未确认的 OVP/UVP/OCD 连续去抖计数会清零，避免缺测前后的不连续样本拼成连续超限。有效采样回来后重新评估保护，全部故障清除时先回待机，下一拍才可能合闸。该接口没有采样超时、AFE 开线诊断，也不替驱动层确认实际 MOS 反馈。

故障快照增加 `measurements_valid`：`false` 时测量字段的零值只是结构体占位，不是采样结果。普通 `pc_bridge` JSON 同步输出 `snapshot_measurements_valid`；24 字节教学遥测载荷结构未变，故障掩码 bit5 分配给 INPUT，bit6 起仍保留。升级后的消费者应识别 bit5；旧版只接受 bit0–4 的解码器可能拒绝或丢弃带 INPUT 的帧，需更新解码器后再接收该故障帧。

> **原理**　每一拍都先评估全部保护，再合并断口。故障态不能跳过评估，否则后出现的过温或过放会被先出现的故障挡住。去抖是为了放过正常尖峰，不是为了把短路拖慢。
> **证据**　可核验实验：`test_bms`（CI 用 `gcc -Wall -Wextra -Werror` 编译并运行）。状态机对照 [阶段 3 §3.4](../../docs/stages/stage-3-AFE-MCU智能BMS.md) 与 [阶段 6 §6.2](../../docs/stages/stage-6-精通与毕业项目.md)。
> **延伸阅读**　[LibreSolar bms-firmware](https://github.com/LibreSolar/bms-firmware)（英文，可选）；本次[缺测故障 GitHub 对读记录](../../docs/research/2026-12-03-firmware-input-fail-safe.md)。五天跟着做见 [共学 · 固件](../../docs/共学/03-固件五天.md)。

这份代码不接电芯、不驱动 MOS。锂电池实验的安全纪律仍在阶段 2。

> **让 AI 改这份代码**　先过 [写代码的五个关卡](../../docs/AI陪练卡.md#写代码的五个关卡)。安全回路、阈值和测试期望值不在「草稿可以」的范围里；合并前按[代码交付单](../../docs/AI陪练卡.md#代码交付单)留命令与输出。

进阶：[PC 综合实验](../../docs/PC综合实验专题.md)。在仓库根运行 `python code/firmware/pc_demo.py`，自动编译本目录的状态机，连接电芯模型、SOC 估算、遥测组帧与接收日志。需要 Python 依赖和 gcc，产物包含 `samples.csv`、`wire.bin`、`telemetry.csv`、`events.json`、`report.json`。那份日志怎么逐拍读，见 [共学 · PC 全链路](../../docs/共学/08-pc全链路五天.md)。
