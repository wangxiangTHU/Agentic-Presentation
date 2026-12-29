# v11 商务简报与版式选择

## 确认复用的源码

从 GitHub 读取下列实现后，在现有 Python 排版、训练与核验流程中移植其计算逻辑。运行时沿用本地模型、PowerPoint 文本框和原生形状，无需 Node、scikit-learn 或网络。表中哈希是读取到的文件对象标识，分支链接可能更新。

| 源码 | 文件对象 | 在工具中的用法 |
|---|---|---|
| [observablehq/plot/src/marks/bar.js](https://github.com/observablehq/plot/blob/main/src/marks/bar.js) | `686c0184605182a9de950aee61ad9e5d9ec2746b` | BarX 以两端点中较小的值为起点，宽度取绝对差再扣内缩。meeting.interval 使亏损和超额共享一条零线。 |
| [d3/d3-shape/src/offset/expand.js](https://github.com/d3/d3-shape/blob/main/src/offset/expand.js) | `965bea1e9d9d0337fc5c81f706c63aeb01f87fce` | 将核对过的分项除以总额得到占比。只在有凭据且分项为正时绘制。 |
| [d3/d3-shape/src/offset/none.js](https://github.com/d3/d3-shape/blob/main/src/offset/none.js) | `d8e11dcbc7c81f5f5f0acfc3aaf961cdf77571e6` | 把各段首尾衔接。meeting.expand 只保留一组数据，checks 从累计金额独立反算边界。 |
| [scikit-learn/scikit-learn/sklearn/ensemble/_bagging.py](https://github.com/scikit-learn/scikit-learn/blob/main/sklearn/ensemble/_bagging.py) | `86692e9eb56b7e5c33d3553399f2f7bb2156c9b2` | 抽取有放回的索引，并用 bincount 将重复数转成权重。抽样对象改为完整题目，题内所有比较共享该题的权重。 |
| [scikit-learn/scikit-learn/sklearn/model_selection/_split.py](https://github.com/scikit-learn/scikit-learn/blob/main/sklearn/model_selection/_split.py) | `35737aa0f8d2d346afdf78bb64b9217ed4ba73a4` | 按唯一组值生成互斥留出集。每折重算归一化和参数，测试题目不参与拟合。 |

对应许可在 agentic_presentation/vendor 下的 plot-LICENSE.txt、d3-scale-shape-LICENSE.txt 和 scikit-learn-LICENSE.txt。完整的 PPT 模板、参考图或其他产品的视觉素材均未进入组件库。

## 工具怎样区分阅读场景

1. tools/press/brief.py 按输入字段与需求识别候选。简报有核心指标、并列指标、两序列差额、分项与合计、缺口构成、行动清单六种构图。其中五种可再生成一份带单个浅色区的候选。规划页多一个金额和占比同行的预算候选。原有候选继续竞争。
2. tools/press/meeting.py 保留底稿中的每项原文。成对数据必须同序，正负共用单位。分项合计、条形端点、百分比和行位置由 tools/press/checks.py 复算。过窄区间、显示不下的图例、无法验证的构成需回退。预算合计已完整写入标题时无需重复一次。
3. tools/encoding.py 识别与正文对应的真实标尺。tools/planner.py 对简报检查紧凑页眉、留白、浅色分区与内容的对齐。年报沿用更大面积色块，便于远距离演示。版式名称、页号、具体公司和固定色值不参与加分。tools/review_local.py 防止通用模型复评撤掉数值标尺，或用同一图形连续讲两个不同问题。
4. 选择“咨询简报”后，桌面预览和实际生成都可检索简报候选。排版失败保留拒绝原因。指定模板或经典模式沿用原有规则。

## 商务模型的判断边界

沿用 v10 已整理的 [Slides-Align 人工排序](https://huggingface.co/datasets/Yqy6/Slides-Align/blob/main/README.md)，数据版本 2f50ac6674a506acb245275e58c8a452c00e6a14，142 份演示、21 个主题、554 份不同正文截图、414 对同题排序。人工标注对象是整套稿件。中国企业管理层对单页的偏好仍缺少直接标签。数据清单生成和抽样说明见 [v10 数据说明](../preference10/README.md)。

research/preference11/learn.py 同时训练单模型和 31 个按主题重采样的线性排序器。脚本会核对单模型参数与 v10 一致。每个成员使用相同特征，在同页候选中扣除本成员的中位分数。tools/consensus.py 只有在至少 25 个成员都比基准高 0.06 或都低 0.06 时才投票。取保守分位值乘 1.6，最终限于正负 2 分。阈值是设计选择，未经人工概率校准。该项只影响经营类正文初选。封面、结尾、研究答辩不受这项评分影响。

| 整题留出实验 | 观察 |
|---|---|
| 414 对全部给出方向 | v10 正确 328 对，31 个模型的中位判断正确 327 对 |
| 允许弃权 | v11 判断 340 对，命中 283 对。v10 在相同的 340 对上也命中 283 对 |
| 每折额外轮流剔除 5 个训练题目，各重训一次 | 2,070 次比较中，v10 翻转 20 次，只取集成中位数翻转 24 次 |
| 两次都达到门槛 | 1,664 次可比较结果中 v11 和 v10 都没有翻转。另有 36 次从有判断变为弃权 |

这表明弃权有效筛出了部分不稳定判断。不能据此推断原始模型更准确。validation.json 给出逐题结果。stress.py 在相同的合格候选上，先读取原预览，再在内存中用 JPEG 质量 85 重编码一次。两版都使用这组图，逐对比较和整页相对中位数分别统计。两两比较会共享候选，统计量并不独立。诊断阶段只读工作目录，不回写模型或改动选版。

## 运行

在 AutoLayout 目录按主 README 安装环境。对照中三个经营场景共用 samples/annual.txt。管理层简报沿用 v10 的咨询主题和主色，答辩单独沿用 research.json。以下命令每次写入新的空目录，保留每轮记录。

```powershell
python -m agentic_presentation.auto samples/annual.txt --annual-mode annual_review --vision required --root runs/demo/annual_review
python -m agentic_presentation.auto samples/annual.txt --annual-mode annual_plan --vision required --root runs/demo/annual_plan
python -m agentic_presentation.auto samples/annual.txt --annual-mode annual_review --direction briefing --theme consulting --accent "#184D87" --vision required --root runs/demo/briefing
python -m agentic_presentation.auto samples/research.json --direction auto --vision required --root runs/demo/research
python -m research.preference11.stress runs/demo
```

验证成稿时，使用 python -m research.preference11.diagnose 和 python -m research.preference11.compare，最后一个参数为已解压的 v11逐页对照 文件夹。前者用 32 × 18 等分网格计算两张成稿灰度覆盖分布的余弦相似度，并统计 PPT 原生形状。后者用同一模型分别读两版成稿。上述指标用于诊断，不能替代专业用户盲测。仅重训需要另备 ../v10-data 下的 manifest.json 和 feature-v1 特征，或相应原始样本。数据未随安装包再分发。
