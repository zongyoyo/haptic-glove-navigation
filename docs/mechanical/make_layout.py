"""手套機構配置：尺寸參數的唯一來源。

執行後產生：
    layout_hands.svg     左右手整體配置（俯視，手背朝上）
    layout_housing.svg   主機盒內部配置、厚度剖面、按鈕座
    glove_params.txt     SolidWorks 全域變數（工具 → 方程式 → 輸入）

    python docs/mechanical/make_layout.py

改尺寸只改下面的 P，再重新執行。單位一律 mm、度。
"""
from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path(__file__).parent

# ============================================================== 參數
# 座標（左手主模型）：X+ 拇指側（橈側）、Y+ 離開手背（厚度方向）、Z+ 朝手腕；原點在主機盒底面中心。
# 右手 = 左手以 YZ 平面（X = 0）鏡射。
P = {
    # ---- 手部參考（成人約 P50，量組員的手後改這裡） ----
    "HAND_W": 84.0,          # 指根處掌寬
    "WRIST_W": 66.0,         # 手腕處寬
    "DORSUM_L": 90.0,        # 手腕橫紋 → 指根關節線
    "IDX_W": 19.0,           # 食指寬
    "IDX_P1_L": 45.0,        # 食指第三指節（近節）長
    # ---- 零件（標稱值，拿到實物要量） ----
    "XIAO_L": 21.0, "XIAO_W": 17.8, "XIAO_H": 3.5,      # XIAO ESP32C3（含 USB-C）
    "DRV_L": 20.3, "DRV_W": 17.8, "DRV_H": 2.5,         # DRV2605L 模組（Adafruit 2305 外形，不焊排針）
    "BAT_L": 35.0, "BAT_W": 30.0, "BAT_T": 5.0,         # 鋰聚合物 503035（約 500 mAh，含保護板）
    "BAT_SWELL": 0.5,                                    # 電池膨脹餘裕
    "LRA_D": 10.0, "LRA_T": 3.6,                         # 硬幣型 LRA
    "LED_D": 10.0, "LED_H": 3.0,                         # WS2812B 圓形小板 Ø10（含 5050 燈珠，實物要量）
    "ANT_L": 40.0, "ANT_W": 20.0,                        # XIAO 附的 FPC 天線 40×20×0.2
    "SW_BODY": 6.0, "SW_H": 5.0,                         # 6×6 輕觸開關
    "CABLE_D": 1.8,                                      # 兩芯矽膠線外徑
    # ---- 主機盒 ----
    "IN_W": 47.0,            # 內部 X
    "IN_L": 33.0,            # 內部 Z
    "WALL": 1.8,             # 側壁
    "INNER_R": 0.6,          # 內腔圓角（XIAO 貼手腕側內壁、離拇指側只有 0.7 mm，必須 ≤ 0.7）
    "PAD_T": 1.5,            # TPU 底墊（貼手）
    "BASE_T": 1.2,           # 底殼
    "FOAM_T": 0.5,           # 電池與板子之間的絕緣泡棉
    "WIRE_CLR": 2.0,         # 板子上方走線空間
    "TOP_T": 1.8,            # 上殼
    "BASE_R": 80.0,          # 底面橫向弧度半徑（貼合手背）
    "FLANGE": 4.0,           # 底墊縫線邊（超出殼體）
    "HOUSING_TO_KNUCKLE": 12.0,  # 主機盒前緣到指根關節線
    "USB_OPEN_W": 12.5, "USB_OPEN_H": 7.0,               # USB-C 開孔（要讓線材的塑膠頭伸進去）
    "LED_WIN_D": 6.0,        # 燈號導光窗
    # ---- 按鈕座 ----
    "POD_POS": 20.0,         # 指根關節線 → 按鈕中心（沿食指）
    "POD_L": 16.0,           # 沿手指長
    "POD_H": 12.0,           # 手背 ↔ 掌心方向高
    "POD_P": 8.5,            # 從手指側面凸出
    "POD_TILT": 25.0,        # 按壓方向往掌心傾斜角
    "CAP_D": 9.0,            # 按鍵帽直徑
    "RIM": 0.8,              # 鍵帽周圍的低護圈高（鍵帽邊緣再凸出 0.7 mm、圓頂 1.35 mm）
    "SERVICE_LOOP": 15.0,    # 跨指根關節的線材餘長
}

