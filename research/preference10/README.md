# 商务正文的构图与偏好判断

## 数据能支持什么结论

取 [Slides-Align 的公开人工排序](https://huggingface.co/datasets/Yqy6/Slides-Align/blob/main/README.md)，版本 2f50ac6674a506acb245275e58c8a452c00e6a14，作者 Yunqiao Yang 等，数据卡标为 MIT。[SlidesGen-Bench 论文](https://arxiv.org/abs/2601.09487) 说明了这些人类偏好数据的用途。排序对象是同一个题目下不同产品生成的整套演示，可能同时受到内容、图像和风格的影响。它不提供每页的专业设计师打分，也没有客户购买记录。

从工作汇报和商业计划中读到 145 条排名。其中 Quake 的 3 条排名没有对应的可用正文截图，明确排除。余下 142 份样本覆盖 21 个题目。去除首尾页，每份等距取最多 4 张正文。562 个采样位置对应 554 个不同文件摘要，没有完全相同的图片跨题目。保留同一套中真实发生的重复。未将原始页面、HTML 或演示文稿打包进工具。

将每页冻结的 CLIP 嵌入和色彩、密度、留白等特征先按稿件求均值。对同题排名不同的稿件构造差分，训练带正则化的成对逻辑回归，每题总权重相同。每次留出整个题目重新计算归一化参数和权重。最后一版使用全部题目训练。对照项为 v9 通用偏好模型在相同正文样本上的均值，不能代替完整的 v9 自动排版系统。

| 样本 | 题目 | 同题排序关系 | v9 判断正确 | 商务模型判断正确 | 差值及按题目重采样的 95% 区间，百分点 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 工作汇报 | 13 | 270 | 207 | 217 | +3.70（−2.58 至 +8.56） |
| 商业计划 | 8 | 144 | 112 | 111 | −0.69（−9.03 至 +8.67） |
| 合计 | 21 | 414 | 319 | 328 | +2.17（−2.93 至 +6.82） |

同题内有多组比较，不能按 414 个独立用户计算。diagnostics.py 以题目为单位重采样 20,000 次，区间跨零。产品来源、语言、照片和内容质量仍可能影响排序。商务模型只用于经营类正文，整套初选中每页相对同页中位数的贡献上限为正负 2 分。单页复评继续使用通用模型。关闭视觉模型时，两类偏好项都为零。单页采用均值模型的线性近似，逐页归一化与截断后不能视为原模型的整套胜率。

还读取了 [SlideAudit](https://github.com/zhuohaouw/SlideAudit) 2,400 份缺陷标注及对应元素描述。数据作者 Zhuohao Zhang 等，2025 年，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。按相同文字分组，要求至少三个文本框、对齐问题标签相反、两边均有强一致性且几何特征不同，只剩 3 对。留出检验未选对，含一次平局。程序不加载这组参数。只随包保留检验实现与汇总结果。

## 源码复用

| 项目和源文件 | 拆解和移植 |
| --- | --- |
| [D3 Bullet](https://github.com/d3/d3-plugins/blob/master/bullet/bullet.js)　39362b486a33a8f7f96c255e15c5b72467cc75ba | 读取 range、measure、marker 如何共用数值标尺，在 tools/press/board.py 中改为所有行共用一套刻度。柱表示第二组，竖线表示第一组，不额外编造阈值 |
| [D3 Scale](https://github.com/d3/d3-scale/blob/main/src/band.js)　88e1fbdf9f5c1953ffb756a97f55a544841c08c8 | 移植 band.rescale 的步幅、内间距和中心对齐公式，作用于行、分栏与责任箭头 |
| [D3 Shape](https://github.com/d3/d3-shape/blob/main/src/offset/diverging.js)　45a5fff6ea7a9d4011e8fe5c62005092e78e299a | 结合 [stack.js](https://github.com/d3/d3-shape/blob/main/src/stack.js) 的序列处理，分别累计正负项，按真实金额构造同一零点两侧的区段。标签装不下时拒绝此构图 |
| [SlidesGen-Bench](https://github.com/YunqiaoYang/SlidesGen-Bench/blob/main/eval/aesthetics_metrics.py) | 延续 v9 对色相聚合、页面信息量和顺序变化的独立实现。此轮直接使用该项目的人工排序数据，未复制其整套评分代码 |
| [DeckBench](https://github.com/morgan-heisler/DeckBench/blob/main/analysis/analyze_multiturn.py) | 查看 compute_baseline_relative_rate 和 comput_delta_per_turn 的对齐逻辑，按相同场景、页序和标题核验基线。采用绝对差，避免以接近零的视觉分数作分母 |

D3 署名与许可见 agentic_presentation/vendor 下 d3-plugins-LICENSE.txt 与 d3-scale-shape-LICENSE.txt。组件只用 PowerPoint 原生文本框、矩形、渐变和可编辑路径。图表数据来源是正文输入，图形没有绑定 Excel 工作表。

## 选版分工

- press/brief.py 和 press/compile.py 负责候选。管理层简报可以检索年度数据组件，经典模式、锁定样式和照片分支保持独立。
- press/checks.py 复核区间、刻度、面积和正负贡献。encoding.py 根据图形几何识别额外数据关系，检查图形比例、标线、对应数字和分组依据。判分不接收候选名字。通过检查的补充表达最多增加 4 分，文字分组最多增加 3.75 分。
- planner.py 平衡可读性、信息表达、视觉偏好和相邻页重复。简报对大面积深底与高饱和铺底有额外扣分。review_local.py 避免复评把相邻不同话题重新改成相同的大色块。replay.py 重新计算移除商务模型、通用偏好或全部视觉项之后的选择。
- 交叉验证在不同产品的稿件间做比较，不直接等于同一引擎内部候选的选择质量。颜色受用户主题控制。成稿内部复测也不能替代独立评审。

## 可选复现

排版不依赖训练目录。以下命令仅用于研究复现，在装好 vision 依赖、可写且上级目录没有同名缓存的 AutoLayout 根目录执行。先取得标注和元素位置，再按固定摘要下载正文采样。

```powershell
python -m pip install httpx
git clone --filter=blob:none --no-checkout --sparse https://github.com/zhuohaouw/SlideAudit.git ../v10-data/SlideAudit
git -C ../v10-data/SlideAudit sparse-checkout set data/annotations data/descriptions
git -C ../v10-data/SlideAudit checkout 642d490b7c1d2e78a50a631bfd359433397f3ecf
python -m research.preference10.fetch
python -m research.preference10.learn
python -m research.preference10.diagnostics
```

输出位于 ../v10-data，训练不会改动程序正在使用的 vendor/business.json。validation.json 与 diagnostics.json 保存分题验证和缺失样本。可用 python -m research.preference10.compare ../v10逐页对照 复测解压后的交付文件。
