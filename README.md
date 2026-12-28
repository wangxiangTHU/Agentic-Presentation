# Agentic Presentation

本地、模型无关的 PPT 工具。用户自己的 AI 负责内容、叙事、版式选择和视觉判断。
同一个宿主就能完成全部工作。服务端不需要模型密钥，也不调用模型 API。

## 先跑中文 Demo

在仓库根目录使用 Python 3.11 或以上版本，建议先激活虚拟环境。

```sh
python -m pip install -e ".[mcp,render,pdf]"
python -m examples.demo
```

- 默认寻找已安装的 Chrome、Edge 或 Chromium。缺少浏览器时执行
  `python -m playwright install chromium`，也可用 `PRESENTATION_CHROME` 指定可执行文件。
- 示例选择微软雅黑、Noto Sans CJK SC、苹方或文泉驿正黑。Linux 上可安装
  `fonts-noto-cjk`。导出后回读需要 PATH 中的 `soffice` 或 Windows 桌面版 PowerPoint。
- 示例使用虚构的仓库发货数据，按顺序创建三页、渲染、只改第二页标题、重新渲染、
  导出并检查。终端会打印工作区 ID、可编辑文件及对照图路径。
  对照图左侧是 HTML，右侧是 Office 实际回读结果。
- `complete: false` 表示审查尚未完成。示例不生成虚假的审查记录。
  缺少 Office 时仍能生成草稿，但没有回读证据就不能通过交付检查。

## 接入本地 MCP

将下列命令和参数填入宿主的 stdio 配置。可执行文件应指向安装依赖的 Python。
把示例中的目录替换为本机绝对路径，并为每个用户单独设置私有工作区。

```json
{
  "mcpServers": {
    "agentic-presentation": {
      "command": "/absolute/path/to/python",
      "args": ["-m", "agentic_presentation", "--root", "/absolute/path/to/tasks", "serve"]
    }
  }
}
```

使用 [宿主操作指引](skills/agentic-presentation/SKILL.md) 查看内容绑定、布局查询、
修改和审查流程。工具只返回当前请求相关的信息。MCP 回传结构化 JSON 和 PNG。
CLI 与 MCP 使用相同的 Pydantic 输入输出协议，CLI 只返回本地图片路径。

## 命令行

```sh
python -m agentic_presentation tools
python -m agentic_presentation call get_capabilities '{}'
python -m agentic_presentation call create_presentation_workspace '{"slide_count":1,"language":"zh-CN"}'
```

省略最后的参数可从标准输入读取 UTF-8 JSON。用 `--root` 时需放在 `call` 或
`serve` 前面。默认目录为当前路径下的 `.presentation-workspaces`。
只使用 CLI 时可以省去安装选项中的 `mcp`。

## 测试

```sh
python -m pip install -e ".[dev,render]"
python -m pytest -ra
ruff check .
```

CI 安装 Chrome、LibreOffice 和中文字体，并运行中文示例。
Python 和 JavaScript 的 MCP 用例检查同一份输入的协议行为。
用例中的审查结果仅用于验证状态转换，不能证明任何模型的视觉质量。

[实现边界](docs/implementation-boundaries.md) · [上游隔离验证](docs/reuse-checks.md) · [三个项目的源码与复现实验](docs/source-audit.md)
