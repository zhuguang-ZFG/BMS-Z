# 参与共建（CONTRIBUTING）

感谢愿意出手。这个仓库是**中文自学路线**，一切改动以"后来的读者少走弯路"为判据。

参与即默认遵守 [贡献者公约](CODE_OF_CONDUCT.md)（Contributor Covenant 2.1 中文版）：互相尊重，对事不对人。

> 🙋 **想出手但不知道做什么**：[共建任务板](docs/共建任务板.md)和 README 是同一份名单。维护者待办只剩 T2（月度外链复查）。T1、T8、T11、T13 和两处照片洞（HIL 同框、功能安全见证）是「欢迎读者贡献」。T3、T6 本轮已写入正文；T4 已齐。照片洞不另开号。每条都写清了交什么、怎么交、什么能收。本页讲的是**怎么**贡献，那页讲的是**缺什么**。

## 欢迎读者贡献

T1、T8、T11、T13 和两处照片洞，维护者没有板子、没有实拍、没有厂商手册。你有，就交。用 [读者贡献模板](.github/ISSUE_TEMPLATE/03-reader-contribution.md)，或直接提 PR。

口诀：旋钮没拧过，格子就留白。快门没按下，示意图还是示意图。手册要能点回网址。

- **T1**：填阶段 2 的空表，带上板子型号和接线照片。
- **T8**：同一串数、同一电流、同一对起始电压，交一行效率。
- **T11**：三张实拍里的一张也收。授权写进 PHOTOS.md。
- **T13**：包级手册，附来源网址。电芯规格书留在电芯那一节。
- **照片洞**：HIL 同框，或功能安全见证现场。

数字要你自己测到，或点得回原文。照片是实拍。商品图留在商品页。

## 讨论区