# 由上面推出來的值
P["OUT_W"] = P["IN_W"] + 2 * P["WALL"]
P["OUT_L"] = P["IN_L"] + 2 * P["WALL"]
STACK = [  # (名稱, 厚度, 顏色)
    ("TPU 底墊", P["PAD_T"], "#9CA3AF"),
    ("底殼", P["BASE_T"], "#6B7280"),
    ("電池＋膨脹餘裕", P["BAT_T"] + P["BAT_SWELL"], "#2E7D5B"),
    ("絕緣泡棉", P["FOAM_T"], "#D6CFC2"),
    ("XIAO／DRV2605L", P["XIAO_H"], "#1F4E8C"),
    ("走線空間", P["WIRE_CLR"], "#EFEAE0"),
    ("上殼", P["TOP_T"], "#9A5300"),
]
P["OUT_H"] = sum(t for _, t, _ in STACK)

# 內部擺放（主機盒座標，X+ 拇指側、Z+ 手腕；單位 mm）
HX, HZ = P["IN_W"] / 2, P["IN_L"] / 2
LAYOUT = {
    # 上層（板子）
    "XIAO": (5.0, 5.0 + P["XIAO_W"], HZ - P["XIAO_L"], HZ),            # USB-C 朝手腕、貼內壁
    # DRV2605L 轉 90°（20.3 沿手長方向），放小指側靠指根那半邊
    "DRV": (-(5.0 + P["DRV_W"]), -5.0, -HZ + 0.7, -HZ + 0.7 + P["DRV_L"]),
    # WS2812B 圓板：圓心；離 XIAO 接腳邊 3 mm（留焊線空間）、離手腕內壁與 DRV2605L 各 1 mm
    "LED": (5.0 - 3.0 - P["LED_D"] / 2, HZ - 1.0 - P["LED_D"] / 2),
    # 天線 40×20 貼上殼內側靠指根那半邊（電池上方，不在電池與手之間）
    "ANT": (-P["ANT_L"] / 2, P["ANT_L"] / 2, -HZ + 0.3, -HZ + 0.3 + P["ANT_W"]),
    # 下層
    "BAT": (HX - 0.25 - P["BAT_L"], HX - 0.25, -P["BAT_W"] / 2, P["BAT_W"] / 2),
    "LRA": (-HX + 0.25 + P["LRA_D"] / 2, 0.0),                          # 圓心
    # 壁上的開口
    "CABLE_EXIT_Z": -10.0,   # 拇指側壁
    "SWITCH_X": -17.6,       # 手腕側壁、小指那半：主電源滑動開關 SS12D00（下殼，撥桿從壁上伸出）
}

# ============================================================== 繪圖工具
BG = "#F7F5F0"
INK = "#1B1E22"
MUTED = "#6B6760"
LINE = "#DDD8CE"
AMBER = "#F2A31B"
AMBER_DEEP = "#9A5300"
SKIN = "#EFE4D6"
SKIN_EDGE = "#C9B8A3"
C_CABLE = "#E8711A"
FONT = "'Noto Sans TC','Microsoft JhengHei','PingFang TC',sans-serif"


