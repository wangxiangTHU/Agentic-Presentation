# 让宿主控制设计

AI 决定一页要表达什么、画面中心在哪里、图片怎样和文字配合。工具保留原始内容，提供可追踪的调整建议、真实渲染和可编辑交付。先看 [10 页画布输入](../examples/art_direction.py) 和[一批页面的完整调用](../examples/studio.py)。这些坐标属于样例，服务端没有针对该题材的分支。

## 一个页面，两种入口

|输入|适用情况|行为|
|---|---|---|
|canvas.layers|已有构图、图片焦点或指定对齐关系|按指定图层编译，角色仅用于描述，跳过预设选版|
|components|有结构化内容，希望快速选版|按角色和内容容量筛选，允许锁定 layout_id|

可以在一份文件内混用。分配整稿时，画布页为 pinned，selected 为 null，原画布直接保留。预设页使用返回的 selected。两条路径都需要 put_slide、render_deck、export_pptx、实际审阅和 validate_deck。

## 画布输入

每页最多 80 个图层，按由后至前排列。单位为英寸，原点为左上角，宽屏尺寸 13⅓ × 7½，标准尺寸 10 × 7½。字体大小用磅。颜色用六位十六进制，或使用 foreground、background、muted、accent、inverse_accent 引用主题。页面可覆盖背景颜色。

- 图层都包含 id、kind、x、y、width、height。title 为标题文本框，绑定页面 title。其他非矩形图层的 id 一一对应 content 中的键。每个值只能出现一次。系统校验多余字段、重复标识、丢失值和错误的值类型。
- text 可设置 size、bold、align、color 和 font_family。逐框字体需在渲染机器上可用。未指定文字颜色且底色已知时，编译器会在主题前景对比不足时选择易辨识的颜色。明确指定的颜色保持原样，预检会报告对比度过低的情况。图片上的文字仍需看实际画面。
- image 使用工作区 assets 内的 PNG 或 JPEG 文件名。contain 完整显示，cover 按框裁切。focus_x 和 focus_y 取值 0 至 1，表示溢出画面的相对偏移。subject 指明原图中希望保留的矩形，left、top、right、bottom 均为原图比例。由宿主判断主体位置，不做人脸识别或自动语义分割。
- rect 使用 fill，可作为有意叠放的底色。over 列出允许相交的下层 rect 或 image 的 ID。两个文本框的重叠始终报错，即使文字颜色相同。检查范围是矩形框，系统无法保证前景未遮住照片中有意义的细节。
- bridge 绘制可编辑的瀑布图。使用有符号增量与整数单位，见[数据约定和渲染评价](design-direction.md)。
- bar 输入 label、value，统一使用非负数。一个页面的条形图按同一个最大值缩放，轨道宽度为 width 减去 label_width 和 value_width。轨道长度必须一致。导出是原生形状和文本框，数值调整由宿主通过内容补丁后重新导出。没有内嵌 Excel 数据表。

## 预检和修改

先将原始 plan 交给 preflight_canvas。传入 workspace_id 和 plans。默认用离线 Chromium 测量，缺少浏览器时可显式设 measure_text=false 进行估算。估算不能替代最终预览。工具不会写入幻灯片，也不会提交审查。

repair 默认关闭。开启后，逐页返回修改后的 plan、changes、lines、image_fit、warnings 和 blockers。changes 保留每个数值参数的修改前后值。locked=true 的图层不参与自动调整。修正策略如下。

1. 只有显式提供 x_guides、y_guides 才对齐左边或上边。默认吸附距离 0.06 英寸，可通过 snap 缩小或关闭。移动时检查边界和碰撞。
2. grow=true 可增加文本框高度，遇到下方内容就停止。设置 min_size 才能减小字号。允许的空间仍不够时报告阻塞，由宿主重新构图或分拆内容。
3. 对启用 balance 的左对齐多行正文，使用浏览器测量不同宽度下的实际断行。优先在标点或词边界处换行，尽量让数字与单位、keep_together 指明的短语一起出现。算法只在可用空间内搜索，不能保证每个短语永不换行。显式换行保持原样。文字内容不会添加隐藏字符。
4. 如果 cover 会裁掉指定主体，计算可行的偏移区间并选择中点。如果连完整主体都放不下，返回阻塞，建议改图框比例或使用 contain。此检查只涵盖裁切。
5. 接受建议后将返回的 plan 写入 put_slide。对已有页面需要 expected_revision。apply_slide_patch 可按 element_id 更换一个 value 或传入同 ID、同 kind 的完整 layer。修改后重新测量与渲染。未改动的页面可复用已有审查证据，旧的整稿导出会失效。

只有真实审阅才能做美学判断。ready 表示此次预检没有阻塞，complete 还需要逐页和导出后的全稿审阅。

## 同一材料的三条路径

```sh
python -m examples.direct --output .presentation-workspaces/direct.pptx --font "Microsoft YaHei"
python -m examples.warehouse --theme harbor
python -m examples.studio
```

三条路径共用 warehouse.plans() 中的标题、数据、说明和图片。使用已安装的中文字体。Linux 环境可以向 direct 传入 Noto Sans CJK SC。A 与 C 使用同一份 art_direction.drafts()。A 仅使用 python-pptx 和 Pillow 直接生成文件，B 沿用预设选版，C 使用预检、画布编译和导出。A 不调用 Agentic Presentation 服务。三条命令均可离线运行。

本次 Windows 样例核对了三份演示的 10 页、42 个非空文本框、6 张原始图片及 4 个条形或柱形的数值和长度。C 版调整了 17 个参数。其中 8 处宽度、5 处坐标、2 处裁切焦点、1 处高度和 1 处字号。第 3 页的纸箱与手部在裁切框内，第 4 页的四组数字和单位保持相邻，第 5 页的两段说明在逗号处换行。以上是特定素材和字体下的结果。

A 的直接写出只覆盖文件创建。B 与 C 还包含启动浏览器、预检、生成预览、PowerPoint 回读和对照图制作。三者的耗时不能直接解释为创作效率。A 与 C 的构图来自同一位作者，这项对照衡量的是排版修正和验证带来的变化。它没有评估不同模型的创意水平。
