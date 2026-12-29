# 设计偏好与构图实现记录

## 复用了哪些源码和数据

| 上游 | 核查内容 | 在 AutoLayout 中的用途 |
| --- | --- | --- |
| [AeSlides](https://github.com/ympan0508/aeslides) 和 [AeSlides-Reward-Bench](https://huggingface.co/datasets/ympan/aeslides-reward-bench/tree/d7fccfc98f6dfa74bb01ffb79f80e51a74c72d61) | 读取 train.parquet 的组号、前页、当前页、偏好状态和细项标注，并核对 [论文方法](https://arxiv.org/html/2604.22840v1) | 对同组优选和淘汰页做差分训练。只读取截图和标签，不运行样本 HTML，不引入上游生成代理 |
| [D3 hierarchy](https://github.com/d3/d3-hierarchy/blob/main/src/treemap/squarify.js) | squarifyRatio，源码对象 f8010703099abb59ed7761c13e34665a8108937b | tools/press/flow.py 按黄金比例逐行压缩长宽比，按金额分配面积。保留原行索引用于项目标签 |
| [D3 Sankey](https://github.com/d3/d3-sankey/blob/master/src/sankey.js) | initializeNodeBreadths 和 computeLinkBreadths，源码对象 56ad6424381db05bc8485df0a362aae43b8db7d4 | 改写为一个起点、多个终点的两栏等比例流向。曲线两侧采样成可编辑的 PowerPoint 自由形状，无循环和多级自动寻路 |
| [SlidesGen-Bench](https://github.com/YunqiaoYang/SlidesGen-Bench/blob/main/eval/aesthetics_metrics.py) | harmony_score 的色相距离与饱和度权重，calculate_rmssd 的连续页面熵差 | 参考评价思路，另写色相圆统计和分区密度特征。没有照搬其打分代码、阈值或完整指标 |
| [CyberAgent 设计评价](https://github.com/CyberAgentAILab/Graphic-design-evaluation) | scatter_plot.ipynb 以图稿和扰动标识对齐人工与模型判断 | 借鉴按内容对齐的检验方式，未混用其海报数据和分数 |

数据由 ympan 与 AeSlides 作者发布，采用 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。本项目对数据进行了筛选、缩放、特征提取和拟合，随包分发拟合参数、代码和汇总值，未打包样本图。D3 的两份许可和署名保存在 agentic_presentation/vendor 下。视觉编码器使用 [Xenova 的量化 CLIP ViT-B/32](https://huggingface.co/Xenova/clip-vit-base-patch32/tree/6b7c523703ae26e39be4b03774966f8571c7f523)。

## 训练样本和检验

共 2,056 个候选，含 932 组明确偏好，91 组并列，10 张未配对。只对明确偏好页提取特征。再剔除 91 组缺前页标识的样本，剩 841 对。用第一个共同前页路径分为 117 组，同一组在一次验证中只落在一侧。这个键不能完全排除相似设计或同一作者跨组。每折独立计算中心、尺度和模型参数，发布时再用全部 841 对拟合一次。

每页由冻结的 512 维图像嵌入和 52 维色彩、边缘、留白、均衡特征表示。learn9.py 以正则化逻辑回归学习同页差异，分为总体偏好、排版和视觉元素三项。后两项以相应负面标记之和的相对大小为目标。核验结果见 validation.json。

| 按组五折验证 | 选对 | 比例 |
| --- | --- | --- |
| 总体偏好 | 538 / 841 | 63.97% |
| 固定 CLIP 提示语参照 | 406 / 841 | 48.28% |
| 双方均接近 16∶9 的总体偏好 | 64 / 107 | 59.81% |
| 同一宽屏子集的固定 CLIP 参照 | 59 / 107 | 55.14% |
| 排版细项有方向的配对 | 410 / 599 | 68.45% |
| 视觉与元素细项有方向的配对 | 206 / 342 | 60.23% |

宽屏样本要求双方宽高比与 16/9 相差小于 0.02。宽屏子集只多选对 5 对，画幅异常、空白或明显错误可能使总体任务更容易。固定提示语参照只用单页 CLIP 分差，不能代替 v8 的整套选版。该数据已用于训练，不能再将它作为独立的外部评测集。模型没有针对本次四份成稿调参。

## 参与选版的边界

工具先按内容结构生成候选。金额能核对时才画流向，预算金额为正且文字排得下才画树图。双端点图要求两组同类同单位数据，距离太近会直接拦截。区间图保留四分位数与样本量。阶段带对应有序行动。可用槽位和拒绝条件见 tools/press/compositions.py、brief.py、checks.py。图形尺寸依赖输入，颜色使用当前主题。新增组件没有固定页码。

tools/preference.py 读真实候选画面。总体、排版、视觉及元素的权重分别为 70%、18%、12%。tools/planner.py 使用同页中位数作为参照，视觉项总计最多增减 4.5 分。正文中偏好模型占视觉项的 72%，首尾页降至 24%，整套缩略总览只用 CLIP。硬性检查优先。tools/review_local.py 对候选做二次复核，成稿后测量记录在任务文件夹。

replay.py 中 head_changed 表示移除偏好项、其余打分和候选均固定时，重新进行整套初选后有差异的页。ranking_changed 移除所有视觉项。review_changed 对比初选与二次复核。它们与跨版本画面是否发生变化是四个不同的问题。

## 可选的研究复现

正常排版使用内置参数，无需下载样本。复现训练时，在安装了主程序及 vision 依赖的 AutoLayout 根目录执行以下命令。建议使用新的可写工作目录，数据和特征放在上一级的 v9-data，下载会访问 Hugging Face。

```powershell
python -m pip install duckdb httpx
python -m research.preference9.rebuild
```

已有可信缓存可以加 --offline。复现脚本对照发布版验证记录和参数，另写 v9-data/slide-preference.json，不覆盖应用参数。不同硬件和运行库可能引入浮点差异。重做成稿比较时，把对照目录放在 AutoLayout 同级，执行以下命令。

```powershell
python -m research.preference9.compare ../v9逐页对照
```

compare.py 读取逐页对照内嵌的 PowerPoint 实测画面，写出构图与复测.html 和核验/成稿同模型复测.csv。模型自身回看结果仅用于定位问题。