class Svg:
    def __init__(self, w, h):
        self.w, self.h, self.parts = w, h, []

    def add(self, s):
        self.parts.append(s)

    def text(self, x, y, s, size=14, weight=400, fill=INK, anchor="start"):
        self.add(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" font-weight="{weight}" fill="{fill}" '
                 f'text-anchor="{anchor}">{escape(s)}</text>')

    def line(self, pts, color, width=2, dash=None, opacity=1):
        d = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        extra = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<polyline points="{d}" fill="none" stroke="{color}" stroke-width="{width}" opacity="{opacity}" '
                 f'stroke-linejoin="round" stroke-linecap="round"{extra}/>')

    def poly(self, pts, fill, stroke=None, sw=1.5, opacity=1):
        d = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        s = f' stroke="{stroke}" stroke-width="{sw}" stroke-linejoin="round"' if stroke else ""
        self.add(f'<polygon points="{d}" fill="{fill}" opacity="{opacity}"{s}/>')

    def rect(self, x, y, w, h, fill, stroke=None, rx=0, sw=1.5, dash=None, opacity=1, rot=None):
        s = f' stroke="{stroke}" stroke-width="{sw}"' if stroke else ""
        if dash:
            s += f' stroke-dasharray="{dash}"'
        if rot:
            s += f' transform="rotate({rot[0]:.1f} {rot[1]:.1f} {rot[2]:.1f})"'
        self.add(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" fill="{fill}" '
                 f'opacity="{opacity}"{s}/>')

    def circle(self, x, y, r, fill, stroke=None, sw=1.5, dash=None):
        s = f' stroke="{stroke}" stroke-width="{sw}"' if stroke else ""
        if dash:
            s += f' stroke-dasharray="{dash}"'
        self.add(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="{fill}"{s}/>')

    def dim_h(self, x0, x1, y, label, color=MUTED):
        """水平尺寸線。"""
        self.line([(x0, y), (x1, y)], color, 1)
        for x in (x0, x1):
            self.line([(x, y - 5), (x, y + 5)], color, 1)
        self.text((x0 + x1) / 2, y - 6, label, 11.5, 600, color, "middle")

    def dim_v(self, x, y0, y1, label, color=MUTED, side=1):
        self.line([(x, y0), (x, y1)], color, 1)
        for y in (y0, y1):
            self.line([(x - 5, y), (x + 5, y)], color, 1)
        self.text(x + 8 * side, (y0 + y1) / 2 + 4, label, 11.5, 600, color, "start" if side > 0 else "end")

    def render(self):
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
                f'viewBox="0 0 {self.w} {self.h}" font-family="{FONT}">\n'
                f'<rect width="{self.w}" height="{self.h}" fill="{BG}"/>\n' + "\n".join(self.parts) + "\n</svg>\n")


def fmt(v):
    return f"{v:g}"


# ============================================================== 圖一：左右手整體配置
FINGERS = [  # (名稱, 中心 x, 寬, 長, 指根 y 偏移)；手部座標：x+ 拇指側、y+ 手腕，指根關節線 y = 0
    ("小指", -28.0, 15.0, 77.0, 8.0),
    ("無名指", -9.0, 17.0, 98.0, 2.0),
    ("中指", 11.0, 19.0, 104.0, 0.0),
    ("食指", 31.5, P["IDX_W"], 93.0, 2.0),
]


