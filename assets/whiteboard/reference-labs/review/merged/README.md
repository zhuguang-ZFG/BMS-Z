# 第七步：90 秒最终合成视频

本目录保留原始无声合并交付；最新 [普通话女声配音与字幕版](../voice/index.html) 已加入本地网站。

已在用户确认单幕成片后完成合并；用户已验收最终视频并确认接入书籍。

[播放完整版](index.html) · [下载 MP4](../../reference-labs-whiteboard.mp4) · [下载 SRT](../../reference-labs-whiteboard.srt) · [转场检查图](transition-contact-sheet.png)

视频为 1920×1080、60 帧/秒、H.264／yuv420p，正好 90 秒、5400 帧，大小 1566692 字节。按探头加载、SOP 联合约束、预充命令与反馈顺序，在 30 秒与 60 秒直接切换。保留单幕原定的完整图停留和下一幕米黄开场；没有添加改变节奏的转场特效。

完整版附 15 条中文 SRT／VTT 字幕，播放器可开关字幕并跳转到三幕起点。当前没有音频轨，尚未配音。视频已加入本地网站构建，三章提供按需播放入口；PDF／EPUB 使用静态图与文字说明。尚未部署。

## 验证

- 合并前核对三段视频 SHA-256，与第 6 步验收记录一致。
- 使用技能 `merge_scenes.py` 的 FFmpeg `-c copy` 路径拼接，没有重新编码。
- 完整解码 5400 帧，时间戳连续；所有 YUV 像素与原单幕逐帧一致，顺序正确。
- 重新封装时 24 个关键帧编码包发生参数集变化；因此不宣称编码包字节完全相同。画面无变化由全部解码帧比较确认。
- 额外比较 18 个 RGB 关键帧，包含开场、起笔、中段、收尾与转场，均与对应原幕一致；实际查看了转场检查图。
- 本地 Edge 在 1280／375 像素宽度下验证播放、90 秒时长、15 条字幕、转场两侧及末尾字幕、三个章节按钮；无页面异常或横向溢出。窄屏为浏览器模拟，未做实体手机测试。

记录：`merge-validation.json` 含输入／输出哈希、帧比较和字幕哈希；`player-validation.json` 含播放器与转场字幕结果。

## 复现

使用用户指定的 [srt-whiteboard-animation](https://github.com/geeklee/srt-whiteboard-animation) 固定提交 `696a7243c0e6ffb6827676e539c2ca5ebae2bf6b`，MIT 许可见 [上游许可](../upstream-LICENSE.txt)。未修改合并脚本。

在仓库根目录执行：

```powershell
tmp/srt-whiteboard-animation/.venv/Scripts/python.exe -X utf8 tmp/srt-whiteboard-animation/scripts/merge_scenes.py --inputs assets/whiteboard/reference-labs/scene-01-probe-whiteboard.mp4 assets/whiteboard/reference-labs/scene-02-sop-whiteboard.mp4 assets/whiteboard/reference-labs/scene-03-precharge-whiteboard.mp4 --output assets/whiteboard/reference-labs/reference-labs-whiteboard.mp4
tmp/srt-whiteboard-animation/.venv/Scripts/python.exe -X utf8 tools/check_whiteboard_merge.py
```

第二条命令验证合并视频并生成字幕、检查图及审阅页，不修改已确认单幕。
