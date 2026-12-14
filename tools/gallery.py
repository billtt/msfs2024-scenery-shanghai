"""Rebuild the local comparison sheet. The PNG renders stay out of the add-on."""

import argparse
import base64
import io
import json
import zipfile
from pathlib import Path

from PIL import Image

from shanghai.geo import ll, xy
from tools.views import SHOTS

# Combinations available at each camera. A single definition drives the UI,
# verification and optional Blender command line printed by --list.
PANELS = {
    "虹口北外滩": [
        (
            "ming",
            "名江七星城",
            "night uniform day",
            "后排高层与前排住宅分开配光，比较不同楼栋的冷暖和明暗。",
        ),
        ("sign", "北外滩发光字", "night", "白色中英文字由三维笔画构成。"),
        ("ascott", "雅诗阁与雅遇", "night day", "两栋公寓与后方椭圆配套楼。"),
        ("ascott-back", "雅诗阁背面", "night", "另一面采用不同的中英文排版。"),
        ("sunac", "融创外滩 188", "day night", "两栋高层的浅色竖框、窗列与顶部线脚。"),
        ("lions", "双狮汇", "day night", "双塔共用商业基座，中部留出平台。"),
        ("lester", "雷士德工学院", "day night", "中央穹顶、底层尖拱和展开的两翼。"),
        ("aia", "友邦金融中心", "night day", "顶部发光字、塔楼竖向灯带和前侧大剧院。"),
        ("theatre", "友邦大剧院", "night", "剧场外侧蓝色包覆与底层入口。"),
        ("centre", "北外滩中心", "day night", "根据施工报道估算核心筒约 260 米，吊臂高度另计。"),
        ("raffles", "北外滩来福士", "day night", "此处展示可选的来福士。SamScene 兼容预设中默认关闭。"),
        ("bund", "北外滩街区", "day night", "白玉兰等地标由其他地景补齐。"),
        ("bund-sky", "在建天际线", "night", "对照在建塔楼、友邦与可选的来福士。"),
    ],
    "虹桥 · ZSSS": [
        ("soho", "凌空 SOHO", "day night", "弯曲楼体、屋面天窗与跨楼连桥。"),
        ("soho-low", "凌空 SOHO 侧面", "night", "连续的横向窗带与冷色轮廓灯。"),
        ("hub", "虹桥天地", "day night", "演艺中心、商场和酒店。"),
        ("hongqiao", "虹桥商务区", "day", "商场与办公楼的屋顶变化。"),
        ("tianjie", "龙湖虹桥天街", "night", "商业裙楼外檐与深色屋盖。"),
        ("sofitel", "虹桥索菲特", "day", "酒店的退台和竖向线脚。"),
        ("sha-north", "虹桥北侧沿线", "day night", "从北侧看向机场，航站区及机坪留给原版或机场插件。"),
        ("sha-south", "虹桥南侧沿线", "night day", "南侧住宅和园区的近地视角。"),
    ],
    "浦东 · ZSPD": [
        ("pvg-village", "沿河民居", "day night", "浦东北侧沿河小院、红灰屋顶和错层侧厢。"),
        ("east", "上海东站", "day night", "参考 2026 年工程图像建模的屋盖、天窗与西侧外露钢架。"),
        ("cargo", "综保区日上综合体", "day night", "屋顶按两季卫星图估计，仓储楼夜间只亮少量窗。"),
        ("ftz", "空港自贸中心", "day night", "办公园区的内院与幕墙。"),
        ("freight", "北区物流库", "day", "屋顶光带与装卸区。"),
        ("depot", "西区双库", "day", "并列的低层大跨度库房。"),
        ("atour", "浦东机场亚朵酒店", "day", "酒店和周边小型建筑。"),
        ("pvg-north", "浦东北侧沿线", "day night", "沿河屋顶的层数取自局部估计。"),
        ("pvg-south", "浦东南侧沿线", "night day", "零散民居和低照度厂区。"),
    ],
    "外环内街区": [
        (
            "north",
            "普陀住宅",
            "night uniform day lite-night lite-day",
            "观察同一视角的楼栋灯色与两版密度。",
        ),
        ("pudong", "浦东住宅", "night uniform day lite-night lite-day", "比较板楼、点式高层与底层裙房。"),
        ("lilong", "徐汇里弄", "day lite-day night lite-night", "小型低层较多，两种密度的差异更明显。"),
        ("hongkou", "虹口住宅", "night", "中高层住宅的夜间分布。"),
        ("yangpu", "杨浦街区", "day", "多层住宅与高层小区。"),
        ("baodi", "宝地广场", "day night", "办公楼竖肋与入口平台。"),
        ("quay", "河滨大楼", "day", "沿苏州河弯曲的住宅立面。"),
        ("gascogne", "淮海公寓", "day", "高低退台与中央竖向线脚。"),
        ("cozy", "康绥公寓", "day", "历史公寓的屋顶轮廓。"),
        ("yangtze", "扬子饭店", "day", "圆角和内退顶层。"),
        ("ruihua", "瑞华公寓", "day", "弧形拐角与横向窗带。"),
        ("marine", "中国船舶大厦", "day", "塔楼、幕墙与低层入口。"),
    ],
}


