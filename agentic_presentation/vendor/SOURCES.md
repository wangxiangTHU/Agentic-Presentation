# 设计来源与实现边界

## AntV Infographic

运行文件为 [@antv/infographic 0.2.20](https://www.npmjs.com/package/@antv/infographic/v/0.2.20) 的 dist/infographic.min.js，随应用离线分发，见 [MIT 许可](antv-LICENSE.txt)。本地文件 antv-0.2.20.min.js 的 SHA-256 为 `2890E658D6018B9AB385B4DA9775B917A99E113EA333C59F03E538290E302B13`。

审核源码时使用提交 `5e456896e2c9731c5f031a9a6b50c36eb856f585`。运行包以 npm 版本与上述哈希为准。

| 场景 | 上游结构 | 适配行为 |
| --- | --- | --- |
| 有顺序的动作 | [sequence-ascending-steps](https://github.com/antvis/Infographic/blob/5e456896e2c9731c5f031a9a6b50c36eb856f585/src/designs/structures/sequence-ascending-steps.tsx) | 读取 SVG 里的每个转角、线宽和三角标记，转成可单独编辑的色块。按下一步的起点限制说明宽度。 |
| 跨岗位交接 | [sequence-zigzag-steps-underline-text](https://github.com/antvis/Infographic/blob/5e456896e2c9731c5f031a9a6b50c36eb856f585/src/designs/structures/sequence-zigzag-steps.tsx) | 读取节点正面与侧面的轮廓和位置，依据节点重建连接线。去掉投影，用编号标明阅读顺序。 |
| 一组正数的比较 | [chart-column-simple](https://github.com/antvis/Infographic/blob/5e456896e2c9731c5f031a9a6b50c36eb856f585/src/designs/structures/chart-column.tsx) | 读取上游绘制的柱体几何，每根柱高都与输入值比例核对，最高项用强调色，其他用浅色。遇到零值交回内置图表组件。 |

集成入口为 [open_design.py](../tools/open_design.py) 中的 geometry 和 infographic，浏览器内的桥接见 [geometry.js](geometry.js)。从 Python 传给独立离线浏览器页的是结构化数据。返回的文字槽位按序号核对后改用工具自己的中文排字和主题字体。标题、正文、单位和脚注保留，缺项或渲染失败会淘汰该方案。曲线用轮廓点近似，渐变、阴影及圆角可能简化。导出的柱和标签均为形状和文本框，未关联 Excel 数据表。

## Slidev Themes

取自 [slidevjs/themes](https://github.com/slidevjs/themes/tree/6bb2889af4c66c1fbab4c1beb2e8d962a3b55648/packages) 的以下文件。随附 [MIT 许可](slidev-LICENSE.txt)。下表中的 Vue 与 CSS 规则已移植到 Python。应用未安装 Vue 或运行 Slidev 服务。

| 原始文件 | 具体复用 |
| --- | --- |
| [Bricks cover.vue](https://github.com/slidevjs/themes/blob/6bb2889af4c66c1fbab4c1beb2e8d962a3b55648/packages/theme-bricks/layouts/cover.vue) 及 [page-1.svg](https://github.com/slidevjs/themes/blob/6bb2889af4c66c1fbab4c1beb2e8d962a3b55648/packages/theme-bricks/assets/page-1.svg) | 无图封面与几何扉页的图形簇，主次字级与留白跟随当前主题。 |
| [Bricks items.vue](https://github.com/slidevjs/themes/blob/6bb2889af4c66c1fbab4c1beb2e8d962a3b55648/packages/theme-bricks/layouts/items.vue) 及 [page-2.svg](https://github.com/slidevjs/themes/blob/6bb2889af4c66c1fbab4c1beb2e8d962a3b55648/packages/theme-bricks/assets/page-2.svg) | 目录将列数绑定到条目数。按横坐标拆出四个原始轮廓，将同一图形用于目录和对应的数字章节。 |
| [Bricks page-4.svg](https://github.com/slidevjs/themes/blob/6bb2889af4c66c1fbab4c1beb2e8d962a3b55648/packages/theme-bricks/assets/page-4.svg) | 留白引言，边缘图形缩入安全区。 |
| [Apple Basic intro-image.vue](https://github.com/slidevjs/themes/blob/6bb2889af4c66c1fbab4c1beb2e8d962a3b55648/packages/theme-apple-basic/layouts/intro-image.vue) 与 [layout.css](https://github.com/slidevjs/themes/blob/6bb2889af4c66c1fbab4c1beb2e8d962a3b55648/packages/theme-apple-basic/styles/layout.css) | 满幅照片，大字标题与紧随其后的说明。增加局部明暗遮罩和逐字对比度检查。 |
| [Apple Basic intro-image-right.vue](https://github.com/slidevjs/themes/blob/6bb2889af4c66c1fbab4c1beb2e8d962a3b55648/packages/theme-apple-basic/layouts/intro-image-right.vue) | 两等分网格，图像上下与右侧等距留白。左栏保留标题、正文与可选标签。 |

图形按本地 SVG 逐个读取，生成 PPTX 自由形状。仅使用原始填色定位对应的深浅关系，交付的配色始终由用户主题决定。章节编号与目录项的对应基于 1–4 的数字顺序。输入中的编号如果另有含义，可以单独更换版式。

## 如何判断实际采用了哪项能力

生成后查看工作目录的 selection.json。每页 selected 是最终方案，trials 下的 source 标注开源来源，native_shapes 是转换后的形状数，preference 是选择偏好分，metrics 是渲染测量，rejected 记载淘汰原因。manual 标识用户是否主动更换过本页。通过可读性等检查只说明该方案具备被选用的条件，不代表用户对美观度的评分。

输入同一份大纲时可用 `--direction minimal` 关闭开源候选参与，保留内置简报排法。运行时可对照 `tests/test_open_design.py` 验证零值处理、内容覆盖、同比例柱高和缺少离线组件时的回退。
