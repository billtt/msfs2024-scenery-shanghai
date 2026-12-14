# 上海外环、虹桥与浦东机场周边地景资料说明

## 地理资料

- © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)，[ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/)。使用 [OSM France 上海提取](https://download.openstreetmap.fr/extracts/asia/china/) 的 2026-12-09 00:41 UTC 快照。S20 主线、楼宇、道路、水域、用地、部分楼高与层数均来自此快照。上海市行政界线未用于确定外环边界。
- Che, Y. 等（2024），[3D-GloBFP 论文](https://doi.org/10.5194/essd-16-5357-2024)。[数据索引及授权](https://zenodo.org/records/15487037) 标为 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。从索引所列 [Figshare 第十部分](https://figshare.com/articles/dataset/28906499) 读取分区 2433 和 2435。数据代表 2020 年，2025 年发布的分区更新不能视作 2025 年实测。对轮廓做了裁剪、去重、用地筛选及局部重拟合，估高值做了分层和异常值限制。
- Contains modified Copernicus Sentinel data (2026). [Sentinel-2 L2A COG](https://registry.opendata.aws/sentinel-2-l2a-cogs/) 经 Element 84 Earth Search 检索。使用 51RUQ 的 2026-11-30 S2A 与 2026-08-02 S2B 两景，取 TCI 色彩和 SCL 分类辅助判断屋顶颜色与水面、植被。插件中没有卫星影像贴图或照片。
- 地景的布点和排除范围是加工后的数据。工程附带可读的 WGS84 XML 布点和排除面。此项目加工后的地理数据库按 [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/) 提供，保留以上作者、数据来源及各自许可说明。独立的源程序包内另有压缩数据和生成脚本。转发编译包时请保留这些说明和对应的数据获取方式。

## 建筑外观参考

以下资料用于归纳建筑体量、屋顶、饰带及夜间窗灯，没有把原始照片、图纸、字体文件或第三方模型放入工程。

- [徐汇区 2026 年公寓修缮记录](https://www.xuhui.gov.cn/zfjg_qzfbm_fgj_bmdt/20261125/577791.html) 和[瑞华公寓的装饰细节](https://m.thepaper.cn/newsDetail_forward_11427915)
- [宝地广场总平面和建筑外观](https://www.caomeiheqiezi.com/bangonglou/yangpuqu/baodiguangchang.html) 及[办公室照片](https://baodiguangchang.51cbd.com/)
- [上海里弄建筑研究和航拍](https://link.springer.com/article/10.1186/s43238-024-00125-4)、[浦东住宅案例](https://www.gooood.cn/k-wah-riverside-e18-residence-by-atelier-ping-jiang-eid-arch-tianhua-architecture-design-aedas.htm)、[浦东夜间住区](https://www.scg.com.cn/scg_jtyw/2023-06-26/Detail_232292.htm)
- [上海多源建筑类型研究](https://chengchengsong.github.io/pdfs/ubem-shanghai-2024.pdf)
- [淮海公寓的高度、退台和竖带](https://m.thepaper.cn/newsDetail_forward_14048713)、[花园公寓](https://m.thepaper.cn/baijiahao_25248615)、[康绥公寓与北侧六个天井](https://www.thepaper.cn/newsDetail_forward_26592977)
- [河滨大楼临河面与 S 形平面](https://thirdpage.thepaper.cn/h5/jrtt/31213590)、[扬子饭店修缮记录](https://www.51ldb.com/shsldb/zg/content/018cf0eab372c0010000b9ff6f110fdc.html)和[酒店的层数及阳台](https://news.xinmin.cn/2023/12/10/32542027.html)、[中国船舶大厦的挑高大堂与幕墙](https://www.workplace.sh.cn/product-detail/MarineTower)

这些特征以低面数体块重建，局部进深、分层与色彩是近似值。河滨大楼的两个相连轮廓分别处理。扬子饭店按地图中的九个层次处理，最上层为内退的屋顶部分。淮海公寓采用资料记载的 53 米总高。自动推算的层高不等于现场测量数据。

## Microsoft Flight Simulator 2024 SDK

[Package Tool](https://docs.flightsimulator.com/msfs2024/retail/sdk-tools/package-tool/package-tool/)、[静态模型 XML](https://docs.flightsimulator.com/msfs2024/retail/content-configuration/models/scenery-model-xml-and-cfg-setup/)、[地景 XML](https://docs.flightsimulator.com/msfs2024/flighting/content-configuration/environment/scenery-objects/scenery-xml-properties/)、[排除面选项](https://docs.flightsimulator.com/msfs2024/retail/devmode/editors/scenery-editor/objects/polygon-objects/)、[glTF 支持范围](https://docs.flightsimulator.com/msfs2024/retail/models-and-textures/msfs-2024-gltf-format/)。

## 虹口北外滩

- 双狮汇参考[虹口区的改造前后照片](https://www.shhk.gov.cn/xwzx/002008/002008040/20230517/9bd396b4-298c-4150-935e-28a93722d594.html)。用双塔、共用平台、明色分格和退进屋顶表现改造后的样子。雷士德工学院参考[市文旅局的修缮照片](https://whlyj.sh.gov.cn/wbzx/20221107/8bddc8d143e94c979cf5857f118ef566.html)，保留折线两翼、尖拱、中央穹顶和北楼。
- 名江七星城的七个轮廓和高度来自 OSM。另看了[小区街面照片](https://www.amap.com/place/B00155LR0P)，用于判断窗列、侧墙分段和体块颜色。融创外滩 188 参考[楼盘实景](https://sh.fang.anjuke.com/loupan/437511.html)与现有轮廓，按两栋高层、两处沿街商业处理。照片未用于地图定位。
- 雅诗阁、雅遇和椭圆配套楼的布置依据[77 街坊方案公示](https://www.shhk.gov.cn/xwzx/002002/20210421/dc2512e0-3bbe-45f8-a221-20aac6356c0f.html)、[方案附图](https://www.shhk.gov.cn/shhk/dc2512e0-3bbe-45f8-a221-20aac6356c0f/8461e5bc-8718-4dba-913d-a03fa0206c4c/虹口区北外滩街道77街坊租赁住房项目方案公示公告附图.pdf#page=1)、[两栋公寓高度和建成情况](https://sh.people.com.cn/n2/2023/0928/c134768-40589806.html)。[东方网实景](https://j.eastday.com/p/1744767884045309)和[虹口区 2026 年介绍](https://www.shhk.gov.cn/qyfwy/030002/030002004/030002004004/20260212/e7d6a064-46c2-4f3e-9df9-46b8b3103f7c.html)用于区分两面的字牌、入口和夜间照明。中英文招牌用自制笔画绘成，沿用共享自发光图集。
- 友邦金融中心采用[公开的 180 米高度](https://www.colliers.com.cn/zh-cn/news/bc24-20250117aiafc)，搭配[演艺空间与塔楼照片](https://wenhui.whb.cn/zhuzhan/hsttupian/20231026/546147.html)。北外滩来福士的 263 米双塔及下沉广场参考[Pelli Clarke & Partners 项目介绍](https://www.archdaily.cn/cn/978397/bei-wai-tan-lai-fu-shi-pelli-clarke-and-partners)与[裙楼屋顶实景](https://www.archina.com/index.php?a=works&g=ela&id=13965&m=index)。屋顶花园、采光顶、幕墙分格和灯带均为近似。
- 北外滩中心参考[91 街坊规划公示](https://www.shhk.gov.cn/xwzx/002002/20230228/ff944761-2c15-4ec0-9e4a-85d3664aee73.html)、[项目图纸](https://www.shhk.gov.cn/shhk/ff944761-2c15-4ec0-9e4a-85d3664aee73/01cdd920-4246-4379-8c70-7cacf5c528a8/地下室公示图-20230228.pdf#page=1)及[上海市政府 2026 年 10 月 27 日工程进展](https://www.shanghai.gov.cn/nw15343/20261027/90f677c733ad4fab94fe6f096212af86.html)。公开进度为已过 200 米，年内预计达到 300 米。这里取核心筒约 260 米的在建阶段，并放置施工平台与两台塔吊。260 米是表现阶段的选择。塔吊和吊臂尖端另计，规划完工高度为 480 米。

## 两个机场周边

- 范围使用 OSM 中的机场边界及七条跑道线。在机场外侧约 4.5 公里基础上，按每个方向的延长线扩展约 9 公里，两侧由约 1.28 公里逐渐展宽到 3.1 公里。范围是建模取样区，不描述实际进离场程序。
- 虹桥参考[上海建筑设计研究院的凌空 SOHO 项目](https://www.siadr.com/projectdetails/5c3c2c36e4d1cc076325f6a9/)、[虹桥天地楼群图](https://www.hkexnews.hk/listedco/listconews/sehk/2024/0419/2024041900304.pdf#page=27)、[龙湖虹桥天街 A、B 馆](https://www.tedahu.com/minhang/tianjie/guanyu.html)和[虹桥商务区高度格局](https://www.shhqcbd.gov.cn/cms/UploadPath/4984abc6-823a-4a0f-8ed6-7a16f8fbf7b2.pdf#page=122)。连桥、采光带、剧场表皮和酒店轮廓按低空视角简化。
- 浦东空港办公与仓储区参考[浦东机场与空港保税园区规划](https://xz.ghzyj.sh.gov.cn/xg/wu_1hqcdv8bmlu42ro16s71nclttp7.pdf#page=1)、[浦东空港保税物流园设计资料](https://www.dcbbs.com/p-205172.html)及两期 Sentinel-2 彩色影像的屋面分布。日上综合体、转运仓和双库为示意体量。酒店参考[浦东机场亚朵酒店实景](https://hotels.ctrip.com/hotels/14171664.html)、[锦江之星浦东机场二店](https://jinjianginnpudongairport2nd.hotelshanghai.cn/cn)及 OSM。酒店、仓库尺寸和层数大多是估算。
- 上海东站取自[口岸办工程说明](https://kab.sww.sh.gov.cn/xwzx/001001/20260518/77f91ec1-c56d-46f3-b925-90b6c1413a20.html)与[市国资委 2026 年 11 月施工进展](https://www.gzw.sh.gov.cn/shgzw_zxzx_gqdt/20261103/cbfa2e82249b4278b5def8dbf48fce87.html)。以约 390 × 335 米的双曲屋面、119 个菱形单元、局部外露的桁架和分叉立柱表现施工阶段。并未还原整座枢纽或地下设施。
- 浦东沿河民居参考[合庆镇乡村住宅实景](https://sh.wenming.cn/pudong/pd_jcxx/202606/t20260612_6996230.htm)和[浦东新区农宅层高资料](https://www.pudong.gov.cn/zwgk/gfxwj-qzfzcwj/2022/297/236127.html)。用卫星屋顶色调、用地、小型房屋密度和邻楼估高筛出 6,239 处可能的低层民居。红灰坡顶、一至三层及小院形态为推断，未套用到有地图轮廓或明确高度的住宅。

## 第三方兼容及材质

[SamScene3D Shanghai City Times 产品页](https://samscene.com/products/shanghai-city-times-for-msfs)说明其地景包含大量建筑，但未提供适用于每个版本的逐栋坐标表。[官网示例图](https://samscene.com/cdn/shop/products/6_28630dfa-99aa-448f-9921-4e356da70646.jpg?v=1627378154&width=1646)的北外滩一带可见位置与来福士接近的双塔。默认避让是保守选择，并不能确认用户安装版本的具体内容。工程没有读取或复制该插件中的资产。

微软资料另见[排除矩形和包挂载顺序](https://docs.flightsimulator.com/msfs2024/flighting/devmode/editors/scenery-editor/objects/exclusionrectangle-objects/)、[楼宇细节层次建议](https://docs.flightsimulator.com/msfs2024/flighting/models-and-textures/modeling/landscape/scenery-lods/)和[FlightSim 材质的自发光与昼夜控制](https://docs.flightsimulator.com/msfs2024/retail/models-and-textures/textures/materials/flightsim-materials/)。本项目未使用会删除其他包独立模型的排除矩形。Windows SDK 编译、游戏内光度和加载顺序仍待实测。
