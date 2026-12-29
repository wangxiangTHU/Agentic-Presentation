# v12　从经营问题选择正文构图

## 哪些信号进了自动选版

“咨询简报”会按相同口径的差额、混合量纲、总额构成、主指标、原则和行动分别取候选。差额柱要求两组一一对应，缺口环要求总额与分项可核算。对未知数字不补值。处理路径是 tools/press/brief.py、compile.py、feature.py，再经 checks.py 和 tools/design_checks.py 检查实际图形与回读坐标。读数者可编辑单独的文字、柱和轮廓。图形按原数据排印，手改数字后需重新导出才能更新几何。

构图区分总值和参照、并列成果和行动说明。并列指标的折页形状共用同一曲线，与数值大小无关。没有用面积比较户数、项目数和百分比。季度差额的柱长共用同一刻度，原始金额留在各柱下。色板沿用选定主题。

判别器 tools/page_preference.py 读取 vendor/page-decisions.json。每组公开案例都有出处、适用场景、原问题、改法和观察条件。取同一类中适用规则的平均值，单页上限 5 分，图表上限 1.5 分。两类合计最多 6.5 分。这是工程权重。每例影响在 selection.json 的 case_编号 中，汇总见 case_vote。用 replay 的 without_cases 只撤销这一分项再跑整稿优化，保持候选、画面和其他打分不变。cases_changed 反映初选，后续本地图文复评另算。商务整稿信号仍用 v11 的 31 个重采样模型，不与这批案例混合训练。

简报页眉奖励从偏爱大面积白底改为检查标题起点和阅读顺序。连续出现的异类多行查数页会扣分。grid_reading 是重复基线和列宽的一种保守测量，柱图下有原值对照时也可能触发。主张、目标、分项、单位等内容仍须通过完整性检查。硬性检查优先。没有按文件名、具体样本文字或页码强制选版。

## 单页数据和证据边界

