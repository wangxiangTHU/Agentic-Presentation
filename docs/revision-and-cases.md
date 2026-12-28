# 改稿与案例复用

## 从改数开始

执行 `python -m examples.weekly_revision`。示例使用模拟数据，依次生成原稿、提出修改、
比较重新编译结果、写入新版本、渲染并导出。支持本地浏览器，缺少 Office 时保留草稿。
请打开输出的 before、after 和 comparisons 核对效果。示例不会代签任何审查。

### 保留设计意图

新建的 chart 和 dual 组件把条形颜色规则写入画布。自由画布也能为 bar 设置以下 fill 值。

```json
{"kind":"series_peak","peak":"accent","other":"muted"}
```

同页条形使用统一刻度。每个 series 内并列最大值同时高亮，未指定 series 的条形属于同组。
零值保留文字，省略没有面积的条形，整页全零会报告错误。固定颜色字符串继续按指定颜色显示。
旧稿没有保存高亮意图，沿用固定色。要启用规则，请用原始内容重新调用 compose_atomic_slide，
或显式修改对应图层。请勿根据旧颜色猜测原作者的含义。

### 先看修改影响，再决定是否保存

通过 inspect_slide 取得当前 revision。向 propose_slide_revision 传递 workspace_id、
position、expected_revision 和 edits。下面的 edits 同时更新标题和一个完整的数值对象。

```json
{
  "edits": {
    "title": "华南本周新增订单最多",
    "bar0_1": {"label": "华南", "value": 100}
  },
  "repair": true
}
```

1. edits 使用元素 ID，允许空对象。工具先在副本上合并全部改动，然后校验最终绑定。
   如果只修改一个已知值，也可用 apply_slide_patch 直接保存。两者都要求当前版本。
2. repair 默认为 false。开启后，画布会尝试一次对齐、图像焦点和允许范围内的文字调整，
   再按实际字形测量对比度，最多一次调整颜色并重新测量。自动调整跳过锁定图层。
   预设页支持内容替换和实测，自动修改图层仅适用于画布。
3. changed_elements 列出受影响的实际对象和字段，包含其他条形被动变化的宽度与颜色。
   adjustments 给出几何修正前后的数值，recolored 列出自动改色的文字。
   weak_before 和 weak_after 分别记录候选改色前后的低对比度或取样不足项。
4. 检查 warnings、blockers 和候选 PNG。measure_text=false 只作估计，ready 始终为 false。
   ready 仅表示候选通过本轮机器检查。请核对数据、单位、结论、素材与裁切。
   修改数据不会替你改写标题。双图须自行维持类别顺序，若要重新执行组件槽位约束，请重新编译。
5. 接受后，将返回的 plan、expected_revision 和原 workspace_id、position 传给 put_slide。
   如果版本已变化，重新读取并提出修改。拒绝时无需撤销，原稿未变。
   候选图写入 qa/proposal-*.png，不覆盖正式预览，也没有审查效力。
6. 再次 render_deck，复查变更页，重新 export_pptx 并对照 Office 回读。
   看过实际画面后调用 record_review。以 validate_deck 的 complete 为交付依据。

## 从已通过的演示稿中复用设计

只有明确同意复用的单用户根目录才适合此功能。新任务可以直接使用 find_atomic_layouts，
没有历史案例时也能完成设计。案例功能仅保存形式选择，不能替代事实核验。

使用 design_library 的标准键或中文名称填写 context。示例中的四项加上 medium 必须与
收录时一致。industry 默认 general，medium 默认 screen。

```json
{
  "context": {
    "industry": "logistics",
    "purpose": "review",
    "audience": "leaders",
    "relationship": "ranking",
    "medium": "screen"
  },
  "tags": ["条形图"],
  "content": {
    "title": "本周新增订单",
    "charts": [{"heading": "区域比较", "points": [
      {"label": "华东", "value": 80}, {"label": "华南", "value": 100}
    ]}],
    "unit": "单",
    "subtitle": "华南比华东多 20 单。"
  }
}
```

- **查询**。将上面的对象传给 find_design_cases，可指定 theme。结果按支持该组合的独立工作区数降序，
  同一演示稿的重复页只计一次。空结果表示当前没有符合条件的记录。skipped_workspaces 表示忙碌或无法读取的工作区数。
- **收录**。获得明确授权后，向 remember_design_case 提交 workspace_id、position、context、
  validate_deck 返回的 deck_evidence，以及原始 compose_atomic_slide 请求作为 source。
  工具要求 complete=true、整稿证据一致、内置命名主题，以及重新编译结果与实际页面完全相符。
  手工排版或自动修复后如无法精确重建，拒绝收录。每个页位保留一项，重复收录覆盖该页旧记录。
- **撤回**。向 forget_design_case 提交 workspace_id 和 position 即可，原稿与审查记录保留。
  旧记录失效后也可撤回。再导出会生成新的证据，需重新复核和收录。

各工作区的 design-cases.json 只保存标准分类、页位、版式、构图、主题、结构版本和证据指纹。
旧记录缺少 `treatment` 时按 `classic` 读取。检索会排除需要照片但新内容没有照片的构图。
使用 [整稿选版](deck-direction.md) 的结果复现单页时，同时传入最终的 `layout`、`treatment`、`placement` 与 `theme`。
查询时会在源工作区重新核对实际文件和审查状态。查询结果只含聚合后的设计组合与计数。
原始文案、文件名、图片、审查意见与工作区路径不进入索引。此机制依赖可信本机目录，
不提供跨用户权限控制。
