"""產生手套組裝說明書（A4 橫式，HTML → PDF）。

    python docs/assembly/make_assembly_guide.py

1. 用 anti/build_models.py 的零件與 render_previews.py 的渲染器畫出每一步的 3D 圖（img/*.png）
2. 把標註（引線、箭頭）疊在圖上，排成 guide.html
3. 用 Microsoft Edge 列印成 assembly_guide.pdf

零件尺寸改了就重新執行一次，圖會跟著更新。
"""
from __future__ import annotations

import html
import math
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "anti"))  # 模型程式在 anti/

import build_models as bm  # noqa: E402
from cad_kernel import Mesh, box, cylinder  # noqa: E402
from render_previews import ortho_projector, render_ortho_view, write_png  # noqa: E402

IMG = HERE / "img"
P = bm.P
W, H = 1000, 640          # 步驟圖解析度（px）
TW, TH = 320, 230         # 零件縮圖

# ============================================================== 零件（組合座標，左手）
pad = bm.build_tpu_base_pad(curved=True).translate(0.0, 0.0, -P["PAD_T"])
bottom = bm.build_housing_bottom()
top = bm.build_housing_top()
pod = bm.build_button_pod_base()
cap = bm.build_button_cap()
bezel = bm.build_button_pod_bezel()
diffuser_raw = bm.build_led_diffuser()
grommet_raw = bm.build_cable_grommet()
clip_raw = bm.build_knuckle_cable_clip()

diffuser = diffuser_raw.translate(bm.LED_CX, bm.LED_CY, bm.Z_CEIL)
grommet = grommet_raw.rotate_y(90.0).translate(P["OUT_W"] / 2.0 - 3.0, bm.CABLE_Y, bm.Z_SPLIT)
clip = clip_raw.rotate_z(-15.0).translate(+39.5, P["OUT_L"] / 2.0 + P["HOUSING_TO_KNUCKLE"] - 1.5, -5.5)
elec = {e.name: e for e in bm.build_dummy_electronics()}
battery, lra = elec["ELEC_LiPo_503035"], elec["ELEC_LRA_Motor"]
slide = elec["ELEC_SlideSwitch"].copy("slide")
slide.merge(elec["ELEC_SlideSwitch_lever"])
xiao = [elec["ELEC_XIAO_PCB"], elec["ELEC_XIAO_USBC"]]
drv, antenna = elec["ELEC_DRV2605L"], elec["ELEC_FPC_Antenna"]
led = [elec["ELEC_WS2812B"], elec["ELEC_WS2812B_5050"]]   # Ø10 圓板＋5050 燈珠
ANT_CY = (bm.ANT_Y0 + bm.ANT_Y1) / 2
foam_z = bm.Z_FLOOR + 0.1 + P["BAT_T"]
foam = box(bm.BAT_X0, bm.BAT_Y0, foam_z, bm.BAT_X1, bm.BAT_Y1, foam_z + P["FOAM_T"], name="foam", color="#E4DDCF")
hand = bm.build_reference_hand_left()
cable = bm.build_routed_cable_left()
pod_on_hand = [bm.place_button_pod_on_left_hand(m) for m in (pod, cap, bezel)]

# 按鈕座區域（按鈕座自己的座標：u 沿手指、w 朝外）
STEM_TOP = bm.STEM_TOP
switch = box(-3.0, -3.0, bm.SW_FLOOR, 3.0, 3.0, bm.SW_FLOOR + 3.5, name="switch", color="#475569")
switch.merge(cylinder(0.0, 0.0, bm.SW_FLOOR + 3.45, STEM_TOP, 1.75, 24, name="stem", color="#475569"))
wire_z = bm.SW_FLOOR + 1.25


def wires(dz: float) -> list[Mesh]:
    return [box(-22.0, -1.3, wire_z - 0.4 + dz, -2.6, -0.5, wire_z + 0.4 + dz, name="w_red", color="#D64545"),
            box(-22.0, 0.5, wire_z - 0.4 + dz, -2.6, 1.3, wire_z + 0.4 + dz, name="w_blk", color="#2B2B2B")]


def screw(cx: float, cy: float, z: float) -> Mesh:
    s = cylinder(cx, cy, z - 8.0, z, 0.95, 16, name="screw", color="#8B95A3")
    s.merge(cylinder(cx, cy, z, z + 1.3, 1.9, 20, name="head", color="#8B95A3"))
    return s