def main(check, listing, archive=False):
    output = Path("previews")
    rows = []
    images = []
    for area, entries in PANELS.items():
        for shot, label, options, note in entries:
            latlon = ll(xy(SHOTS[shot][0]))[::-1]
            coords = ", ".join(f"{x:.5f}" for x in latlon)
            modes = options.split()
            rows.append(dict(area=area, key=shot, name=label, options=modes, note=note, coordinates=coords))
            images.extend(f"{shot}-{opt}.png" for opt in modes)
    assert len(images) == len(set(images))
    if listing:
        for lite in (False, True):
            shots = []
            for row in rows:
                modes = [m.removeprefix("lite-") for m in row["options"] if m.startswith("lite-") == lite]
                if modes:
                    shots.append(row["key"] + ("-lite" if lite else "") + ":" + "+".join(modes))
            print(" ".join(shots))
        return
    if check or archive:
        for image in images:
            with Image.open(output / image) as f:
                assert f.size == (1920, 1080)
                f.verify()
    # Keep the filmstrip independent of the full-size photographs. Scrolling
    # on a phone should not decode a second 1080p image for every button.
    for row in rows:
        path = output / (row["key"] + "-" + row["options"][0] + ".png")
        if not path.is_file():
            continue
        with Image.open(path) as frame, io.BytesIO() as stream:
            frame.thumbnail((224, 126), Image.Resampling.LANCZOS)
            frame.convert("RGB").save(stream, "JPEG", quality=78, optimize=True)
            row["thumbnail"] = "data:image/jpeg;base64," + base64.b64encode(stream.getvalue()).decode(
                "ascii"
            )
    output.mkdir(exist_ok=True)
    body = Path("viewer/gallery.html").read_text(encoding="utf-8")
    body = body.replace(
        "/* PANELS */", json.dumps(rows, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    )
    (output / "index.html").write_text(body, encoding="utf-8")
    print(len(rows), "cameras", len(images), "pictures")
    if archive:
        target = Path("dist/Shanghai-S20-Gallery.zip")
        target.parent.mkdir(exist_ok=True)
        # Only ship the named views and the index. The PNG files are already compressed.
        with zipfile.ZipFile(target, "w") as z:
            for name in ["index.html", *images]:
                z.write(output / name, target.stem + "/" + name)
        with zipfile.ZipFile(target) as z:
            assert z.testzip() is None and len(z.namelist()) == 1 + len(images)
        print(target, target.stat().st_size, "bytes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--list", action="store_true")
    options.add_argument("--archive", action="store_true", help="Verify and package the offline gallery")
    args = parser.parse_args()
    main(args.check, args.list, args.archive)
