# 本期采用的开源工作流方法

2026-12-01 通过 GitHub API 实查：

| 项目 | Stars（抓取时） | 本期借鉴 | 落点 |
| --- | ---: | --- | --- |
| [Remotion](https://github.com/remotion-dev/remotion) | 76,885 | 用帧时间派生所有展示状态，便于重渲染与检查 | `compose.clip_frame_index` |
| [Manim Community](https://github.com/ManimCommunity/manim) | 43,174 | 参数驱动图形；曲线和仪表来自同一物理模型 | `precharge_motion.state` / 书中 RC 模型 |
| [Motion Canvas](https://github.com/motion-canvas/motion-canvas) | 20,617 | 旁白事件触发动画，避免硬编码等待秒数 | 分镜 `animation_cues` 的短语与 SAPI 词事件 |

方法参考原文：[Motion Canvas Time Events](https://github.com/motion-canvas/motion-canvas/blob/main/packages/docs/docs/getting-started/time-events.mdx)、[Signals](https://github.com/motion-canvas/motion-canvas/blob/main/packages/docs/docs/getting-started/signals.mdx)。

本期继续使用仓库现有 Python/Pillow/FFmpeg 流水线，没有安装或复制这些项目的运行时或代码。

新增画面元素：横版在完整电路图两侧放测量与证据面板，竖版重新排为上、下两条信息带；正常曲线的电压表与原图使用同一物理时间；许可交接的小电路用流动点标出电流方向，速度仅为示意；能量柱分别累计阻热与容储，95% 截止值来自同一模型。标签继续保留 K1、K2、Rpre、Cdc 及其参数。

字幕与时序：默认 System.Speech 路径返回的词事件存在 22050/16000 采样率比例偏差。生成器校验与已认可录音的 PCM 完全一致，再用显式 16 kHz 的合成逐词核对换算，所有事件必须单调、位于录音时长内，交叉校验差异不得超过 30 ms。音频原件不变，不做语速伸缩。

混音：本期显式启用 `sapi-gentle` 轻压缩，减少尖峰限制整体增益的问题；配置保留在分镜。最终仍需通过原有响度、真峰值、帧数与音视频来源一致性检查。