def center(m: Mesh) -> tuple[float, float, float]:
    xs, ys, zs = zip(*m.verts)
    return ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, (min(zs) + max(zs)) / 2)


def up(m: Mesh, dz: float) -> Mesh:
    return m.translate(0.0, 0.0, dz)


# ============================================================== 渲染＋標註
class Fig:
    """一張步驟圖：3D 渲染＋疊在上面的 SVG 標註。"""

    def __init__(self, name, meshes, az, el, focus=None, margin=0.80, w=W, h=H):
        self.name, self.w, self.h = name, w, h
        buf = render_ortho_view(meshes, w, h, az, el, bg=(255, 255, 255), margin=margin, focus=focus)
        write_png(IMG / f"{name}.png", w, h, buf)
        self.project = ortho_projector(focus or meshes, w, h, az, el, margin)
        self.marks: list[str] = []
        print("rendered", name)

    def label(self, p3, text, dx, dy, color="#1B1E22"):
        x, y = self.project(p3)
        tx, ty = x + dx, y + dy
        anchor = "start" if dx >= 0 else "end"
        lines = text.split("\n")
        # 文字不可超出圖框：估計寬度（中文 18 px、英數 10 px）後把引線端點往內收
        tw = max(sum(18 if ord(ch) > 0x2E80 else 10 for ch in t) for t in lines)
        tx = min(tx, self.w - 14 - 12 - tw) if dx >= 0 else max(tx, 14 + 12 + tw)
        ty = min(max(ty, 24), self.h - 14 - 22 * len(lines))
        self.marks.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{color}"/>'
            f'<polyline points="{x:.1f},{y:.1f} {tx:.1f},{ty:.1f} {tx + (8 if dx >= 0 else -8):.1f},{ty:.1f}" '
            f'fill="none" stroke="{color}" stroke-width="1.6"/>')
        for i, t in enumerate(lines):
            self.marks.append(
                f'<text x="{tx + (12 if dx >= 0 else -12):.1f}" y="{ty + 6 + i * 22:.1f}" font-size="18" '
                f'font-weight="{700 if i == 0 else 400}" fill="{color}" text-anchor="{anchor}" '
                f'class="halo">{html.escape(t)}</text>')

    def arrow(self, p_from, p_to, color="#E8711A"):
        (x0, y0), (x1, y1) = self.project(p_from), self.project(p_to)
        ang = math.atan2(y1 - y0, x1 - x0)
        hx, hy = x1 - 14 * math.cos(ang), y1 - 14 * math.sin(ang)
        px, py = -math.sin(ang) * 7, math.cos(ang) * 7
        self.marks.append(
            f'<line x1="{x0:.1f}" y1="{y0:.1f}" x2="{hx:.1f}" y2="{hy:.1f}" stroke="{color}" stroke-width="3" '
            f'stroke-dasharray="7 5"/>'
            f'<polygon points="{x1:.1f},{y1:.1f} {hx + px:.1f},{hy + py:.1f} {hx - px:.1f},{hy - py:.1f}" fill="{color}"/>')

    def html(self, cls="fig"):
        return (f'<div class="{cls}"><img src="img/{self.name}.png" alt="">'
                f'<svg viewBox="0 0 {self.w} {self.h}" preserveAspectRatio="xMidYMid meet">{"".join(self.marks)}</svg></div>')


# ============================================================== 各頁內容
pages: list[str] = []
HX, HY = P["OUT_W"] / 2.0, P["OUT_L"] / 2.0


def step_page(no, title, sub, fig: Fig, parts, steps, notes=(), extra=""):
    parts_html = "".join(f"<li>{p}</li>" for p in parts)
    steps_html = "".join(f"<li>{s}</li>" for s in steps)
    notes_html = "".join(f"<p>{n}</p>" for n in notes)
    pages.append(f"""
<section class="page" id="p{len(pages) + 1}">
  <header><div class="no">{no}</div><div><h1>{title}</h1><p class="sub">{sub}</p></div></header>
  <div class="body">
    {fig.html()}
    <aside>
      <h2>這一步用到</h2><ul class="parts">{parts_html}</ul>
      <h2>做法</h2><ol>{steps_html}</ol>
      {f'<div class="note"><b>注意</b>{notes_html}</div>' if notes else ''}
      {extra}
    </aside>
  </div>
  <footer>機車用觸覺輔助手套　組裝說明書　·　圖為左手；右手用 R_ 零件，步驟相同<span>{len(pages) + 1}</span></footer>
</section>""")


