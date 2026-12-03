# 普通话女声配音与中文字幕

按用户选择采用通用普通话女声 `zh-CN-XiaoxiaoNeural`（AI 合成），使用已确认的 15 句讲解。每句在原有 6 秒段落内开始与结束，完整视频仍为 90 秒，三幕仍各 30 秒。

- [播放配音版](index.html)：网页可开关中文字幕。
- [下载固定字幕成片](../../reference-labs-narrated-captioned.mp4)：字幕已经写入画面，离线观看无需另加载字幕。
- [下载内嵌字幕版](../../reference-labs-narrated.mp4)：保留原视频画面，附 AAC 配音和可选中文字幕轨；字幕开关取决于播放器支持。
- [独立配音](../../reference-labs-narration.m4a)、[SRT 字幕](../../reference-labs-whiteboard.srt)、[VTT 字幕](../../reference-labs-whiteboard.vtt)。

## 制作与核对

`tools/voice_whiteboard_labs.py` 调用 Edge TTS 生成女声，逐句移除外侧静音、保音高调整较长句子的速度、保留内部停顿；每句前留 0.12 秒，末尾留间隔，没有截断句子。全片统一音量。最长语速调整约为 1.303 倍。无声源片保留，配音生成只发送讲解文字。

`tools/check_whiteboard_voice.py` 验证输出哈希、时长、1080p／60fps、AAC 音轨、字幕轨及逐句时间边界。三段单幕和完整可选字幕版的编码画面包与无声原片完全一致；固定字幕版重新编码视频，音轨直接复用。所有 MP4 完整解码通过。固定字幕实际查看了第 63 秒画面，位于底部留白，没有覆盖主体。

对最终配音做了本地 faster-whisper-small 逐句识别，结果见 `validation.json`。识别包含简繁字及“合闸／核炸”等同音误写，未用自动识别结果改写字幕。自动核对不是人工听审；更大的本地模型缓存不完整，因此没有把它计为完成的验证。

复现：`python -X utf8 tools/voice_whiteboard_labs.py`；`python -X utf8 tools/check_whiteboard_voice.py`。生成需要联网的语音服务；使用已保存资产构建网站不需要访问该服务。`render.json` 记录原视频、字幕与六个交付文件的哈希。普通网站构建通过 `docs/.vitepress/whiteboard-media.mjs` 校验并同步配音版本。
