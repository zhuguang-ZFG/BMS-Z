# 第三步：原版预览台

用户确认线稿后，已创建并载入两幕标注。参数幕 7 个区域，运放幕 5 个区域；各 30 秒，最后 1 秒完整停留。

- [参数幕编辑器截图](scene-01-identifiability-editor.png)
- [运放幕编辑器截图](scene-02-opamp-limits-editor.png)

已通过真实系统文件夹选择器载入 `assets/whiteboard/reference-labs-02`，不是模拟文件句柄。核对编辑器配置、12 个区域的字幕与名称、1920×1080 画布和 30 秒播放时钟，并实际启动、暂停播放。界面当前停在第一幕，可直接切换与播放。

截图为已载入的原版编辑器界面，不是下一阶段的编号区域检查图。预览用矩形代理揭示，不能替代最终连续笔迹验收。本轮没有调整已确认线稿、录制配音或渲染视频。

可复现标注：`python -X utf8 tools/annotate_whiteboard_labs_02.py`。源图哈希、区域覆盖与时间检查见 `../../annotation-validation.json`，编辑器载入验证见 `../../preview-validation.json`。
