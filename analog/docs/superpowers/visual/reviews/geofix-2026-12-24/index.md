# 几何修复审阅包：ch15-decap-resonance-v2

**状态**：待签核。工作树里的资产仍是已签核版本，本文只提交改法与证据。

## 缺陷

`scripts/audit_visual_geometry.py` 报两处文字互压（轴标题压住刻度标签）：

```text
FAIL figures-v2/ch15-decap-resonance-v2
    文字互压 '理想串联谐振频率 f₀ / MH' × '5' 交叠 12×3
    文字互压 '理想串联谐振频率 f₀ / MH' × '10' 交叠 24×3
```

原因：轴标题 `text(560, 592, …, 24)` 与刻度标签 `text(x, 572, …, 22)` 只差 20 px，
标题字号 24、居中展开约 320 px 宽，正压住 x≈413 的 `5` 与 x≈597 的 `10`。

## 改法（一行）

`scripts/visuals/scenes/ch15_reference_figures.py:46`

```diff
-          text(560, 592, '理想串联谐振频率 f₀ / MHz', 24, anchor='middle')]
+          text(560, 606, '理想串联谐振频率 f₀ / MHz', 24, anchor='middle')]
```

y 从 592 移到 606：仍在刻度（572）与图注（635）之间，两侧留 34 / 29 px。

## 证据

| 项 | before | after |
|---|---|---|
| 该图审计 | 1 张有缺陷 | `ok figures-v2/ch15-decap-resonance-v2` |
| `min_print_pt` | 8.606 | 8.606（未变小） |
| 包围盒 | pass | pass |
| `ch15-decap-resonance-v2.svg` sha256 | `f39af101…e8ef11` | `7404aac8…988c60b` |
| `-print.svg` sha256 | `f39af101…e8ef11` | `7404aac8…988c60b` |

复现：`python scripts/audit_visual_geometry.py ch15-decap-resonance-v2`。

## 签核后我要做的

1. 应用上面一行改动，`build_handdrawn_wave2.py --scenes scripts.visuals.scenes.ch15_reference_figures --only ch15-decap-resonance-v2` 重渲染
2. 落盘 `assets/figures-v2/ch15-decap-resonance-v2{,-print}.svg` 与 `.webp`
3. 写**新**的 review 记录（`method: user-review-via-packet`，`asset_sha256` 指向新 sha），**不覆盖** `consolidation-2026-11-10` 那次签核
4. 复跑：几何审计（该图 0 缺陷）、`check_visual_manifest.py`、`build_book.py`、站点构建

在此之前 `build_book.py` 会拒绝未审图，因此本包不改工作树资产。

## 未纳入本包

`figures/ch14-three-ledgers`：同一审计报 5 处互压，但全仓找不到生成器，属直接编辑的手绘静态资产；改它需要单独的手工改图 + 签核流程。

## 包内文件

```text
before/ch15-decap-resonance-v2.svg       已签核版本（与 HEAD 一致）
before/ch15-decap-resonance-v2-print.svg
after/ch15-decap-resonance-v2.svg        修复后版本
after/ch15-decap-resonance-v2-print.svg
```
