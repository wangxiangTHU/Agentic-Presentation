# 正文排版决策库

这套工具把正文处理分成三步。先根据实际字段、数据口径和字数筛选可用的表达，再检索匹配的设计规则，最后渲染候选、检查可读性并考虑相邻页面。主色与字体来自用户选择的主题。每个新方案在 [decisions.json](decisions.json) 中有条件、用途和说明，几何实现放在 [body.py](../tools/body.py)，用 [decisions.py](../tools/decisions.py) 匹配。

## 从 GitHub 复用到本地的部分

| 项目 | 调研时星数约 | 实际使用 | 保留在本地的部分 |
| --- | ---: | --- | --- |
| [UI UX Pro Max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) | 17.4 万 | 移植 BM25 排序，选取 6 条风格和 5 条图表的名称、检索词 | [检索实现](../tools/decision_search.py)、[检索词](visual-terms.json)、[MIT 许可](uiux-LICENSE.txt) |
| [D3](https://github.com/d3/d3) | 11.4 万 | 在离线浏览器调用 d3-scale 4.0.2 和 d3-shape 3.2.0 | [调用代码](decision-entry.js)、[本地包](decision.min.js)、[D3 及依赖许可](d3-LICENSE.txt) |
| [Lucide](https://github.com/lucide-icons/lucide) | 2.68 万 | 0.468.0 的 createElement 及 19 个图标节点 | [调用代码](decision-entry.js)、[许可](lucide-LICENSE.txt) |

### 检索与约束

上游 [core.py](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill/blob/main/src/ui-ux-pro-max/scripts/core.py) 在 fit 阶段记录词频、文档频率和平均长度，在 score 阶段按相关性返回候选。移植保留该计算和默认参数，中文改用相邻双字，英文和数字按连续字符取词。原始文件的 Git blob 为 88e99ea4aab99b9790f46616c948176bd2b6d494。

[design_system.py](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill/blob/main/src/ui-ux-pro-max/scripts/design_system.py) 中的 _apply_reasoning 先找行业规则再合并优先级与约束。本地借鉴这种筛选方式，按幻灯片字段和读者任务编写自己的规则。没有引入网页组件、网页字号或产品配色。原始文件的 Git blob 为 d8c279ba9c0a7fa55d1eeff3272ac98f76c0205f。

[styles.csv](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill/blob/main/src/ui-ux-pro-max/data/styles.csv) 取第 1、27、28、47、50、66 号记录。[charts.csv](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill/blob/main/src/ui-ux-pro-max/data/charts.csv) 取第 2、3、8、12、13 号记录。分别对应本地 s 和 c 开头的编号。原始 Git blob 为 7ed18d6ef06557b9a6f2285b87b458fd71e4722f 和 f1fafd7cf16093a7cf496e0de39ff4982932636b。

### 图表与符号

- [band.js](https://github.com/d3/d3-scale/blob/v4.0.2/src/band.js) 通过步长、内边距和对齐方式分配行列。scaleBand 布置行中心，scalePoint 放置路径节点，[scaleLinear](https://github.com/d3/d3-scale/blob/v4.0.2/src/linear.js) 把同单位数值映射到共享尺度。哑铃图用空心、实心区分两期，重合时保留同心点与两侧数字。
- [pie.js](https://github.com/d3/d3-shape/blob/v3.2.0/src/pie.js) 分配扇区角度。工具关闭自动排序并逐项校验角度占比。[link.js](https://github.com/d3/d3-shape/blob/v3.2.0/src/link.js) 把起点和终点映射为横向或纵向路径，适合一问两种处理方式。
- [Lucide 的 createElement.ts](https://github.com/lucide-icons/lucide/blob/0.468.0/packages/lucide/src/createElement.ts) 递归创建 SVG 节点。[入口](https://github.com/lucide-icons/lucide/blob/0.468.0/icons/door-open.svg)、[计时](https://github.com/lucide-icons/lucide/blob/0.468.0/icons/timer.svg)等图标由动作词匹配。只对内置图标与程序生成的路径采样。每个笔画转换为可编辑的 PowerPoint 自由形状，曲线有近似误差，修改图标位置时可先组合各笔画。

## 13 条正文规则

| 页面任务 | 可选规则 | 去掉不合适方案的条件 |
| --- | --- | --- |
| 比较一组数字 | 占比与原数、构成环与明细、同轴比较 | 必须标记「构成」才计算占比。新版强调最大项还要求独占首位且至少占 40%。有零值或差距小于 5 个百分点时，跳过圆环。 |
| 说明现场 | 图版与题注、画面与旁注 | 全宽画幅优先留给比例至少 1.16、说明不超过 52 字的横图。 |
| 比较两组数据 | 净变化与分项、哑铃图 | 只有明确可加总的数据才算总差额。普通双系列只作对照。 |
| 确定首要指标 | 目标与依据、指标清单 | 只放大明确标识且唯一的目标。保留现状、周期和各自的单位。 |
| 解释流程 | 操作路径、操作清单 | 说明超过 23 字改用纵向清单。动作无法逐项匹配或图标重复时使用编号。 |
| 区分条件 | 条件分支、平行对照 | 由标题中的问句、条件词或标签触发分支。一般方案对照保留同等权重。 |

这些门槛是本产品的可调整默认值。问句和图标匹配依赖关键词，复杂语义可能误判。广告、艺术和咨询等行业的审美偏好仍需真实读者验证。

## 查看和复现实验

导出目录的 selection.json 保存候选。diagnostics.bm25 是检索相关度。工具给符合所选风格的候选相同的基础偏好，新规则还可取得最多 4 分检索加权，按实测文字间距和覆盖面积加减 3 分，完整动作图标额外加 1 分。文字溢出、意外重叠和局部低对比度等问题优先淘汰。最终选择还受相邻页面影响。分数用于选版，不能解读为美观率或付费意愿。

同一内容与配图用两版工具分别执行「三版同看」，保留各自 runs 下的 compare- 开头的目录。可在新工具目录使用下列命令，替换为实际批次目录名。两个批次必须均用 PowerPoint 回读。

```powershell
python -m agentic_presentation.comparison runs/compare-old runs/compare-new review.html
```

复核程序比较大纲、原图哈希、每组主题参数、PPTX 和回读图哈希。打开输出的离线页面即可切换三种风格、选择正文页、放大比较。文件中包含回读图，分享时请注意原稿内容。

## 构建依赖

运行时直接读取本地打包文件。开发时如需重新构建，将 decision-packages.lock 复制为新建构建目录的 package-lock.json，将其中 packages 下空键的 dependencies 作为 package.json 的 dependencies。将 decision-entry.js 放到同目录并命名为 entry.js。使用 npm ci --ignore-scripts 及本地 esbuild 0.25.12 执行以下命令。

```powershell
.\node_modules\.bin\esbuild.cmd entry.js --bundle --format=iife --minify --legal-comments=inline --outfile=decision.min.js
```

本次生成文件的 SHA-256 为 EA1922109F8B85D1E0433CF482DAED0A7D2D2984FDBD8C6CEDAD35C2E3F821E2。上一轮的排印、取景和像素评价说明见 [RESEARCH.md](RESEARCH.md)。
