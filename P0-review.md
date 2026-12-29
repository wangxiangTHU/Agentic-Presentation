# Agentic Presentation 自动排版

# v8　统一选版与本地视觉评审

在交付包中双击 `Start.cmd`，加载年度示例，选择用途和配色，点击「自动排版并生成」。保持「沿用 v6」未勾选。结束后界面会显示本地模型的复评页数和换版页数。点击「整套预览」查看成稿和候选，文件留在当前任务目录。人工换版会进入独立任务，并跳过自动视觉替换。

### 在另一台 Windows 电脑安装

需要 Python 3.11 或以上、本地 Chrome 或 Edge 和可用的中文字体。PowerPoint 桌面版提供实际字框检查。安装依赖需要联网，排版和本地图文评审不调用外部服务。压缩包附带本地模型，不含虚拟环境。通过 Git 检出时请按文件摘要另备本地权重。先解压到可写目录，在该目录运行

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[render,mcp,vision]"
.\.venv\Scripts\python.exe -m agentic_presentation.auto samples/annual.txt --annual-mode annual_review --vision required --root runs/review
.\.venv\Scripts\python.exe -m agentic_presentation.auto samples/annual.txt --annual-mode annual_plan --vision required --root runs/plan
.\.venv\Scripts\python.exe -m agentic_presentation.auto samples/annual.txt --annual-mode annual_review --direction briefing --theme consulting --accent "#184D87" --vision required --root runs/briefing
.\.venv\Scripts\python.exe -m agentic_presentation.auto samples/research.json --direction auto --vision required --root runs/research
```

### 决策由谁负责

- `tools/art_direction.py` 的 `design_deck` 保留严格槽位、主题和指定处理方式。`tools/automatic.py` 的 `compose_deck` 负责自由输入、专业图表和跨库候选。两者都通过 `tools/planner.py` 做内容意图判断、候选打分和整稿选择。两类接口允许的候选范围不同。旧版 v6 只在显式选择经典模式时使用。
- 内容完整、数字和单位、溢出与对比度由各入口的编译和检查程序负责。新评分看标尺、正负零线、双序列、文字大小、共同基线、视觉重心与色彩面积。页码所在行及底稿注明的来源与主体文字分开评估。序列优化衡量相邻标题、页码、内容密度、章节重复和首尾关系。版式名称和指定品牌色不在新评分函数的参数中。评分只用于同页候选比较。
- `tools/local_clip.py` 用本地 ONNX 图像和文字编码器对渲染画面与英文任务描述做余弦匹配。单页分差相对候选中位数计算，模型项最多增减 4.5 分。没有中文 OCR、文案重写、生成图片或独立的人类审美标注。小字号、事实、否定关系和商业偏好都不能靠此相似度判定。
- `auto.py` 在工作区内保存初选后，通过 `tools/review_local.py` 驱动合入的 `deck_vision.py`、`vision.py`。本地模式检查每页，选择最多两个有可用替代方案的页面复测。把真实渲染的两个方案随机放到左右两侧，判定函数只读取画面分数。单页有胜出者才比较整套，整套比较按 30% 总览、70% 变化页缩略图加权。差距不足、证据过期、锁定对象或失败的检查会阻止自动替换。日志中的 confidence 是阈值映射，不能当作统计概率。单张预读的 A 表示已收到唯一画面。仅有两个 margins 的轮次才是单页盲评。
- `auto.py` 把最终方案送往 PowerPoint。实际字框异常时恢复复评前版本，原流程允许再做一轮自动修复。导出后对成稿的模型测量只写入记录。MCP 客户端仍可通过有证据绑定的评审接口进行单页或整套复评。只调用设计工具会返回提案，不会擅自保存或导出。
- `--vision required` 缺少权重时中止，`auto` 在权重目录不存在时只测版面并说明原因，`off` 关闭模型。已存在的目录若缺文件、哈希不符或依赖异常，会显式报错。模型可放在 `models/clip` 或用 `AUTOLAYOUT_CLIP` 指向本地目录。采用 [Xenova 的 CLIP ViT-B/32 ONNX 版本](https://huggingface.co/Xenova/clip-vit-base-patch32/tree/6b7c523703ae26e39be4b03774966f8571c7f523)，上游见 [OpenAI 模型卡](https://huggingface.co/openai/clip-vit-base-patch32)。权重版本、文件摘要及全部提示语见 `tools/local_clip.py`。
- 任务文件夹有 `selection.json`、`visual-review.json`、`design-audit.json` 和 `qa`，含输入内容与预览，按原材料的权限保存。使用 `python -m agentic_presentation.replay 任务文件夹` 固定已保存候选和测量结果，复算去掉模型项后的初选，与原始初选和复评结果逐页核对。只支持未手选、未触发 Office 重排且有本地模型记录的工作区。
