# Dashi 12 套主题、1,020 个页面的源码与实测

本次按页面键核对注册表、清单、元数据与运行组件。1,020 个键在静态 React 渲染和离线 Chromium 挂载时均有输出。相同结构名跨主题出现，去重后得到 689 个 slot 字符串。这个数字不能直接当作独立构图数。

[上游固定版本](https://github.com/chuspeeism/dashi-ppt-skill/tree/d2b75389ca056a3a8fb5b997b79a098acce0c189) 为公开发行包 0.4.14。[构建记录](https://github.com/chuspeeism/dashi-ppt-skill/blob/d2b75389ca056a3a8fb5b997b79a098acce0c189/skills/dashi-ppt/project/distribution-source.json) 指向 4861688b7c2d09d125780a3a7824e77a35e39258。公开目录有原始辅助源码和主题元数据，页面组件主体以 12 个编译后的 ES 模块提供。这里读取了实际运行函数和控件，并执行了浏览器包。无法由这些材料还原 1,020 份作者手写的 JSX。

## 逐主题结果

“数量”和“长度”分别统计带数组数量绑定、带长度绑定的页面。“可放图”要求有支持初始写入的图片槽。后三列统计能精确接收指定图片数的页面，列间有交集。“上下文”表示注册了图片 React Context。“覆盖”表示存在主题专用的默认值或控件覆盖。

|主题|页数|数量|长度|可放图|1 张|2 张|3 张|上下文|覆盖|
|---|---:|---:|---:|---:|---:|---:|---:|:---:|:---:|
|01 轻拟态风|84|80|3|23|22|20|11|有|无|
|02 炫光紫绿风|74|67|4|18|18|10|7|无|有|
|03 深浅代码风|77|44|0|15|14|12|5|有|有|
|04 玻璃糖果风|74|61|3|22|22|13|10|无|有|
|05 色谱图表风|94|90|0|32|32|31|17|无|无|
|06 深色图谱风|83|77|0|40|40|39|2|有|无|
|07 冷白调研风|71|64|0|21|21|19|3|无|无|
|08 黑金实验风|84|81|0|37|37|37|34|有|无|
|09 深蓝杂志风|111|102|7|27|20|21|24|有|无|
|10 金色指数风|95|72|3|25|19|12|11|有|无|
|11 高能增长风|87|69|2|32|29|10|9|有|无|
|12 声波霓虹风|86|64|0|34|21|8|11|无|无|
|合计|1020|871|22|326|295|232|144|7 套|3 套|

4、5、6 张图的精确可用页面分别有 92、42、26 个。326 个图文页面中有 31 个不能只给一张图。主题 06 有 39 个双图候选，到三张时只剩 2 个。主题 08 则仍有 34 个。先选色调、再强行塞入图片会浪费大量候选。适合的顺序是先用素材数量、图片与说明的对应关系做硬筛选，再看裁切和整稿风格。

## 从页面键到实际画面

1. [注册表](https://github.com/chuspeeism/dashi-ppt-skill/blob/d2b75389ca056a3a8fb5b997b79a098acce0c189/skills/dashi-ppt/project/scripts/workflow/theme-registry.mjs#L60-L85) 将主题页面与清单关联。[填充检查](https://github.com/chuspeeism/dashi-ppt-skill/blob/d2b75389ca056a3a8fb5b997b79a098acce0c189/skills/dashi-ppt/project/scripts/workflow/inspect-fillplan.mjs) 和 [媒体槽检查](https://github.com/chuspeeism/dashi-ppt-skill/blob/d2b75389ca056a3a8fb5b997b79a098acce0c189/skills/dashi-ppt/project/scripts/workflow/media-slots.mjs#L20-L46) 给出字段、数组、数量键、是否可预填及接受类型。一个槽定义可以接收一整个数组。879 个页面含数组，871 个带数量绑定。两类统计不等同。
2. [规范化](https://github.com/chuspeeism/dashi-ppt-skill/blob/d2b75389ca056a3a8fb5b997b79a098acce0c189/skills/dashi-ppt/project/src/components/themes/canonical-metadata.mjs#L13-L46) 把默认值和控件覆盖合并，调整取值范围。[主题注册生成器](https://github.com/chuspeeism/dashi-ppt-skill/blob/d2b75389ca056a3a8fb5b997b79a098acce0c189/skills/dashi-ppt/project/src/components/themes/theme-registry-codegen.mjs#L8-L41) 区分主题覆盖和图片上下文。主题 02 定义色板，03 结合装饰和 3D 预设，04 使用 accentTone。没有上下文的主题也能走直接传参路径。
3. [主题 01](https://github.com/chuspeeism/dashi-ppt-skill/blob/d2b75389ca056a3a8fb5b997b79a098acce0c189/skills/dashi-ppt/project/src/components/themes/theme01/source/slides/theme.js) 在局部容器内定义字体、颜色和样式，字体由宿主提供。[主题 12](https://github.com/chuspeeism/dashi-ppt-skill/blob/d2b75389ca056a3a8fb5b997b79a098acce0c189/skills/dashi-ppt/project/src/components/themes/theme12/source/src/swTheme.js) 则把取色数据交给组件内联消费，允许逐页覆盖强调色。主题 03 另有 [基础预设](https://github.com/chuspeeism/dashi-ppt-skill/blob/d2b75389ca056a3a8fb5b997b79a098acce0c189/skills/dashi-ppt/project/src/components/themes/theme03/source/src/presetBase.js) 与 [三维预设](https://github.com/chuspeeism/dashi-ppt-skill/blob/d2b75389ca056a3a8fb5b997b79a098acce0c189/skills/dashi-ppt/project/src/components/themes/theme03/source/src/preset3d.js)。视觉变化还涉及排版尺度、装饰图层、媒体位置和明暗关系。
4. [页面外壳](https://github.com/chuspeeism/dashi-ppt-skill/blob/d2b75389ca056a3a8fb5b997b79a098acce0c189/skills/dashi-ppt/project/src/components/themes/index.jsx#L7-L60) 把页面键、控件、默认值挂在根元素。[浏览器运行时](https://github.com/chuspeeism/dashi-ppt-skill/blob/d2b75389ca056a3a8fb5b997b79a098acce0c189/skills/dashi-ppt/project/src/components/themes/client-runtime.jsx#L1121-L1164) 合并外部输入，按数量补齐数组，注入媒体 API 和对应 Provider，同步挂载 1920 × 1080 根节点，再绑定媒体来源。[主题 04 图片槽](https://github.com/chuspeeism/dashi-ppt-skill/blob/d2b75389ca056a3a8fb5b997b79a098acce0c189/skills/dashi-ppt/project/src/components/themes/theme04/source/image-slot.js) 处理填充、适配与位置。只检查静态 img 会漏掉大量路径。
5. [整稿分配](https://github.com/chuspeeism/dashi-ppt-skill/blob/d2b75389ca056a3a8fb5b997b79a098acce0c189/skills/dashi-ppt/project/scripts/workflow/layout-allocation.mjs#L1-L113) 在可用候选间控制重复。[内容投影](https://github.com/chuspeeism/dashi-ppt-skill/blob/d2b75389ca056a3a8fb5b997b79a098acce0c189/skills/dashi-ppt/project/src/variant-materializer.mjs#L7-L37) 根据源标识重取值。将图片和说明绑到固定源标识，换版时才能检查内容是否仍完整。

## 三个图文组件

|页面键与布局|运行时的联动条件|对排版的启发|
|---|---|---|
|theme01_page076 · filmstrip|imageSlotCount 控制 2 至 5 张图片，另有说明数组|给图注预留独立行高，数量先校验|
|theme04_page041 · gallery|mediaCount 可取 1 至 4，另有 mediaLayout、focusIndex、showCaptions|主次顺序、焦点、图注可见性分别处理|
|theme09_page024 · storyboard|imgCount 接收 3 至 6 张，另有 shots 数组|一张图不能填分镜，图少时改用独立照片版式|

## 运行验证与反例

静态探针为 1,020 个运行组件分别执行 React 18.3.1 的 renderToStaticMarkup。614 页含绝对定位，430 页含 SVG，60 页有静态 img。共有 241 条控制台提示，其中 useLayoutEffect 165 条、defaultProps 74 条，未识别的 DOM 属性和列表键各 1 条。静态生成没有抛出异常。此步不验证布局外观。

浏览器探针在离线 Chromium 逐主题加载相应的 imported-theme-runtime 包，逐页挂载、注入不同来源的微型测试图、读取图片节点或背景图，再释放组件。统计的是 1 到 6 张范围内通过上游精确容量检查的 831 种页面与数量组合。两个页面有两种输入字段，本轮使用各自首个可预填字段。未测试视频、交互编辑、所有控件排列或 6 张以上的容量。

- 同步返回时，762 组已能读到全部独立图源。等待两帧后有 823 组。检查的是 DOM 引用，不能据此断言图像没有遮挡或裁切。
- [主题 06 运行函数](https://github.com/chuspeeism/dashi-ppt-skill/blob/d2b75389ca056a3a8fb5b997b79a098acce0c189/skills/dashi-ppt/project/dist/theme-runtime/theme06.module.mjs) 的第 25、52 页默认分别走表格与地图分支。即使已经设置 mediaSlotCount，两页仍需显式切换 layout 为 media。1、2 张各一组，共修正 4 组。
- [主题 07](https://github.com/chuspeeism/dashi-ppt-skill/blob/d2b75389ca056a3a8fb5b997b79a098acce0c189/skills/dashi-ppt/project/dist/theme-runtime/theme07.module.mjs) 第 9 页在 imageCount 达到 cardCount 时才显示图片。把卡片数量同步为 1 或 2，修正 2 组。
- [主题 11](https://github.com/chuspeeism/dashi-ppt-skill/blob/d2b75389ca056a3a8fb5b997b79a098acce0c189/skills/dashi-ppt/project/dist/theme-runtime/theme11.module.mjs) 第 10 和 14 页把 avatarCount 作为布尔开关，设为 true 后才显示头像。修正 2 组。
- [主题 12](https://github.com/chuspeeism/dashi-ppt-skill/blob/d2b75389ca056a3a8fb5b997b79a098acce0c189/skills/dashi-ppt/project/dist/theme-runtime/theme12.module.mjs) 第 30 页默认显示倒影，三张图能出现六个节点。关闭 showReflection 后节点数与素材数相同。按独立来源检验可避免把倒影当成另一张图。

加入对应控件后，831 组全部命中预期的独立图源数。结果只涉及已测运行版本。同步时点和等待帧数会影响观察结果。

## 接入 Agentic Presentation 的范围

直接在隔离探针中调用上游的注册、媒体槽匹配、页面标准化、React 组件与浏览器运行模块。生产程序使用自己的 Python 数据结构和几何算法，保留原有可编辑导出路径。未引入上游 AGPL 代码、成套模板、素材或专有导出器。上游范围见[许可文件](https://github.com/chuspeeism/dashi-ppt-skill/blob/d2b75389ca056a3a8fb5b997b79a098acce0c189/LICENSE)。

- `get_design_system` 增加 harbor、press、signal，沿用 editorial。颜色、反差页强调色、字号、留白、间距、标题倍率和图片占比由主题决定。选择后保存完整参数，修改一页不会改变全稿。
- Demo 现有 22 种几何版式。本轮增加 10 种，含 7 种图文版式和 3 种数值或日程版式。支持单图、双图、三图，一页最多六个内容组件。没有导入 1,020 个同名模板，四至六图密集画廊仍需拆页。
- 分配时读取真实素材尺寸。原图宽高比与图槽宽高比的较小值除以较大值，得到 cover 的可见面积比例或 contain 的占用比例。前者损失扣分更高。焦点决定从哪边裁切，程序不做人脸识别。
- 预览写入 CSS object-fit 与 object-position。PowerPoint 写入原始图片和四个裁切量，回读还要逐项比对图片字节、文本和元素标识。柱图由原生形状和文本框组成。
- 十页中文样例用六张 AI 生成的仓库场景图。第 3 页首版纵向图槽只保留约 58% 的原图，加入横图内嵌候选后可显示完整双手和纸箱。第 6 页两图各有独立图注。第 7 页采用右侧满幅人物图，第 10 页采用横幅。Windows PowerPoint 实际回读得到 55 个对象，其中 42 个文本框、6 张原图、7 个形状。

## 复现

在独立受信任的上游检出目录中准备上述版本。探针会实际执行该目录的 JavaScript。常规导出与测试无需安装 Dashi。以下命令从本仓库根目录运行。

```sh
npm install --prefix ../Dashi --no-save --package-lock=false --ignore-scripts --no-audit --no-fund react@18.3.1 react-dom@18.3.1
node tools/upstream/catalog_probe.mjs ../Dashi ../catalog.json
python tools/upstream/mount_probe.py ../Dashi ../catalog.json ../mount.json
python -m examples.warehouse --theme harbor
```

catalog.json 的 rows 按 key 记录字段数量、控件、媒体定义与精确可接受图片数。mount.json 使用相同键，attempts 按输入张数记录同步、两帧后、联动后的图源数，以及前后节点数。普通运行在导出后等待实际审查，不自动写入通过结论。
