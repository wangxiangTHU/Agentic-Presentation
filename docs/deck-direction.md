# 用同一份材料比较整稿设计

宿主负责事实、页面顺序和每页的意图。引擎接收已经分好页的结构化内容，选择能放下这些内容的构图，
返回可编辑的 PagePlan 和每一个选择的依据。它使用可重复的规则和测量，不需要另一个模型或密钥。

## 跑一次九页对照

从仓库根目录执行。运行环境见 [README](../README.md)。

```sh
python -m examples.autonomous_deck --root .presentation-workspaces/auto
python -m examples.autonomous_deck --root .presentation-workspaces/baseline --classic
```

[示例](../examples/autonomous_deck.py)使用相同的模拟订单、照片、页序和初始设计方向。
对照组固定原版构图，实验组允许比较所有适用的构图。每次执行都创建新的工作区。

| 文件 | 检查内容 |
|---|---|
| `design.json` | 选择的主题、候选构图、测量、淘汰原因、序列调整与最终图层 |
| `answer.pptx` | 可编辑的文字、图片、形状与条形图。条形图由可编辑形状组成 |
| `qa/slide-N.png` 与 `qa/office-N.png` | 浏览器和 Office 的实际画面。后者需要可用的 PowerPoint 或 LibreOffice |
| `audit.json` | 每页最小字号、检查过的文字元素数、当前证据与跨页问题 |

先比较第 3 页和第 7 页能多快找到读数，再比较第 5 页两种派单方案的代价是否容易对应。
最后以缩略图检查整稿。测试用的模拟结果不能证明真实用户偏好。

## 接入宿主

先用 `create_presentation_workspace` 建立对应页数的 16:9 工作区，放好所用素材。
例如创建两页后，将以下对象里的工作区 ID 换成返回值，传给 `design_deck`。

```json
{
  "workspace_id": "0123456789abcdef0123456789abcdef",
  "brief": {
    "purpose": "decision",
    "audience": "leaders",
    "industry": "logistics",
    "relationship": "ranking",
    "medium": "screen"
  },
  "pages": [
    {
      "slide_id": "opening",
      "purpose": "提出决策问题",
      "content": {"title": "是否调整派单频率？", "subtitle": "东区仓试点提案，数据为模拟。"}
    },
    {
      "slide_id": "evidence",
      "purpose": "定位耗时最长的环节",
      "content": {
        "title": "等待拣货最久", "unit": "小时",
        "charts": [{"heading": "平均耗时", "points": [
          {"label": "等待拣货", "value": 28},
          {"label": "打包复核", "value": 4},
          {"label": "等待揽收", "value": 12},
          {"label": "转运交接", "value": 4}
        ]}],
        "subtitle": "先缩短派单间隔，观察拣货等待时间。"
      }
    }
  ]
}
```

- **内容与意图**　沿用[单页槽位](atomic-layouts.md)。`purpose` 用于记录作者意图。程序通过槽位、
  页位、可选的 `tags` 和 `layout` 匹配。三项可并列也可排序时优先并列。顺序关系请传
  `tags=["sequence"]`。只有步骤能容纳的内容需要确认顺序，避免误加编号。页数、ID、证据与来源声明都要通过原校验。
- **设计方向**　用 `recommend_design` 的首选方向映射到四个组件主题。简报和极简对应 consulting，
  工程和教学对应 tech，画报和学术对应 magazine，舞台电影感和海报对应 stage。
  可传顶层 `theme` 覆盖为命名主题或完整的 ThemeTokens。已有品牌规范的宿主应显式传入这套令牌。
- **构图约束**　可逐页固定 `layout`、`treatment` 或 `placement`。照片可标注
  `subject={left,top,right,bottom}`，坐标按原图归一化。未指定摆放时，允许调整焦点。
  主体大于裁切窗口时尝试完整显示。手动固定的裁切发生冲突则淘汰该方案。
  `image_fit` 在 cover 模式下代表原图保留面积比例，在 contain 模式下代表图框填充比例。
- **测量与选择**　一次调用共用一个浏览器。超限、未核验的引用、溢出、无法保留的主体或已知低反差会阻止候选入选。
  剩余方案比较字号、换行、数字层级、裁切与页位。动态规划记住前两页的构图类别，连续相同扣 9 分，
  第三次及以后扣 18 分，隔页重复扣 2 分。`merit` 只在同一页内比较，`sequence_adjustment` 显示最终组合的节奏代价。
  全部失败时返回页位和原因，不保存半套结果。若仅需估算，可传 `measure_text=false`，此时 `ready=false`。
- **保存与重放**　检查返回的 `pages` 后，将每项的 `position` 和 `plan` 传给 `put_slide`。
  替换已经存在的页面要携带其 `expected_revision`。保留原始输入。将初始页面的 `layout`、`treatment`、
  `placement` 替换为选中值，再加返回的 `theme`，即可传给 `compose_atomic_slide` 重放。
  只有作者同意、整稿已通过且能精确复现时才[记录案例](revision-and-cases.md)。

| 适用内容 | 在 classic 之外可选择的 treatment |
|---|---|
| 不带图的封面、结尾、观点 | bookend |
| 带图的封面、结尾、图文页 | photo_left、photo_right、panorama |
| 三项并列、两项对比、步骤、指标 | columns、ledger |
| 三项并列、两项对比 | side_title |
| 单组或两组条形图 | 单组用 wide_chart，双组用 large_labels |

## 如何按问题返工

1. `render_deck` 后调用 `audit_deck_design`，传工作区 ID 和与简报一致的 `medium`。
   保存过的组件、自由画布和预设均可检查。没有浏览器时用 `measure_pixels=false` 只查结构和排版。
2. `findings` 指向页位、元素及参考页。屏幕、舞台和讲义的小字提示线分别为 16、20、12 磅。
   正文标题在可比页面中有多数样式时才比较偏差。连续三页的几何轮廓一致、跨页复用相同图片、
   单页文字过密都会提示。刻意对照和首尾呼应可以保留。
3. 检查确认后，可用 `propose_slide_revision` 试修局部反差，或在原始输入里调整相应页面的构图。
   对有修改的页重新保存和渲染。默认像素检查要求当前预览与重新渲染的画面一致。
4. 运行 `export_pptx` 后再次检查整稿。只有当前文件和证据均匹配时才返回 `office_evidence` 和各页
   `office_delta`。浏览器字形反差与跨渲染器平均像素差是不同的量。后者超过 4% 时提示人工对照，
   小范围错字和裁切仍需逐页看图。审查结果由宿主或作者单独提交，空问题列表不会自动使稿件通过。
