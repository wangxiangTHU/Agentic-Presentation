# Agentic Presentation · AI 原生的演示文稿设计引擎

让 AI 从经过复核的设计中选取可复用的做法，把内容和设计意图编译成可编辑的 PowerPoint，
并在提交改动前检查实际画面。当前支持本地 MCP、命令行和 Windows 桌面应用。

[架构与长期路线图](docs/architecture.md) · [整稿自主设计](docs/deck-direction.md) · [看图改稿与盲选](docs/vision-review.md) · [改稿与案例复用](docs/revision-and-cases.md)

## AutoLayout v15 单页蒸馏

在 Windows 上安装 Python 3.11 或更高版本后，从仓库根目录运行以下命令。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[render,mcp,vision]"
.\Start.cmd
```

使用 `Start.cmd` 打开年度示例，使用 `TemplateLab.cmd` 扫描自己的模板目录。结构预检可以单独运行。对可信文件做实图复评时，需要安装桌面版 PowerPoint 并准备本地视觉模型。

Git 仓库不包含模型权重。从 [CLIP 固定版本](https://huggingface.co/Xenova/clip-vit-base-patch32/tree/6b7c523703ae26e39be4b03774966f8571c7f523) 获取 `tokenizer.json`、`preprocessor_config.json` 和上游 `onnx/` 子目录中的 `vision_model_quantized.onnx`、`text_model_quantized.onnx`。将四个文件放在同一个 `models/clip/` 目录下，或用环境变量 `AUTOLAYOUT_CLIP` 指向已有目录。[加载器](agentic_presentation/tools/local_clip.py) 会核对文件摘要。

详见 [v15 使用指南与实测结果](research/preference15/README.md)。本地知识库和任务输出分别保存在 `design-library/` 和 `runs/`，默认由 Git 忽略。

## 先看同一份内容的两种排法

宿主 AI 把目标、听众和按页组织的材料交给 `design_deck`。引擎按内容选组件、比较构图、
测量文字与图片，再为整套稿选择组合。导出后用 `audit_deck_design` 定位小字、反差不足、
重复构图和标题样式偏移。所有方案都可以用原来的编辑工具调整。

在装有 Python 3.11+、中文字体和 Chrome / Edge 的机器上运行以下命令。
如需 PowerPoint 或 LibreOffice 回读图，请按下方环境说明安装对应软件。

```sh
python -m pip install -e ".[mcp,render,pdf]"
python -m examples.autonomous_deck --root .presentation-workspaces/auto
python -m examples.autonomous_deck --root .presentation-workspaces/baseline --classic
```

两组使用同一份九页模拟提案。比较输出目录中的 `answer.pptx`、`design.json` 和 `audit.json`。
检查 `qa/review-*.png` 中的浏览器与 Office 画面。示例保留草稿状态，不自动批准。

## 让 AI 自己选页、改稿和复评

上一节生成的 `deck-vision-request.json` 可以直接交给 `refine_deck_design`。
AI 先看带页码的全稿缩略图，选出最值得改的页面，逐页带着前后文比较候选，再把修改放回全稿复看。
例如，第 2 页能否回答封面的问题，第 5 页和第 8 页的两个决策点能否相互呼应。
整稿复评可以否决单页胜出的方案。若只想改一页，也可以单独发起评审。

把同一目录里的 `vision-request.json` 交给 `refine_slide_design`，
让视觉模型判断第二页的 24 小时目标能否被一眼看见。宿主可以根据返回的图片逐轮反馈。
在支持图像采样的 MCP 客户端中，显式设置 `auto_sample=true` 可以让宿主自动完成看图、改稿和复选。
默认不请求采样。启用前请确认目标和相关画面可以交给宿主使用的模型。整稿模式包含所有页面。

引擎逐轮检查几何、字形反差和图片裁切。新旧方案随机交换左右位置。平局或判断把握不足时保留上一版。
工具返回候选稿，保存和批准仍是独立操作。[复现流程与离线盲选](docs/vision-review.md)

## 先试一次改数

在装有 Python 3.11+、中文字体和 Chrome / Edge 的机器上，从仓库根目录执行

```sh
python -m pip install -e ".[mcp,render,pdf]"
python -m examples.weekly_revision
```

示例把模拟周报中的华南订单从 60 单改成 100 单，超过华东的 80 单。比较输出中的
`before` 和 `after`，深色标记应移到华南。示例会检查修改是否与重新生成一致，并输出
可编辑草稿。没有 Office 回读或实际审查时，`complete` 保持为 false。

## 设计方式

用户自己的 AI 负责事实、叙事和审美判断。可以委托整稿选版，也可以逐页决定图层、留白、字号、图文比例与重点。
工具负责测量、提出有限调整、渲染、原生导出和复核。一个宿主即可完成全流程。
服务端不保管模型密钥。可选的图像采样由 MCP 客户端负责选择和调用模型。22 种预设版式仍可按需选用。

## 直接从大纲生成

[自动排版工具](docs/automatic.md)接收 Markdown 或 JSON，输入只需内容、图片和可选语义标签。
系统从原图提取统一配色，检索单页组件并真实渲染候选。测量实际字形对比度，必要时调整文字区域的遮罩，
检查裁切、溢出和相邻页面的构图变化，再确定整套组合。桌面、命令行和 MCP 使用同一个 `compose_deck` 接口。

```sh
python -m agentic_presentation.desktop
python -m agentic_presentation.auto ./outline.md
```

## 先检索单页，再应用主题

默认从一页的语义和内容出发。把主题和构图分开管理，不用上传整套 PPTX 或在提示中传入模板截图。
[15 个独立版式与 4 套主题](docs/atomic-layouts.md)支持按标签及槽位检索，并直接输出可编辑画布。

1. `find_atomic_layouts` 接收当前页的 content 和可选 tags。三栏卡片的三个标题各限 10 字，每栏正文限 40 字。超限会返回具体字段。
2. `get_theme_tokens` 返回颜色、字体层级、间距与圆角。选择 tech、stage、consulting、magazine，或传入自定义令牌。
3. `compose_atomic_slide` 按 layout 或匹配结果编译单页。给不同主题传同一份内容即可换肤。使用 16:9 工作区继续预检、保存、渲染和导出。

完成下方环境安装后，执行 `python -m examples.atomic_gallery` 可批量验证 60 个组合。
[单页样例](examples/atomic_examples.py)只用于验证，主题和组件代码都不依赖样例。原有自由画布和预设接口继续可用。

[咨询简报、瑞士海报和中文书页](docs/style-research.md)展示如何分别控制视觉主题与版式。
调用 `get_art_directions` 获取三套独立令牌，把任一令牌对象和可选的 `treatment` 交给
`compose_atomic_slide`。封面、图表、图文、指标和结尾支持新排版，纯中文短标题可以原生竖排。

## 从行业、任务和审美开始

在画第一张草图前调用 `design_library` 和 `recommend_design`。
同为客户提案，软件产品可并列同一输入在不同版本里的操作画面，建筑方案可用同尺度平面图追踪动线。
知识库提供 12 个行业与通用入口、10 类需求、6 类听众、8 种视觉方向和 8 种信息关系。
宿主可指定风格、调整字体和配色，自己选择关键页的构图。

按下节安装依赖后，运行以下两个例子。

```sh
python -m examples.design_matrix industry-matrix.csv
python -m examples.design_atlas
```

矩阵按行业和任务输出 120 组起始建议。12 页样册用同一组订单数据比较八种视觉表达，
再给出经营复盘、科研答辩、制造异常分析和课堂练习四个例子。数据和场景均为模拟。
示例按页检查实际渲染，对第五页故意放在暗处的深色图注尝试重新选色。宿主仍需看过最终图片才能记录审查。
详见[设计方向与渲染评价](docs/design-direction.md)。

## 先跑自由画布 Demo

在仓库根目录使用 Python 3.11 或以上版本，建议先激活虚拟环境。

```sh
python -m pip install -e ".[mcp,render,pdf]"
python -m examples.studio
```

- 默认寻找已安装的 Chrome、Edge 或 Chromium。缺少浏览器时执行
  `python -m playwright install chromium`，也可用 `PRESENTATION_CHROME` 指定可执行文件。
- 示例选择微软雅黑、Noto Sans CJK SC、苹方或文泉驿正黑。Linux 上可安装
  `fonts-noto-cjk`。导出后回读需要 PATH 中的 `soffice` 或 Windows 桌面版 PowerPoint。
- 样例含 10 页虚构的发货试点材料和 6 张 AI 模拟图片。[自由设计稿](examples/art_direction.py)
  只属于这份样例。调用方可以跳过模板检索，直接提交自己的图层。
  工作区内的 preflight.json 记录逐项调整，answer.pptx 保留可编辑对象。
  导出对照图左侧是 HTML，右侧是 Office 实际回读。
- `complete: false` 表示审查尚未完成。示例不生成虚假的审查记录。
  缺少 Office 时仍能生成草稿，但没有回读证据就不能通过交付检查。

## 让自己的 AI 画一页

在工作区内调用 `preflight_canvas`，传入 workspace_id 与 plans 数组。
下面是一条 plan。位置和尺寸单位为英寸，字号为磅。宽屏画布为 13⅓ × 7½ 英寸。

```json
{
  "slide_id": "lead",
  "title": "哪些订单最晚发出？",
  "role": "cover",
  "purpose": "说明本周复盘重点",
  "content": {"scope": "单仓试点 · 第 1 周"},
  "canvas": {
    "background": "#083B39",
    "x_guides": [0.85],
    "layers": [
      {"id":"scope","kind":"text","x":0.87,"y":0.8,"width":7,"height":0.6,"size":20,"color":"#FFB763"},
      {"id":"title","kind":"text","x":0.85,"y":3,"width":11,"height":1.5,"size":54,"grow":true}
    ]
  }
}
```

- 默认只检查。传入 `repair=true` 后，会在允许的范围内提出修正，原稿与已有工作区页面均保持不变。
  阅读 changes、warnings 和 blockers。确认 ready 之后，将返回的 plan 传给 `put_slide`。
  选用画布时省略 layout_id 和 components。不同页面可自由混用两种模式。
- `render_deck` 复用已有画面，其余页共用一个离线浏览器。用 `export_pptx` 回读检查结果。
  `apply_slide_patch` 支持按 ID 替换一个内容值或一个图层，需传当前版本号。改动后复查该页和整稿。
- [完整画布约定、适用范围与三版对照](docs/free-canvas.md)

## 可选的模板选版示例

```sh
python -m examples.warehouse --theme harbor
```

这个 10 页的单仓试点提案自带 6 张 AI 生成的模拟场景图，数据仅用于演示。
可以用 `--assets` 指向同名 JPG 素材目录，或将主题换成 `press`、`signal` 或 `editorial`。
示例只给出内容、图片焦点和页面明暗，10 页均由工具分配版式。与自由画布示例相同，
导出后需要看过逐页对照图再记录审查。查看 [Dashi 主题源码和运行验证](docs/theme-audit.md)。

1. 调用 `get_design_system`，例如传入 `{"theme":"harbor"}`。可直接编辑返回的
   design.tokens，特别是本机已安装的中文字体。将 design 传入建工作区工具。
   `tone="contrast"` 按页互换纸张色和文字色，另用反差强调色。
2. 图文页先放 image 组件。默认 `fit="contain"` 保留完整图片。
   `fit="cover"` 让照片铺满，`focus_x`、`focus_y` 在 0 到 1 之间控制裁切位置，
   相当于 CSS 的 object-position。PowerPoint 保留原图和可修改的裁切参数。
   case 可用一张图配指标和说明。process、case、comparison 等可放两张或三张图，
   按相同顺序追加相同数量的 text 图注。图注是独立文本框。
3. 调用 `allocate_deck_layouts` 前将素材放入工作区 assets。返回的候选
   `image_fit` 按组件列出 cover 的保留面积比例或 contain 的填充比例。
   图片比例来自实际文件，缺失或不可读会阻止整稿就绪。无工作区的
   `query_layouts` 仅检查结构和几何。确定后把 selected 作为 layout_id 传给 put_slide。
4. statement 的大数字使用 metric 加可选 text，comparison 或 timeline 可交替传
   两到三组 metric、text。模板模式每页最多六个组件，标题单列。自由画布允许 80 个图层。

## 用同样的输入比较排版

```sh
python -m examples.demo --classic
python -m examples.demo
python -m examples.demo --repeat-chart
```

前两次沿用同一组内容，依次输出原始固定版式与整稿选版结果。第三次把同一组四项数据
连续使用三次，观察逐页首选与全稿安排的区别。每次创建独立工作区，结果保存在
工作区的 `answer.pptx`。Office 回读后的逐页画面保存在 `qa/office-N.png`。

在 Windows 的微软雅黑、Chrome 和 PowerPoint 环境下，默认示例三页分别有 2、3、3
个可用候选，依次选中深色封面、纵向柱图、左侧标题配右侧行动清单。
重复图表用例中，三页的单页首选都是纵向柱图，整稿依次采用横条末端标值、
纵向柱图和标签上置横条图。切换字体或画幅后，候选集可能变化。

| 工具 | 输入与行为 |
|---|---|
| `preflight_canvas` | 无写入地检查自由画布，返回可选修正、阻塞项、行数和保留画面比例 |
| `query_layouts` | 不传 plan 时列出原有角色契约。传入 plan、aspect、design 时额外返回 ranking，含候选版式、评分、容量、绑定及淘汰原因 |
| `allocate_deck_layouts` | 提供 workspace_id 与按页序排列的 plans。可指定 seed 和 measure_text。按工作区的实际主题和画幅筛选，返回每页 selected 和整稿 blockers |
| `put_slide` | 把 selected 写入原 plan 的 layout_id 再提交。存储时重新检查容量和绑定，无画布且未指定 layout_id 时沿用固定版式 |
| `apply_slide_patch` | 按原组件 ID 修改内容并沿用已选版式。若内容超出容量，先重新查询，再带当前版本换版 |

22 种预设版式覆盖开场、列表、分栏、网格、条形图、柱形图和图文页。筛选时检查组件类型、
必填数量、文字长度、可用宽高和图片槽。所有内容必须能按原 ID 写入。用
`measure_text=true` 可让 Chromium 逐个检查候选版式是否溢出，示例已开启。
评分考虑角色与换行，整稿分配最多保留 48 条候选序列，并降低临近页面重复排法的得分。
同一输入、环境和种子可复现。仅有一个可用版式也能选用。指定 layout_id 即锁定该页。
如果没有合适的版式，返回 `ready=false` 及原因，保留原稿，交由宿主决定是否拆页。

算法根据 [Dashi 公开契约的隔离实验](docs/source-audit.md)独立实现。
不依赖其源码、模板和导出程序。候选评分用于排序，不代表视觉质量已经通过审查。
换版、改字和导出后的实际效果仍需检查。

## 接入本地 MCP

将下列命令和参数填入宿主的 stdio 配置。可执行文件应指向安装依赖的 Python。
把示例中的目录替换为本机绝对路径，并为每个用户单独设置私有工作区。

```json
{
  "mcpServers": {
    "agentic-presentation": {
      "command": "/absolute/path/to/python",
      "args": ["-m", "agentic_presentation", "--root", "/absolute/path/to/tasks", "serve"]
    }
  }
}
```

使用 [宿主操作指引](skills/agentic-presentation/SKILL.md) 查看内容绑定、布局查询、
修改和审查流程。工具只返回当前请求相关的信息。MCP 回传结构化 JSON 和 PNG。
CLI 与 MCP 使用相同的 Pydantic 输入输出协议，CLI 只返回本地图片路径。

## 命令行

```sh
python -m agentic_presentation tools
python -m agentic_presentation call get_capabilities '{}'
python -m agentic_presentation call create_presentation_workspace '{"slide_count":1,"language":"zh-CN"}'
```

省略最后的参数可从标准输入读取 UTF-8 JSON。用 `--root` 时需放在 `call` 或
`serve` 前面。默认目录为当前路径下的 `.presentation-workspaces`。
只使用 CLI 时可以省去安装选项中的 `mcp`。

## 测试

```sh
python -m pip install -e ".[dev,render]"
python -m pytest -ra
ruff check .
```

CI 安装 Chrome、LibreOffice 和中文字体，并运行中文示例。
Python 和 JavaScript 的 MCP 用例检查同一份输入的协议行为。
用例中的审查结果仅用于验证状态转换，不能证明任何模型的视觉质量。

[实现边界](docs/implementation-boundaries.md) · [上游隔离验证](docs/reuse-checks.md) · [三个项目的源码与复现实验](docs/source-audit.md)