# ---- 封面
full = [hand, pad, bottom, top, diffuser, grommet, *pod_on_hand, cable, clip]
cover = Fig("cover", full, -50, 38, margin=0.9, w=1100, h=700)
cover.label((0.0, bm.LED_CY, bm.Z_TOP), "主機盒（手背）", -150, -200)
cover.label(center(pod_on_hand[2]), "按鈕座（食指第三指節拇指側）", 40, -170)
pages.append(f"""
<section class="page cover" id="p1">
  <div class="cover-text">
    <p class="eyebrow">NCKU 單晶片 × 工業設計　第九組</p>
    <h1>機車用觸覺輔助手套<br>組裝說明書</h1>
    <p class="lead">手背主機盒＋食指按鈕座，左右手各一組。<br>本說明以左手示範，右手使用鏡射零件（R_），步驟完全相同。</p>
    <ol class="toc" start="0">
      <li>零件與工具</li><li>按鈕開關接線</li><li>鍵帽與壓框</li><li>下殼：馬達、開關、電池</li>
      <li>上層電路板與接線</li><li>上殼內側：導光窗與天線</li><li>合蓋、護套、鎖螺絲</li>
      <li>底墊固定到手套</li><li>按鈕座與走線</li><li>右手與功能測試</li>
    </ol>
  </div>
  {cover.html("fig cover-fig")}
  <footer>列印檔：anti/stl/print、anti/3mf　·　接線圖：docs/wiring　·　韌體：firmware/<span>1</span></footer>
</section>""")

# ---- 零件與工具
thumbs = [
    ("L_01 TPU 底墊", "TPU 95A", "1", pad),
    ("L_02 下殼", "PETG／PLA+", "1", bottom),
    ("L_03 上殼", "PETG／PLA+", "1", top),
    ("L_04 按鈕座", "PETG／TPU", "1", pod),
    ("C_05 鍵帽", "PETG／PLA+", "1", cap),
    ("C_06 按鈕壓框", "PETG／PLA+", "1", bezel),
    ("C_07 導光窗", "透明／霧白 PETG", "1", diffuser_raw),
    ("C_08 線材護套", "TPU 95A", "1", grommet_raw),
    ("C_09 走線夾", "TPU 95A", "1", clip_raw),
]
cells = []
for i, (name, mat, qty, mesh) in enumerate(thumbs):
    f = Fig(f"part_{i + 1:02d}", [mesh], -55, 32, margin=0.82, w=TW, h=TH)
    cells.append(f'<div class="cell">{f.html("thumb")}<b>{name}</b><span>{mat}　× {qty}</span></div>')
pages.append(f"""
<section class="page" id="p2">
  <header><div class="no">0</div><div><h1>零件與工具</h1><p class="sub">每隻手的數量。列印件在 anti/stl/print（右手用 R_01–R_04，C_ 開頭左右共用）</p></div></header>
  <div class="body parts-page">
    <div class="grid">{"".join(cells)}</div>
    <aside>
      <h2>電子零件</h2>
      <ul class="parts">
        <li>Seeed XIAO ESP32C3（含附的外接天線）</li><li>DRV2605L 模組</li><li>硬幣型震動馬達（ERM）Ø10</li>
        <li>WS2812B 圓形小板 Ø10</li><li>鋰聚合物電池 503035</li><li>6×6×5 輕觸開關</li><li>SS12D00 滑動開關（主電源）</li>
      </ul>
      <h2>五金耗材</h2>
      <ul class="parts">
        <li>M2×8 自攻螺絲 × 4</li><li>兩芯矽膠線 Ø1.8，約 20 cm</li><li>0.5 mm 絕緣泡棉</li>
        <li>B7000 或熱熔膠</li><li>針線；選配 15 mm 魔鬼氈</li>
      </ul>
      <h2>工具</h2>
      <ul class="parts"><li>烙鐵、焊錫、剝線鉗</li><li>斜口鉗、鑷子</li><li>十字起子 PH0</li></ul>
      <div class="note"><b>列印</b><p>硬件層高 0.16 mm、3 層牆；TPU 層高 0.2 mm。底墊不想開支撐可改印 L_01b 平面版。</p></div>
    </aside>
  </div>
  <footer>機車用觸覺輔助手套　組裝說明書<span>2</span></footer>
</section>""")

