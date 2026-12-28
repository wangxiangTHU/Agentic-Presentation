# Agentic Presentation 自动排版

## 在这台 Windows 电脑上直接使用

双击解压目录中的 `Start.cmd`。本次工作区里的版本可以直接使用已经配置好的本机环境。程序默认加载年度底稿。改左侧大纲，或打开自己的 Markdown、TXT、结构化 JSON，选择图片所在目录，点「自动排版并生成」。右侧可以逐页查看结果和选版依据，满意后点「另存为 PPTX」。处理时长取决于图片和候选数量。程序只使用本地文件，无需登录或模型密钥。

大纲和配图放在同一目录。桌面版的 Markdown 默认使用中性黑白，导入 JSON 时可沿用大纲中的主题。你也可以选择预设主题、跟随正文配图取色，或点「选主色」指定颜色。为了保证文字可读，过浅或过深的自选色可能调整明度，实际颜色记在 selection.json 中。点击「清除」取消自定义色。

## 一份数据做年终总结和年初规划

打开 `samples/annual.txt` 或在左侧编辑示例。左侧「场景」的第二个下拉框选择「年终总结」或「年初规划」，点击「自动排版并生成」。切换这个下拉框会保留刚才修改的底稿。每次生成的文件存到独立目录。重新从「示例」菜单加载会恢复样例文字。下拉框内的用途优先于底稿的用途。需要保留底稿时，建议先复制 TXT 文件再用文本编辑器编辑。

全年预算、完成额与下一年目标各填四个季度。分项行从左到右填写名称、上年实际、本年预算、本年实际和来年目标。三组总量分别核对，季度合计和各分项合计不同会阻止导出。不用填千分位，不能把满意度、毛利率、去重人数等不可加总指标按季相加。正文中的原因、项目成果和风险说明由你提供。程序仅核算结构化数字，不会根据数字编造业务解释，也不会自动改写自由文字中的金额。请将样例团队、模拟数据说明和所有正文替换成自己的内容。

目前支持 2 至 5 个业务分项，规划支持 2 至 5 个项目，填写 Q1 到 Q4 的起止季度。可整体省略预警或首季行动等选填模块。超出字数时按工具提示压缩。输入已按页组织好的 Markdown 或 JSON 也能单独使用各版式。两套默认配色仅作示范，主色可重新选择。参见[小红书 11 个账号的阅读记录](annual-notes.md)。

命令行可分别运行

```powershell
python -m agentic_presentation.auto samples/annual.txt --annual-mode annual_review
python -m agentic_presentation.auto samples/annual.txt --annual-mode annual_plan
```

## 让同一个生成器处理不同场景

点「示例 ▾」选择渠道经营复盘、实验答辩、工程交付验收或新品摄影提案。这四份大纲使用模拟数据，每份六页。也可以打开自己的大纲，选「场景」里的行业与用途。两个下拉框只覆盖本次生成的场景，打开新大纲时会恢复「沿用」。配色和表达方向独立。JSON 大纲可加 `"industry": "research", "occasion": "defense"`。不填写时仍按内容查找可用的版式。

| 示例 | 适用信息 | 候选排法 |
| --- | --- | --- |
| 经营复盘 | 同一指标有预算和实际两列 | 保留原数，共用零线比较有符号差额 |
| 科研答辩 | 样本数、上下四分位与中位数齐全 | 点和线共用标尺，证据范围与未验证项分开 |
| 交付验收 | 阻断条件、责任组、实测和状态 | 先按条件查处置方式，再看指定的核对行 |
| 品牌提案 | 产品照片、渠道、画面任务和交付格式 | 根据原图比例留出文字栏，另页逐行对照渠道需求 |

候选先检查输入字段，行业与用途为适合的选项增加权重。预算表若有多个指标，需要在标题指明一个指标。数值含混、分位数顺序有误或样本量不完整时保留普通表格。表格行由 `highlight_row` 指定，从 1 开始。行业选择不会替你认定哪行异常。点「看排版思路」可先看建议，生成后用「换版式」查看通过测量的其他选项。

脚本和 MCP 的 `compose_deck`、`get_composition_advice` 都接受上述可选字段。行业键可选 `research health manufacturing logistics software finance public education retail energy built culture general`，用途键可选 `annual_review annual_plan decision review defense fundraising pitch launch training incident policy story`。这些是知识库分类，前后对照覆盖表中四组，年度底稿另有两种用途。

## 正文设计决策

输入大纲后点「看排版思路」查看推荐方式。工具会依据构成、可加总、目标、问句、动作和字数检索 13 条正文规则。原有版式也会参与渲染。使用「换版式」可选择不同的图表和构图。查看[源码复用、条件与前后对照用法](agentic_presentation/vendor/DECISIONS.md)。

## 三版同看

