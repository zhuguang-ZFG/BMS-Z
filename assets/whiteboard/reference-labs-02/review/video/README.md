# 第六步：两幕连续笔迹视频

用户已确认第五步时序和两段单幕成片。本目录保留单幕视频记录；可查看[女声配音与字幕单幕页](../voice/index.html)或第七步 [60 秒完整版](../merged/index.html)。完整版当前等待最终验收。

| 场景 | 无声底片 | 中文字幕 | 规格 |
|---|---|---|---|
| 参数可辨识性 | [MP4](../../scene-01-identifiability-whiteboard.mp4) | [SRT](../../scene-01-identifiability-whiteboard.srt) | 30 秒，1920×1080，60 帧/秒 |
| 运放带宽与压摆率 | [MP4](../../scene-02-opamp-limits-whiteboard.mp4) | [SRT](../../scene-02-opamp-limits-whiteboard.srt) | 30 秒，1920×1080，60 帧/秒 |

另有同名 VTT 和[无声审阅页](index.html)。[关键帧总览](video-contact-sheet.png)展示每幕开场、15 秒与 29.5 秒画面。

## 检查结果

两幕均完整解码，合计 3600 帧，逐帧时间戳连续；编码为 H.264／yuv420p，每幕正好 30 秒。84 次渲染画布检查未发现未来区域提前落墨或已完成区域缺失；26 个解码抽帧通过开场纸底、区域中段遮罩与结尾完整图检查。

已实际查看关键帧与配音固定字幕抽帧。29、29.5、29.983 秒的解码帧均通过源图完整性检查；有损编码检查允许边缘误差，不声明与源 PNG 像素完全相等。笔尖覆盖从内容泄漏检查中单独排除。

记录见 `video-validation.json`、两份 `*-render.json` 和 `*-pen-trace.json`。源图哈希对应第四步检查，标注哈希对应第五步预览台保存记录。

## 渲染与复现

使用 `geeklee/srt-whiteboard-animation` 固定提交 `696a7243c0e6ffb6827676e539c2ca5ebae2bf6b` 的连续笔迹引擎，配置为骨架路径、轮廓上色、2:1 线稿／上色比例、1920 长边、60 帧/秒。纸色从源图采样，关闭背景替换；使用上游无文字程序化笔尖，高度 100 像素。引擎文件哈希保存在渲染记录中，许可见 [MIT 许可](../regions/upstream-LICENSE.txt)。

首次在新工作区复现时，将上游仓库固定到相同提交并建立隔离环境：

```powershell
git clone https://github.com/geeklee/srt-whiteboard-animation.git tmp/srt-whiteboard-animation
git -C tmp/srt-whiteboard-animation checkout --detach 696a7243c0e6ffb6827676e539c2ca5ebae2bf6b
python tmp/srt-whiteboard-animation/scripts/prepare_env.py --check
python tmp/srt-whiteboard-animation/scripts/prepare_env.py
```

若该目录已存在，不要重复克隆；确认 `git -C tmp/srt-whiteboard-animation rev-parse HEAD` 输出上述提交后，再运行环境检查。项目渲染包装器会再次核对提交、源图哈希、标注哈希和渲染输出记录，避免误用其它版本或未验收素材。

```powershell
tmp/srt-whiteboard-animation/.venv/Scripts/python.exe -X utf8 tools/render_whiteboard_labs.py scene-01-identifiability
tmp/srt-whiteboard-animation/.venv/Scripts/python.exe -X utf8 tools/render_whiteboard_labs.py scene-02-opamp-limits
tmp/srt-whiteboard-animation/.venv/Scripts/python.exe -X utf8 tools/check_whiteboard_videos.py --batch 2
```

上述检查器会生成本目录无声审阅页及逐幕字幕；配音交付见 `../voice/README.md`。
