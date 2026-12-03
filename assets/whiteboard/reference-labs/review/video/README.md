# 第六步：单幕成片

已根据用户“继续下一步”的确认，生成三段连续笔迹视频。本目录保留第 6 步单幕交付；用户随后确认合并，[90 秒完整版](../merged/index.html)已完成并通过验收。三幕已接入本地网站构建，PDF／EPUB 保留静态图；尚未配音或部署。

## 播放与下载

[打开三幕审阅页](index.html)，可分别播放、开关中文字幕、展开文字讲解或下载 MP4／SRT。支持直接打开本地 HTML 文件。

| 场景 | 视频 | 字幕 | 时长与规格 | 文件大小 |
|---|---|---|---|---:|
| 探头加载与显示 | [MP4](../../scene-01-probe-whiteboard.mp4) | [SRT](../../scene-01-probe-whiteboard.srt) | 30 秒，1920×1080，60 帧/秒 | 573072 字节 |
| SOP 联合约束 | [MP4](../../scene-02-sop-whiteboard.mp4) | [SRT](../../scene-02-sop-whiteboard.srt) | 30 秒，1920×1080，60 帧/秒 | 526270 字节 |
| 预充命令与反馈 | [MP4](../../scene-03-precharge-whiteboard.mp4) | [SRT](../../scene-03-precharge-whiteboard.srt) | 30 秒，1920×1080，60 帧/秒 | 468110 字节 |

每段均为 H.264／yuv420p，1800 帧，无音频轨。字幕为已确认讲解的逐幕时间偏移，每幕 5 条；同目录也提供 VTT。字幕未烧录进无文字源画面，可由播放器开关。

## 验收

[开场／中段／结尾关键帧总览](video-contact-sheet.png)。完整抽帧保存在 `frames/`。

- 三幕完整解码共 5400 帧，时间戳连续，每幕正好 30 秒。
- 渲染期间 126 次不含笔尖覆盖的画布检查：未来区域没有提前落墨，已结束区域像素完整。
- 39 个解码抽帧检查：干净米黄开场、各区域中段的遮罩、结尾 1 秒完整图。压缩检查容许编码边缘误差，并排除移动笔尖本身；不将笔尖误判成提前出现的图形。
- 实际查看了关键帧和绘制中画面，笔尖与绘制位置对应。最终视频有损压缩，不声称与 PNG 逐像素相等。
- 本地 Edge 在 1280／375 像素宽度下逐一验证三段播放、跳转、5 条中文字幕及当前字幕，页面无横向溢出和脚本异常。这是桌面浏览器模拟窄屏，未声称实体手机测试。

可追溯记录：`video-validation.json`、`player-validation.json`、各幕 `*-render.json` 和 `*-pen-trace.json`。渲染记录含源图、标注、视频及引擎文件 SHA-256；源图与标注和第 5 步已确认版本一致。

## 渲染方式

使用 [srt-whiteboard-animation](https://github.com/geeklee/srt-whiteboard-animation) 固定提交 `696a7243c0e6ffb6827676e539c2ca5ebae2bf6b` 的 `render_stream_whiteboard.py` 引擎和技能隔离环境。上游 MIT 许可见 [许可文件](../upstream-LICENSE.txt)。

`tools/render_whiteboard_labs.py` 负责读取已确认版本、配置并调用引擎：1920 长边上限、60 帧/秒、骨架笔迹、轮廓上色、2:1 线稿／上色比例。背景从源图四角内缩采样，关闭原图背景替换以保留源像素。采用上游程序化无文字笔尖，高度 100 像素；未使用带文字的手部 PNG。引擎文件未修改。

在仓库根目录用技能 `.venv` 执行，以下为第一幕示例：

```powershell
tmp/srt-whiteboard-animation/.venv/Scripts/python.exe -X utf8 tools/render_whiteboard_labs.py scene-01-probe
```

另两幕分别使用 `scene-02-sop`、`scene-03-precharge`。三段齐备后运行：

```powershell
tmp/srt-whiteboard-animation/.venv/Scripts/python.exe -X utf8 tools/check_whiteboard_videos.py
```

用户已确认这三段单幕成片，最终合并记录见 [第七步说明](../merged/README.md)。
