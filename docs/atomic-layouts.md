# 单页资产与主题

输入是一页有语义的内容。四套主题与十五个组件独立存放。生成时先选合适的组件，再传主题。示例和回读图只用于测试，不参与选版。

## 从一页内容开始

1. 根据听众要判断的问题，确定这一页要表达并列、先后、比较、结论还是证据。可用 recommend_design 查询行业建议。
2. 调用 find_atomic_layouts。可只传 tags 或 group 查看候选和槽位，再传一次 content 过滤不适配的组件。检索不接收主题，也不需要工作区。默认最多返回五个结果。
3. 选择一个主题键，或者用 get_theme_tokens 取出对应值，修改颜色、字体、字号、边距、间隔或圆角。建议全稿保持同一套主题。
4. 调用 compose_atomic_slide。它返回普通 PagePlan，传给 16:9 工作区的 preflight_canvas、put_slide、render_deck、export_pptx。保留原始调用参数，换主题时仅替换 theme 重新编译。已入库页面覆盖时需要 expected_revision。
5. 检查裁切、断行、图表、局部反差和 Office 回读。组件完成后允许自由编辑画布。若要继续执行槽位约束，应修改原始 content 并重新编译。直接编辑成品画布或 PowerPoint 不会反向改动原始数据。

### 三个并列观点

下面的 JSON 可以直接传入 compose_atomic_slide。检索时只取 tags 和 content 两个字段。

```json
{
  "slide_id":"priorities",
  "purpose":"说明三个不同环节的变化",
  "theme":"tech",
  "tags":["并列"],
  "content":{
    "title":"试点调整三个交接环节",
    "items":[
      {"heading":"派单","body":"按两小时的间隔拆分批次。"},
      {"heading":"复核","body":"打包前核对商品与数量。"},
      {"heading":"揽收","body":"提前确认车辆和交接时间。"}
    ]
  }
}
```

把 tags 改为 ["流程"] 会采用横向步骤。若两种关系都成立而意图未明确，编译会要求指定标签或 layout。显式传入 layout 时以它为准，仍校验内容。完整名称、键或场景标签可用于检索，多个标签按命中数排序。每个候选至少命中一个给定标签。

给 find_atomic_layouts 传入 layout 和 content 可以检查指定组件。超出字数时返回 rejected 下的 path、actual、limit 和 reason。items[1].heading 指第二张卡片的标题。按 Unicode 码点计数，空格、数字和标点均计入，不允许显式换行和制表符。不得静默丢弃多余字段或裁去原文。缩短文案或拆页后重试。

## 四组组件

全部组件都要求 title。问号表示可选。上限是输入约束，最终仍应实测不同字体与语言的实际宽度。

|类别|键|槽位与限制|
|---|---|---|
|结构|cover|标题 18 字，副标题 34 字，kicker 20 字可选，照片可选|
|结构|agenda|标题 10 字，2 至 5 个章节标题，每个 16 字|
|结构|divider|标题 16 字，number 3 字，副标题 32 字可选|
|结构|closing|标题 20 字，副标题 36 字，横幅照片可选|
|观点图文|quote|标题 32 字，副标题或来源 36 字可选|
|观点图文|split|标题 18 字，副标题 65 字，kicker 18 字可选，照片一张|
|观点图文|cards|标题 24 字，3 组 heading 10 字、body 40 字|
|观点图文|focus|标题 22 字，副标题 22 字，3 组 heading 12 字、body 30 字|
|逻辑|compare|标题 24 字，2 组 heading 12 字、body 54 字|
|逻辑|steps|标题 24 字，3 至 4 组 heading 9 字、body 28 字|
|逻辑|matrix|标题 23 字，axes.columns 两个 8 字列名，axes.rows 两个 6 字行名，4 组 heading 12 字、body 18 字，逐行从左到右|
|数据|kpi|标题 24 字，1 至 3 组 heading 10 字、value 9 字、body 22 字|
|数据|chart|标题 23 字，1 组图形，副标题 48 字解释数据|
|数据|dual|标题 23 字，2 组图形，类别与顺序一致，全页共用标尺|
|数据|table|标题 23 字，3 至 5 列，2 至 6 行数据，列名 8 字，单元格 9 字，highlight_row 为从 1 开始的数据行号|

- 图片文件名引用工作区 assets 中的 PNG 或 JPEG。照片按框裁切，宿主可在编译请求的 placement 中设置 fit、focus_x 和 focus_y，也可在返回的画布上修改焦点。带坐标的图表原图应另用 contain。
- chart 和 dual 使用 unit（6 字内）、charts 数组。每项含 heading（14 字内）与 points。每组 2 至 5 个点，label 不超过 6 字，value 为非负数，显示不超过 6 个字符，至少一个值为正。对比前需由宿主确认单位和口径。条形及表格使用可编辑形状和文本框，不绑定工作簿。
- 结构、观点图文、逻辑和数据的 group 值依次为 structure、story、logic、data。完整约束以 find_atomic_layouts 返回的 slots 为准。若要一次列出全部，可传 {"limit":15}。

条形的 fill 现在保存 series_peak 规则，修改数据后按每组最大值重新计算强调色。
并列最大值都强调，条长依然使用整页共用标尺。字符串颜色保持固定。
已有的固定颜色页面若要启用动态高亮，请从原始输入重新编译。参见[改稿与案例复用](revision-and-cases.md)。

## 主题只控制外观

|键|方向|处理方式|
|---|---|---|
|tech|浅色科技|冷白底、蓝色强调，浅蓝衬底和小圆角|
|stage|深色发布会|深色底、薄荷绿强调，较大字号与圆角|
|consulting|咨询商务|白底、深蓝和青灰，紧凑间距与直角|
|magazine|杂志极简|暖纸色、陶红强调、衬线标题、宽留白与直角|

字号单位为磅，边距、间隔、圆角单位为英寸。字体按渲染主机安装情况选择。Windows 可用微软雅黑和宋体，Linux 建议安装 Noto Sans CJK SC 与 Noto Serif CJK SC。新增字体后重启长驻服务。使用自定义主题时传完整令牌对象，未安装字体在验证环节报告。

## 实现与验证

- [主题](../agentic_presentation/tools/atomic_themes.py)、[槽位和检索](../agentic_presentation/tools/atomic_catalog.py)、[组件函数](../agentic_presentation/tools/atomic.py)各自独立。新增组件需要注册约束、同名构图函数、单页样例和边界测试。
- [独立输入](../examples/atomic_examples.py)仅包含场景标签和模拟内容。数据不代表真实运营表现。照片来自项目原有的模拟素材。
- 运行 python -m examples.atomic_gallery 创建四个临时校验工作区，每个工作区将 15 个单页批量交给 Office。可传 --theme tech 只校验一套主题。批量文件不作为资产或检索输入。测试代码不签署视觉审查。
- 运行 python -m pytest tests/test_atomic.py 核对 60 种组合、超长字段、重复类别、歧义、圆角与自定义主题。用户覆盖率和主观质量还需要真实场景评测。