def hand(s: Svg, cx, cy, sign, k, label):
    """畫一隻手（手背朝上、手指朝上）。sign=+1 左手（拇指在右），-1 右手。"""
    def pt(x, y):
        return (cx + sign * x * k, cy + y * k)

    hw, ww, dl = P["HAND_W"] / 2, P["WRIST_W"] / 2, P["DORSUM_L"]
    # 手套袖口
    s.poly([pt(-ww - 2, dl), pt(ww + 2, dl), pt(ww + 2, dl + 28), pt(-ww - 2, dl + 28)], "#E7E1D6", SKIN_EDGE, 1, )
    # 拇指（從手掌橈側靠手腕處往外上伸出）
    tx, ty = pt(hw - 10, 72)
    ang = 42 * sign
    s.rect(tx - 11 * k, ty - 66 * k, 22 * k, 70 * k, SKIN, SKIN_EDGE, rx=11 * k, rot=(ang, tx, ty))
    # 手掌（手背）
    s.poly([pt(-hw + 2, -2), pt(hw, -2), pt(hw, 48), pt(ww, dl), pt(-ww, dl), pt(-hw, 45)], SKIN, SKIN_EDGE)
    s.line([pt(hw, 46), pt(hw - 9, 66)], SKIN_EDGE, 1.5)
    # 四指
    for name, fx, fw, fl, fy in FINGERS:
        x0, y0 = pt(fx - fw / 2 if sign > 0 else fx + fw / 2, fy - fl)
        s.rect(x0, y0, fw * k, (fl + 6) * k, SKIN, SKIN_EDGE, rx=fw * k / 2)
        # 指節線（近節與中節交界）
        if name == "食指":
            jx0, jy = pt(fx - fw / 2, fy - P["IDX_P1_L"])
            jx1, _ = pt(fx + fw / 2, fy - P["IDX_P1_L"])
            s.line([(jx0, jy), (jx1, jy)], SKIN_EDGE, 1.2, "3 3")
    # 指根關節線
    s.line([pt(-hw, 0), pt(hw, 0)], SKIN_EDGE, 1, "2 4")

    # ---- 主機盒 ----
    ow, ol = P["OUT_W"], P["OUT_L"]
    z0 = P["HOUSING_TO_KNUCKLE"]
    fl = P["FLANGE"]
    a, b = pt(-ow / 2 - fl, z0 - fl), pt(ow / 2 + fl, z0 + ol + fl)
    s.rect(min(a[0], b[0]), a[1], abs(b[0] - a[0]), b[1] - a[1], "#C9CDD3", "#8B929C", rx=8, sw=1, dash="3 3")
    a, b = pt(-ow / 2, z0), pt(ow / 2, z0 + ol)
    s.rect(min(a[0], b[0]), a[1], abs(b[0] - a[0]), b[1] - a[1], INK, rx=7)
    # USB-C（朝手腕）
    ux = (LAYOUT["XIAO"][0] + LAYOUT["XIAO"][1]) / 2
    a, b = pt(ux - P["USB_OPEN_W"] / 2, z0 + ol - 1.2), pt(ux + P["USB_OPEN_W"] / 2, z0 + ol + 1.2)
    s.rect(min(a[0], b[0]), a[1], abs(b[0] - a[0]), b[1] - a[1], "#9AA1AA", rx=2)
    # 燈號窗（靠手腕、略偏小指側）
    lx, ly = pt(LAYOUT["LED"][0], z0 + ol / 2 + LAYOUT["LED"][1])
    s.circle(lx, ly, P["LED_WIN_D"] / 2 * k, AMBER)

    # ---- 線材與按鈕座 ----
    ix_r = 31.5 + P["IDX_W"] / 2          # 食指拇指側邊緣
    knuckle_y = 2.0
    pod_y = knuckle_y - P["POD_POS"]
    exit_pt = (ow / 2, z0 + ol / 2 + LAYOUT["CABLE_EXIT_Z"])
    route = [exit_pt, (ow / 2 + 6, exit_pt[1] - 4), (ix_r + 1.5, knuckle_y + 6)]
    # 跨關節的 S 形餘長
    for i in range(5):
        route.append((ix_r + (2.6 if i % 2 == 0 else 0.4), knuckle_y + 3 - i * 2.6))
    route.append((ix_r + 1.5, pod_y + P["POD_L"] / 2))
    s.line([pt(x, y) for x, y in route], C_CABLE, 2.2)
    a, b = pt(ix_r - 0.5, pod_y - P["POD_L"] / 2), pt(ix_r + P["POD_P"] - 0.5, pod_y + P["POD_L"] / 2)
    s.rect(min(a[0], b[0]), a[1], abs(b[0] - a[0]), b[1] - a[1], AMBER_DEEP, rx=3 * k)
    bx, by = pt(ix_r + P["POD_P"] - 0.5, pod_y)
    s.circle(bx, by, 2.2 * k, AMBER)

    s.text(cx, cy + (P["DORSUM_L"] + 46) * k, label, 18, 900, INK, "middle")
    return pt


