# PPTAgent、Dashi、SlideGen 的源码与隔离实验

基线为 [Agentic-Presentation 0b157c3](https://github.com/wangxiangTHU/Agentic-Presentation/tree/0b157c3cf62a565a1c80cf61c402dd31faf900e4)。用[仓库发货试点](../examples/demo.py)的三页中文样例，分别检查页面、数据和媒体在转换中能否保留。表内的“现有实现”指 Demo 的运行代码。文末的脚本只在独立实验中调用上游。

| 项目 | 现有实现 | 跑过的上游模块 | 移植判断 |
|---|---|---|---|
| PPTAgent | 自研工作区、过期检查、HTML 截图、python-pptx 导出和 Office 回读 | Skill 审查函数、DeepPresenter 转换器 CLI 和 JS 接口 | 保留现有导出，单独评估原生表格、字体探测与图表占位接口 |
| Dashi | 按角色、语义查询，组件绑定内容 ID | 公开契约、容量过滤、全稿分配、字段映射 | 优先独立实现内容容量检查和换版后的事实核对 |
| SlideGen | PDF 页、表格、图片与位置提取 | 图号匹配、双栏合并、图片填槽、原模板写入 | 借鉴填槽前检查与合并规则，要求保留来源、备注、媒体和原计划 |

**三个项目的核心模块都没有进入 Demo 的运行依赖。** 以下区分源码中读到的控制流、实际运行的函数和本项目测试脚本补充的操作。未调用外部模型，未评测生成内容的好坏。

## 1. PPTAgent 的审查与转换是两条调用链

### 版本与实际入口

[Skill 的依赖清单](https://github.com/icip-cas/PPTAgent/blob/beadb5eca51531f6c6e6a4074fef8aaf4805d092/skills/pptagent/requirements.txt#L1-L3)锁定 `pptagent==1.1.37`。[build](https://github.com/icip-cas/PPTAgent/blob/beadb5eca51531f6c6e6a4074fef8aaf4805d092/skills/pptagent/scripts/pptagent_runtime/core.py#L283-L342)从 Python 包取 `SCRIPT_PATH`，把每个 HTML 路径传给 Node。核对 PyPI wheel 内的 JS，和 [v1.1.37 标签](https://github.com/icip-cas/PPTAgent/blob/6a633f4f37e5c3cc1e5c1bcdf6808ccdf6db7ed8/deeppresenter/html2pptx/html2pptx.js)的 Git blob 相同，均为 `5dbd241e70ac7ee343fe84fa9111ee9b90255b6c`。对照 [v1.1.39 的浏览器启动](https://github.com/icip-cas/PPTAgent/blob/04d36dfc17cabe6dea0040de4a126f2b31f4db93/deeppresenter/html2pptx/html2pptx.js#L2835-L2851)，忽略行尾后转换器差异集中在指定本机 Chromium 的分支，两版 CLI 相同。

本次转换用 **v1.1.39 原样 JS** 和 Skill 锁文件安装的 Node 依赖。设置 `DEEPPRESENTER_CHROMIUM` 指向本机 Chrome。[Python 包入口](https://github.com/icip-cas/PPTAgent/blob/04d36dfc17cabe6dea0040de4a126f2b31f4db93/deeppresenter/__init__.py#L1-L9)要求 POSIX，Windows 上未运行完整 DeepPresenter。此前对 1.1.37 临时副本的单页试验见[第一轮记录](reuse-checks.md)。

### 审查为什么会失效

1. [input_snapshot 和 render_current](https://github.com/icip-cas/PPTAgent/blob/beadb5eca51531f6c6e6a4074fef8aaf4805d092/skills/pptagent/scripts/pptagent_runtime/core.py#L93-L145)把任务字段、选中页面、整个 assets 目录以及 slides 下所有非 HTML 文件纳入快照。渲染记录还要带有可重算的图片摘要。
2. [record_slide_review 与 review_gaps](https://github.com/icip-cas/PPTAgent/blob/beadb5eca51531f6c6e6a4074fef8aaf4805d092/skills/pptagent/scripts/pptagent_runtime/core.py#L211-L255)根据相对路径找渲染证据。记录时检查一次，构建前重算。即使传入 pass，[validate_review](https://github.com/icip-cas/PPTAgent/blob/beadb5eca51531f6c6e6a4074fef8aaf4805d092/skills/pptagent/scripts/pptagent_runtime/visual.py#L15-L42)也拒绝含 major 或 blocker 的记录。
3. [构建](https://github.com/icip-cas/PPTAgent/blob/beadb5eca51531f6c6e6a4074fef8aaf4805d092/skills/pptagent/scripts/pptagent_runtime/core.py#L283-L342)始终检查截图是否过期，严格模式另查逐页结论。[整稿检查](https://github.com/icip-cas/PPTAgent/blob/beadb5eca51531f6c6e6a4074fef8aaf4805d092/skills/pptagent/scripts/pptagent_runtime/core.py#L366-L503)从导出物生成预览，把整稿审查绑定到 PPTX 摘要。best-effort 模式允许部分检查未齐时交付，`complete` 仍要求全部通过。

**实测**　[review_probe.py](../tools/upstream/review_probe.py)用 Demo 的真实 HTML 与 PNG 建立临时渲染记录，以固定审查输入测试协议。每轮都先还原文件，确认全部恢复有效。

| 唯一改动 | 失效结果 |
|---|---|
| 修改第二页 HTML | 仅第二页 |
| 改动第一张 PNG 的字节 | 仅第一页 |
| 在 assets 新增未引用的 unused.css | 三页全部失效 |
| 向第一条 pass 记录加入 major 问题 | 写入被拒绝 |

Demo 的 [evaluate](../agentic_presentation/tools/pages.py#L65-L109)按任务、页面和该页引用的素材及证据计算版本。保留这一粒度可以避免无关素材触发全稿重审。上面的固定输入只检验审查状态，不代表视觉模型看过图。

### DOM 怎样变成 PowerPoint 对象

[转换器入口](https://github.com/icip-cas/PPTAgent/blob/04d36dfc17cabe6dea0040de4a126f2b31f4db93/deeppresenter/html2pptx/html2pptx.js#L2835-L2987)在 Chrome 打开本地 HTML，通过 CDP 查询每个节点实际使用的字体，优先选覆盖字形最多的一种。[尺寸检查](https://github.com/icip-cas/PPTAgent/blob/04d36dfc17cabe6dea0040de4a126f2b31f4db93/deeppresenter/html2pptx/html2pptx.js#L50-L152)读取 body 的计算尺寸，按每英寸 96 像素换算，并检查页面比例和文本下边距。[DOM 遍历](https://github.com/icip-cas/PPTAgent/blob/04d36dfc17cabe6dea0040de4a126f2b31f4db93/deeppresenter/html2pptx/html2pptx.js#L1521-L1565)提取文本、位置及占位框。[复杂背景处理](https://github.com/icip-cas/PPTAgent/blob/04d36dfc17cabe6dea0040de4a126f2b31f4db93/deeppresenter/html2pptx/html2pptx.js#L171-L261)和 [addElements](https://github.com/icip-cas/PPTAgent/blob/04d36dfc17cabe6dea0040de4a126f2b31f4db93/deeppresenter/html2pptx/html2pptx.js#L544-L698)分别处理栅格图和可编辑对象，其中表格走 `addTable`。

[Demo 的 HTML](../agentic_presentation/engines/html.py#L11-L49)给浏览器设置视口，页面元素全是绝对定位，body 没有显式高度。用 [13 个输入](../tools/upstream/export_probe.py)逐个运行严格模式，并读取 PPTX 的 XML 和对象结构。

| 输入 | 实际结果 |
|---|---|
| 三页原始 HTML | 3 页均失败，读取到 13.3 × 0.0 英寸，期望 13.3 × 7.5 |
| 只在副本中为 html 和 body 指定 1280 × 720 像素、零边距 | 3 页均成功，各有 2、13、4 个对象，非空文本顺序一致，原有名称保留 0/19 |
| 2 × 2 HTML 表格 | 1 个原生表格，4 个单元格，0 张图片 |
| 渐变色块加文字 | 1 张图片和 1 个可编辑文本对象 |
| 标题加图表占位框 | 命令行输出只有标题，0 个图表 |
| 内嵌 SVG | 本样例在 [className.includes](https://github.com/icip-cas/PPTAgent/blob/04d36dfc17cabe6dea0040de4a126f2b31f4db93/deeppresenter/html2pptx/html2pptx.js#L1541-L1559) 报错，尚未走到 SVG 处理分支 |
| flex 容器直接放文字、图片缺失、40 像素文字贴近底边 | 三个输入分别因未包裹文字、找不到图片、下边距不足而失败 |

例如第二页的 `queue.label`、`queue`、`queue.value` 变成了通用对象名。当前 [verify_pptx](../agentic_presentation/engines/pptx.py#L86-L107)逐对象核对名称，替换导出器后无法满足这一条件。[apply_slide_patch](../agentic_presentation/tools/quality.py#L29-L49)改的是源页面，源 ID 本身仍在。

**图表由谁创建**　[CLI 循环](https://github.com/icip-cas/PPTAgent/blob/04d36dfc17cabe6dea0040de4a126f2b31f4db93/deeppresenter/html2pptx/html2pptx_cli.js#L90-L130)没有消费返回的占位框。直接调用 JS 可取得 `trend` 的位置和尺寸，宽 7.5 英寸、高约 3.33 英寸。[本实验的调用方](../tools/upstream/slots.cjs)将四个数值传给 PptxGenJS 的 `addChart`。[回读脚本](../tools/upstream/compare.py)确认原生图表序列和嵌入工作簿 B2 至 B5 均为 28、4、12、4，PowerPoint 也成功渲染。原 Demo 第二页和直接转换的第二页都是形状及文字，没有数据图表。

| 与同一 HTML 截图比较 | 封面 | 等待时间 | 试点方案 |
|---|---:|---:|---:|
| 当前导出经 PowerPoint 回读 | 0.009802 | 0.011112 | 0.018391 |
| 补尺寸后上游导出经 PowerPoint 回读 | 0.009811 | 0.011125 | 0.018401 |

数值是 1280 × 720 图像的 RGB 平均绝对差除以 255。大面积空白也计入平均值。三页均接近，无法据此推断其他版式效果或判断可编辑性。

**模型边界**　v1.1.39 的 [PPTAgent.loop](https://github.com/icip-cas/PPTAgent/blob/04d36dfc17cabe6dea0040de4a126f2b31f4db93/deeppresenter/agents/pptagent.py#L17-L29)反复调用 [action 与 execute](https://github.com/icip-cas/PPTAgent/blob/04d36dfc17cabe6dea0040de4a126f2b31f4db93/deeppresenter/agents/agent.py#L191-L255)，决策来自 `llm.run`。[inspect_slide](https://github.com/icip-cas/PPTAgent/blob/04d36dfc17cabe6dea0040de4a126f2b31f4db93/deeppresenter/tools/reflect.py#L20-L62)先检查转换，只有启用多模态且打开 heavy_reflect 时才返回预览图。其余情况下的有效提示只能证明通过程序检查。这里依据源码追踪，未运行模型循环。

## 2. Dashi 如何让同一份事实适配多个版式

> 以下对比记录的是基线提交。后续版本已独立实现[布局筛选](../agentic_presentation/tools/layouts.py)和[整稿分配](../agentic_presentation/tools/allocation.py)，[示例](../examples/demo.py)默认开启。复现旧导出实验时使用 `--classic`。

### 从输入校验到整稿分配

1. [validatePageContentPack](https://github.com/chuspeeism/dashi-ppt-skill/blob/d2b75389ca056a3a8fb5b997b79a098acce0c189/skills/dashi-ppt/project/src/variant-contract.mjs#L123-L201)要求条目有稳定、唯一的 ID。同一 ID 出现在条目和图表时，标签、数值和单位必须一致。[resolveContentMap](https://github.com/chuspeeism/dashi-ppt-skill/blob/d2b75389ca056a3a8fb5b997b79a098acce0c189/skills/dashi-ppt/project/src/variant-contract.mjs#L69-L120)把目标字段映射到源路径。测试把同一项分别写成 28 和 29，校验报冲突。映射到不存在的字段会抛错。
2. [theme-registry](https://github.com/chuspeeism/dashi-ppt-skill/blob/d2b75389ca056a3a8fb5b997b79a098acce0c189/skills/dashi-ppt/project/scripts/workflow/theme-registry.mjs#L20-L83)从元数据中过滤可用主题，按需加载布局契约。当前快照读到 12 个主题、1,020 条页面记录。这里只统计元数据，未渲染这些页面。
3. [listLayoutsForContentPacks](https://github.com/chuspeeism/dashi-ppt-skill/blob/d2b75389ca056a3a8fb5b997b79a098acce0c189/skills/dashi-ppt/project/scripts/workflow/layout-query.mjs#L107-L151)先检查所需媒体槽，再为每条记录计算内容映射，剔除装不下必填项的候选。[打分与容量计算](https://github.com/chuspeeism/dashi-ppt-skill/blob/d2b75389ca056a3a8fb5b997b79a098acce0c189/skills/dashi-ppt/project/scripts/workflow/layout-query.mjs#L309-L396)看角色、文字长度、剩余容量、详情字段和图表数值等。内容能否放下是硬条件，角色可参与排序。
4. [allocateDeckLayouts](https://github.com/chuspeeism/dashi-ppt-skill/blob/d2b75389ca056a3a8fb5b997b79a098acce0c189/skills/dashi-ppt/project/scripts/workflow/layout-allocation.mjs#L1-L113)每页最多取 18 个候选，组合出三种不同结构。保留与页内最佳总分相差不超过 16 分的至多 96 组，再做最多三轮逐页替换。目标值为适配分损失乘 150 加上重复惩罚，既看相邻页的版式家族，也看全稿中重复的布局与组合。固定种子解决并列排序。
5. [materializeTemplateProjection](https://github.com/chuspeeism/dashi-ppt-skill/blob/d2b75389ca056a3a8fb5b997b79a098acce0c189/skills/dashi-ppt/project/scripts/workflow/layout-query.mjs#L468-L595)记录选中条目与目标结构。[materializeTemplateVariantProps](https://github.com/chuspeeism/dashi-ppt-skill/blob/d2b75389ca056a3a8fb5b997b79a098acce0c189/skills/dashi-ppt/project/src/variant-materializer.mjs#L7-L37)按 sourceId 重读源值，将其写入标量字段或数组。缺少源条目会报错。

### 真实函数的输出

[layout_probe.mjs](../tools/upstream/layout_probe.mjs)固定 theme01、种子 audit-1、查询上限 50。按 metrics 角色查到 7 条。另一组查询传入正文意图与四项必填数据，分别为等待拣货 28、打包复核 4、等待揽收 12、转运交接 4，单位均为小时。两次查询的条件不同。

| 三次输入使用相同四项数据 | 候选数 | 分到的三个模板编号 |
|---|---:|---|
| 第 1 页 | 26 | 007、072、028 |
| 第 2 页 | 26 | 026、055、048 |
| 第 3 页 | 26 | 064、058、074 |

同种子重跑得到同一分配。第一页三种模板中，四项来源的顺序分别为 0123、3210、1023。把源条目 f0 从 28 改成 37 后重新生成字段，三种结果都只改变该数值及包含它的标签。这个测试覆盖数据一致性，尚未评价实际排版是否合适。

| 合成压力测试中的必填项数 | 2 | 4 | 5 | 6 | 7 | 8 | 10 | 16 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 返回的候选数 | 35 | 26 | 18 | 5 | 2 | 1 | 1 | 0 |

上表重复使用同一组标签和值，为每一项分配不同 ID。7 项时，查询仍得到两条结果，分配器却因凑不齐三种而抛错。另一次固定四项数据，指定 1、2、3、4 个媒体引用，分别得到 8、8、3、2 个候选。媒体仅有路径，测试范围止于槽位匹配。

**对 Demo 的判断**　[query_layouts](../agentic_presentation/tools/layouts.py#L131-L140)仅按角色及语义标签筛选。最有价值的改动是让它回答“必填信息和媒体能否全部放下”，并说明缺少哪些槽位。只要有一种合格布局就可以返回，零候选时指明需要拆页的内容。按交接范围仅研究公开契约，未调用专有导出引擎，未复制 Dashi 代码或模板。

## 3. SlideGen 的模型决策和模板执行在哪里分开

### 论文到计划的调用链

[实际流水线](https://github.com/Y-Research-SBU/SlideGen/blob/f9416e4c99e83dfe368d26bb8c74e02889da8b3a/SlidesAgent/new_pipeline_logtime.py#L171-L245)依次解析原稿、提取图片表格、处理公式、筛选和分配媒体、生成讲稿与页面计划，最后调用 `generate_pptx_from_plan(args, 3)`。以下前三点为源码追踪。

- [parse_raw](https://github.com/Y-Research-SBU/SlideGen/blob/f9416e4c99e83dfe368d26bb8c74e02889da8b3a/SlidesAgent/parse_raw.py#L365-L398)重新调用文档转换器，覆盖入口前一次转换的结果。清理后的 Markdown 不足 500 个字符时，回退分支指定 CUDA 和 float16。随后将文本交给模型生成提纲。
- [gen_image_and_table](https://github.com/Y-Research-SBU/SlideGen/blob/f9416e4c99e83dfe368d26bb8c74e02889da8b3a/SlidesAgent/parse_raw.py#L527-L635)拿 Docling 的页图与出处框，转换坐标原点，按页图宽度与 PDF 点数的比值缩放，裁剪图片。表格保存成 PNG。有标题的图表才进入这里的索引。[前次 PDF 测试](reuse-checks.md)运行了坐标辅助函数，裁图与邻近文字由本地 PDF 工具完成。主流程这里直接使用 Docling BoundingBox，不能把辅助函数通过记成跑通整条解析链。
- [筛选](https://github.com/Y-Research-SBU/SlideGen/blob/f9416e4c99e83dfe368d26bb8c74e02889da8b3a/SlidesAgent/gen_figure_match.py#L274-L367)与[图文匹配](https://github.com/Y-Research-SBU/SlideGen/blob/f9416e4c99e83dfe368d26bb8c74e02889da8b3a/SlidesAgent/gen_figure_match.py#L455-L588)依赖模型。源码先解析并保存模型返回的 figures.json，再对分配后的条目调用 compute_gp。面积权重无法独立完成图文匹配。[generate_slide_plan](https://github.com/Y-Research-SBU/SlideGen/blob/f9416e4c99e83dfe368d26bb8c74e02889da8b3a/SlidesAgent/layout_agent_xin.py#L17-L112)把提纲、图表匹配、公式及筛选结果填入 Jinja 提示词，交给模型选择模板和正文，生成 slide_plan.json。

### 拿到计划后，纯代码能做什么

本机直接导入 SlidesAgent 时会初始化模型相关模块，遇到缺少 camel 的错误。[filler_probe.py](../tools/upstream/filler_probe.py)在临时包中加载两份上游文件和原始第三套模板，扫描到 24 种布局。以下使用手写测试计划，未让模型参与。

| 代码路径 | 测试结果 |
|---|---|
| [pair_T1_to_T19](https://github.com/Y-Research-SBU/SlideGen/blob/f9416e4c99e83dfe368d26bb8c74e02889da8b3a/SlidesAgent/layout_filler.py#L598-L643) | 两张同节纯文字页合并成一张双栏页。跨节或第二页有图片时均不合并。合并后自定义 source_ids 丢失 |
| [insert_visuals_auto](https://github.com/Y-Research-SBU/SlideGen/blob/f9416e4c99e83dfe368d26bb8c74e02889da8b3a/SlidesAgent/layout_filler.py#L148-L168) | 两张不同图片传给只有一个图片槽的 T2_ImageRight。出现警告，zip 循环只写入第一张，回读图片字节与第一张相同 |
| [resolve_visual_paths](https://github.com/Y-Research-SBU/SlideGen/blob/f9416e4c99e83dfe368d26bb8c74e02889da8b3a/SlidesAgent/layout_filler.py#L229-L423) | 元数据 ID 为 3，图注含 Figure 7，计划中 fig-7.png 通过图号索引解析到目标图片 |
| [generate_pptx_from_plan](https://github.com/Y-Research-SBU/SlideGen/blob/f9416e4c99e83dfe368d26bb8c74e02889da8b3a/SlidesAgent/layout_filler.py#L803-L903) | 输入两节三张正文页，合并后原计划写回两张。模板另加封面、目录、两张分节页和尾页，回读 PPTX 共七页 |
| [双栏分支与备注写入](https://github.com/Y-Research-SBU/SlideGen/blob/f9416e4c99e83dfe368d26bb8c74e02889da8b3a/SlidesAgent/layout_filler.py#L895-L959) | 双栏的两段文字保留为可编辑文本。此分支提前 continue，跳过常规备注写入。双栏备注为空，后面的普通页保留 note-C |

**Windows 调整**　原入口查找形如 `<a_b>_raw_content.json` 的文件，Windows 文件名不能包含尖括号。合并与图片槽测试使用原函数。后续图号匹配和整份生成只在临时副本中去掉模型名前缀的尖括号，共 8 处。原仓库和模板未改动。上述结果没有覆盖模型、GPU 解析或完整论文到幻灯片的流程。

**对 Demo 的判断**　把“图注编号对应哪张图”和“这张图能否支撑本页结论”分开。前者可做成可测试的素材检索，后者仍需用户的 AI 判断。填表、插图前应核对容量，合并时保留来源和备注，并另存派生计划。

## 4. 如何复现

在独立的 Python 环境和临时目录中运行。实测为 Windows、Python 3.13、Node 22.19、Chrome、Microsoft YaHei、桌面 PowerPoint。准备下列独立检出目录，与 Agentic-Presentation 并排放置。上游源码、模板和测试输出均无需放入项目。

| 目录 | 仓库与检出提交 |
|---|---|
| PPTAgent | [icip-cas/PPTAgent](https://github.com/icip-cas/PPTAgent/tree/beadb5eca51531f6c6e6a4074fef8aaf4805d092) `beadb5eca51531f6c6e6a4074fef8aaf4805d092` |
| Deep139 | [icip-cas/PPTAgent](https://github.com/icip-cas/PPTAgent/tree/04d36dfc17cabe6dea0040de4a126f2b31f4db93) `04d36dfc17cabe6dea0040de4a126f2b31f4db93` |
| SlideGen | [Y-Research-SBU/SlideGen](https://github.com/Y-Research-SBU/SlideGen/tree/f9416e4c99e83dfe368d26bb8c74e02889da8b3a) `f9416e4c99e83dfe368d26bb8c74e02889da8b3a` |
| Dashi | [chuspeeism/dashi-ppt-skill](https://github.com/chuspeeism/dashi-ppt-skill/tree/d2b75389ca056a3a8fb5b997b79a098acce0c189) `d2b75389ca056a3a8fb5b997b79a098acce0c189` |

下列 PowerShell 命令在本项目根目录运行。脚本会加载外部代码，转换器会在浏览器中打开本地文件。仅用核实过的检出目录和本次生成的 Demo 工作区。实验不读取用户文档，不需要模型密钥。

```powershell
$env:PYTHONUTF8 = '1'
python -m pip install -e ".[dev,render]" PyYAML numpy opencv-python-headless
$skill = (Resolve-Path '../PPTAgent/skills/pptagent').Path
$engine = (Resolve-Path '../Deep139/deeppresenter/html2pptx').Path
npm.cmd ci --prefix $skill --ignore-scripts --no-audit --no-fund
$env:NODE_PATH = (Resolve-Path "$skill/node_modules").Path
$env:DEEPPRESENTER_CHROMIUM = (python -c "from agentic_presentation.tools.workspace import browser_path; print(browser_path())")
$root = Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString())
$run = python -m examples.demo --classic --root $root | ConvertFrom-Json
$demo = Join-Path $root $run.workspace_id
$out = Join-Path $root 'converted'

python tools/upstream/review_probe.py $skill $demo
python tools/upstream/export_probe.py $engine $demo $out
node tools/upstream/slots.cjs $engine $out
python tools/upstream/compare.py $out $demo
node tools/upstream/layout_probe.mjs ../Dashi
python tools/upstream/filler_probe.py ../SlideGen
```

逐项检查退出码。转换实验会在新建的 `$out` 中保存 results.json、HTML、PPTX 和 Office 回读图。用新目录重跑，避免读取旧产物。脚本对指定版本的失败现象也做了断言。变更版本、浏览器或模板后，应复核输出。六个脚本需要外部检出，独立于常规 pytest 和 CI。

**源码来源**　[转换器文件头](https://github.com/icip-cas/PPTAgent/blob/04d36dfc17cabe6dea0040de4a126f2b31f4db93/deeppresenter/html2pptx/html2pptx.js#L1-L4)注明基于 Anthropic Skills 修改，[转换子目录](https://github.com/icip-cas/PPTAgent/blob/04d36dfc17cabe6dea0040de4a126f2b31f4db93/deeppresenter/html2pptx/package.json)标为 ISC，[Skill](https://github.com/icip-cas/PPTAgent/blob/beadb5eca51531f6c6e6a4074fef8aaf4805d092/skills/pptagent/package.json)标为 MIT。[SlideGen](https://github.com/Y-Research-SBU/SlideGen/blob/f9416e4c99e83dfe368d26bb8c74e02889da8b3a/LICENSE)和 [Dashi](https://github.com/chuspeeism/dashi-ppt-skill/blob/d2b75389ca056a3a8fb5b997b79a098acce0c189/LICENSE)分别含 MIT 和 AGPL-3.0 许可文本。这里仅记录所查文件。若以后复制具体模块，还需按文件核对来源、适用许可和保留声明的要求。