[讨论区](https://github.com/zhuguang-ZFG/BMS-Z/discussions)已经开了。分类有 11 个，slug 就是中文名：公告（公告，仅维护者可发）、综合、建议、投票（投票）、求助问答（问答）、作品展示、打卡、保护板（问答）、算法（问答）、协议（问答）、固件（问答）。打卡、求助问答、作品展示、保护板、算法、协议、固件这 7 个有发帖模板，slug = 中文名 = 模板文件名。发帖时选同名分类，表才会套上。新增或改名分类时，名称要和模板文件名相同，否则表不会套上。

共学打卡优先发到「打卡」，卡住了发到「求助问答」，作品发到「作品展示」。也可以改走 Issue：[打卡模板](.github/ISSUE_TEMPLATE/04-check-in.md)、[晒作品模板](.github/ISSUE_TEMPLATE/05-show-work.md)。

## 两条轻量入口（不用写代码）

- **内容纠错**：[Issue 纠错模板](https://github.com/zhuguang-ZFG/BMS-Z/issues/new/choose)：写清文件+小节、原文、应为、依据（datasheet / 标准 / 实测）。错别字、死链也算。
- **内容建议**：同上入口选「内容建议」：写明想看的主题、资料或呈现方式；能说清"它解答什么真实问题"的建议最容易被采纳。

## 直接提 PR

小改动（错别字、死链、表述歧义）直接提；**涉及结构、新增页面/动画、外链清单的改动，建议先开 Issue 对齐**。

代码改动在 PR 里附[代码交付单](.github/ISSUE_TEMPLATE/06-code-delivery.md)：任务、改动、没碰什么、测试先红后绿、命令与原始输出、已知风险、回滚、签字。没有原样输出的「通过」按未跑处理；测试被放宽、跳过或删除的 PR 不收。

### 内容约定（PR 会被按这些逐条看）

1. **全中文**：术语以 [docs/glossary.md](docs/glossary.md) 为准；新术语进表，定义 2–3 句 + 一句"什么时候会遇到它"。
2. **标题锚点是公共合同**：既有小节标题不改字（外部链接与交叉引用按 GitHub slug 规则指向它们）；新增小节标题避免与既有撞名。
3. **教程↔详解的"摘要+链接"螺旋结构是刻意设计**，不是重复内容，不要"顺手去重"。
4. **外链纪律**：新增链接必须实测可达；反爬站点报假死时，先按 [.lychee.toml](.lychee.toml) 头部注释的流程核实"链接本身活着"再放行，**只放行假死，不洗白真死链**；付费墙论文只引用、不链接。
5. **事实与数值**：阈值/参数标注"示例值，以 datasheet 为准"；厂商宣传口径写成"据厂商发布"，不写成既定事实。
6. **新动画 SVG 三约定**（CI 强制）：含 `<title>`；至少一个 `<animate` 元素；含 `prefers-color-scheme: dark` 样式块（从既有 SVG 复制）。新增后同步三处计数：根 README（两处）+ [docs/circuits/README.md](docs/circuits/README.md)，并按 `.github/scripts/check_docs.py` 注释要求更新 `MIN_SVGS` 下界。
7. **动画必须有独立文字描述**：不看动画也能读懂正文（视障与打印场景）。
8. **资源标签**：在 [资源总纲](docs/bms-resources.md#资料标签怎么读) 新增推荐材料时，附「难度 / 建议初读时间 / 语言 / 获取条件」四项。初读时间是阅读建议，不代替官方课程时长；未确认免费或完整访问条件时标「原站确认／平台确认」，不要用过期星标数充当质量评价。速查卡新增条目须回链原章节，示例值注明来源与单位。
9. **核心问题课程图**：移动、改名或新增主线内容时，只改 `curriculum/concepts.json`，不要手改生成的 `docs/核心问题地图.md`；每个概念必须保住阶段教程、伴读书、动画和视频段映射，并填写领域、难度、状态、课前押注、交付物与课后复答。运行 `python tools/gen_curriculum_pages.py` 生成页面；`python tools/check_curriculum.py` 会检查文件、视频段、先修环路与生成物漂移，并已并入 `check_docs` 门。
10. **开源硬件案例**：原理图／PCB 剖析必须固定到 40 位提交 SHA，登记仓库、许可证、开发状态、源文件和“不能照抄”的边界；电动自行车、电动摩托车、电动汽车分开归类，不按电压猜车型。登记在 `curriculum/hardware_cases.json`，用 `python tools/check_hardware_cases.py` 检查。

### 提交前跑本地门禁

完整仓库检查与出版工具使用 Python 3.12+；`code/` 教学配套仍按 Python 3.10+ 检查。两份门脚本在运行期间统一 Python 的 UTF-8 输入输出，结束时清理本轮 pytest 临时目录；PowerShell 同时恢复调用方原有的编码环境变量。书稿测试包含单卷 `bms-book/tests` 与合集 `book/tests`。

首次在本机跑门禁，先安装 CI 同款的外部依赖（Playwright Chromium 与固定提交的白板引擎）：

```powershell
powershell -NoProfile -File scripts/setup-local-gates.ps1
```

```bash
bash scripts/setup-local-gates.sh
```

```powershell
powershell -NoProfile -File scripts/local-gates.ps1
```

```bash
bash scripts/local-gates.sh
```

本地门全绿再推：check_docs → 书稿 check → ruff → pytest soc → compare.py 冒烟 → pytest protocol → pytest 擂台基线 → pytest 书稿+视频 → 固件 gcc+run → hil_replay → 生成图对账 → 社交卡对账 → 发布记录对账 → 分类真值对账 → 仓库简介对账。这十五个名字是两份门脚本自己吐出的标签，照字抄，不要改成顺口的说法——`check_docs` 第一步里有一道门（`check_local_gate_lists()`）把箭头串、两份脚本头注释的本地专属门名单、下面那两个步数、还有各处「第几步」的序号全都对回脚本实际吐出的标签，少改一处就红。前十步和 CI 的 `tests` 工作流对齐；后五步只在本地跑——生成图要 numpy 的浮点位（CI 的 numpy 跟着 requirements 区间走，微差会让无关 PR 变红）、社交卡要系统字体目录里的中文字体（runner 上没有）、发布记录要和 git 标签与 `gh` 的 Release 比，连 CHANGELOG 节首那句「共 N 条 / 覆盖 M 个提交」也要用 `git rev-list` 现数，收口那次「把 Unreleased 并进版本节漏没漏条」还要逐份快照读历史正文比（`git show <rev>:CHANGELOG.md`）——`actions/checkout` 默认不抓 tag，runner 上既数不到标签也取不到历史正文、讨论区分类要 `gh` 登录（runner 上的 gh 没凭证）、GitHub 的仓库简介（About）那一行压根不在仓库文件里，取它的现值也要 `gh` 登录。这五样在本地缺了记 SKIP，不算失败。**改完这两份门脚本要真的跑一遍 `bash scripts/local-gates.sh`（或 `.ps1`）才算绿**：真值门会 spawn python 子进程，子进程按控制台编码输出中文（中文 Windows 是 GBK），手动敲命令时那个 shell 里往往带着 `PYTHONIOENCODING=utf-8`，「手动跑绿」会把这类解码崩溃整个盖住——上一轮就是这么漏的，脚本一跑第十三步「发布记录对账」当场以 traceback 收场。PR 推送后 `tests` 与 `links` 都应通过；`links` 对反爬站点的误报按第 4 条处理。

### 许可

提交即表示同意：文档（docs/、README 等）按 [CC BY-SA 4.0](LICENSE)，代码（`code/` 与 `challenges/`）按 [MIT](LICENSE) 发布。引用的外部资料注明出处与版权归属（先例见各中文导读文件头部声明）。
