# 让视觉模型观察画面，再提交修改

用一句能验证的目标开始。例如让仓库主管先读出承诺的出仓时间，再找到试点周期。
字号、遮挡和反差可以测量。目标是否显眼、照片中的视线往哪里走、前后页是否重复，
交给能看图的宿主判断。服务端只接受限定的设计操作。

## 试一套模拟提案

在仓库根目录按 [README](../README.md) 配置依赖和浏览器，再执行

```sh
python -m examples.autonomous_deck --root .presentation-workspaces/auto
```

命令打印的工作区目录中有 `vision-request.json`。它已经包含真实的页码、版本、渲染证据、
第二页的原始组件请求和阅读目标。运行示例不会联系模型。MCP 服务和示例应使用同一根目录
`.presentation-workspaces/auto`，工作区 ID 是目录中的子目录名。

### 让 AI 从全稿选出最值得改的页

把同目录的 `deck-vision-request.json` 交给 `refine_deck_design`。自己的稿件只需提供
workspace_id、明确的阅读目标 goal 和 `render_deck` 返回的有序 evidence_ids。需要换构图时，
把可精确重建对应页面的原始组件请求放入 sources。手工调整过的页面可以省略来源，沿用图层调整。

每次收到 `needs_review` 都先看本轮 PNG 与 prompt，保留原始请求，用本次的
`{"turn_id":"…","judgment":{…}}` 替换 reply。根据 phase 选择判断格式。

1. **overview** 显示全稿。选择可以修改的页位，说明它和其他页的关系。允许用空数组结束。

   ```json
   {
     "observation": "第 2 页三个数字等大，读者难以从中找到封面问题的答案。",
     "targets": [{"position": 2, "goal": "先让读者看到 24 小时目标，再看现状和周期。"}]
   }
   ```

2. **slide** 每页按下节的单页格式判断。相邻缩略图来自同一套原稿，便于单独观察本页变化。
   已选中的局部修改暂存，只有整稿复评才会同时显示。若选中页有未解决的反差问题，
   返回 `blocked`，检查 reviewed 中的 warnings。
3. **comparison** 左 A、右 B 各是一套完整的编号缩略图，左右随机。此处只做整稿选择。

   ```json
   {"choice":"B","confidence":0.88,"observation":"B 的第二页先回答了封面问题，第三页再解释等待时间。"}
   ```

4. **done** 只有整稿明确偏好改版且置信度至少为 0.65 才返回 `proposed` 和非空 changes。
   平局、看不清、偏好原稿或没有可见改善时保留原稿。检查 changes 后，把每项和 workspace_id
   一起交给 `put_slide`。逐页写入，遇到版本冲突应停止并重新检查，最后重新渲染、导出、复核。

选择页数 max_pages 默认 2，允许 1 至 3。每页 max_rounds 默认 1，允许 1 至 2。
自动模式最多请求 `2 + max_pages × (1 + max_rounds)` 次视觉判断，最高 11 次。
启用整稿采样会把**所有页面**的缩略图交给客户端使用的模型。大稿的缩略图只能判断整体节奏，
小字和精细图表仍需放大核对。任何一页重新渲染，或改变目标、来源和预算，都需要重新开始。

### 在支持图片的宿主中逐轮评审单页

1. 把请求对象传给 `refine_slide_design`。如果是自己的页面，先 `put_slide` 和 `render_deck`，
   将 `inspect_slide` 返回的 revision 填入 expected_revision，取对应位置的预览证据作为 evidence_id。
   只需再给 workspace_id、position 和 goal。需要切换构图时加上能精确重建本页的 source。
2. 收到 `needs_review` 后，让宿主同时看 PNG 和 prompt。上方只有一页时为 A，两页时左 A 右 B。
   启用 `include_neighbors` 时，下方缩略图按页序显示相邻页，供比较节奏。
3. 保留原请求，在 `reply` 中放入返回的 turn_id 和视觉判断。下面是可能的首次判断。
   其中的元素 ID 对应示例第二页，实际判断必须来自本轮画面。

```json
{
  "turn_id": "<本轮返回的 64 位标识>",
  "judgment": {
    "choice": "A",
    "confidence": 0.9,
    "dimension": "hierarchy",
    "target": "v1",
    "observation": "三项数字同色同大，24 小时目标和 14 天周期容易混淆。保留目标字号，降低另外两项的视觉权重。",
    "edits": [
      {"id": "v0", "size": 46, "ink_from": "b0"},
      {"id": "v2", "size": 46, "ink_from": "b2"}
    ]
  }
}
```