# ---- 1 按鈕開關接線
f = Fig("s1_switch", [pod, up(switch, 12), *wires(12)], -140, 26, margin=0.78)
f.arrow((0, 0, 13.0), (0, 0, 4.2))
f.label((0, 0, 12 + bm.SW_FLOOR + 3.5), "6×6 輕觸開關\n接腳往外彎平", 150, -150)
f.label((-20, 0, wire_z + 12), "兩芯線焊在對角兩腳", -40, -120)
f.label((-8.0, 0.0, wire_z), "出線槽（朝手腕）", -60, 110)
step_page("1", "按鈕開關接線", "先把線焊好，再把開關放進按鈕座",
          f, ["L_04 按鈕座", "6×6×5 輕觸開關", "兩芯矽膠線 約 20 cm"],
          ["四支接腳往外彎平（不用剪），焊點會落在按鈕座下方的走線空間。",
           "紅、黑線各焊一支<b>對角</b>的腳（同一邊的兩腳內部本來就通，接對角才一定是開關的兩端）。",
           "線先從上方穿進按鈕座、從出線槽拉出，再把開關對準定位孔放下，接腳從四個缺口通過。",
           "按下開關確認有清脆的段落感，用三用電表量通斷。"],
          ["線要從朝<b>手腕</b>那端的槽出來，之後才接得到主機盒。"])

# ---- 2 鍵帽與壓框
f = Fig("s2_cap", [pod, switch, *wires(0), up(cap, 9), up(bezel, 18)], -40, 28, margin=0.8)
f.arrow((0, 0, 18.5), (0, 0, 11.0))
f.arrow((0, 6.5, 27.0), (0, 6.5, 19.5))
f.label((4.65, 0, 9 + 6.5), "耳片對準兩側卡槽", 170, -40)
f.label((0, 0, 9 + STEM_TOP), "鍵帽頂在開關按桿上", -200, -60)
f.label((0, 6.0, 18 + bm.RIM_TOP), "壓框：鍵帽凸出護圈 0.7 mm\n摸得出是按鈕", 120, -120)
step_page("2", "鍵帽與壓框", "鍵帽放進卡槽，再用壓框固定",
          f, ["C_05 鍵帽", "C_06 按鈕壓框", "B7000 或熱熔膠（少量）"],
          ["鍵帽兩側的耳片對準按鈕座的長槽放下，凸條朝上。",
           "壓框沿四周塗少量膠，蓋上壓住鍵帽耳片。",
           "膠乾前按幾下，確認鍵帽不會卡住、每次都會觸發。"],
          ["膠不要流進鍵帽周圍的縫，會把鍵帽黏死。"])

# ---- 3 下殼：LRA 與電池
f = Fig("s3_lower", [bottom, up(lra, 10), up(slide, 10), up(battery, 18), up(foam, 26)], -60, 34, margin=0.8)
f.arrow((bm.LRA_CX, bm.LRA_CY, 16.5), (bm.LRA_CX, bm.LRA_CY, 6.0))
f.arrow((bm.SWITCH_X, -HY + 1.75, 15.5), (bm.SWITCH_X, -HY + 1.75, 6.0))
f.label((bm.SWITCH_X - 4.3, -HY, 10 + 4.8), "主電源滑動開關\n撥桿穿出手腕側的槽", -80, 120)
f.arrow((8, 0, 24.5), (8, 0, 8.5))
f.label((bm.LRA_CX, bm.LRA_CY + 5.0, 10 + 4.9), "震動馬達：黏進圓座\n線從缺口拉出", -60, -150)
f.label((bm.BAT_X1, bm.BAT_Y1, 18 + 6.3), "鋰電池 503035", 90, -110)
f.label((bm.BAT_X1, 0, 26 + foam_z + 0.5), "絕緣泡棉 0.5 mm", 120, -60)
f.label((bm.USB_CX, -HY, 6.0), "手腕側（USB-C 開孔）", 40, 120)
step_page("3", "下殼：馬達、開關、電池", "震動馬達黏在底殼；主電源開關卡在手腕側",
          f, ["L_02 下殼", "震動馬達", "SS12D00 滑動開關", "鋰電池 503035", "絕緣泡棉"],
          ["震動馬達底面塗膠，壓進小指側的圓座，兩條線從缺口拉出。",
           "滑動開關撥桿朝外，塞進手腕側小指那半的卡槽，撥桿從壁上的槽穿出。",
           "電池平放在兩條限位肋之間，出線端朝小指側（靠開關）。",
           "電池上面貼一片絕緣泡棉，和上層電路板隔開。"],
          ["電池不可彎折、刺破；膨脹的電池不要使用。", "震動馬達要黏牢，鬆動會讓震動變弱又有雜音。"])