点击顶部「三版同看」，工具会使用当前大纲和图片依次生成咨询简报、艺术刊物和发布会三份 PPTX。每个版本独立保存，首次运行可能需要几分钟。用右侧按钮切换版本时页码不变，点「对照页」可逐页对比三套实测结果。点「换版式」只改当前版本中的一页，点「另存为 PPTX」保存当前版本。

在对照页点图可放大，用左右键切换同一页的版本。图下显示设计理由与实测指标。边缘密度表示局部画面细节多少，不是美观分数。建立对照前会校验大纲、图片内容、导出文件与回读图，避免拿到过期截图。没有 Office 时使用浏览器预览并单独标明。

三版同看会覆盖单个参考构图和表达方向。默认分别使用商务、杂志和深色主题，保留用户指定的主色。在配色栏选定主题，三版就使用同一主题。需要只生成一套时，可在「表达」选择咨询简报、艺术刊物或发布会，再点击「自动排版并生成」。构图与配色独立。

默认样例为 samples/open-night.md，时间和客流是模拟数据，配图为 AI 场景。以下三种写法分别用于可加总分项、普通双系列和构成关系。请把不同图表放在不同页。

```md
# 排队少三分钟，核票少一分钟
拆解 当前 | 目标 | 分钟
- 排队 | 7 | 4
- 核票 | 3 | 2
- 过闸 | 2 | 2

# 两期满意度对照
双图 试行前 | 试行后 | %
- 午间 | 82 | 84
- 夜场 | 79 | 85

# 夜场客流分布
开馆第一小时是入场高峰。
构成 分时段入馆人数 | 人
- 18–19时 | 310
- 19–20时 | 120
- 20–21时 | 70
```

仅在互斥且可加总的情况下使用「拆解」和「构成」。工具不会推断某项百分比是否能与其他项相加。

```powershell
python -m agentic_presentation.auto samples/open-night.md --compare --root runs
python -m agentic_presentation.auto samples/open-night.md --compare --theme consulting --accent "#006555" --root runs
python -m agentic_presentation.auto samples/open-night.md --direction journal --theme magazine --root runs
```

[查看本轮四个项目的源码拆解、版本和适用边界](agentic_presentation/vendor/RESEARCH.md)。

## 比较同一页的不同排法

「表达」和「配色」可分别设置。智能选择会根据图片宽高比、文字长度、步骤顺序与数值特征建议方案。摄影画册偏向大图和跨栏版式，图形叙事偏向节点与章节图形，简洁汇报保留内置简报和常规排法。指定某个参考构图会提高它的选择优先级。

生成后点「换版式」，直接看当前页通过检查的浏览器缩略图。点击喜欢的方案，只重选这一页，保留其他各页，重新导出一份 PPTX 并回读。若要把改过的大纲或配色应用到整份文件，请重新点击「自动排版并生成」。换版式使用上次生成时保存的内容。

「学术示例」的第 8 页可以直接比较阶梯、折线、横排、逐行等流程排法。图片和数字为模拟示例。详细的[组件来源与源码对应表](agentic_presentation/vendor/SOURCES.md)包含实际使用的上游文件、限制与许可。

## 从内容开始

点击「看排版思路」，先查看每一页适合的表达方式。以「学术示例」为例，分时客流适合共用零基线的竖柱，等候时间和试验场次要分开处理。有先后关系的步骤根据文字长度选择横排或纵排。正文按共同标题基线和层级评分，同一份大纲中的章节过渡页尽量共用构图。修改大纲或切换目录后，可以重新查看思路。

构图选项默认「按页面内容选择」。选择特定参考时，工具会把参考的构图加入候选，仍会检查文字和版面。颜色、字体不随参考切换。

「导入参考图」支持批量选择，内容相同的图片自动去重。对未收录的构图，程序比较归一化的明暗空间分布，界面标为「近似」。该方法无法理解原图的文字语义。参考图只用于分析，记录保存在 runs/library.json。首批样本的构图、图解与章节导航经过人工标注，代码将这些观察整理成可复用的建议。引入新图不会自动训练模型或新增组件。

可在 Markdown 标题下方单独写一行「章节 01」，将这一页作为章节过渡。章节照片可选。

## 独立指定构图与颜色

`get_composition_advice` 直接根据原子版式和内容给出结构建议、备选表达、参考来源和应避免的排法。它不依赖配色、工作区或渲染环境。`get_reference_styles` 仅在显式传入 `include_sample_colors=true` 时附上原参考的近似色。`compose_deck` 接受独立的 `style`、`direction`、`theme` 和 `accent`。命令行和 API 的 auto 主题只参考演示稿自身的配图。

```powershell
python -m agentic_presentation.auto samples/academy.md --theme ink --accent "#006B64" --root runs
python -m agentic_presentation.auto samples/warehouse.json --direction auto --theme ink --accent "#115893" --root runs
python -m agentic_presentation.references incoming --batch 02 --out runs/library.json
python -m agentic_presentation.auto samples/academy.md --reference incoming/example.jpg --theme consulting --root runs
python -m agentic_presentation.atlas samples/academy.md --pages 1 3 4 8 --theme ink --root proofs
```

