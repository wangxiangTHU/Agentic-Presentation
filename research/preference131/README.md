# v13.1　跨页证据、商业叙事与模板检索

## 本轮拆解的 GitHub 源文件

| 上游文件 | 阅读时的 Git blob SHA |
|---|---|
| [jieba / textrank.py](https://github.com/fxsjy/jieba/blob/master/jieba/analyse/textrank.py) | `230e2a942c2446304ef8c191d305794672dc23be` |
| [dbt-utils / equality.sql](https://github.com/dbt-labs/dbt-utils/blob/main/macros/generic_tests/equality.sql) | `d7d7197cf02da16fdd4a150943fe8951232d28e7` |
| [dbt-utils / relationships_where.sql](https://github.com/dbt-labs/dbt-utils/blob/main/macros/generic_tests/relationships_where.sql) | `c35a380a8d49202581080297b39f5ca95c559bf1` |
| [tiktoken / core.py](https://github.com/openai/tiktoken/blob/main/tiktoken/core.py) | `530f8f59b7688f4ad5c591817e9181145293b36d` |
| [tiktoken / openai_public.py](https://github.com/openai/tiktoken/blob/main/tiktoken_ext/openai_public.py) | `02c9ee20fa186223145da1de759bdf001f1f1e1c` |

- dbt-utils 的 equality 将可比列投影后做两个方向的差集，relationships_where 用条件过滤和左连接定位缺少对应记录的键。narrative.reconcile 将前者适配为双向多重集差，保留重复行。年度工作规划以项目、负责组、验收标准为连接键，核验预警列出的组是否存在。先验证再引用。项目预算为全期申请额，首季开始的项目不能被当作第一季度实际支出。按相同负责人建立的提醒只表明责任组对应，不证明风险已经发生。
- 结巴 TextRank 使用加权无向图、稳定遍历顺序、阻尼 0.85 和十轮迭代。pattern_digest.rank 沿用该计算方法，把节点从词替换为去重后的单页结构，边只连接同一文件里相邻且通过筛查的页面。中心性只用于同等文本框距离、同等来源数时的排序，不作为审美真值。另存前后页类型计数，达到两次观察才提示常接页型。
- tiktoken 的 encode_ordinary 对摘要文本做本地 BPE 计量。o200k_base 的编码表按上游摘要值核验，只在本机存在已缓存的对应词表时启用。GUI 不下载词表，不上传原文。缺少可选依赖时显示 UTF-8 字节，不能把字节数作为实测 token 数。
- 上述为本轮增量。底层的 STORM 章节与证据分工、MarkItDown 分组遍历、Superset 差值与贡献计算以及 Metabase 条件匹配已在 v13 实现。来源链接和文件指纹见应用 research/preference13/README.md 或交付包内的基础来源.md。适用许可与声明随应用放在 agentic_presentation/vendor 目录。

## 决策过程与限制

1. auto.generate 先保留 input.json。insights 从能识别的原始字段计算差额、同比、预算完成率、已确认比例、增量份额与中位数差。每页保留可追溯的字段引用、计算和备注。
2. narrative.connect 以任务角色查找唯一参照页。季度、年度和渠道分项以相同单位的合计进行校验。工程单缺口还须与原因页相符。研究样本量只在各行人数相同且底稿明确为同一组时才加重复测量说明。若某跨页条件不满足，跳过相应连接，原有独立页仍以各自字段计算。建议检查 content-trace.json 中的 narrative.checks。
3. 年终总结突出转折与复盘，管理层简报突出净差额与尚待核实的金额，年初规划区分目标与投入申请，研究答辩区分组间汇总与个人变化。项目沿用底稿页序。行业规则来自已有行业问题库与 editorial.json，供复核口径使用。当前程序主要覆盖带标签的结构化中文底稿，不自动补充外部事实，未训练新的文案或视觉模型。
4. 标题、指标、行动项和脚注按槽位约束进入候选页面。三栏指标组件有脚注时上移正文，并同步调整色带、数字与分隔线。所有候选继续接受宽度、碰撞和视觉评审。未固定任何一页的模板编号。
5. 个人模板只影响可用候选的排序。同步程序抽取角色、结构、色板、字数档与证据类别。主库过滤非宽屏、缺少可测标题或两个文字框交叠面积达到较小框 55% 的结构。此筛查不等于人工判断设计质量。导入后元素仍由本地组件绘制，用户主色优先。默认模板库关闭。重新同步同一总目录可复用未变文件的解析缓存，并更新索引。

## 实测如何解释

正式对照复用 v12 底稿与渲染评审配置，不启用私人模板库。单独的隔离试验使用 v11 和 v12 已导出样例，8 份 62 页提取出 35 种结构，没有用户私人文件。对最终 265 个可用候选重放模板排序，有 22 页至少一个候选获得匹配分。计数不代表 22 页一定换版。测试文件只覆盖 6 种检索页型。

| 结构类别 | 详细 JSON | 精简摘要 |
|---|---:|---:|
| 论点与依据 | 515 | 98 |
| 收尾 | 333 | 69 |
| 核心指标 | 503 | 105 |
| 开场 | 394 | 81 |
| 分项构成 | 521 | 100 |
| 趋势对照 | 519 | 97 |
| 六次查询合计 | 2785 | 550 |

使用 o200k_base 对同一索引的每类前三个结果分别计数。精简版保留标题区域、句式、文本框数量、数字与配图数量、证据类别，省去逐元素坐标和字号明细。减少 80.25% 仅针对六次查询的摘要正文，不含消息包装、系统提示、用户底稿或回答。完全本地自动选版不需要调用语言模型。实测原始结果见 extraction.json，窗口测试见 ui-check.json。

## 复测

在应用目录执行。示例目录请换成自己有权使用的模板目录。若已建库，重复传入路径将按该路径重建当前索引。加 --dest 可在独立目录试验，主程序只自动读取默认的 design-library。

```powershell
python -m agentic_presentation.distill "D:\我的模板" --industry general --enable
python -m agentic_presentation.distill --query trend --boxes 12 --budget 160
python -m agentic_presentation.distill --query trend --boxes 12
python -m agentic_presentation.distill --disable
python -m agentic_presentation.auto samples/annual.txt --annual-mode annual_review --vision required --root runs/review
python -m agentic_presentation.auto samples/annual.txt --annual-mode annual_plan --vision required --root runs/plan
python -m agentic_presentation.auto samples/annual.txt --annual-mode annual_review --direction briefing --theme consulting --accent "#184D87" --vision required --root runs/brief
python -m agentic_presentation.auto samples/research.json --direction auto --vision required --root runs/defense
```

CLI 的 budget 只限制返回对象中的 text 值。额外的计量字段供调用端查看，外部模型如需参考摘要，仅发送 text 即可。可用 --keep-copy 关闭文案推导。