# ---- 4 上層電路板與接線
lower_done = [bottom, lra, slide, battery, foam]
f = Fig("s4_boards", [*lower_done, *[up(m, 14) for m in (*xiao, drv, *led)]], -60, 34, margin=0.8)
DRV_CX, DRV_CY = (bm.DRV_X0 + bm.DRV_X1) / 2, (bm.DRV_Y0 + bm.DRV_Y1) / 2
for p0 in ((bm.USB_CX, -4, 26), (DRV_CX, DRV_CY, 25), (bm.LED_CX, bm.LED_CY, 26)):
    f.arrow(p0, (p0[0], p0[1], p0[2] - 11))
f.label((bm.USB_CX, -HY - 1.2, 14 + 9.0), "XIAO：USB-C 對準手腕側開孔", 70, 60)
f.label((DRV_CX, bm.DRV_Y1, 14 + 9.7), "DRV2605L：轉 90°\n小指側、靠指根那半", -40, -120)
f.label((bm.LED_CX, bm.LED_CY - 2.5, 14 + 10.2), "WS2812B 圓板：燈珠朝上\n手腕側、XIAO 旁邊", -120, 150)
wiring = """
<h2>接線（左右手相同）</h2>
<table class="wire">
<tr><th>零件</th><th>接到 XIAO</th></tr>
<tr><td>按鈕兩條線</td><td>D1、GND</td></tr>
<tr><td>WS2812B DI／VCC／GND</td><td>D3／3V3／GND</td></tr>
<tr><td>DRV2605L SDA／SCL</td><td>D4／D5</td></tr>
<tr><td>DRV2605L VIN／GND</td><td>3V3／GND</td></tr>
<tr><td>馬達兩條線</td><td>DRV OUT+／OUT−</td></tr>
<tr><td>電池 ＋（經開關）／−</td><td>背面 BAT+／BAT−</td></tr>
<tr><td>電池分壓（選配）</td><td>D0，燒錄後再接</td></tr>
</table>
<p class="small">WS2812B 的 DO 不接。每條線該剪多長標在接線圖 docs/wiring/wiring_left.svg（右手 wiring_right.svg）</p>"""
step_page("4", "上層電路板與接線", "三塊板子放在泡棉上，再依下表接線",
          f, ["XIAO ESP32C3", "DRV2605L", "WS2812B 圓形小板", "細導線"],
          ["XIAO 放拇指側，USB-C 對準手腕側開孔。",
           "DRV2605L 轉 90° 放小指側、靠指根那半，架在三根支撐柱和電池泡棉上。",
           "WS2812B 圓板先焊好三條線，燈珠朝上放手腕側、離 XIAO 約 3 mm。",
           "依右表接線；<b>電池最後才焊</b>。"],
          ["電池正負極接反會燒板子，焊之前用電表確認。"], extra=wiring)

# ---- 5 上殼內側：導光窗與天線
flip = lambda m: m.rotate_x(180.0).translate(0.0, 0.0, bm.Z_TOP)  # noqa: E731  上殼翻過來，內側朝上
f = Fig("s5_top_inside", [flip(top), up(flip(diffuser), 12), up(flip(antenna), 10)], -120, 48, margin=0.8)
dpos = (bm.LED_CX, -bm.LED_CY, bm.Z_TOP - bm.Z_CEIL)
f.arrow((dpos[0], dpos[1], dpos[2] + 14), (dpos[0], dpos[1], dpos[2] + 5))
f.label((dpos[0], dpos[1], dpos[2] + 14.5), "導光窗壓進遮光筒\n圓頂朝外", 120, -110)
f.label((8.0, -ANT_CY, bm.Z_TOP - bm.Z_CEIL + 10.5), "天線 40×20\n貼靠指根那半", 150, 170)
f.arrow((0, -ANT_CY, bm.Z_TOP - bm.Z_CEIL + 10), (0, -ANT_CY, bm.Z_TOP - bm.Z_CEIL + 1.5))
step_page("5", "上殼內側：導光窗與天線", "上殼翻過來，從內側裝",
          f, ["L_03 上殼", "C_07 導光窗", "XIAO 附的外接天線"],
          ["導光窗圓頂朝外，從上殼內側壓進遮光筒、穿出 Ø6 的孔，周圍點一點膠。",
           "天線（40×20）背膠撕開，貼在上殼內側靠指根那半，貼齊定位肋。",
           "天線線頭接到 XIAO 的 U.FL 座（按到「喀」一聲）。"],
          ["天線只能貼上殼；貼在殼底（電池和手之間）訊號會被吃掉。", "天線不要折，會改變頻率、距離變短。"])