## 一份能直接用的简短大纲

```md
# 配送时效复盘
过去四周的试点结果，数据为模拟值。

# 订单在哪个环节停留最久
最大的改进空间在拣货前。
图表 每单平均耗时 | 小时
- 等待拣货 | 20
- 打包复核 | 8
- 转运交接 | 4
@ 模拟数据

# 下周调整
1. 提前派单 | 每两小时发一次任务。
2. 现场复核 | 拣货完成后检查数量。
3. 记录耗时 | 按班次核对。

# 复盘时间
下周五由仓库主管汇总试行数据。
```

每个一级或二级标题开始一页。这是简化的大纲语法，不会执行网页、脚本或远程链接。可按下表逐行填写。

| 内容 | 写法 |
| --- | --- |
| 标题 | `# 标题` |
| 正文 | 直接写在标题下，多行会合成一个段落 |
| 眉题 | `> 项目名称` |
| 配图 | `![](本地图片.jpg)` |
| 来源说明 | `@ 数据来源` |
| 目录 | 每行一条 `- 章节名称` |
| 并列观点 | 每行一条 `- 观点 \| 说明` |
| 操作步骤 | 每行一条 `1. 步骤 \| 说明` |
| 指标 | 每行一条 `- 标题（单位） \| 数字 \| 口径` |
| 图表 | 先写 `图表 图名 \| 单位`，下面每行一条 `- 类别 \| 数值` |

建议封面写标题和一句副标题，标题不超过 18 字。图文页配一张图片，正文最多 65 字。三栏各用 10 字以内标题和 40 字以内正文。图表支持 2 至 5 项，标签最多 6 字。指标页最多 3 个读数。过长或不匹配时工具会报错，不会静默删掉数字。矩阵、双图、表格等较复杂的结构可以用 JSON，参见 samples/warehouse.json。跨系统缺少相同字体会影响断行。

## 自动选版做什么

1. 根据内容形状、页面位置和可选语义标签，在 15 个单页组件中匹配。含义有歧义时允许调用方补充 tags。输入不需要坐标、色值和版式编号。
2. 按用户选择生成整套主题。只有启用跟随正文配图取色才统计照片颜色。
3. 在本地 Chromium 中渲染候选。预检溢出、重叠和裁切，测量实际字形位置的背景对比度。图上文字过淡时提高局部遮罩强度并重测。文字、照片、图表标记和遮罩在 PPTX 内分别可编辑。
4. 实测标题行数、文字面积、过密间距和字号层级，结合各页的内容关系与相邻页面的重复代价，选择整套排法。连续数据页优先保持稳定。评分属于可解释的工程规则，不代表人的美感偏好或付费意愿。
5. 生成 PPTX 后优先显示本机 Office 回读图。没有可用 Office 时显示浏览器预览，仍需人工复核。图表采用独立可编辑形状，修改数据后请重新生成。

本工具保留已经整理好的文案和页序，不代写报告。它不依赖模型做排版，也不识别图片中人物的含义。有明确裁切要求时，可通过 JSON 中的 subject 提供需保留的归一化边界。示例图片为 AI 生成场景，业务数值为模拟值。

## 复现和接入

每次运行生成独立目录。input.json 是输入，selection.json 记录主题、各页候选、未通过原因、重试次数、选中方案及坐标，qa 目录存放浏览器和 Office 回读图，answer.pptx 是导出文件。工具不会代替用户签署审阅通过。

如移动到另一台机器，使用 Python 3.11 或以上版本，安装 Tk、本地 Chrome 或 Edge。PowerPoint 或 LibreOffice 用于导出后回读。在本目录执行以下命令完成依赖安装，安装需要联网。运行时使用本机环境和本地浏览器。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[render,mcp]"
.\.venv\Scripts\python.exe -m agentic_presentation.desktop
```

在已经激活的项目环境下也可直接运行以下命令。

```sh
python -m agentic_presentation.auto samples/night.md
python -m agentic_presentation.auto samples/warehouse.json
python -m agentic_presentation --root ./jobs serve
```

MCP 宿主先创建 16:9 工作区并备好 assets，再调用 `compose_deck`，传入 workspace_id 和 pages。每项至少有 content，可带 tags、source_note、subject 和证据字段。返回的 pages 中包含已选 plan 和试排记录。如需取得合格候选的可编辑计划及预览图，另传 keep_candidates=true。默认关闭以控制返回体大小。这个接口不覆盖已有页面。要交付时逐页调用 put_slide，接着调用 render_deck 和 export_pptx。宿主侧超时需覆盖多次真实渲染。桌面版和命令行已串联上述步骤。