[Contra Labs](https://contralabs.com/research/frontier-design-slides-benchmark) 报告了设计师整稿盲选和逐页点评。没有找到能直接验证投票者专业身份并可复用的逐张商务幻灯片成对原始票。下列数据分别处理。

* 7 个页面改稿与 5 个图表改稿来自公开讲解。以下是针对这些案例提炼的观察项。没有复制图片或整套素材，没有把规则实现当成作者对本工具投票。
* 从 [AeSlides-Reward-Bench](https://huggingface.co/datasets/ympan/aeslides-reward-bench) 的原始标注中筛查成对单页。按双方正文命中相同业务词类、文本多重集 Dice 至少 0.55、排除首尾页和明显教学场景得到 47 对。HTML 只作字符串清洗。筛选有误差，页面内容也可能不同，人员身份未经核实。见 page_pairs.py 和 business-pages.json。保留上游组 ID 和数值，不附原文和图。数据归属及基础模型见 [AeSlides](https://github.com/ympan0508/aeslides) 和 research/preference9。CC BY 4.0，做了筛选、统计和派生建模。
* 依据共同首张前序页的标识分出 18 组做五折检验，剔除跨折完全相同的特征。对 47 对正文，通用方法命中 33 对，只用筛选子集训练命中 24 对，移除筛选子集训练也命中 33 对。按组重采样 4000 次，前两项 95% 区间分别为 48.3% 至 88.6% 和 35.3% 至 66.7%。这个小样本不足以支持上线专门的商务单页模型，保留通用模型。这是既有语料的交叉验证，不能充当独立客户验收。
* [SlideAudit](https://github.com/zhuohaouw/SlideAudit) 由 Zhuohao Zhang 等发表于 UIST 2025，[论文](https://doi.org/10.1145/3746059.3747736)，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。从 2400 页中找到 803 页有至少三个有效文字区域，按每项强一致标注另取子集，以来源为留出组，训练集去除相同归一化文本。文字框几何只测拥挤、层级、空间和文字量。每折正负例各至少 12 个且 AUC 至少 0.65 才提供独立诊断。四项均未满足，validation.json 中空值表示未部署或无法计算。不进入选版。

## 公开案例的观察条件

| 编号与来源 | 范围 | 原先的阅读障碍 | 提取的判断依据 | 实现 |
|---|---|---|---|---|
| [c1 · Dave Paradi](https://www.thinkoutsidetheslide.com/showing-variance-to-plan-slide-makeover-99/) | 页面 | 预算差额淹没在明细中 | 标明各项对净变化的方向与影响 | signed |
| [c2 · Dave Paradi](https://www.thinkoutsidetheslide.com/focusing-the-message-for-variance-analysis-slide-makeover-86/) | 页面 | 偏差分析同时强调全部明细 | 先读差额，再回查来源 | focus |
| [a6 · Dave Paradi](https://www.thinkoutsidetheslide.com/reporting-related-results-slide-makeover-102/) | 页面 | 不同量纲的成果难以比较 | 将指标名称和原值绑定，避免混用比例尺 | units |
| [a4 · Storytelling with Data](https://www.storytellingwithdata.com/blog/2022/1/14/executive-summary-slides) | 页面 | 摘要没有清楚的阅读起点 | 先给经营结果，再分层给出支持信息 | lead |
| [b2 · Presentation Process](https://www.presentation-process.com/slide-design-information.html) | 页面 | 表格与结论争抢注意力 | 让判断占主要位置 | focus |
| [b7 · Presentation Process](https://www.presentation-process.com/minimal-slide-design.html) | 页面 | 装饰元素分散对步骤的关注 | 用连续的路径表达先后关系 | path |
| [b3 · BrightCarbon](https://www.brightcarbon.com/blog/how-to-reduce-text-on-your-presentation-slides/) | 页面 | 并列活动与目标关系模糊 | 突出共同目标，分别组合活动与说明 | group |
| [a0 · Storytelling with Data](https://www.storytellingwithdata.com/blog/a-diverging-bar-makeover-how-to-tackle-the-challenge-of-scope-creep) | 图表 | 对称长条使差异难辨 | 缩短对照距离，明确差异 | compare |
| [a9 · Storytelling with Data](https://www.storytellingwithdata.com/blog/accessible-data-viz) | 图表 | 远端图例增加反复查找 | 把比例直接关联到类别并提供文字线索 | bind |
| [a10 · Storytelling with Data](https://www.storytellingwithdata.com/blog/my-favorite-makeover-that-didnt-make-the-book) | 图表 | 大量系列挤在同一画面 | 突出需要追踪的信息 | focus |
| [a11 · Storytelling with Data](https://www.storytellingwithdata.com/blog/bar-charts-and-dot-plots-and-line-graphs-oh-my) | 图表 | 多期比较需要在远处找对应项 | 逐类并置起点与终点 | compare |
| [c0 · Storytelling with Data](https://www.storytellingwithdata.com/blog/better-than-a-big-bar-chart) | 图表 | 密集的多系列难以比较 | 采用共用标尺，减少跨系列查找 | compare |

## 源码复用

| 文件 | Git blob 标识 | 在本地实现的部分 |
|---|---|---|
| [chart-column.tsx](https://github.com/antvis/Infographic/blob/main/src/designs/structures/chart-column.tsx) | bc3040e9a39a3fd4cc73acc780d85a115cedbfdc | 含零值域，先定位零点，再取柱顶和绝对高度。移植到 columns，正负两侧分别放标签。 |
| [sequence-timeline.tsx](https://github.com/antvis/Infographic/blob/main/src/designs/structures/sequence-timeline.tsx) | 15f020f0263155d7ae1bf1d976dff602be2c1514 | 节点中心按项宽和间距计算，连线从首项中心到末项中心。转为横向 stations，色阶跟着节点走。 |
| [pie.js](https://github.com/d3/d3-shape/blob/main/src/pie.js) | 6748f45fb6ad3da91e7a84da366b7837b6724114 | 使用不排序的整圆分配。保留输入顺序，按正值累计转数，零间隙。非正项不进此构图。 |
| [arc.js](https://github.com/d3/d3-shape/blob/main/src/arc.js) | f98e420afd240848eec25e4c32efebd39c2fc280 | 外弧顺序、内弧逆序，十二点起始。沿用原生轮廓采样器，无 SVG 或图片嵌入。 |

源项目的数值和构图算法转写为 Python，未打包两套 JS 渲染器。保留 agentic_presentation/vendor/antv-LICENSE.txt 和 d3-scale-shape-LICENSE.txt。核验覆盖正、负与零，扇区半径和扫角，标签绑定，路径端点，文字层顺序。通过选版后还要检查 Office 实际字框和可编辑对象，避免仅检查导出前的数据。

## 本机复跑

在应用目录运行下列命令。交付版的 Start.cmd 提供同样入口。前三组使用同一份年度底稿，简报与总结正文逐字相同。答辩继续使用原对照的独立研究底稿。

```powershell
python -m agentic_presentation.auto samples/annual.txt --annual-mode annual_review --vision required --root runs/review
python -m agentic_presentation.auto samples/annual.txt --annual-mode annual_review --direction briefing --theme consulting --accent "#184D87" --vision required --root runs/brief
python -m agentic_presentation.auto samples/annual.txt --annual-mode annual_plan --vision required --root runs/plan
python -m agentic_presentation.auto samples/research.json --direction auto --vision required --root runs/research
python -m agentic_presentation.replay "任务输出目录"
```

复跑偏好研究时，按 research/preference9 准备数据与特征后运行 python -m research.preference12.page_pairs。SlideAudit 的 data 目录传给 python -m research.preference12.audit train。研究数据不随程序分发。日常排版不需要这些数据。
