# 从源码到可编辑幻灯片

以下是本轮在 GitHub 仓库页面看到的约数。星数会变动，只用来筛选值得拆解的项目。最终采用与否看中文覆盖、导出能力、运行成本和许可。

| 项目 | 仓库星数 | 实际运行版本 | 用在什么地方 |
| --- | ---: | --- | --- |
| [Pretext](https://github.com/chenglou/pretext) | 5.13 万 | 1.0.0 | 对同一段中文测量多种行宽 |
| [Apache ECharts](https://github.com/apache/echarts) | 6.81 万 | 6.1.0 common | 读取柱体、分组、堆叠和扇区坐标 |
| [Smartcrop.js](https://github.com/jwagner/smartcrop.js) | 1.30 万 | 2.0.5 | 按画框比例选择原图的可见部分 |
| [OpenCV](https://github.com/opencv/opencv) | 9.22 万 | 本机 opencv-python-headless 5.1.0.95 | 根据已渲染页测量视觉重心、局部密度和大图标题背景 |

## 中文排印

上游 [layout.ts](https://github.com/chenglou/pretext/blob/v1.0.0/src/layout.ts) 中的 prepareWithSegments 保留分段、字宽和词边界信息。layoutWithLines 重用准备结果，借助 [line-break.ts](https://github.com/chenglou/pretext/blob/v1.0.0/src/line-break.ts) 遍历断点。一次准备可以试多种行宽。

[studio.js](studio.js) 从原有宽度逐次收窄 2 像素，最多缩至原宽的 72%。对比等行数方案，检查数字与单位、中文标点、中文词边界、孤字和各行长短。只将收益足够的方案传给 [studio_lab.py](../tools/studio_lab.py)，保留原句、字号和对齐。锁定文字、手动分行、特殊字距和竖排保留原设定。正文溢出时重试原行宽。输出时在 [pptx.py](../engines/pptx.py) 写入中文语言、东亚换行与悬挂标点设置。换电脑或发生字体替代后仍可能重排。

## 咨询图表

上游 [barGrid.ts](https://github.com/apache/echarts/blob/6.1.0/src/layout/barGrid.ts) 计算类目内的组宽和起点偏移，再利用坐标轴将数据值投影到绘图区。[dataStack.ts](https://github.com/apache/echarts/blob/6.1.0/src/processor/dataStack.ts) 按类目或原始索引建立堆叠。[pieLayout.ts](https://github.com/apache/echarts/blob/6.1.0/src/chart/pie/pieLayout.ts) 计算扇区起止角与半径。

工具创建不可见的离线 ECharts 图，关闭动画，从 getItemLayout 读取上游真实几何。横条、竖柱、成对条形、堆叠柱、构成环和变化瀑布分别生成独立形状和文本框。瀑布基线、差额和勾稽校验由本地 Decimal 运算完成，透明底柱与可见差额柱交给 ECharts 堆叠。最终逐项核对长宽或圆心角与原数值比例，再输出 PPTX。零变化保留标签与连接线。

只有“构成”启用构成环，“拆解”或 JSON 标签“可加总”启用累加。普通双系列不会自动相加。用户需确认各项互斥且统计口径一致。柱和标签可以独立编辑，没有绑定 Excel 工作表，数据变更后应重新生成。

## 杂志图文

上游 [smartcrop.js](https://github.com/jwagner/smartcrop.js/blob/v2.0.5/smartcrop.js) 先检测边缘和饱和度，再用 importance 计算画面中心、边缘与三分位置的权重。score 为候选区域打分，topCrop 保存优胜窗口。这里禁用肤色权重，固定缩放，只选择裁切位置。

工具按原图剩余可移动距离把 topCrop 转为水平或垂直焦点，交给现有 PPTX 图片裁切接口。用户指定的焦点、主体边界、锁定图、完整显示模式优先。摄影跨页、竖排题签和刊物数字层级由 [artboard.py](../tools/artboard.py) 实现。算法无法理解哪一件展品最重要，必要时在输入里指定 subject。

## 渲染评价

OpenCV 的 [Canny 实现](https://github.com/opencv/opencv/blob/5.1.0/modules/imgproc/src/canny.cpp) 提供梯度、非极大值抑制和双阈值边缘连接。另核对了 [moments 的实现](https://github.com/opencv/opencv/blob/4.x/modules/imgproc/src/moments.cpp)。工具在缩至 640 × 360 的渲染图上统计 8 × 6 网格内的边缘密度与重心。表格和数据图允许更高密度，刻意偏置的图文页不因重心偏移受罚。满幅图另在隐藏文字后检查标题区边缘。

这些指标会影响合格候选的相对顺序。字形对比度、重叠、文字溢出和图片主体边界仍有独立检查。引擎显式偏好用户所选风格。上述分数是工程启发式评价，无法替代品牌判断，也没有经用户付费偏好训练。

每份 selection.json 的 trials 提供 source、native_shapes、preference、rejected 和 diagnostics。pretext_checked 与 pretext_adjusted 表示实测和调整的文字框数，crop_x 和 crop_y 表示裁切焦点，peak_edge_fraction 与 density_cost 表示局部最高密度及扣分，title_backdrop_edges 记录标题背景边缘比例。

## 分发与复现

- Pretext 的 [许可](pretext-LICENSE.txt) 和上游数据声明随包附带。用 esbuild 0.28.2 执行 `esbuild dist/layout.js --bundle --format=iife --global-name=Pretext --minify --outfile=pretext-1.0.0.min.js`。校验值为 `5F46A671BB9198648E112EECDBEEF2B0D4A3C4D718BF9A895D132870CF860159`。
- Apache ECharts 的 [许可](echarts-LICENSE.txt)、[NOTICE](echarts-NOTICE.txt)、[D3 许可](echarts-LICENSE-d3.txt) 与 [ZRender 许可](zrender-LICENSE.txt) 随包附带。运行文件来自 echarts@6.1.0 的 dist/echarts.common.min.js。校验值为 `61F13280ABA3161F77FC801BF5F9C786F55F10432153A0683FC5CC0700B013D5`。
- Smartcrop.js 的 [许可](smartcrop-LICENSE.txt) 随包附带。运行文件来自 smartcrop@2.0.5。校验值为 `FBC74CD1EDD245B335AF2404B5B55E29DCA3F0C22053A4B6027DF1AE05C340C7`。
- 以上校验值使用 SHA-256。OpenCV 通过 Python render 依赖安装，未把运行库二进制复制到本包。没有 OpenCV 时保留既有检查，跳过边缘指标。
- 查看[上一轮的 Slidev 和 AntV 接入记录](SOURCES.md)。所有预览均从大纲和原始配图生成。
