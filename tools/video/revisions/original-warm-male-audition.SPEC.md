# 小电讲电路：原创普通话男声试听

2026-12-01 用户明确要求“用男声吧”，后续配音方向改为原创普通话男声，保留温暖、自然、循循善诱的讲解要求。

沿用已确认的预充开场文字，生成 A「温暖沉稳」和 B「自然轻快」两段试听。使用既有 Qwen3-TTS VoiceDesign 流程，按描述生成原创音色。模型和服务的核对来源见 `original-warm-voice-audition.SPEC.md`。

试听保存到 `media/video/review/original-warm-male-20261201/`，与原版小晓使用相同文字和总体响度。仅作线性增益调整，不加背景音乐、混响、变调或动态压缩；校验原始文件哈希、音频有效性、削波和浏览器播放。自然度和发音需要实际试听判断。

选定男声音色后，验证 K1/K2、欧姆、毫法、伏特和长段落的表达，再使用所选原创样本固定音色、重录整集、重排字幕和笔绘时序。当前阶段只生成试听，未完成整集男声重制。

生成：

```powershell
python -u -X utf8 tools/video/voice_design_audition.py --spec tools/video/revisions/original-warm-male-audition.json --variant warm-male
python -u -X utf8 tools/video/voice_design_audition.py --spec tools/video/revisions/original-warm-male-audition.json --variant lively-male
python -X utf8 tools/video/original_voice_review.py --spec tools/video/revisions/original-warm-male-audition.json
python -X utf8 tmp/check-original-voice-review.py --folder media/video/review/original-warm-male-20261201
```

## 本次结果

- A 已生成，12.96 秒；原始 WAV SHA256：`4d50d29024112713f46eeafbe0f8e0f8eaa6fcf9e6a50c3e2810dbe5d24b8109`。
- 线性音量匹配后为 −22.99 LUFS、−3.63 dBTP，削波采样数为 0。原版小晓对照为 −23.0 LUFS。
- B 两次请求均收到服务端 `event: error`、`data: null`，没有音频；原因未明确。首次失败已归档，第二次失败保留在请求记录中，未继续自动重试。
- 以 `--allow-partial` 生成仅包含 A 和原版对照的试听页，明确标注 B 暂不可用。
- 1366 和 390 像素宽度的浏览器检查通过：音频可播放、链接有效、播放互斥、无横向溢出或页面脚本错误。
- 男声方向已确认；A 的实际听感待用户试听，整集尚未换成男声。
