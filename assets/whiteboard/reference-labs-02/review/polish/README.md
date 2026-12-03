# 小电讲电路 · 60 秒审阅版

[审阅页快照](index.html) · [SRT](reference-labs-02-polished.srt) · [可播放的正式图解](../../../../../docs/public/whiteboard-media/batch-02.html)

本目录保留制作过程和验收记录。审阅页引用的 `reference-labs-02-polished-captioned.mp4` 与 `reference-labs-02-polished.mp4` 是本机大文件，未随仓库保存；审阅页快照需这些本地文件才能播放。

本轮重写十句旁白，用“你看”“咱们”“记得”等自然措辞陪观众看实验，减少命令式讲解。继续使用普通话女声 `zh-CN-XiaoxiaoNeural`（AI 合成），按原速重新生成配音和字幕，句间保留约 0.8～2.4 秒停顿。语气通过文案、标点和留白调整；`direction` 是编辑说明，不是传给语音服务的情绪参数。

电路旁补上 A/B 候选、R1/C1 标号及数值；放大通道补 A1、vin/vout、频率、输入峰值与模型压摆率。参数跟随镜头移动，主图落笔结束后淡入；裁切不完整的标签或对应波形已离开画面时隐藏标签，避免误读。保留实验侧栏、旋钮、锁定标记、推近回拉和十处笔尖写字。主图品牌笔为“小电讲电路”，两幕各 30 秒、1080p、60 帧/秒。

## 查看与比较

播放器支持桌面和窄屏，可在相同时间切换早期对照、本轮固定字幕版、可开关字幕版。`before-rich/` 保存增加实验侧栏之前的版本，解说和字幕也与本轮不同；更早版本仍留在 `previous/`。

- [十句画面](caption-contact-sheet.png)
- [375 像素宽度对照](caption-mobile-comparison.png)
- [转场与结尾](motion-transition-contact-sheet.png)
- [笔尖写字过程](handwriting-contact-sheet.png)
- [第一幕品牌笔](scene-01-pen-check.png) · [第二幕品牌笔](scene-02-pen-check.png)
- [解说稿](narration-script.json) · [参考项目与采用方式](workflow-references.md)

## 内容边界

第一幕保留相同电容、电阻翻倍、先锁定候选参数再预测、独立数据验证，以及看过验证结果调参后另留最终验证数据的要求。短窗和长窗坐标尺度不同，曲线接近不能直接证明参数唯一。

A/B 是两组独立候选模型，各自包含 R1/C1；A 的 R1 为 16 mΩ，B 的 R1 为 32 mΩ，C1 均为 2200 F。标注引导线使用虚线，与电路导线区分。

第二幕先小信号扫频，再固定频率改变幅度；降低幅度后正弦波恢复，是支持压摆率受限的线索。中、右面板幅度各自归一化。削顶图是独立排查示意，需要结合器件条件与实测，不能当成模型直接输出。

A1 是简化放大通道模型，并非带供电与反馈的完整芯片原理图。小信号两图分别为 1/10 kHz、输入峰值 50 mV；同频对照为 10 kHz、输入峰值 2 V 与 50 mV。SR = 0.05 V/μs 是本实验模型值，不代表具体芯片的保证值。

## 重建

仓库根目录执行：

```powershell
python -X utf8 tools/whiteboard_workflow_02.py
```

改 `narration-script.json` 可重做解说和字幕。语音缓存按文案、音色、语速命名；没有缓存时需要访问 Edge TTS。两个动效视频通过源文件、绘图时序及脚本哈希验证后复用。依赖现有 FFmpeg、Python 的 edge_tts/numpy/Pillow/PyAV/OpenCV/Playwright 和本地 Edge。

图文侧栏、标注与写字层在 `tools/whiteboard_experiment_overlay.py`；镜头和合成在 `tools/motion_whiteboard_labs_02.py`。参数直接读取书内 `identifiability-report.json` 及运放实验 `config.json`/`report.json`。缓存同时检查叠加脚本、数值来源、字库、白板技能的骨架算法和原绘图笔迹记录，改任一来源都会要求重渲染。

写字采用字形骨架追踪，不作为规范笔顺教材。十处写字窗口从已有主图笔迹记录计算，避免两支笔同时落笔；动态层限于 y < 920，字幕区保持独立。

只验收现有版本：

```powershell
python -X utf8 tools/whiteboard_workflow_02.py --check-only
```

改白板源图或分区时，需在固定技能的 Python 环境中用 `tools/render_whiteboard_labs.py` 重新渲染对应幕，并指定 `--polish-dir assets/whiteboard/reference-labs-02/review/polish`。解说与已审核绘图语义分别保存，不能靠改文字跳过科学内容审核。

## 验收记录

以 [workflow-validation.json](workflow-validation.json) 的状态及哈希为准；媒体与浏览器检查均成功才写入 `passed`。

- `validation.json`：时长、帧数、字幕嵌入、配音和静音段。
- `visual-validation.json`：3600 帧拼接一致性、字幕区隔离、十句字幕边界、最终图形及音轨相关性。
- `browser-validation.json`：1280/375 像素视口播放、版本切换、字幕时点、章节跳转。
- `narration-validation.json`：文案、时序及音轨来源、十句时长和停顿。
- 五项回归检查：书写完整性、双笔互斥、字幕区隔离、参数来源与出场时序、镜头裁切时波形标签的归属。

自动检查与关键帧审阅不代替完整人工听审；窄屏检查不等于实体手机测试。本目录为本地审阅版，尚未投稿。
