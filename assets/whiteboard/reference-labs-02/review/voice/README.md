# 第二批：普通话女声与中文字幕

[打开两幕配音审阅页](index.html)。每幕 30 秒，1080p60，通用普通话女声（AI 合成），字幕可开关。页面同时提供固定字幕版、SRT 和独立音频下载，可直接打开本地 HTML 使用。

| 场景 | 配音视频 | 固定字幕视频 | 独立配音 |
|---|---|---|---|
| 参数可辨识性 | [MP4](../../scene-01-identifiability-narrated.mp4) | [MP4](../../scene-01-identifiability-narrated-captioned.mp4) | [M4A](../../scene-01-identifiability-narration.m4a) |
| 运放带宽与压摆率 | [MP4](../../scene-02-opamp-limits-narrated.mp4) | [MP4](../../scene-02-opamp-limits-narrated-captioned.mp4) | [M4A](../../scene-02-opamp-limits-narration.m4a) |

## 配音与字幕

采用用户选择的普通话女声，音色为 `zh-CN-XiaoxiaoNeural`。本轮将十句解说改写为更接近日常讲解的口述句式，并同步更新 SRT、VTT、内嵌字幕和线稿标注中的语义字幕。每句仍在对应 6 秒绘制窗口内从 0.12 秒开始；语音约 4.33–5.65 秒，仅最后两句分别做 1.4% 与 4.4% 的轻微时长适配，避免明显加速。两幕分别响度处理、分别导出，不生成两幕合并文件。

音频为 AAC、48 kHz 单声道；解码峰值约 −1.49 至 −1.50 dBFS，无削波。普通配音 MP4 的视频包与已验收无声底片完全一致，另含可选中文字幕轨；固定字幕版将中文字幕烧入画面底部留白区域。

字幕保留五条／幕的 SRT 和 VTT，文本与新版解说一致，时间窗口保持原有 6 秒节奏。固定字幕十条均抽帧检查，字幕位于底部 160 像素预留区。已查看代表性字幕帧，未见遮挡主体或截断。

## 验证与限制

六份音视频交付均检查了文件哈希、时长、AAC 音轨和解码峰值；四份 MP4 完整解码通过。普通配音版另外校验了原视频包一致性与内嵌字幕文字。十句配音均落在原字幕窗口内，每句窗口内均有有效音频。自动转写只作辅助校验；术语识别仍有误差，不能替代人工听审。

Edge 本地文件模式在 1280 与 375 像素宽度下，分别检查两幕播放、音频解码、全部字幕、三个字幕跳转点和字幕开关，下载链接有效，无横向溢出或脚本错误。窄屏检查是桌面浏览器模拟，不是实体手机测试。

使用本地缓存的 `faster-whisper-small` 对十句做了独立自动转写。记录保留原始识别文字：存在繁简差异与“扫频”“斜率”“压摆率”等术语误识别，尤其第 6 句文本相似度较低。自动转写不能代替人工听音，也不能据此断言发音正确或错误；请在审阅页试听术语和节奏。

证据文件：`render.json`（来源、语音时长与文件哈希）、`validation.json`（媒体、字幕与原始转写）、`browser-validation.json`（浏览器检查）。每条固定字幕对应 `*-caption-*.png`，桌面与窄屏截图为 `player-*.png`。

## 复现

需先完成 `../video/README.md` 的无声底片和字幕，再在仓库根目录运行：

```powershell
python -X utf8 tools/voice_whiteboard_labs_02.py
python -X utf8 tools/check_whiteboard_voice_02.py
python -X utf8 tmp/reference-implementation-20261130/check_voice_page_02.py
```

语音生成使用 Edge 在线服务，只发送解说文本；缓存以文本、音色和语速确定。其他媒体检查本地执行，自动转写使用已缓存模型。`--prepare-only` 只准备配音，`--page-only` 只更新审阅页；临时音频位于 `tmp/whiteboard-voice-02/`。

用户已确认两段独立成片；第七步 [60 秒完整版](../merged/index.html)已生成，合并记录见 [说明](../merged/README.md)，等待最终合成视频验收。
