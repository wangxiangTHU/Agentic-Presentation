# 设计方向与渲染评价

先确认要影响哪项决定，读者需要什么证据，再决定视觉风格。这里的行业经验是初版编辑建议，仍需用用户材料核对。所有样例均使用虚构数据。

## 画草图前调用

`design_library` 接收空对象或关键词，例如 `{"keyword":"拣货"}`。调用 `recommend_design` 时使用库中的键或完整中文名称。没有对应行业可选 general。

```json
{
  "industry": "manufacturing",
  "purpose": "incident",
  "audience": "frontline",
  "relationship": "change",
  "medium": "screen",
  "image_count": 0,
  "evidence_complete": true
}
```

1. 读 question、goal、evidence 和 key_page。制造异常分析可以核对同一班次的计划与交付，确认停机和返工有无重复计算。
2. 根据 storyline 安排行文。检查 figure.requires 与实际材料是否相符。evidence_complete 由宿主提供，省略时返回核验提醒，填 false 时 figure_action 给出替代表达。工具无法从这一个字段判断数据可信度。
3. 比较 options 中的三个方向及理由。visual 提供构图、字体、照片与误区建议。用户指定 style 时优先采用。medium 可选 screen、handout、stage。没有图片时设置 image_count 为 0。
4. 将 design.tokens.font_family 换成本机安装的字体，把 design 传给 create_presentation_workspace。自由画布上的 text 可以逐框指定 font_family。画布的实际构图、内容及字体大小由宿主决定。
5. 审阅时使用 review 和 cautions。原始照片、图表或引用需由宿主注明来源。先确认内容和视觉意图，再查看像素测量结果。

[行业与需求](../agentic_presentation/tools/guidebook.py)提供证据和叙事顺序。
[关键页示例](../agentic_presentation/tools/scenarios.py)按选方案、解释结果、展示体验、指导操作四组编写，每行业四条，共 48 条。
[排序逻辑](../agentic_presentation/tools/direction.py)叠加行业场景、需求、听众、信息关系、媒介和图片条件的偏好。
权重是编辑假设，候选次序不代表用户满意度。可用同一需求替换听众或媒介进行比较。

## 图形与数据

bar 按同页最大值缩放。比较比例时，先核对分母并标出百分比单位。流程可用连续文字和图片表达。
趋势线、区间图与机制图目前提供选图条件和缺失数据处理建议，原图需由宿主提供。

bridge 通过一个画布框绑定起点与增减项，生成可编辑的 PowerPoint 文本框与形状。
运行时计算终点和统一比例，零变动只有文字与连接线。没有内嵌电子表格。下列片段可与独立的 title 文本框一起使用。

```json
{
  "slide_id": "shift",
  "role": "chart",
  "title": "本班少交付 60 件",
  "purpose": "示例数据，核查停机影响",
  "canvas": {
    "layers": [
      {"kind":"text","id":"title","x":0.7,"y":0.6,"width":11.9,"height":1,"size":32},
      {"kind":"bridge","id":"change","x":0.5,"y":2,"width":12.3,"height":4,"size":17}
    ]
  },
  "content": {
    "change": {
      "start_label":"计划交付","start":800,"end_label":"实际交付","unit":" 件",
      "expected_end":740,
      "steps":[{"label":"停机影响","delta":-90},{"label":"返工占用","delta":-30},{"label":"加班补产","delta":60}]
    }
  }
}
```

仅接受 1 到 6 个整数变动项，余额非负且至少一处为正。需要小数时可换算为更小的整数单位。
有独立终值时传入 expected_end 校验。请使用同一单位，保留时间范围、预算和实绩的区别。若只知道两个端点，请直接比较端点。

## 用实际画面校正

先执行 preflight_canvas、put_slide 和 render_slide。将 workspace_id、position、evidence_ids 中该页的值作为 evidence_id 传给 analyze_render。可选 opening_style 对照插图开场页的建议面积范围。此项允许偏离，数据页无需套用。

- 工具检查当前版本和文件散列，重新渲染并与已保存的预览比较。独立浏览器进程可能有边缘取整误差，每通道最多允许差 2，差异通道数总和最多为总像素数的千分之一。
- 黑字与白字截图之差定位字形。取字形覆盖率至少一半的位置，在隐藏文字的截图中采集背景亮度。每个文本框最多约 4096 个点。p10 为文字色与这些背景之间对比度的第 10 百分位。18 磅以上或至少 14 磅粗体用 3，其余用 4.5 作为提示线。该方法仍可能漏掉个别难读笔画。
- repair 默认关闭。打开后只为未锁定的画布文本框尝试主题前景、背景、强调色、白色和黑色。没有合适颜色时提醒人工调整。候选稿会重绘并复测，结果包含原图和候选图，原始页面及审查状态保持不变。
- 选用候选时，调用 put_slide 并传入 plan 和 expected_revision，再次渲染、审阅。最终应比对 Office 回读，字号层级、信息是否清楚、裁切是否恰当和审美取舍仍由宿主判断。

## 复现

运行 `python -m examples.design_matrix industry-matrix.csv` 导出 120 个组合。每类任务使用一组公开的[默认情境](../examples/design_matrix.py)，可按实际需求改写。

运行 `python -m examples.design_atlas` 生成 [12 页样例](../examples/design_atlas.py)。前八页固定任务和事实，显式切换风格。后四页按行业和任务读取首选方向。每页的构图由示例作者编写。工作区保存 direction-N.json、visual-N.json、预览与回读。第 5 页使用刻意设计的低对比图注验证颜色修复。示例不会自行签署审查结果。