# ---- 6 合蓋、護套、鎖螺絲
inner_all = [bottom, lra, slide, battery, foam, *xiao, drv, *led]
SCREW_Z = bm.Z_TOP + 20 + 10      # 螺絲懸在上殼上方，箭頭指向耳孔
screws = [screw(x, y, SCREW_Z) for x, y in bm.LUG_CENTERS]
gr_ex = grommet.translate(12.0, 0, 0)
f = Fig("s6_close", [*inner_all, gr_ex, up(top, 20), up(diffuser, 20), *screws], -55, 34, margin=0.8)
f.arrow((HX + 14, bm.CABLE_Y, bm.Z_SPLIT), (HX + 2, bm.CABLE_Y, bm.Z_SPLIT))
for x, y in bm.LUG_CENTERS:
    f.arrow((x, y, SCREW_Z - 8.5), (x, y, bm.Z_TOP + 20.5))
f.label((HX + 18, bm.CABLE_Y, bm.Z_SPLIT + 1.5), "護套卡進拇指側夾槽\n按鈕線從中間穿過", 60, 70)
f.label((bm.LUG_CENTERS[0][0], bm.LUG_CENTERS[0][1], SCREW_Z + 1.3), "M2×8 自攻螺絲 × 4", -80, -60)
f.label((-HX, -HY + 4, 20 + 9.5), "對齊防雨階梯緣蓋上", -60, 110)
step_page("6", "合蓋、護套、鎖螺絲", "按鈕線穿過護套，再蓋上上殼",
          f, ["L_03 上殼（已裝好導光窗、天線）", "C_08 線材護套", "M2×8 自攻螺絲 × 4"],
          ["按鈕線先穿過護套，再焊到 XIAO 的 D1 與 GND（步驟 4 的表）。",
           "護套卡進拇指側壁的夾槽。",
           "整理好線，上殼對齊防雨階梯緣蓋上，不要夾到線。",
           "四顆螺絲對角輪流鎖，鎖到貼合就停。"],
          ["自攻螺絲鎖太緊會把塑膠孔鎖花，要拆裝韌體時會鬆。",
           "蓋上前先接 USB 開機一次，確認燈號與震動正常。"])

# ---- 7 底墊固定到手套
housing_done = [bottom, top, diffuser, grommet]
f = Fig("s7_pad", [hand, pad, *[up(m, 22) for m in housing_done]], -50, 40,
        focus=[pad, *[up(m, 22) for m in housing_done]], margin=0.62)
f.arrow((0, 0, 20.5), (0, 0, 3.0))
y_kn = HY + P["HOUSING_TO_KNUCKLE"]
f.label((P["OUT_W"] / 2.0 + P["FLANGE"], 0, -P["PAD_T"]), "底墊：縫線孔縫在手套上\n或先用魔鬼氈穿兩側槽", 120, 120)
f.label((0, HY, -0.5), "主機盒前緣距指根關節約 12 mm", -170, 150)
f.label((bm.USB_CX, -HY, 22 + 9.0), "USB-C 朝手腕", 120, -90)
step_page("7", "底墊固定到手套", "先固定底墊，再把主機盒放進去",
          f, ["L_01 TPU 底墊", "組好的主機盒", "針線或 15 mm 魔鬼氈"],
          ["戴上手套握住把手，找出手背中央、指根關節往手腕約 12 mm 的位置。",
           "底墊放上去，USB-C 那側朝手腕，用縫線孔縫一圈（或先用魔鬼氈綁著試戴）。",
           "主機盒放進底墊的凹槽，周圍點膠固定。"],
          ["縫之前一定要戴著手套握把手試過：手腕彎曲、握拳都不能頂到。"])

