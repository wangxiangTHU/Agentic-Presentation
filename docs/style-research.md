# 同一个美术馆夜场，三种排版

四个周五共 2,000 人次。每场平均 500 人次，18 至 19 时有 310 人次，占 62%。试行方案把开馆首小时的平均等候从 12 分钟降到 8 分钟设为目标，计划连续试四场。所有数值均为演示数据，8 分钟尚未经试行验证。展厅、队伍和夜景为生成图像。项目不会导入成套 PPTX。

## 根据读者选择构图

| 使用场景 | 建议主题 | 排版方式 | 同一个 62% 怎么讲 |
| --- | --- | --- | --- |
| 运营周会、管理层汇报、咨询提案 | cobalt | report | 把首小时到场比例写进结论式标题，左侧列分时段人数，右侧解释增派人手的理由。 |
| 艺术节、品牌发布、远距离投影 | vermilion | poster | 把 62% 放大成左侧主标题，右边逐项标出读数，保留比较依据。 |
| 展览策划、文化出版、近距离阅读 | paper | folio | 右侧竖题“入夜时分”，旁边用短段落叙述入馆人数，数字放在正文和图表里。 |

主题可换，版式独立。三个默认配对只存在于演示脚本。颜色、字体层级、页边距、栏间距和圆角保存在令牌对象中。标题方向、图片范围、图文顺序、页脚位置由单页组件决定。直接换主题不会改写标题。

## 源码中用到的做法

- 麦肯锡开源图表项目 Vizro 的[颜色常量](https://github.com/mckinsey/vizro/blob/f573626c166df150dad46eeb87201fe69b021bf6/vizro-core/src/vizro/themes/_colors.py#L5-L25)和[蓝色色阶](https://github.com/mckinsey/vizro/blob/f573626c166df150dad46eeb87201fe69b021bf6/vizro-core/src/vizro/themes/_palettes.py#L18-L28)把九级蓝色独立于图表存放。样稿从中取出浅蓝 `#DBEBFE`、对照蓝 `#8CC6FF`、重点蓝 `#004DE0` 和灰 `#3E495B`，另选 `#051C2C` 作深色。最高值着深蓝，其他值共用对照色。咨询简报为独立风格研究，未使用麦肯锡官方幻灯片模板、徽标或专有字体。
- 独立项目 hire-your-mck 的[页头和来源栏](https://github.com/brianlee0113/hire-your-mck/blob/a246c09152489aaa2f24324f9332f97f16692600/renderer/pptx_render.py#L424-L474)分别处理结论、单位和脚注，[图表清理](https://github.com/brianlee0113/hire-your-mck/blob/a246c09152489aaa2f24324f9332f97f16692600/renderer/pptx_render.py#L778-L796)关掉多余网格。我们沿用原子版式的条形和标签构件，单独给图表单位和来源留位置。短来源说明不能替代真实证据，正式材料还需绑定 evidence。
- Swiss Grid Explorer 的[网格计算](https://github.com/vicc3d/swiss-grid-explorer/blob/6ef90677e13182209022a7cc52003e8abe2b6e6e/scripts/illustrator/swiss_grid_explorer.jsx#L493-L504)先减页边距和栏缝，再均分剩余宽度。这里按 12 栏实现，跨栏只包含内部的栏缝。StyleKit 的[海报示例](https://github.com/AnxForever/stylekit/blob/2249c1628d3e7d6cb055ed0d964fbada9e9a90b0/lib/styles/swiss-poster.ts#L163-L173)使用重黑体、紧行距与不对称分栏。演示封面分为五栏标题和七栏图片，图文页用四栏文字和八栏照片，字号根据中文实际占宽收缩。
- 赫蹏的[竖排规则](https://github.com/sivan/heti/blob/7d5ceb72a6a76bb73155a6079fc3918918b52f80/lib/modifiers/writing-mode.scss#L5-L18)采用从右到左排列的文字列和 0.125 em 字距。预览沿用这两个参数，导出用 PowerPoint 的原生东亚竖排属性 eaVert 和字距 spc。楷体标题、宋体正文、纸色和砖红色由本项目选配。短纯汉字标题可竖排，混合西文、数字、标点或超过九字时横排。正文保留横排以便阅读。

上述项目提供设计规则和色值参考。排版实现使用本项目现有的画布、图片裁切、柱条及导出程序。未引入外部项目运行时，也没有搬运模板文件或整段源代码。

## 调用方法

1. 用 `find_atomic_layouts` 按标签和槽位检索。仍使用原有的 15 个组件和字数检查。
2. 调用 `get_art_directions`，取 `palettes` 中的完整令牌对象传给 `compose_atomic_slide.theme`，再把 `report`、`poster` 或 `folio` 作为 `treatment` 传入。原有的四个主题键也可用。新增的三个名称只是查询结果里的字典键。
3. 三种排版覆盖 `cover`、`chart`、`split`、`kpi`、`closing`。其中封面、图文、结尾都要传图片。其余十个组件可单独使用新主题，省略 treatment 和 source_note。
4. 可传单行 `source_note`，上限 48 字，半幅封面按栏宽另行限制。照片可传 `subject`，用 0 至 1 的 left、top、right、bottom 标记需完整保留的区域。裁切焦点由 `placement` 决定，`preflight_canvas` 会检查主体能否放下。
5. 预检实际文本与图片，检查返回的警告和阻断项，再保存、预览、导出并复核。柱条为可编辑形状，标签为原生文本框，直接修改数字不会自动改变条长。更新数据后请重新编译单页。

## 复现样稿

安装主项目的 render 依赖，准备可用的 Chrome 或 Chromium 和 PowerPoint 或 LibreOffice。把三张图放在同一个资源目录，文件名为 hall.png、queue.png 和 exit.png。如果换图，请同步校准示例的焦点和主体边界。

```sh
python -m examples.night_gallery --assets ./assets --root ./night-workspaces
```

可加 `--only folio` 单独运行书页版。字体根据本机可用字体选择，样稿在 Windows 使用微软雅黑、宋体、楷体、Georgia 和 Arial Black。跨平台替代字体可能改变字宽和换行。工作区保留输入、令牌、预览和 Office 对照图。脚本不会自动代替审阅人确认结果。
