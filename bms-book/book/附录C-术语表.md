# 附录 C 术语表

**表 C-1**　全书 46 条缩写术语速查（定义以正文为准）

| 缩写 | 英文 | 中文 | 说明 |
|---|---|---|---|
| AFE | Analog Front End | 模拟前端 | 多串电压/温度采样与均衡驱动 |
| BMS | Battery Management System | 电池管理系统 | 本书主题 |
| BMU | Battery Management Unit | 电池管理单元 | 本书按主控用法：汇总决策、对外通信并协调执行；其他项目也可能用于从控，须按职责核对 |
| BCU | Battery Control Unit | 电池控制单元 | 常指 pack 主控 |
| CMC / CMU | Cell Monitoring Circuit / Unit | 单体监测从控 | 负责一组电芯的采样，并可按设计执行均衡；名称、通道数与职责分配取决于系统 |
| SOC | State of Charge | 荷电状态 | 剩余电量百分比 |
| SOH | State of Health | 健康状态 | 容量/功率衰减程度 |
| SOP | State of Power | 功率状态 | 指定预测窗口内、满足电压、电流、温度等约束时允许的充放电功率 |
| OCV | Open Circuit Voltage | 开路电压 | 满足规定静置条件后的端电压；SOC 估算需用适配该电芯、温度和充放电方向的曲线 |
| EKF | Extended Kalman Filter | 扩展卡尔曼滤波 | 非线性状态估计 |
| UKF | Unscented Kalman Filter | 无迹卡尔曼滤波 | 另一类非线性滤波 |
| RLS | Recursive Least Squares | 递推最小二乘 | 在线参数辨识 |
| HPPC | Hybrid Pulse Power Characterization | 混合脉冲功率特性 | 常用参数辨识工况 |
| IMD | Insulation Monitoring Device | 绝缘监测装置 | 高压对机壳绝缘电阻监测 |
| EOL | End of Line | 下线检测 | 生产末端测试 |
| HIL | Hardware-in-the-Loop | 硬件在环 | 控制器接仿真模型测试 |
| SPM | Single Particle Model | 单粒子模型 | 简化电化学模型 |
| SPMe | SPMe | 扩展单粒子模型 | 增加电解液动力学 |
| DFN | Doyle-Fuller-Newman | 全阶电化学模型 | 常用高精度基准 |
| SEI | Solid Electrolyte Interphase | 固体电解质界面膜 | 与老化/产气相关 |
| C-rate | C-rate | 倍率 | 电流与额定容量之比；充电和放电均可用 C 倍率表示 |
| DBC | Database CAN | CAN 数据库 | 信号定义文件 |
| E2E | End-to-End | 端到端保护 | CRC/计数器/超时 |
| OSHWA | Open Source Hardware Association | 开源硬件协会 | 开源硬件认证 |
| FMEA | Failure Mode and Effects Analysis | 失效模式与影响分析 | 风险分析 |
| FTA | Fault Tree Analysis | 故障树分析 | 自顶向下分析 |
| PCS | Power Conversion System | 储能变流器 | 储能系统功率变换 |
| EMS | Energy Management System | 能量管理系统 | 上层调度 |
| NIS | Normalized Innovation Squared | 归一化新息平方 | 残差相对噪声的度量 |
| NEES | Normalized Estimation Error Squared | 归一化估计误差平方 | 需要状态参考真值及误差协方差，不能只凭电压新息计算 |
| Joseph form | Joseph covariance update | Joseph 协方差更新 | 显式保留状态与测量协方差项，改善数值结构 |
| Observability | Observability | 可观测性 | 状态能否由输入与输出区分；满秩不等于噪声下可准确估计 |
| OVP / UVP | Over / Under Voltage Protection | 过压 / 欠压保护 | 通常连续 N 拍去抖后动作 |
| OCD / SCD | Over Current Discharge / Short Circuit Discharge | 过流 / 短路放电保护 | 触发阈值、去抖、锁存与恢复行为依保护器件和系统配置 |
| UT / OT | Under / Over Temperature | 低温 / 过温保护 | 分别指低温和过温保护；阈值、确认时间与动作路径按具体器件和产品需求定义 |
| DTC | Diagnostic Trouble Code | 诊断故障码 | 故障标识符；编码和长度依诊断协议定义，可关联实现支持的故障快照 |
| DID | Data Identifier | 数据标识符 | UDS 0x22/0x2E 读写的地址 |
| NRC | Negative Response Code | 负响应码 | UDS 负响应 0x7F + 服务 + NRC |
| UDS | Unified Diagnostic Services | 统一诊断服务 | ISO 14229，读写/故障/刷写 |
| FBL / SBL | First-stage / Secondary Bootloader | 第一阶段 / 第二阶段引导程序 | 本书 31.5 的一种平台实现；可更新性、存储位置与回滚由启动架构决定，不是 UDS 的强制结构 |
| HVIL | High Voltage Interlock Loop | 高压互锁 | 检测互锁链路状态并按整车安全设计触发相应动作；不能替代断电、验电与确认母线放电 |
| HARA | Hazard Analysis and Risk Assessment | 危害分析与风险评估 | 针对车辆场景识别危害并形成安全目标及风险分类依据 |
| ASIL | Automotive Safety Integrity Level | 汽车安全完整性等级 | A–D 严格度逐级提高；等级由 HARA 针对安全目标确定 |
| FTTI | Fault Tolerant Time Interval | 故障容忍时间间隔 | 安全机制未激活时，从故障发生到可能出现危害事件的最短时间间隔；用于约束安全机制的检测与反应设计 |
| K 值 | （自放电率分选指标） | 自放电率 | 自放电压降的速率或分档指标；单位需注明时间窗口，阈值按产线规范确定 |
| BCL | Battery Charge Limit | 电池充电需求 | GB/T 27930 中 BMS 发给充电机的需求电压/电流信息 |

## 版本与核对

术语以本书正文为准；条目背后的标准会更新，引用时先核对现行版本原文：

- **ISO 14229（UDS）、ISO 15031-6（DTC 格式）**：表 C-1 只记用途与缩写，服务号与字节布局以现行版本原文为准（第 31 章同口径）。
- **GB/T 27930、GB 18384**：充电报文与高压安全限值按现行版本核对，本书数字是教学引用（第 11、32 章）。
- **SPM / SPMe / DFN**：模型命名以 PyBaMM 当前文档为准，本书沿用其术语、不另造译名（第 23 章）。

**跨卷同构**　本表与卷 I 附录《术语表》同构：都是"缩写 → 全称 → 边界说明"，查词习惯通用：先回正文，再回表。