# ---- 8 按鈕座與走線
asm = [hand, pad, *housing_done, *pod_on_hand, cable, clip]
f = Fig("s8_pod", asm, -35, 42, focus=[top, *pod_on_hand, cable, clip], margin=0.78)
f.label(center(pod_on_hand[2]), "按鈕座：食指第三指節拇指側\n中心距指根關節 20 mm", 0, -260)
f.label(cable.verts[len(cable.verts) // 2], "跨指根關節留 15 mm\nS 形餘長", -40, 160)
f.label(center(clip), "走線夾縫在指根處", 60, -280)
f.label(center(grommet), "從主機盒護套出線", 40, -230)
step_page("8", "按鈕座與走線", "按鈕座放在握把時拇指按得到的地方",
          f, ["組好的按鈕座", "C_09 走線夾", "針線"],
          ["戴著手套握把手，用拇指找最順手的按壓點（約在食指第三指節中段、靠拇指那側）。",
           "按鈕座的弧面貼著手指，按壓面稍微朝掌心（約 25°），用兩翼的孔縫上。",
           "線沿食指掌骨走，跨過指根關節時留一段 S 形餘長，用走線夾固定。",
           "握拳、張開幾次，確認線不會被拉緊。"],
          ["握緊把手時不應該壓到按鈕；會誤觸就把按鈕座往手指尖移一點。"])

# ---- 9 右手與功能測試
# 手背朝上、手指朝前並排：左手在左（拇指 +X 朝中間），右手鏡射後在右
GAP = 68.0
both = [m.translate(-GAP, 0.0, 0.0) for m in asm] + [m.mirror_x(m.name + "_R").translate(GAP, 0.0, 0.0) for m in asm]
f = Fig("s9_both", both, -90, 70, margin=0.86)
f.label((-GAP, 0, bm.Z_TOP), "左手（主控）", -120, -170)
f.label((GAP, 0, bm.Z_TOP), "右手（鏡射）", 120, -170)
tests = """
<h2>功能測試（左手序列埠 115200）</h2>
<table class="wire">
<tr><th>操作</th><th>應該看到</th></tr>
<tr><td><code>status</code></td><td>DRV2605L=有</td></tr>
<tr><td>按左手按鈕一下</td><td>手機播放／暫停</td></tr>
<tr><td>按右手按鈕一下</td><td>手機音量＋</td></tr>
<tr><td><code>nav 2 3 150</code></td><td>雙手黃燈、間斷震動</td></tr>
<tr><td><code>nav 4 3</code></td><td>雙手綠燈、抵達節奏</td></tr>
</table>"""
step_page("9", "右手與功能測試", "右手照同樣步驟做，最後兩手一起測",
          f, ["R_01 底墊、R_02 下殼、R_03 上殼、R_04 按鈕座", "C_05–C_09 與左手相同", "電子零件與左手相同"],
          ["右手用 R_ 開頭的列印件，其他零件、接線（按鈕也接 D1）都和左手一樣。",
           "左手燒 firmware/glove_left，右手燒 firmware/glove_right。",
           "手機配對 HapticGlove-L，打開 App 連線。",
           "依右表逐項測試，再用 App 的「震動測試」頁試每個提示。"],
          ["右手沒有藍牙，按鈕是透過左手送到手機；左手沒開時右手按鈕不會有反應。"], extra=tests)

# ============================================================== HTML
CSS = """
@page { size: A4 landscape; margin: 0; }
* { box-sizing: border-box; }
body { margin: 0; font-family: 'Noto Sans TC','Microsoft JhengHei',sans-serif; color: #1B1E22; background: #E9E5DD; }
.page { width: 297mm; height: 210mm; padding: 11mm 13mm 9mm; background: #F7F5F0; position: relative;
        page-break-after: always; overflow: hidden; display: flex; flex-direction: column; margin: 0 auto 6mm; }
@media print { body { background: none; } .page { margin: 0; } }
body.single .page { display: none; margin: 0; }
body.single .page:target { display: flex; }
header { display: flex; align-items: center; gap: 5mm; margin-bottom: 4mm; }
header .no { width: 15mm; height: 15mm; border-radius: 50%; background: #1B1E22; color: #F2A31B;
             font-size: 9mm; font-weight: 900; display: flex; align-items: center; justify-content: center; flex: none; }
h1 { margin: 0; font-size: 8mm; font-weight: 900; }
.sub { margin: 1mm 0 0; color: #6B6760; font-size: 4mm; }
.body { flex: 1; display: flex; gap: 6mm; min-height: 0; }
.fig { position: relative; flex: 1; background: #FFFFFF; border: 1px solid #DDD8CE; border-radius: 4mm; overflow: hidden; }
.fig img, .fig svg { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: contain; }
.halo { paint-order: stroke; stroke: #FFFFFF; stroke-width: 5px; stroke-linejoin: round; }
aside { width: 84mm; flex: none; font-size: 3.5mm; line-height: 1.5; }
aside h2 { font-size: 3.8mm; color: #9A5300; margin: 0 0 1.5mm; }
aside ul.parts { margin: 0 0 3.5mm; padding-left: 4.5mm; }
aside ol { margin: 0 0 3.5mm; padding-left: 5mm; }
aside ol li { margin-bottom: 1.2mm; }
.note { background: #FFF4DC; border-left: 1.5mm solid #F2A31B; padding: 2mm 3mm; border-radius: 1.5mm; margin-bottom: 3mm; }
.note b { color: #9A5300; } .note p { margin: 0.8mm 0 0; }
table.wire { border-collapse: collapse; width: 100%; font-size: 3.2mm; margin-bottom: 1.5mm; }
table.wire th, table.wire td { border-bottom: 1px solid #DDD8CE; padding: 0.9mm 1.2mm; text-align: left; }
table.wire th { color: #6B6760; font-weight: 600; }
.small { font-size: 3mm; color: #6B6760; margin: 0; }
code { font-family: Consolas, monospace; background: #EFEAE0; padding: 0 1mm; border-radius: 1mm; }
footer { position: absolute; left: 13mm; right: 13mm; bottom: 4mm; font-size: 2.8mm; color: #8C877E;
         display: flex; justify-content: space-between; }
.cover { flex-direction: row; gap: 8mm; }
.cover-text { width: 100mm; flex: none; display: flex; flex-direction: column; justify-content: center; }
.cover h1 { font-size: 11mm; line-height: 1.25; }
.eyebrow { color: #9A5300; font-weight: 700; font-size: 3.8mm; margin: 0 0 3mm; }
.lead { color: #4A4640; font-size: 4mm; line-height: 1.6; }
.toc { font-size: 3.6mm; line-height: 1.75; padding-left: 5mm; margin: 2mm 0 0; counter-reset: none; }
.toc li::marker { color: #9A5300; font-weight: 700; }
.cover-fig { margin: 6mm 0 8mm; }
.parts-page .grid { flex: 1; display: grid; grid-template-columns: repeat(3, 1fr); gap: 3mm; }
.cell { background: #FFFFFF; border: 1px solid #DDD8CE; border-radius: 3mm; padding: 1.5mm 2.5mm 2mm;
        display: flex; flex-direction: column; font-size: 3.3mm; }
.cell span { color: #6B6760; font-size: 3mm; }
.thumb { position: relative; flex: 1; min-height: 0; }
.thumb img, .thumb svg { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: contain; }
"""
(HERE / "guide.html").write_text(
    f'<!DOCTYPE html><html lang="zh-Hant"><head><meta charset="utf-8"><title>機車用觸覺輔助手套 組裝說明書</title>'
    f'<style>{CSS}</style><script>if(location.hash)document.documentElement.className="single";'
    f'addEventListener("DOMContentLoaded",()=>{{if(location.hash)document.body.classList.add("single")}})</script>'
    f'</head><body>{"".join(pages)}</body></html>', encoding="utf-8")
print("wrote guide.html,", len(pages), "pages")

# ============================================================== PDF（Microsoft Edge）
edge = next((p for p in (Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
                         Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe")) if p.exists()),
            None) or (shutil.which("msedge") and Path(shutil.which("msedge")))
if edge:
    pdf = HERE / "assembly_guide.pdf"
    subprocess.run([str(edge), "--headless", "--disable-gpu", "--no-pdf-header-footer",
                    "--print-to-pdf-no-header", f"--print-to-pdf={pdf}", (HERE / "guide.html").as_uri()],
                   check=False, capture_output=True, timeout=180)
    print("wrote", pdf.name if pdf.exists() else "(PDF failed)")
else:
    print("找不到 Microsoft Edge，略過 PDF；用瀏覽器開 guide.html 列印即可")
