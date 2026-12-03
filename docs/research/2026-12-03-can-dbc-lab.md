---
search: false
---

# GitHub 项目对照：把 CAN/DBC 示例补成可复核实验

核对日期：2026-12-03。本轮补齐现有通信实验，入口是 [CAN 实验](../../code/protocol/README.md#can-实验)。原 `can_arbitration_dbc.py` 只有最小 ID 比较；课程交付物却要求按 DBC 手算解码，缺少可运行的对应证据。

## 实际核对的上游

| 项目与许可证 | 固定版本 | 本轮已读内容 | 采用方式 |
|---|---|---|---|
| [cantools](https://github.com/cantools/cantools/tree/465c1af2bc438616c1fd99fc2a55c54f07421ec5)，MIT | 45.3.0，`465c1af2bc438616c1fd99fc2a55c54f07421ec5` | README.rst、motohawk.dbc 示例、Message 的 encode/decode 实现、相关测试入口与依赖声明 | 安装发布包，实际读取本仓原创 DBC，独立核对字节和物理量 |
| [python-can](https://github.com/hardbyte/python-can/tree/702ec3eb79530b9242a1167c049cfe2cfec235e5)，LGPL-3.0 | v4.6.1，`702ec3eb79530b9242a1167c049cfe2cfec235e5` | 虚拟接口文档、VirtualBus 构造、发送、接收与 shutdown 实现 | 安装发布包，以显式 VirtualBus 完成同一进程内收发 |
| [canmatrix](https://github.com/ebroecker/canmatrix/tree/547c1ec0dfe178a08ce769d615c8bddeee3ac622)，BSD-2-Clause | `547c1ec0dfe178a08ce769d615c8bddeee3ac622` | README 的多格式导入、导出、转换与比较说明 | 保留为格式转换候选，本轮未安装或运行 |

没有复制上游 DBC 或实现。教学帧、标准库编解码与手算向量为本仓新增；发布包测试不等于从固定提交重建或运行上游完整测试套件。

## 具体落地

- [标准库示例](../../bms-book/code/can_arbitration_dbc.py)与[教学 DBC](../../bms-book/code/teaching_status.dbc)描述一个经典 CAN 标准数据帧，正负电流、温度偏移、量程与量化精度均显式声明。
- 四组独立手算向量覆盖两种电流方向和表示范围端点。基础演示、cantools 与虚拟收发逐字节核对；128 组固定种子输入继续比较两种实现。
- [基础行为测试](../../bms-book/tests/test_can_dbc.py)拒绝非法 ID、错误长度、扩展/远程/错误/FD 帧、越界和非有限数；[实际工具测试](../../bms-book/tests/test_can_dbc_tools.py)检查 DBC 范围、严格解码与资源关闭，并故意修改偏移，确认对账会失败。
- 第 19 章、阶段 5 讲义和课程实践入口同步更新。CI 安装单独的[可选依赖清单](../../bms-book/requirements-can.txt)，执行测试与 `--cross-check`；缺依赖时该命令明确失败，不把跳过当通过。

## 实验边界

VirtualBus 可靠投递并保持消息顺序，但不模拟仲裁和速率限制，也不提供物理波形、ACK 或硬件 CRC 的验证。`winner()` 只比较同类 11 位标准数据帧。

cantools `Message.decode()` 默认允许多余字节；本例明确关闭 `allow_excess`，同时禁止截短解码。帧身份和帧类型由本例另外检查。DBC 范围并不自动等于电池的工作边界；计数器字段没有附带防重放、新鲜度或身份认证。

本实验主动拒绝网格外输入，例如 0.1 A 分辨率下的 0.15 A；这是教学输入约束，不声称 cantools 的默认量化策略相同。没有进行真实 CAN 硬件或实物电池实验。

## 本轮已运行的验证

Windows、Python 3.12.13、cantools 45.3.0、python-can 4.6.1：基础与真实工具测试合计 **58 项通过**，四组手算向量经过实际虚拟收发并完成对账。首次实现前基础测试为 45 项失败、2 项通过；实现后基础 47 项通过，再加入 11 项工具回归。未安装依赖的路径使用 Python `-S` 独立验证，未修改系统 CAN 接口配置。