4. 引擎检查候选并重新渲染。若仍返回 `needs_review`，用新 turn_id 和新判断替换 reply。
   两版随机交换左右位置。先选保留哪一版，再决定是否对选中稿继续操作。没有改进空间就省略全部修改字段。
5. `proposed` 给出 plan、changed_elements 和选中稿的 PNG。`unchanged` 表示保留原稿。
   `blocked` 表示留存版本还有弱反差或字形采样不足。检查通过后才将 plan 与原 expected_revision
   一起交给 `put_slide`，再次渲染、导出并复核。此工具本身不写入 slides、审查记录或 PPTX。

CLI 可用相同的 JSON。下例在仓库根目录运行，替换工作区 ID 后即可查看返回的本地图片路径。

```sh
python -m agentic_presentation --root .presentation-workspaces/auto call refine_slide_design < .presentation-workspaces/auto/<工作区ID>/vision-request.json
```

### 让 MCP 客户端自动完成多轮判断

客户端支持 `sampling/createMessage` 且可处理图片时，可在工具请求里明确设置 `auto_sample=true`。
工具会把本轮提示和一张包含候选的 PNG 交给客户端。请求不附带其他对话上下文，不给模型调用工具的权限。
模型选择、费用、授权和图片处理地点取决于客户端。请先确认目标、画面、图层标识、几何信息和可选的
相邻页能交给该客户端使用的模型。普通模式只返回图片和提示，不发起采样。CLI 使用逐轮模式。

客户端不支持采样、拒绝请求、超过单次 90 秒、返回不合规的 JSON 或引用了未展示的对象时，
查看 sampling_note，在当前看板上手动继续。模型等待期间工作区锁已释放。
当前页、预览文件或选用的邻页证据过期时应重新渲染并开启新一轮。

## 哪些操作允许自动执行

| 操作 | 范围 |
|---|---|
| 判断 | choice 为 A、B、tie 或 uncertain。dimension 为 hierarchy、balance、legibility、crop 或 rhythm。target 指向可见文字、条形或图片 |
| 文字 | 绝对坐标和尺寸用英寸，字号用磅。可改粗细，或通过 ink_from 取同页已有文字颜色。尊重显式最小字号 |
| 图片 | 可改图框和 0 至 1 的焦点位置。保留原素材、适配方式和主体保护区域 |
| 条形图 | 仅调整标签字号。数值、标尺、动态高亮和类别不由模型改写 |
| 重新构图 | treatment 取自当前组件可选项，从原始 source 重建后再做本轮局部调整。含锁定层的画布禁止重新构图 |
| 修复反差 | fix_contrast 只尝试修改未锁定的弱反差文字，之后重新渲染并采样 |

默认最多尝试两次改稿。max_rounds 允许 1 至 3，自动模式至多请求一次初评和每次改稿后一次复选。
每次最多调整八层。几何冲突、文字溢出、主体裁切冲突或字形反差不足会淘汰候选。
低于 0.65 的自报置信度、平局或无法判断时保留上一版并停止。阈值是保守的策略参数，未做概率校准。
重复画面或几乎没有像素变化也会停止。history 中的 difference 是明显变化的像素比例，与审美好坏无关。
视觉模型有可能看错内容、偏好某一侧，或建议把说明放在不合适的数字下方。交付前仍要核对含义和 Office 回读。

## 比较 AI 和人的选择

把工具最终返回的 data 或包含 data 的 JSON 保存到本地，例如 `result.json`。在同一工作区中生成盲选页。

```sh
python -m examples.vision_gallery --workspace <工作区目录> --output review.html result.json
```

可传多个单页或整稿结果文件。工具从工作区 qa 读取经过指纹校验的两版图片，按原顺序显示。
整稿结果含 comparison_id 时，最后一组展示两套完整序列。导出的 HTML 自带页面图片和模型评语，
分享时按原稿的敏感程度处理。每次选择后才显示评语，也可以跳过选择直接看结果。
导出偏好 JSON 时，先揭晓再选或揭晓后更改的记录标为 blind=false。这个文件只含比较序号、页位、轮次、
选择和保留结果，不附图片或评语。仅用 blind=true 的记录分析首次偏好，平局和未投票单列。

评审缓存位于工作区 `qa/vision-*.json`、`qa/deck-vision-*.json` 与 `qa/vision-*.png`，其中可能含原文、素材预览和判断记录。
它们不进入案例库。按项目的保留期限管理这些文件，删除缓存后将无法续评或还原相关对照。