def make_hands():
    k = 2.0
    s = Svg(1120, 780)
    s.text(60, 56, "手套機構配置：左右手整體（俯視，手背朝上）", 24, 900)
    s.text(60, 84, "主機盒在手背、按鈕座在食指第三指節（近節）的拇指側；右手是左手的鏡射。"
           "尺寸來源：docs/mechanical/make_layout.py", 13.5, 400, MUTED)

    cy = 300
    pr = hand(s, 270, cy, -1, k, "右手")
    pl = hand(s, 640, cy, +1, k, "左手（主模型）")

    # 鏡射面
    mx = 455
    s.line([(mx, 120), (mx, 700)], AMBER_DEEP, 1.5, "8 6")
    s.text(mx, 716, "鏡射面", 12.5, 700, AMBER_DEEP, "middle")
    s.text(mx, 733, "（SolidWorks：插入 → 鏡射零件）", 11.5, 400, MUTED, "middle")

    # 左手尺寸標註
    ow, ol, z0 = P["OUT_W"], P["OUT_L"], P["HOUSING_TO_KNUCKLE"]
    a, b = pl(-ow / 2, z0 + ol), pl(ow / 2, z0 + ol)
    s.dim_h(a[0], b[0], b[1] + 22, f"{fmt(round(ow, 1))}")
    a, b = pl(-ow / 2, z0), pl(-ow / 2, z0 + ol)
    s.dim_v(a[0] - 16, a[1], b[1], f"{fmt(round(ol, 1))}", side=-1)
    a, b = pl(-ow / 2, 0), pl(-ow / 2, z0)
    s.dim_v(a[0] - 16, a[1], b[1], f"{fmt(z0)}", side=-1)
    ix_r = 31.5 + P["IDX_W"] / 2
    a, b = pl(ix_r + P["POD_P"] + 6, 2.0), pl(ix_r + P["POD_P"] + 6, 2.0 - P["POD_POS"])
    s.dim_v(a[0], b[1], a[1], f"{fmt(P['POD_POS'])}")

    # 圖例與重點
    x0, y0 = 800, 130
    s.rect(x0, y0, 280, 530, "#FFFFFF", LINE, rx=14)
    s.text(x0 + 20, y0 + 32, "圖例", 15, 700, AMBER_DEEP)
    items = [
        (INK, "主機盒（電子零件全部在內）"),
        ("#C9CDD3", "TPU 底墊縫線邊"),
        (AMBER, "燈號導光窗（靠手腕、偏小指側）"),
        ("#9AA1AA", "USB-C 充電孔（朝手腕）"),
        (AMBER_DEEP, "按鈕座＋按鍵"),
        (C_CABLE, "按鈕線（跨關節留 S 形餘長）"),
    ]
    for i, (c, t) in enumerate(items):
        y = y0 + 62 + i * 28
        s.rect(x0 + 20, y - 11, 16, 14, c, rx=3)
        s.text(x0 + 46, y, t, 12.5)
    s.text(x0 + 20, y0 + 258, "主要尺寸（mm）", 15, 700, AMBER_DEEP)
    rows = [
        ("主機盒外形", f"{fmt(round(ow, 1))} × {fmt(round(ol, 1))} × {fmt(round(P['OUT_H'], 1))}"),
        ("前緣到指根關節", fmt(z0)),
        ("按鈕中心到指根關節", fmt(P["POD_POS"])),
        ("按鈕座", f"{fmt(P['POD_L'])} × {fmt(P['POD_H'])} × {fmt(P['POD_P'])}"),
        ("按壓方向往掌心傾斜", f"{fmt(P['POD_TILT'])}°"),
        ("參考掌寬／手背長", f"{fmt(P['HAND_W'])}／{fmt(P['DORSUM_L'])}"),
    ]
    for i, (a_, b_) in enumerate(rows):
        y = y0 + 288 + i * 25
        s.text(x0 + 20, y, a_, 12.5, 400, MUTED)
        s.text(x0 + 262, y, b_, 12.5, 700, INK, "end")
    s.text(x0 + 20, y0 + 448, "手部尺寸是成人參考值，", 12, 400, MUTED)
    s.text(x0 + 20, y0 + 468, "實際以組員的手與手套量測為準，", 12, 400, MUTED)
    s.text(x0 + 20, y0 + 488, "改 make_layout.py 的 P 後重新產生。", 12, 400, MUTED)
    (OUT / "layout_hands.svg").write_text(s.render(), encoding="utf-8")


