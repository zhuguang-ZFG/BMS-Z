# 小电讲电路 · B 站投稿包

- 标题：曲线重合，参数就准了吗？再聊聊运放失真｜小电讲电路
- 视频：`reference-labs-02-polished-captioned.mp4`，60 秒、1080p60、固定中文字幕。
- 封面：`cover-1920x1080.png`；小图检查：`cover-mobile.png`。
- 字幕：`reference-labs-02-polished.srt` / `reference-labs-02-polished.vtt`。
- 建议合集：电池与模拟电路：60 秒白板科普。

## 简介

短脉冲中两条曲线几乎重合，参数就找准了吗？先锁定候选参数，再用独立数据验证；随后看运放扫频及输入幅度变化带来的波形线索。

读图说明：A/B为一阶RC教学模型，R1=16/32 mΩ，C1=2200 F，短窗与长窗坐标尺度不同。运放为简化模型：10 kHz，输入峰值2 V/50 mV，SR=0.05 V/μs（模型值）。削顶仅为排查示意，需结合器件条件与实测确认。

绘制流程参考 srt-whiteboard-animation（MIT）。

## 自动投稿

在本目录运行 `powershell.exe -NoProfile -ExecutionPolicy Bypass -File ./upload-to-bilibili.ps1 -Action Validate` 可离线核对投稿文件与最新验收回执。

`-Action Login` 扫码登录，`-Action ListSeasons` 查看账号的合集小节；`-Action Publish -SectionId <小节ID>` 投稿并加入小节。若稿件已上传，使用 `-Action Publish -SectionId <小节ID> -Bvid <BV号>` 只执行加入合集，避免再次上传。

默认凭据路径为 `%LOCALAPPDATA%/biliup/cookies.json`，也可通过 `-CookieFile` 指定本地路径。未记录成功的 BV 号前，不视为已经投稿。旧版文件保留作历史资料，脚本只使用 submission.json 指定的精修版。

全片已通过自动画面、字幕和音轨同步检查；本次未新增完整人工听审。分区在发布前依据账号可用分类确认。

## 投稿回执

- BVID：`BV1aS1hzuEuq`
- 状态：已开放浏览。
- 合集/小节：小电讲电路 / 正片（第 2 条）。
- 时长：61 秒。
- 标签：电池管理系统、BMS、参数辨识、电池建模、运算放大器、模拟电路、压摆率、电路仿真、科普、白板动画。
- 简介按平台 250 字符上限整理为 222 字符，参数和示意图边界已保留。
- B 站返回封面：`http://i1.hdslb.com/bfs/archive/32fc416e5a99944b39996f99e4d98e5f9e5fb70e.jpg`；已和本地 1920×1080 定稿封面对照。
- 验收回执：`publication-result.json`。
