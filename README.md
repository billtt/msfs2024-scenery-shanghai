# 上海 S20、虹桥与浦东机场周边建筑 · MSFS 2024

## v0.3.0 进近优先版 · 可直接安装

**[下载主包](https://github.com/billtt/msfs2024-scenery-shanghai/releases/download/v0.3.0/Shanghai-S20-Approach-v0.3.0.zip)**　｜　[SamScene 可选补丁](https://github.com/billtt/msfs2024-scenery-shanghai/releases/download/v0.3.0/Shanghai-S20-SamScene-Patch-v0.3.0.zip)　｜　[发布说明与 SHA-256](https://github.com/billtt/msfs2024-scenery-shanghai/releases/tag/v0.3.0)

1. 关闭 MSFS 2024，将同名旧包完整移出 Community。主包与 Full、Lite 共用包名，只保留一个版本。
2. 解压主包，复制整个 `billtt-scenery-shanghai-s20` 文件夹到 Community。文件夹内应直接看到 `manifest.json`。无需 SDK。
3. **仅在启用 SamScene Shanghai City Times 时**，另将补丁内的 `billtt-shanghai-samscene-poi-patch` 放到 Community。补丁按 2.1.0 制作，只含局部排除，未附带第三方模型或贴图。停用 SamScene 时也移出补丁，以免地标缺失。版本和加载顺序可能影响叠楼。

本版以 0.2.1 本地试飞版为基准，保留全部 16 组 [50 处重点布点](reports/locations.csv)、1,190 个独立轮廓布点和 1,020 个估高至少 90 米的布点，类别有交集。沿用试飞版的夜间自发光倍率 1.5 和普通模型 LOD 阈值。同步重裁默认建筑排除面，主包由 22,304 面减少到 12,270 面。

| 位置 | 试飞版布点 | 本版布点 | 保留率 |
| --- | ---: | ---: | ---: |
| 虹桥机场及进近区 | 4,832 | 4,832 | 100% |
| 浦东机场及进近区 | 469 | 469 | 100% |
| 距保护区边缘 0–3 km | 2,354 | 1,783 | 75.7% |
| 3–7 km | 4,458 | 2,123 | 47.6% |
| 7–12 km | 5,277 | 1,459 | 27.6% |
| 超过 12 km | 5,573 | 815 | 14.6% |
| **合计** | **22,963** | **11,481** | **50.0%** |

保护区沿用两座机场的地理快照，覆盖场区周边约 4.5 km，以及 7 条跑道双向各 9 km 的延长线扇区，半宽从 1.28 km 增至 3.1 km。区外按距保护区的距离递减，以 500 米网格分配名额，格内优先保留高楼和大体量建筑。布点是模型放置次数，一处可能包含多栋楼。布点降幅不能直接换算为帧率提升，尤其在机场保护区内。

### 复现 v0.3.0

将下方 v0.2.0 Full SDK 压缩包完整解压到仓库根目录，保留 `SH24-Full/Optional`。从仓库根目录运行，输出目录 `build/Approach` 需事先移开。仅生成本版可使用 Python 3.11、NumPy 2.4.6、Shapely 2.2.0。编译时关闭模拟器，以下以 Steam 版、默认 SDK 路径为例。

```powershell
python -m unittest discover -s tests -p test_approach.py
python -m tools.approach
Push-Location build/Approach
& 'C:\MSFS 2024 SDK\Tools\bin\fspackagetool.exe' "$PWD\ShanghaiS20.xml" -rebuild -nopause -forcesteam
Pop-Location
python -m tools.package_approach
```

打包命令核对编译后的布点、模型引用、排除范围和文件清单，在 `dist/v0.3.0` 输出两份 ZIP 和校验文件。安装后可运行 `python -m tools.verify_approach "你的 Community 路径"` 核对两个包。

`data/approach-base.json.gz` 保存 0.2.1 已筛除冲突的布点编号（从 1 开始，对应 `sites.npz`）。`data/approach-patch.json.gz` 保存三份局部排除 XML。重建无需安装 SamScene。地理数据与许可见 [SOURCES.md](windows/SOURCES.md)。

---

## v0.2.0 Full、Lite SDK 工程和离线预览

以下说明和对照图适用于 v0.2.0。两份工程覆盖上海外环内、虹桥和浦东机场周边，另为虹口北外滩等区域单独建模。

### 在 Windows 上自行编译 Full 或 Lite

**[下载 Full 工程 · 43.81 MB](https://github.com/billtt/msfs2024-scenery-shanghai/releases/download/v0.2.0/Shanghai-S20-Full-SDK.zip)**　｜　[下载 Lite 工程 · 38.47 MB](https://github.com/billtt/msfs2024-scenery-shanghai/releases/download/v0.2.0/Shanghai-S20-Lite-SDK.zip)　｜　[全部下载与说明](https://github.com/billtt/msfs2024-scenery-shanghai/releases/tag/v0.2.0)

1. 从上面选一份 SDK 工程。建议先用 Full，偏好较低密度时可选 Lite。两版使用相同包名，一次只安装一个。GitHub 的 **Code → Download ZIP** 和 **Source code** 只含生成器及数据，仓库 `windows/` 下的脚本需要配套工程才能运行。
2. 在安装了 MSFS 2024 和 [MSFS 2024 SDK](https://docs.flightsimulator.com/msfs2024/retail/sdk-tools/package-tool/package-tool/) 的 Windows 电脑上，完整解压到一个新的短路径，例如 `D:\SH24`。进入 `SH24-Full` 或 `SH24-Lite`，确认 `Build.cmd`、`ShanghaiS20.xml` 和 `SourceIndex.json` 在同一目录。不需要 Python、Blender 或重新下载地图。
3. 关闭正在运行的模拟器，双击 `Build.cmd`。已安装 SamScene Shanghai City Times 时，首次用这个默认设置即可。需要先校验时可在解压目录的 PowerShell 运行 `.\Build.cmd -CheckOnly`。若编译失败，查看窗口第一条错误和 `Build.log`，不要安装不完整的输出。
4. 等候窗口显示 `Built package`。只将最后一行所指的整个 `billtt-scenery-shanghai-s20` 文件夹复制到当前使用的 Community 目录。默认在 `Packages` 下，自选参数的输出在 `Variants/Pick-xxxxxxxx/Packages` 下。替换同名旧包时先把旧目录移出，防止遗留 BGL。脚本不会修改 Community 或其他插件。
5. 重启模拟器。详见 [Windows 安装说明](windows/README.txt)和 [50 处重点建筑的 WGS84 坐标表](reports/locations.csv)。建议先核对北外滩，再比较虹桥和浦东两侧的楼高与夜间亮度。

| 版本 | SamScene 默认布点 | 16 组全开 | 近景逐栋屋顶投影合计 | SDK 工程压缩包 |
| --- | ---: | ---: | ---: | ---: |
| Full | 287,784 | 287,785 | 148.93 km² | 43.81 MB |
| Lite | 190,023 | 190,024 | 135.81 km² | 38.47 MB |

布点代表放置模型的位置。一个模型可能包含一组楼，一片建筑也可能拆成多个模型。面积取全开时的 LOD0 屋顶俯视投影，每处各算一次，包含屋檐，未扣除相邻建筑的少量重叠。Lite 减少 33.97% 布点，保留 91.19% 屋顶面积。两版保留全部独立轮廓，Lite 还保留拟合高度 ≥16 米或外接矩形 ≥225 平方米的普通模型。小屋、里弄差异最明显。以上均为离线统计，不能换算成帧率、显存或编译后包体积。

## 夜景与查看器

[下载离线三维查看器 · 22.89 MB](https://github.com/billtt/msfs2024-scenery-shanghai/releases/download/v0.2.0/Shanghai-S20-Preview.html) · [下载 42 个机位的高清对照图 · 258.56 MB](https://github.com/billtt/msfs2024-scenery-shanghai/releases/download/v0.2.0/Shanghai-S20-Gallery.zip)

使用支持 WebGL 2 的新版 Chrome 或 Edge 打开下载的 HTML。默认机位是名江七星城夜景。高清图包完整解压后打开 `index.html`，拖动分隔线比较不同灯色、昼夜和密度。两者都可选，无需放进 Community。

| 名江七星城夜景 | 浦东机场北侧沿河民居 |
| --- | --- |
| ![名江七星城夜间窗灯](previews/ming-night.png) | ![浦东机场北侧沿河民居](previews/pvg-village-day.png) |

以上为工程模型的 Blender 离线渲染。实飞效果受模拟器光照、曝光和地面环境影响。

- 楼栋共用 15 种发光系数。每栋的亮度与偏色由位置、用途或专门指定的配色决定。相同位置换密度时颜色一致，三个 LOD 也保持相同系数。随机值在生成工程时确定，不随镜头移动或每次进游戏重新抽取。远距离会合并几何和窗格，不能保证远近每扇窗都一一对应。
- 同楼内部按住户或办公区域成组分配开灯、熄灯、窗帘遮挡、明暗和暖白、冷白等颜色。住宅有不同的住户作息，办公室可按一整排亮灯，仓库较暗。用共享贴图和 UV 变化表现，不运行逐帧脚本，不逐扇创建点光源。没有实测开尔文或照度数据。
- [材质检查](reports/lighting.json)直接读取导出文件。默认 Full 的 87.56% 布点与最近邻有不同的楼栋系数。最近邻使用同一套几何模板时，64.14% 的组合也有差异。此统计只描述材质系数，屏幕实际亮度还取决于贴图、距离、天气、曝光及显示设置。
- **鼠标左键旋转，中键或右键拖动平移，滚轮缩放。** 点楼查看名称、位置、估高依据和灯色。可用顶部列表、小地图、全域地图和 WGS84 坐标跳转，输入顺序为纬度、经度。触屏支持双指平移和缩放。
- 夜景选“统一对比”时，将每栋系数暂时换成相同的中性灰，保留住户开灯图案、视角和曝光。选“随机”回到实际工程配色。“夜灯强度”可在 35% 到 190% 调整，超过 glTF 单通道上限时等比例限幅。整体强度会写入导出的配置，统一对比只用于预览。
- [统一楼栋系数](previews/ming-uniform.png) · [分栋明暗与色调](previews/ming-night.png) · [发光字近景](previews/sign-night.png) · [浦东沿河民居](previews/pvg-village-day.png)。Blender 图中为便于检查，包含可选的来福士，游戏默认工程关闭该组。所有图都只展示这套插件的建筑，树木、地面、道路作为位置参照。

## SamScene 与其他地景的叠楼

两个包可以在同一地点各放一个独立模型，出现两层屋顶、交叉的墙、闪烁或灯光重影。自动建筑排除面只处理检测、OSM 和微软生成的建筑，不能为两个手工模型自动去重。SDK 的[排除矩形](https://docs.flightsimulator.com/msfs2024/flighting/devmode/editors/scenery-editor/objects/exclusionrectangle-objects/)会受包加载顺序影响，宽泛排除还可能误删周围物体。本包没有添加会清除第三方库对象的排除矩形。

- 默认针对 `samscene3d-sightseeing-shanghaicitytimes`。固定保护区避开陆家嘴三件套、东方明珠、环球港双子塔、白玉兰广场、张江科学之门等地标。16 组可选建筑中，只关闭北外滩来福士。依据是 [SamScene 产品页](https://samscene.com/products/shanghai-city-times-for-msfs)和[官网北外滩图片](https://samscene.com/cdn/shop/products/6_28630dfa-99aa-448f-9921-4e356da70646.jpg?v=1627378154&width=1646)里位置相近的一对塔楼。没有读取用户安装包，无法保证所有版本均包含这对塔楼，或全部重复建筑都已避开。
- **如果来福士缺失**，用 `Build-All.cmd` 启用所有可选组。固定保护区仍然保留。该命令忽略 `Selection.txt`。若同时需要其他避让，请在查看器里单独启用来福士，导出后用 `Build.cmd`。
- **若有别的重复楼**，在“兼容”中关闭对应组，或者点一栋普通楼选“隐藏此楼”。关闭组会同时移除整组布点和其独立排除面。普通楼单独隐藏后，邻楼共用的排除面仍在。已关闭的组可用“看楼”或顶部机位暂时查看，只有主动点“启用这组”才会改变导出结果。
- 下载 `Selection.txt` 后放在 `Build.cmd` 旁并重新构建。支持导入、恢复和再导出，网页刷新不会自动保存。配置对 Full 与 Lite 通用，安装密度由工程决定。若本次配置有变化，脚本创建独立工程副本，避免覆盖原件。每份新副本约 175–215 MB 源文件，另有 SDK 编译缓存。
- 不使用网页时，可运行 `Build.cmd -LightPercent 80` 整体调暗。用 `Build.cmd -CheckOnly` 做 SHA-256 检查，用 `Build.cmd -PrepareOnly` 仅创建工程，之后用开发者模式打开所示 XML。根目录的 `ShanghaiS20.xml` 对应默认预设。

## 具体覆盖

| 区域 | Full 全开位置 | 独立轮廓 | 其中本版按项目调整 | 主要变化 |
| --- | ---: | ---: | ---: | --- |
| 上海 S20 内 | 236,985 | 752 | 22 | 里弄、老公房、多层坡顶、板楼、点式塔楼、学校、写字楼与厂房 |
| 虹口北外滩取样框 | 1,460 | 134 | 21 | 八组点名建筑及其附楼 |
| 虹桥机场周边 | 53,213 | 284 | 14 | 凌空 SOHO、虹桥天地、天街 A/B 馆、商务区酒店和住宅 |
| 浦东机场周边 | 13,765 | 258 | 15 | 空港自贸中心、日上综合体、转运仓、双库、周边酒店和在建上海东站 |

统计口径见 [stats.json](data/stats.json)。北外滩框在外环内，虹桥范围与 S20 也有交集，表中各行不能相加。虹桥新增到外环之外的布点 37,035 处，浦东机场周边另增 13,765 处。机场范围以 OSM 机场边界的凸包向外扩约 4.5 公里，同时向 7 条跑道两端各取约 9 公里的扩展区域。机场核心区、机坪、航站楼和部分换乘、建设区不放房屋也不清除原有地景。所有范围只用于模拟器视景，不用于真实导航。

### 北外滩

- 双狮汇的双塔与共用屋顶平台，雷士德工学院的穹顶、尖拱和折线翼楼，另有北侧附楼。
- 名江七星城按四栋临街楼和三栋后排高层分置，分别设置窗灯。融创外滩 188 有两栋住宅和沿街商业，重新安排了竖窗和浅色外框。
- 雅诗阁、雅遇以及椭圆配套楼参考 77 街坊公示图与实景。临街两面分别放置“北外滩 THE NORTH BUND”发光字，使用立体笔画和共享自发光材质。近景、中景保留字形，远景省略。
- 友邦金融中心与大剧院保留楼顶 AIA、幕墙灯带和剧院外壳。来福士的双塔、下沉广场、屋顶花园和采光顶为独立开关组。
- 北外滩中心取在建阶段。[上海市政府 2026 年 10 月 27 日报道](https://www.shanghai.gov.cn/nw15343/20261027/90f677c733ad4fab94fe6f096212af86.html)提到已超 200 米，预计年内可达 300 米。模型选择约 260 米的核心筒、施工层及两台塔吊。该高度是估计，吊臂高度另计。上海东站也按[施工照片](https://www.gzw.sh.gov.cn/shgzw_zxzx_gqdt/20261103/cbfa2e82249b4278b5def8dbf48fce87.html)做在建形态。

### 轮廓、高度与体量

- 以 [OpenStreetMap 上海快照](https://download.openstreetmap.fr/extracts/asia/china/) 2026-12-09 00:41 UTC 的 S20 主线闭合边界裁切，投影面积约 662.43 平方公里。并入两机场周边后的采样范围合计约 1,072 平方公里，包括水域和保留区域。处理市域 OSM 时有 5 个无法成面的要素被跳过。
- 全开工程中，75,060 处基于 OSM 面，另有遥感补充轮廓和 6 处手工补入的位置。遥感底库来自 [3D-GloBFP](https://zenodo.org/records/15487037)，代表 **2020 年**。使用 [Copernicus Sentinel-2](https://registry.opendata.aws/sentinel-2-l2a-cogs/) 的 2026-08-02 和 2026-11-30 两期分类和彩色图做水域、植被与屋顶色调筛选。影像不能证明每栋楼目前仍存在。没有把这些影像或建筑照片直接放进插件。
- 548 处地图标注高度、5,775 处楼层推算、6 处项目资料高度、458 处同组住宅推断。其余主要为遥感、邻域、用地和外观估算。浦东周边通过相邻屋顶大小、用地、红色屋顶线索及高度分布识别出 6,239 个可能的庭院民居布点，按 40 种尺寸和 75 套外形变化拟合，限制孤立的异常估高。估算方法与参考资料见 [SOURCES.md](windows/SOURCES.md)。
- [地标表](data/keepouts.csv)、沿江楼群、超高层筛选、特殊建筑与机场等共同构成 596 个固定保护区。Full 和 Lite 全开分别有 13,622、13,908 个局部自动建筑排除面。Lite 的面可能更碎，总面积较小。关闭来福士还会移除一块专属面。
- 499 套共享几何模板覆盖 16 类外形，634 个额外灯光和窗格变体提高重复模板的变化。另有 1,224 个独立轮廓模型，其中包括本版 50 处和早期 [15 个重点轮廓](data/details.json)。河滨大楼分两段处理。所有模型共享三张 2048 × 2048 原创图集，用于底色、自发光与环境遮蔽／粗糙度／金属度。源 PNG 合计约 1.10 MB。
- 每个 LOD 只有一个图元和一种材质，使用静态实例。Full 的近、中、远景按布点加权，平均每处约 169、39、13 个三角形。最远景每个模型不超过 150 个顶点。近景保留轮廓、屋顶、阳台、窗列和连桥等低空特征。实际显示距离、裁切、地形贴合、夜景曝光和加载开销由游戏决定。
- 有些小型附属房、低置信度轮廓和施工地块会留空，保护区与自动生成排除面的边缘也可能漏楼或重楼。没有替换地形、影像、道路、路灯、植被或摄影测量网格。无法保证每栋楼、每个窗位或每个在建项目与现场完全一致。

## 验证结果与复现

[源码包](https://github.com/billtt/msfs2024-scenery-shanghai/releases/download/v0.2.0/Shanghai-S20-Source.zip)含程序、数据快照、说明、测试、查看器源文件、四张示例图和报告。生成的 SDK 工程、离线查看器和完整图集在同一版本的发布附件中单独提供。原始地理大文件不随包分发。

用 [SHA-256 校验清单](https://github.com/billtt/msfs2024-scenery-shanghai/releases/download/v0.2.0/SHA256SUMS.txt) 核对发布附件。以 Full 为例，在下载目录的 PowerShell 中运行 `Get-FileHash .\Shanghai-S20-Full-SDK.zip -Algorithm SHA256`，将结果与清单里同名文件的 64 位十六进制值比对。大小写不影响结果。

- [Full 检查](reports/full.json)和 [Lite 检查](reports/lite.json)读取实际导出的 XML、模型和三档几何。检查模型引用、坐标、朝向、GUID、顶点、索引、UV、材质、排除面、受保护区域及分组关系。按项目定义的保护范围，几何穿入和未覆盖布点均为 0。
- [Full glTF 日志](reports/gltf-full.log)与 [Lite glTF 日志](reports/gltf-lite.log)合计检查 13,740 个文件，通用校验器报告 0 错误、0 警告。微软的 `ASOBO_material_day_night_switch` 扩展超出通用校验范围，另用脚本核对开关和 RGB 系数，最终效果要交给游戏实测。
- [测试记录](reports/all-tests.txt)含几何、开关、模型灯色和 PowerShell 脚本测试。测试替身只用于进程返回码、日志和输出文件校验，没有生成可安装 BGL。[Chrome 交互测试](reports/viewer-tests.txt)和[实际配置导入](reports/selection-tests.txt)覆盖导出文件到两个 Windows 工程的流程。[对照页检查](reports/gallery-tests.txt)覆盖桌面、手机、机位切换和分隔线拖动。
- 另见[资源统计](reports/metrics.json)、[住宅高度推算抽查](reports/heights.json)、[输入文件校验值](reports/inputs.sha256)和[原始快照重建记录](reports/reproducibility.txt)。估高抽查使用带标签的住宅楼，同一小区内可能有相邻训练样本，不能当作全市实际楼高误差。

### 用离线快照导出

使用 Python 3.14 的独立环境。下述命令在源码根目录运行，生成器要求空的输出目录。已有 `build` 时可通过 `--out` 另选目录，验证和打包也要指定对应目录。只改模型、贴图和灯色不需要下载地图。

```sh
python -m pip install -r requirements.txt
python -m shanghai.sdk
python -m shanghai.check build/full --mode full --report reports/full.json
python -m shanghai.check build/lite --mode lite --report reports/lite.json
python -m tools.package
python -m tools.metrics
python -m tools.lighting_check
python -m unittest discover -s tests -v
```

- 单独生成轻量版可用 `python -m shanghai.sdk --mode lite --out build-alt`。可传 `--emission 0.72` 设置生成器的发光基准，默认 0.86。随后可运行 `python -m tools.package --mode lite --root build-alt`。常规调亮调暗使用 Windows 的 `-LightPercent` 更方便。
- `shanghai/buildings.py`、`special.py`、`bund.py`、`airside.py` 负责几何，`atlas.py` 生成共享贴图，`lighting.py` 分配灯色，`signage.py` 绘制招牌。模型键决定库 GUID。后续可在 Blender 精修单个近景文件，保留地面原点、方向、尺度、LOD 文件名及 XML GUID。修改后用 Project Editor 构建或重新运行 `tools.package` 刷新校验索引。
- `data/sites.npz` 的 `center` 为局部东、北坐标（米），`angle` 为从东逆时针弧度，`model` 索引 `models.json.gz`，`scale` 是统一比例，`target` 是拟合目标高度，`group` 是可选组编号。正数 ID 为 pyosmium 面编号，负数为遥感分区内编号或手工位置编号。高度依据 `source` 的 0–7 分别为邻域推算、遥感、楼层、地图高度、同组推算、公开高度、机场周边推算和外观估算。
- `data/focus.json` 包含组名和手工位置，`data/details.json` 记录早期单独调整的轮廓。更改位置、地标保护表和分组时，应重做地理快照和校验。兼容清单只允许系列标记、`off 组名`、`hide 建筑序号`、`gain 数值` 及注释。普通楼序号自 1 起算，同一位置在两版中序号相同。

### 可选的地图更新

在新工作副本中进行。重新获取 OSM 会读取在线最新版本。原始 Sentinel 场景及 3D-GloBFP 分区固定在 `tools/fetch.py`。更新前核对 OSM ID、卫星覆盖和季节选择。地理处理会重写 `data/`，只应加载自己生成的 pickle 缓存。

```sh
python -m pip install -r requirements-geo.txt
python -m tools.fetch
python -m shanghai.extract
python -m shanghai.sources
python -m tools.estimate_check
python -m shanghai.plan
python -m shanghai.enrich
python -m shanghai.snapshot
```

### 浏览器和渲染图

```sh
npm install --prefix cache --ignore-scripts --no-audit --no-fund three@0.180.0 esbuild@0.25.10 playwright-core@1.55.0 gltf-validator@2.0.0-dev.3.10
python -m tools.viewer
node tools/validate-gltf.cjs build/full
node tools/validate-gltf.cjs build/lite
node tests/viewer.cjs
python -m tests.selection
```

`tools.viewer` 默认读取 `build/full` 与已附的 `viewer/context.png`。地图更新后用 `--ground` 重绘预览底图。浏览器测试需已安装 Chrome，配置导入测试需 PowerShell 7 的 `pwsh`。安装模拟器插件无需 Node.js 或上述测试工具。

以下是 Blender 5 静帧制作示例。重新导出全部机位时，运行 `python -m tools.views build/full` 和 `python -m tools.views build/lite north pudong lilong`。如缺地理缓存，预览地面将简化为纯色，树木省略。

```sh
python -m tools.views build/full ming ascott sign
blender --background --factory-startup -noaudio -t 8 --python-exit-code 1 --python tools/render.py -- 1920 16 previews ming:night+uniform+day ascott:night+day sign:night
python -m tools.gallery --list
```

`--list` 打印所有机位对应的 Blender 渲染参数。完成全部 74 张图后运行 `python -m tools.gallery --archive` 检查尺寸、生成对照页并打包，然后用 `node tests/gallery.cjs` 测试。只需验证和生成对照页时可改用 `--check`。这些图片和对照页都不进入游戏包。

最后用 `python -m tools.source_archive` 生成源码包及校验清单。用 `python -m tools.verify_source` 可在空目录从压缩包重建两版工程并逐文件比对。加 `--raw` 会先校验本地缓存的 12 份原始输入，重算地理快照。它要求与本版一致的原始文件，普通离线重建不需要这一步。

数据含 © OpenStreetMap contributors、Che 等的 3D-GloBFP。Contains modified Copernicus Sentinel data (2026). 来源与授权见 [SOURCES.md](windows/SOURCES.md)。
