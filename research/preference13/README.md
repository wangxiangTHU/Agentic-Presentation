# v13　从底稿提取可核对的结论

## 实现与来源

核读下列 8 个代码或配置文件。文件指纹为 GitHub 返回的 blob SHA，链接指向上游分支。项目使用本地 Python 重写规则，未将整套上游应用、在线检索、远程模型或训练集嵌入演示工具。

| 文件 | 阅读版本 |
|---|---|
| [markitdown / _pptx_converter.py](https://github.com/microsoft/markitdown/blob/main/packages/markitdown/src/markitdown/converters/_pptx_converter.py) | `76cf7751bcde0ba584845bf03d615dc959affb5a` |
| [storm / article_generation.py](https://github.com/stanford-oval/storm/blob/main/knowledge_storm/storm_wiki/modules/article_generation.py) | `6289c7aa190e6b3d6b7d8aae52e2240b19e18ae8` |
| [storm / article_polish.py](https://github.com/stanford-oval/storm/blob/main/knowledge_storm/storm_wiki/modules/article_polish.py) | `171054dbb4117855cbfdaeb0886cec6c8f40b13d` |
| [storm / outline_generation.py](https://github.com/stanford-oval/storm/blob/main/knowledge_storm/storm_wiki/modules/outline_generation.py) | `a96c79783b3a848a8527ca551be6cb566a69ac02` |
| [superset / contribution.py](https://github.com/apache/superset/blob/master/superset/utils/pandas_postprocessing/contribution.py) | `b9c85c3f4efc62a1f5637106c40a78882d8850a5` |
| [superset / compare.py](https://github.com/apache/superset/blob/master/superset/utils/pandas_postprocessing/compare.py) | `b287abb3bf0b93bfdbb80ef19a0222a852ddbf1c` |
| [superset / cum.py](https://github.com/apache/superset/blob/master/superset/utils/pandas_postprocessing/cum.py) | `e022412438450bcf3bb6340fc818293cdbc66762` |
| [metabase / TransactionTable.yaml](https://github.com/metabase/metabase/blob/master/resources/automagic_dashboards/table/TransactionTable.yaml) | `0a5fea14804d654fc195b748f2a3ed7c53ec947c` |

- **Microsoft MarkItDown** 的 PPTX 转换器按顶部和左侧坐标排序，逐层处理分组，并把表、图与讲者备注分开读取。这里在 `distill.shapes` 中复用遍历顺序，累积组内缩放和平移。直接读取 OOXML 关系与占位符，不解包执行，不抓取外链，不保存原句、媒体或讲者备注。
- **Stanford STORM** 的提纲、章节取证、导语与去重过程分别位于三个模块。这里把章节缩小成单页，在 `insights.intent / headline / enrich` 中按任务选择论点、引用底稿字段、写出推导并过滤重复提示。原有页序由底稿决定，系统不会擅自调换业务章节。没有运行原项目的在线写作模型。
- **Apache Superset** 的 compare、contribution 和 cum 处理差值、相对变化、占比及累计量。`insights.compare` 将算子改为 Decimal，增加标签顺序校验、分母为零时留空、跨正负增量时不报份额。比例按百分点比较。季度累计只对有预算与实际语义的年度单季数据启用。
- **Metabase X-ray** 的交易自动仪表盘用字段条件、维度和指标决定可以问哪些问题。仅借鉴这种分工。行业与场景采用现有 guidebook，`vendor/editorial.json` 增加零售、制造、软件、研究和通用口径提醒。行业知识属于核对建议，不能充当真实业绩或外部证据。没有复制 Metabase 的代码或配置。
- MarkItDown 和 STORM 的 MIT 声明，以及 Superset 的 Apache 2.0 许可与 NOTICE 位于应用的 `agentic_presentation/vendor` 中。

## 如何运行

在 AutoLayout 目录安装依赖后执行。Windows 需要本机 PowerPoint 和 Chrome 或 Chromium 才能复现这批回读。默认主流程无远程写作模型调用。演示用的是随项目提供的模拟数据。

```powershell
python -m agentic_presentation.auto samples/annual.txt --annual-mode annual_review --vision required --root runs/review
python -m agentic_presentation.auto samples/annual.txt --annual-mode annual_plan --vision required --root runs/plan
python -m agentic_presentation.auto samples/annual.txt --annual-mode annual_review --direction briefing --theme consulting --accent "#184D87" --vision required --root runs/brief
python -m agentic_presentation.auto samples/research.json --direction auto --vision required --root runs/defense
```

- 自动模式在生成版式候选前调用内容分析。`--keep-copy` 可关闭此步骤。MCP 的 compose_deck 另有 `develop_content` 参数，默认关闭以兼容原调用。经典模式与点名模板保留原文。只对匹配的结构化输入做推导，通用散文、图片和不明口径不会被补成行业数据。
- `input.json` 是解析底稿。`edited-story.json` 为排版输入。`content-trace.json` 包含结论、引用字段、逐页备注、数字过程及核对建议。`selection.json` 与 `visual-review.json` 记录构图和本地视觉判断。可编辑 PPTX 导出后，如修改数值，应从底稿重新运行。
- 案例中三份经营文件共享年度底稿，研究答辩沿用研究样本。比较采用 v12 原导出与 v13 在相同输入下的最终 PowerPoint 预览。未启用私人模板库。模型 design_value 用于观察画面差异，不是内容正确率，未将其转成百分制。
- 检查对照包可用 `python -m research.preference13.compare "逐页对照包目录"`。程序核对两版标题与新增正文、脚注是否实际存在于 PPTX，并将同一版模型的回读结果、备注和截图并列。需保留包内的核验目录与逐页对照.html。

## 本地模板蒸馏

1. 启动 TemplateLab.cmd，先选行业。混合用途可选通用。选择一个包含所有模板的总文件夹，允许子文件夹。勾选“允许自动选版参考此库”即生效，取消可停用。
2. 本地读取 PPTX、POTX、PPTM、POTM。读取演示文档和主题 XML，遍历可识别文字、分组、表、图表和图片槽。统计标题位置、字号、观察字数档、标题句式、证据类型、色板与版面。标题识别与内容分类是启发式判断。图片不会做 OCR，旧式 PPT、加密文件和纯截图可能被跳过。旋转、复杂 SmartArt、母版继承和字体替代可能影响结果。仅使用有权分析的文件。
3. SHA-256 做文件去重与本地增量缓存。每次成功同步将当前索引替换为所选目录的结果，未变化文件复用缓存。若没有任何可识别结构则保留旧库。缓存保留匿名结构及文件指纹。彻底清空时可在关闭软件后移除本地 design-library 文件夹，源模板不会被改动。
4. 自动排版按行业及页型过滤宽屏结构，再按文本框数量和样本数检索最多 3 条。版式排序会参考标题坐标、文本量、大号数字位置数量等，最多加 2 分。可在 selection.json 的 template_matches 与 template_vote 检查。用户配色、原始数据、字框检查优先。句式分类与证据类型保存在摘要中，仅供检索参考。库不会自行把示例的行业结论或数值写进客户 PPT。
5. 本机分析和选版不需要把模板送给大模型。可选查询会按 UTF-8 字节限制输出，默认至多 1500 字节。字节数不等同 token 数。extraction.json 是用八份历史导出在隔离目录重建两次、对实际候选进行试算的记录，不是对用户尚未提供的私有模板的质量评价。色板计数包含页面实用色与主题 XML 的去重组合。

```powershell
python -m agentic_presentation.distill "D:\我的模板" --industry general --enable
python -m agentic_presentation.distill --query trend --boxes 12
python -m agentic_presentation.distill --disable
```
