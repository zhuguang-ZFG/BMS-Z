# 第四步：区域检查图

状态：本目录保留第 4 步检查图与当时发现的问题。用户随后确认调整，第 5 步已完成，最新结果见 [最终分区与时序](final/README.md)。原始第 4 步标注备份位于 `stage4-annotations/`，与本目录旧验证文件的哈希对应；源图保持不变，尚未渲染视频。

## 查看

- [三幕总览](region-contact-sheet.png)
- [探头加载与显示](scene-01-probe-regions.png)：5 个区域。
- [SOP 联合约束](scene-02-sop-regions.png)：7 个区域。
- [预充命令与反馈](scene-03-precharge-regions.png)：5 个区域。

每张检查图左侧保留原图 1920×1080 像素坐标；右侧是新增检查栏，列出顺序、名称、时间和坐标。编号、边框、侧栏不是动画内容。箭头是矩形代理的方向，不代表最终连续笔迹。

## 检查结论与第五步调整建议

三幕均通过整数坐标、画布边界、串行时序、最终笔画覆盖及至少 0.5 秒完整画面停留检查。当前每幕 30 秒，最后区域结束于 29 秒。`validation.json` 保存逐区像素归属与文件 SHA-256。

逐图检查同时发现三个语义时序问题，不能仅凭最终覆盖完整宣称通过：

| 场景 | 发现 | 第五步应调整 |
|---|---|---|
| 探头 | 区域 5 的大矩形与区域 1–3 重叠，延后信号源下沿及部分仪器边框，主体会分段出现。 | 缩小波形对照的区域，分别归属节点与仪器的连接曲线，使原信号、接入、仪器主体依次完整出现。 |
| SOP | 区域 5 从电芯中部横跨下半画面，电芯下部和负载连接被延后；区域 6 又截走误差箭头下端。 | 将历史极化曲线与误差提示分开圈定，收紧联合条件区域，保留电芯和误差箭头各自完整的出场。 |
| 预充 | 区域 4 覆盖区域 3 中的蓝色命令箭头和受控对象，命令与反馈会一起到第 4 区才显示。 | 分开命令通路、反馈通路与时钟；让命令先出现，反馈及重叠计时后出现。 |

后续区域扣除由上游渲染器自动完成；当前 `protectedRegions` 为空。不能通过保护先前主体来修复这些问题，因为先前已被后续矩形扣除的像素可能永久遗漏。应收紧或拆分矩形，必要时增加区域数量，维持每幕 30 秒。调整后重新生成检查图及覆盖报告，再由预览台保存最终时序。

## 工具来源与复现

上游：https://github.com/geeklee/srt-whiteboard-animation ，固定提交 `696a7243c0e6ffb6827676e539c2ca5ebae2bf6b`。使用其 `scripts/render_annotation_preview.py`，本地适配见 `render-annotation-preview.patch`，上游 MIT 许可见 `upstream-LICENSE.txt`。

适配仅涉及检查图呈现：中文侧栏、避免标签遮挡小器件、限制强调色、按 `sequence` 排序和按实际端点绘制方向箭头。不改变标注 JSON、源图或动画渲染逻辑。

在该固定提交的干净技能副本中应用补丁后，用技能自己的 `.venv` 执行，以下为仓库根目录的 PowerShell 示例（探头幕）：

```powershell
tmp/srt-whiteboard-animation/.venv/Scripts/python.exe -X utf8 tmp/srt-whiteboard-animation/scripts/render_annotation_preview.py assets/whiteboard/reference-labs/scene-01-probe.png assets/whiteboard/reference-labs/scene-01-probe.annotation.json assets/whiteboard/reference-labs/review/scene-01-probe-regions.png
```

另外两幕将文件名前缀换为 `scene-02-sop`、`scene-03-precharge`。检查图放在 `review/` 子目录，避免原版预览台把它们误载入为新增场景。
