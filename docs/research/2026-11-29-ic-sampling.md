---
search: false
---

# 第 15 章增量容量：GitHub 来源与本地复算

核对日期：2026-11-29。本记录对应[第 15 章](../../bms-book/book/15-SOH的两张脸.md)的采样与平滑修订。

| 项目 | 固定提交 | 已读位置 | 采用内容 | 验证程度 |
|---|---|---|---|---|
| [cellpy](https://github.com/jepegit/cellpy/tree/98863cb88251ead972099eefdc511f95aa1d1487) | `98863cb88251ead972099eefdc511f95aa1d1487` | `src/cellpy/ica.py`、`src/cellpy/utils/ica.py`、`docs/guides/ica.md`、`tests/test_ica.py`、`LICENSE.md` | 半循环分工、区间中点、配置记录、归一化的证据边界 | 源码与指南阅读；未安装或运行完整 cellpy，也未复现其真实电芯数据 |
| [SciPy 1.18.1](https://github.com/scipy/scipy/tree/e4e854eaa8f18d807cd3496028e257e36caa93cc) | `e4e854eaa8f18d807cd3496028e257e36caa93cc` | `scipy/signal/_savitzky_golay.py`、本地 API 文档、`LICENSE.txt` | 公开 `savgol_filter` API | 本地 SciPy 1.18.1 实际运行；内部窗口另用 NumPy 最小二乘拟合独立核对 |

两项目分别采用 MIT、BSD-3-Clause。仓库内新实验与图稿为原创，没有拷贝上游函数源码；SciPy 通过现有依赖调用。链接和许可证由 GitHub API 实际读取。Context7 未检索到正确的电池分析 cellpy；没有把同名的细胞分析/元胞自动机库作为依据。

cellpy 的 `IcaOptions`、`transform_half_cycle()`、`_differentiate()`、`_midpoints()` 和 `_normalize_to_area()` 是本轮主要阅读对象。当前源码先 V(Q) 插值，再 Q(V) 反插值，差分结果落在中点，可选高斯后平滑与面积归一。本书的简化实验直接对单调电压上的容量插值、差分，再应用三阶 Savitzky–Golay；它不等价于 cellpy 整条管线，也不把排序当作解决电压回头的方法。

## 可复算内容

```text
python bms-book/code/ic_sampling_evidence.py --out tmp/ic-sampling
python tools/gen_ic_sampling_evidence.py --report tmp/ic-sampling/ic-sampling-report.json
python -m pytest bms-book/tests/test_ic_sampling_evidence.py bms-book/tests/test_ic_dv.py -q -p no:cacheprovider
```

JSON 报告记录 NumPy/SciPy 版本、种子、噪声口径、网格、定位方法、边界拒绝数、统计和用于绘图的数组；没有时间戳。相同环境与输入可重绘同一图。

第一组只计算独立高斯电压误差造成的分母风险：两端各 1 mV 标准差，2 mV 步长下 ΔV≤0 的概率为 7.864960%。71% 是一阶相对变化尺度，不是可靠的精确标准差。

第二组在准确的 5 mV 电压网格上，给累计容量端点加入独立 0.0002 Ah 高斯噪声。两座峰复用 `ic_dv.py` 的解析积分；种子 1515，2000 次配对样本，三阶 SG 窗为关闭、11 点、41 点。所有处理共用相同的输入噪声。峰位采用预定 3.30–3.50 V 窗内最大值加三点抛物线插值；边界峰拒绝并计数。样本标准差采用 `ddof=1`，RMSE 采用均方根，二者有限样本分母不同。

| 平滑窗 | 峰位偏差 / mV | 峰位标准差 / mV | RMSE / mV | 无噪声峰高误差 |
|---|---:|---:|---:|---:|
| 关闭 | +0.301 | 5.940 | 5.946 | −0.260% |
| 11 点 / 50 mV | −0.033 | 2.081 | 2.080 | −0.460% |
| 41 点 / 200 mV | −0.027 | 1.058 | 1.059 | −16.672% |

本地环境：NumPy 2.5.1、SciPy 1.18.1。三组各有 2000/2000 次有效定位。宽窗稳定峰位却压低峰高；这只是已声明模型内的反例，不提供通用平滑窗或产品精度。真实容量积分误差通常相关，真实电压也不准确，不能把本组散布移植给实测数据。

原文无对应程序的“18–21 mV，2000 次”撤回，改为上述可复算、口径不同的新实验。§15.7 同时修正独立误差必然最乐观的表述：差值方差须保留协方差项，共同稳定偏移可能抵消，统计显著不等于永久老化。