# ============================================================== 圖二：主機盒與按鈕座
def make_housing():
    s = Svg(1120, 900)
    s.text(60, 56, "主機盒內部配置、厚度剖面、按鈕座（左手）", 24, 900)
    s.text(60, 84, "主機盒座標：X+ 拇指側、Z+ 手腕、Y+ 離開手背；右手鏡射後 X 反向，零件本身不鏡射（見規劃文件）",
           13.5, 400, MUTED)

    # ---- A. 俯視內部配置 ----
    k = 6.0
    cx, cy = 300, 330
    def q(x, z):
        return (cx + x * k, cy + z * k)
    s.text(60, 130, "A　俯視：內部配置（比例 6:1）", 16, 700, AMBER_DEEP)
    ow, ol = P["OUT_W"], P["OUT_L"]
    a = q(-ow / 2, -ol / 2)
    s.rect(a[0], a[1], ow * k, ol * k, "#FFFFFF", INK, rx=4 * k, sw=2)
    a = q(-HX, -HZ)
    s.rect(a[0], a[1], P["IN_W"] * k, P["IN_L"] * k, "none", "#B8B2A6", rx=P["INNER_R"] * k, sw=1, dash="4 3")
    # 下層
    x0, x1, z0, z1 = LAYOUT["BAT"]
    a = q(x0, z0)
    s.rect(a[0], a[1], (x1 - x0) * k, (z1 - z0) * k, "#2E7D5B", "#2E7D5B", rx=6, opacity=0.16, dash="6 4")
    bl = q(x1, 6.0)
    s.line([bl, (bl[0] + 60, bl[1] + 30)], "#2E7D5B", 1.2)
    s.text(bl[0] + 64, bl[1] + 34, "下層：電池", 11.5, 700, "#2E7D5B")
    s.text(bl[0] + 64, bl[1] + 50, f"{fmt(P['BAT_L'])}×{fmt(P['BAT_W'])}×{fmt(P['BAT_T'])}（虛線）", 11, 400, "#2E7D5B")
    lx, lz = LAYOUT["LRA"]
    c = q(lx, lz)
    s.circle(c[0], c[1], P["LRA_D"] / 2 * k, "#E9D5FF", "#7C3AED", 1.5, "5 3")
    s.line([(c[0] - P["LRA_D"] / 2 * k, c[1]), (c[0] - P["LRA_D"] / 2 * k - 34, c[1] + 40)], "#7C3AED", 1.2)
    s.text(c[0] - P["LRA_D"] / 2 * k - 38, c[1] + 54, "下層：LRA", 11.5, 700, "#7C3AED", "end")
    s.text(c[0] - P["LRA_D"] / 2 * k - 38, c[1] + 70, "黏底殼（虛線）", 11, 400, "#7C3AED", "end")
    # 上層
    for key, name, color in (("XIAO", "XIAO ESP32C3", "#1F4E8C"), ("DRV", "DRV2605L", "#2563EB")):
        x0, x1, z0, z1 = LAYOUT[key]
        a = q(x0, z0)
        s.rect(a[0], a[1], (x1 - x0) * k, (z1 - z0) * k, color, rx=4, opacity=0.85)
        s.text((q(x0, 0)[0] + q(x1, 0)[0]) / 2, q(0, (z0 + z1) / 2)[1], name, 12, 700, "#FFFFFF", "middle")
        s.text((q(x0, 0)[0] + q(x1, 0)[0]) / 2, q(0, (z0 + z1) / 2)[1] + 16, "上層", 10.5, 400, "#DCE6F5", "middle")
    lc = q(*LAYOUT["LED"])
    s.circle(lc[0], lc[1], P["LED_D"] / 2 * k, "#2B2B2B", INK, 1)
    s.rect(lc[0] - 2.5 * k, lc[1] - 2.5 * k, 5 * k, 5 * k, AMBER, rx=2)
    s.text(lc[0], lc[1] + P["LED_D"] / 2 * k + 30, "WS2812B 圓板 Ø10", 11, 700, AMBER_DEEP, "middle")
    x0, x1, z0, z1 = LAYOUT["ANT"]
    a = q(x0, z0)
    s.rect(a[0], a[1], (x1 - x0) * k, (z1 - z0) * k, "none", "#B45309", rx=3, sw=1.5, dash="2 3")
    s.text(q(0, 0)[0], q(0, z0)[1] + 18, "天線 40×20（貼上殼內側）", 11, 700, "#B45309", "middle")
    # USB-C 開孔
    ux = (LAYOUT["XIAO"][0] + LAYOUT["XIAO"][1]) / 2
    a = q(ux - P["USB_OPEN_W"] / 2, ol / 2 - P["WALL"])
    s.rect(a[0], a[1] - 2, P["USB_OPEN_W"] * k, P["WALL"] * k + 4, "#9AA1AA", INK, rx=3, sw=1)
    s.text(q(ux, 0)[0], q(0, ol / 2)[1] + 22, f"USB-C 開孔 {fmt(P['USB_OPEN_W'])}×{fmt(P['USB_OPEN_H'])}", 11, 700,
           INK, "middle")
    # 線材出口、開關
    e = q(ow / 2, LAYOUT["CABLE_EXIT_Z"])
    s.circle(e[0], e[1], 7, C_CABLE)
    s.line([(e[0], e[1]), (e[0] + 40, e[1] - 30)], C_CABLE, 2.2)
    s.text(e[0] + 44, e[1] - 34, "按鈕線出口", 11.5, 700, C_CABLE)
    sw_ = q(LAYOUT["SWITCH_X"], ol / 2)
    s.rect(sw_[0] - 15, sw_[1] - 6, 30, 12, "#9AA1AA", INK, rx=2, sw=1)
    s.text(sw_[0], sw_[1] + 26, "主電源開關", 11, 700, INK, "middle")
    # 方向與尺寸
    s.dim_h(q(-ow / 2, 0)[0], q(ow / 2, 0)[0], q(0, -ol / 2)[1] - 26, f"{fmt(round(ow, 1))}")
    s.dim_v(q(ow / 2, 0)[0] + 70, q(0, -ol / 2)[1], q(0, ol / 2)[1], f"{fmt(round(ol, 1))}")
    s.line([(q(0, -ol / 2)[0], q(0, -ol / 2)[1] - 50), (q(0, ol / 2)[0], q(0, ol / 2)[1] + 60)], AMBER_DEEP, 1, "8 6")
    s.text(q(0, 0)[0], q(0, -ol / 2)[1] - 56, "鏡射面 X = 0", 11, 700, AMBER_DEEP, "middle")
    s.text(q(-ow / 2, 0)[0], q(0, ol / 2)[1] + 62, "↓ 手腕（Z+）", 11.5, 700, MUTED)
    s.text(q(ow / 2, 0)[0], q(0, ol / 2)[1] + 62, "拇指側（X+）→", 11.5, 700, MUTED, "end")

    # ---- B. 剖面（從手腕往手指看） ----
    k2 = 6.0
    bx0, by0 = 760, 175
    s.text(660, 130, "B　剖面：厚度堆疊（從手腕看，比例 6:1）", 16, 700, AMBER_DEEP)
    width = ow * k2
    total = P["OUT_H"] * k2
    n = len(STACK)
    gap = 19
    ly0 = by0 + total / 2 + (n - 1) * gap / 2      # 標籤由下往上排
    y = by0 + total
    for i, (name, t, color) in enumerate(STACK):
        h = t * k2
        s.rect(bx0, y - h, width, h, color, "#FFFFFF", sw=0.8)
        ly = ly0 - i * gap
        s.line([(bx0, y - h / 2), (bx0 - 14, y - h / 2), (bx0 - 30, ly - 4)], MUTED, 1)
        s.text(bx0 - 34, ly, f"{name} {fmt(round(t, 2))}", 11, 600, INK, "end")
        y -= h
    s.dim_v(bx0 + width + 14, by0, by0 + total, f"{fmt(round(P['OUT_H'], 1))}")
    s.text(bx0 + width / 2, by0 + total + 22, f"手背（底面橫向弧度 R{fmt(P['BASE_R'])}）", 11.5, 400, MUTED, "middle")
    s.text(660, by0 + total + 62, "厚度目標 ≤ 16 mm；換 4 mm 厚電池可再薄 1 mm。", 11.5, 400, MUTED)

    # ---- C. 按鈕座（食指近節橫切面） ----
    k3 = 7.0
    s.text(660, 400, "C　按鈕座：食指第三指節橫切面（左手，比例 7:1）", 16, 700, AMBER_DEEP)
    fx, fy = 800, 610
    r = P["IDX_W"] / 2 * k3
    s.circle(fx, fy, r, SKIN, SKIN_EDGE, 1.5)
    s.circle(fx, fy, r + 1.2 * k3, "none", "#B8B2A6", 1, "4 3")
    s.text(fx, fy + 4, "食指", 13, 700, MUTED, "middle")
    s.text(fx, fy - r - 2.2 * k3, "手背 ↑", 11.5, 700, MUTED, "middle")
    s.text(fx, fy + r + 2.2 * k3 + 10, "掌心 ↓", 11.5, 700, MUTED, "middle")
    # 按鈕座在拇指側（右邊），往掌心傾斜
    import math
    tilt = math.radians(P["POD_TILT"])
    ux_, uy_ = math.cos(tilt), math.sin(tilt)       # 按鍵朝外方向（往右下 = 拇指側偏掌心）
    vx_, vy_ = -uy_, ux_
    base_c = (fx + (r + 1.2 * k3) * ux_, fy + (r + 1.2 * k3) * uy_)
    ph, pp = P["POD_H"] * k3, P["POD_P"] * k3
    def pp_(a, b):
        return (base_c[0] + ux_ * a + vx_ * b, base_c[1] + uy_ * a + vy_ * b)
    s.poly([pp_(0, -ph / 2), pp_(pp, -ph / 2), pp_(pp, ph / 2), pp_(0, ph / 2)], AMBER_DEEP, INK, 1.2)
    sw_ = P["SW_BODY"] * k3
    s.poly([pp_(1.2 * k3, -sw_ / 2), pp_(1.2 * k3 + 3.5 * k3, -sw_ / 2), pp_(1.2 * k3 + 3.5 * k3, sw_ / 2),
            pp_(1.2 * k3, sw_ / 2)], "#4B5563")
    cap = P["CAP_D"] * k3
    rim = P["RIM"] * k3
    cap_top = rim + 1.35 * k3                       # 鍵帽圓頂凸出護圈 1.35 mm（邊緣 0.7 mm）
    s.poly([pp_(pp - 0.2 * k3, -cap / 2), pp_(pp + cap_top, -cap / 2), pp_(pp + cap_top, cap / 2),
            pp_(pp - 0.2 * k3, cap / 2)], AMBER)
    for sgn in (-1, 1):
        s.poly([pp_(pp, sgn * cap / 2 + sgn * 1), pp_(pp + rim, sgn * cap / 2 + sgn * 1),
                pp_(pp + rim, sgn * (ph / 2)), pp_(pp, sgn * (ph / 2))], "#7A4200")
    # 拇指按壓方向
    tip = pp_(pp + cap_top + 4, 0)
    tail = pp_(pp + cap_top + 70, 0)
    s.line([tail, tip], INK, 2)
    s.poly([tip, (tip[0] + 12 * ux_ + 6 * vx_, tip[1] + 12 * uy_ + 6 * vy_),
            (tip[0] + 12 * ux_ - 6 * vx_, tip[1] + 12 * uy_ - 6 * vy_)], INK)
    s.text(tail[0] + 6, tail[1] + 4, "拇指按壓", 12, 700)
    s.text(fx + r + 30, fy - r - 6, f"往掌心傾斜 {fmt(P['POD_TILT'])}°", 11.5, 700, AMBER_DEEP)
    notes = [
        f"6×6 輕觸開關＋Ø{fmt(P['CAP_D'])} 鍵帽，鍵帽凸出周圍 {fmt(P['RIM'])} mm 低護圈約 0.7 mm",
        f"座體 {fmt(P['POD_L'])}（沿手指）× {fmt(P['POD_H'])} × 凸出 {fmt(P['POD_P'])} mm，底面依手指弧度",
        "縫在手套上（底部縫線孔），線從座體靠手腕端出來",
    ]
    for i, t in enumerate(notes):
        s.text(660, 790 + i * 22, "• " + t, 12)

    # ---- D. 介面清單 ----
    x0, y0 = 60, 560
    s.rect(x0, y0, 560, 300, "#FFFFFF", LINE, rx=14)
    s.text(x0 + 20, y0 + 32, "D　殼體介面（建模時要留的開口與特徵）", 15, 700, AMBER_DEEP)
    rows = [
        "USB-C：朝手腕；插座面距外殼表面 ≤ 0.6 mm，開孔讓線材塑膠頭伸入",
        f"燈號：上殼 Ø{fmt(P['LED_WIN_D'])} 導光窗，靠手腕端、偏小指側 3 mm，內側有遮光筒",
        "按鈕線：拇指側壁出線，加 TPU 護套防折；跨指根關節留 S 形餘長",
        "天線 40×20：上殼內側靠指根那半，不可夾在電池與手之間",
        "上下殼：長邊 4 個卡扣（原型可改 M2 自攻螺絲＋外壁凸耳）",
        f"底部：TPU 底墊含 {fmt(P['FLANGE'])} mm 縫線邊，縫或黏在手套上",
        "電源開關（可選）：手腕側壁小指那半，需改接線（串在電池 BAT+）",
        "LRA 黏在底殼內側，整個主機盒一起震，透過底墊傳到手背",
    ]
    for i, t in enumerate(rows):
        s.text(x0 + 20, y0 + 64 + i * 28, "• " + t, 12.5)
    (OUT / "layout_housing.svg").write_text(s.render(), encoding="utf-8")


# ============================================================== SolidWorks 全域變數
def make_sw_params():
    lines = ["' Haptic glove - global variables (mm / deg). Generated by make_layout.py; edit there, not here.",
             "' SolidWorks: Tools > Equations > Import. Left hand is the master; right = Insert > Mirror Part."]
    for key, v in P.items():
        lines.append(f'"{key}" = {fmt(round(v, 3))}')
    lines.append(f'"OUT_H" = {fmt(round(P["OUT_H"], 3))}')
    (OUT / "glove_params.txt").write_text("\r\n".join(dict.fromkeys(lines)) + "\r\n", encoding="ascii")


if __name__ == "__main__":
    make_hands()
    make_housing()
    make_sw_params()
    print("OK:", ", ".join(p.name for p in sorted(OUT.glob("layout_*.svg"))), "+ glove_params.txt")
