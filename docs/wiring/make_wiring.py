"""產生左右手手套的接線圖（SVG）。

腳位改了的話，改下面的 PINS 再執行：
    python docs/wiring/make_wiring.py
腳位要和 firmware/glove_*/config.h 一致。
"""
from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path(__file__).parent

# ---- 配色（同 App / 提案簡報） ----
BG = "#F7F5F0"
INK = "#1B1E22"
MUTED = "#6B6760"
LINE = "#DDD8CE"
AMBER = "#F2A31B"
AMBER_DEEP = "#9A5300"
POWER = "#D64545"
FONT = "'Noto Sans TC','Microsoft JhengHei','PingFang TC',sans-serif"

# 各訊號線顏色
C_BTN = "#E8711A"
C_LED = "#7C3AED"
C_SDA = "#2563EB"
C_SCL = "#059669"

W, H = 1120, 780

# ---- 建議裁線長度（cm） ----
# 依 anti/build_models.py 的 3D 配置估算：從焊點往上到板子上方的走線空間、沿殼內直角走到另一端焊點，
# 再加約 1.5 cm 餘裕（開蓋重焊用），四捨五入到 0.5 cm。
# 右手是鏡射配置，但 XIAO 本身不鏡射：D 腳那排換到靠中間、3V3／GND 那排換到靠拇指側壁，所以長度不同。
WIRE_CM = {
    "left": {
        "btn_sig": 4.5, "btn_gnd": 6.5, "btn_out": 9,
        "led_di": 5, "led_vdd": 3.5, "led_gnd": 3.5,
        "sda": 5.5, "scl": 6, "drv_vin": 5, "drv_gnd": 5,
        "lra": 4.5, "bat": 4, "bat_sw": 5, "bat_cell": 2.5,
    },
    "right": {
        "btn_sig": 6.5, "btn_gnd": 4.5, "btn_out": 9,
        "led_di": 3, "led_vdd": 5, "led_gnd": 5,
        "sda": 4, "scl": 4.5, "drv_vin": 7, "drv_gnd": 7,
        "lra": 4.5, "bat": 4, "bat_sw": 5, "bat_cell": 2.5,
    },
}
L = WIRE_CM["left"]  # make() 會換成目前這隻手的


def cm(v):
    return f"{v:g} cm"

# ---- XIAO ESP32C3 腳位（USB 朝上；左排 D0–D6，右排 5V/GND/3V3/D10–D7） ----
BX0, BX1, BY0, BY1 = 480, 660, 170, 582
PIN_Y = [210 + i * 50 for i in range(7)]
LEFT_PINS = [("D0", "GPIO2"), ("D1", "GPIO3"), ("D2", "GPIO4"), ("D3", "GPIO5"),
             ("D4", "GPIO6"), ("D5", "GPIO7"), ("D6", "GPIO21")]
RIGHT_PINS = [("5V", ""), ("GND", ""), ("3V3", ""), ("D10", "GPIO10"),
              ("D9", "GPIO9"), ("D8", "GPIO8"), ("D7", "GPIO20")]


class Svg:
    def __init__(self):
        self.parts = []

    def add(self, s):
        self.parts.append(s)

    def text(self, x, y, s, size=14, weight=400, fill=INK, anchor="start"):
        self.add(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{fill}" '
                 f'text-anchor="{anchor}">{escape(s)}</text>')

    def line(self, pts, color, width=3, dash=None):
        d = " ".join(f"{x},{y}" for x, y in pts)
        extra = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<polyline points="{d}" fill="none" stroke="{color}" stroke-width="{width}" '
                 f'stroke-linejoin="round" stroke-linecap="round"{extra}/>')

    def rect(self, x, y, w, h, fill, stroke=None, rx=10, sw=1.5, dash=None):
        s = f' stroke="{stroke}" stroke-width="{sw}"' if stroke else ""
        if dash:
            s += f' stroke-dasharray="{dash}"'
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}"{s}/>')

    def length(self, x, y, v, color=INK, anchor="middle"):
        """線長標籤：白底膠囊＋數字，貼在線段旁邊。"""
        t = cm(v)
        w = 9 + 7.2 * len(t)
        x0 = x - w / 2 if anchor == "middle" else (x if anchor == "start" else x - w)
        self.rect(x0, y - 9, w, 18, "#FFFFFF", color, rx=9, sw=1.2)
        self.text(x0 + w / 2, y + 4, t, 11, 700, color, "middle")

    def dot(self, x, y, r=5, fill=INK):
        self.add(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}"/>')

    # 接地符號：線拉到 x 後往下畫
    def ground(self, x, y):
        self.line([(x, y), (x, y + 12)], INK, 2.5)
        for i, half in enumerate((11, 7, 3)):
            yy = y + 12 + i * 4
            self.line([(x - half, yy), (x + half, yy)], INK, 2.5)

    # 3V3 電源標籤（右端在 x）
    def v33(self, x, y):
        self.rect(x - 46, y - 12, 46, 24, POWER, rx=12)
        self.text(x - 23, y + 5, "3V3", 13, 700, "#FFFFFF", "middle")

    def render(self):
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
                f'font-family="{FONT}">\n' + "\n".join(self.parts) + "\n</svg>\n")


def board(s: Svg, used_left, used_right):
    # USB-C
    s.rect(545, 152, 50, 22, "#9CA3AF", rx=6)
    s.text(570, 145, "USB-C", 11, 700, MUTED, "middle")
    s.rect(BX0, BY0, BX1 - BX0, BY1 - BY0, INK, rx=16)
    s.text((BX0 + BX1) / 2, BY0 + 26, "XIAO ESP32C3", 15, 700, "#F7F4EE", "middle")
    for (name, gpio), y in zip(LEFT_PINS, PIN_Y):
        used = name in used_left
        s.rect(BX0 - 9, y - 9, 18, 18, AMBER if used else "#4B5058", rx=4)
        s.text(BX0 + 16, y + 1, name, 14, 700, AMBER if used else "#8A8F98")
        if gpio:
            s.text(BX0 + 16, y + 16, gpio, 10, 400, "#A9A49B")
    for (name, gpio), y in zip(RIGHT_PINS, PIN_Y):
        used = name in used_right
        s.rect(BX1 - 9, y - 9, 18, 18, AMBER if used else "#4B5058", rx=4)
        s.text(BX1 - 16, y + 1, name, 14, 700, AMBER if used else "#8A8F98", "end")
        if gpio:
            s.text(BX1 - 16, y + 16, gpio, 10, 400, "#A9A49B", "end")
    s.text((BX0 + BX1) / 2, BY1 - 34, "背面焊點", 11, 400, "#A9A49B", "middle")
    s.text((BX0 + BX1) / 2, BY1 - 16, "BAT+  ／  BAT−", 13, 700, "#F7F4EE", "middle")


def button(s: Svg, y_sw, pin_y, elbow_x, color, title, sub):
    """拇指按鈕：一端接腳位，一端接 GND。"""
    r, l = 330, 270
    s.line([(BX0 - 9, pin_y), (elbow_x, pin_y), (elbow_x, y_sw), (r, y_sw)], color)
    s.dot(r, y_sw, 5, color)
    s.dot(l, y_sw, 5, INK)
    s.line([(l + 4, y_sw - 2), (r - 6, y_sw - 16)], INK, 2.5)   # 開關片
    s.line([(300, y_sw - 13), (300, y_sw - 26)], INK, 2)        # 按壓桿
    s.line([(288, y_sw - 26), (312, y_sw - 26)], INK, 2.5)
    s.line([(l, y_sw), (235, y_sw)], INK, 2.5)
    s.ground(235, y_sw)
    s.text(60, y_sw - 2, title, 15, 700)
    s.text(60, y_sw + 17, sub, 12, 400, MUTED)
    s.length(400, y_sw - 14, L["btn_sig"], color)
    s.length(212, y_sw - 14, L["btn_gnd"], INK)
    s.text(60, y_sw + 36, f"兩芯線殼外約 {cm(L['btn_out'])}（含跨指根 S 形餘長），", 11.5, 400, C_BTN)
    s.text(60, y_sw + 52, "進殼後分開兩芯，各自量上面的長度", 11.5, 400, C_BTN)


def ws2812(s: Svg, pin_y):
    x0, y0, w, h = 250, 330, 150, 92
    s.rect(x0, y0, w, h, "#FFFFFF", LINE)
    s.text(x0 + 12, y0 + 24, "WS2812B", 15, 700)
    s.text(x0 + 12, y0 + 42, "Ø10 圓板（DO 不接）", 12, 400, MUTED)
    din_y = y0 + 64
    s.text(x0 + w - 10, din_y + 5, "DIN", 12, 700, C_LED, "end")
    s.line([(BX0 - 9, pin_y), (455, pin_y), (455, din_y), (x0 + w, din_y)], C_LED)
    s.dot(x0 + w, din_y, 4, C_LED)
    s.length(427, din_y - 14, L["led_di"], C_LED)
    # 電源
    s.text(x0 + 10, y0 + 66, "VCC", 11, 700, MUTED)
    s.text(x0 + 10, y0 + 84, "GND", 11, 700, MUTED)
    s.line([(x0, y0 + 62), (x0 - 24, y0 + 62)], POWER, 2.5)
    s.v33(x0 - 24, y0 + 62)
    s.line([(x0, y0 + 80), (x0 - 60, y0 + 80)], INK, 2.5)
    s.ground(x0 - 60, y0 + 80)
    s.length(x0 - 76, y0 + 62, L["led_vdd"], POWER, "end")
    s.length(x0 - 76, y0 + 86, L["led_gnd"], INK, "end")


def drv2605(s: Svg, sda_pin_y, scl_pin_y):
    x0, y0, w, h = 250, 462, 150, 150
    s.rect(x0, y0, w, h, "#FFFFFF", LINE)
    s.text(x0 + w / 2, y0 + 24, "DRV2605L", 15, 700, INK, "middle")
    s.text(x0 + w / 2, y0 + 42, "震動驅動 · I²C 0x5A", 11, 400, MUTED, "middle")
    sda_y, scl_y = y0 + 72, y0 + 112
    s.text(x0 + w - 10, sda_y + 5, "SDA", 12, 700, C_SDA, "end")
    s.text(x0 + w - 10, scl_y + 5, "SCL", 12, 700, C_SCL, "end")
    s.line([(BX0 - 9, sda_pin_y), (440, sda_pin_y), (440, sda_y), (x0 + w, sda_y)], C_SDA)
    s.line([(BX0 - 9, scl_pin_y), (462, scl_pin_y), (462, scl_y), (x0 + w, scl_y)], C_SCL)
    s.dot(x0 + w, sda_y, 4, C_SDA)
    s.dot(x0 + w, scl_y, 4, C_SCL)
    s.length(x0 + w - 44, sda_y, L["sda"], C_SDA, "end")   # 外面兩條線中間太擠，標在框內腳名旁
    s.length(x0 + w - 44, scl_y, L["scl"], C_SCL, "end")
    # 左側：電源與馬達
    pins = [("VIN", y0 + 66), ("GND", y0 + 88), ("OUT+", y0 + 112), ("OUT−", y0 + 134)]
    for name, y in pins:
        s.text(x0 + 10, y + 4, name, 11, 700, MUTED)
    s.line([(x0, y0 + 66), (x0 - 24, y0 + 66)], POWER, 2.5)
    s.v33(x0 - 24, y0 + 66)
    s.line([(x0, y0 + 88), (x0 - 60, y0 + 88)], INK, 2.5)
    s.ground(x0 - 60, y0 + 88)
    s.length(x0 - 76, y0 + 66, L["drv_vin"], POWER, "end")
    s.length(x0 - 76, y0 + 92, L["drv_gnd"], INK, "end")
    # 震動馬達（ERM）
    mx, my = 110, 668
    s.line([(x0, y0 + 112), (150, y0 + 112), (150, my - 8), (mx + 26, my - 8)], AMBER_DEEP, 2.5)
    s.line([(x0, y0 + 134), (165, y0 + 134), (165, my + 8), (mx + 26, my + 8)], AMBER_DEEP, 2.5)
    s.add(f'<circle cx="{mx}" cy="{my}" r="28" fill="#FFFFFF" stroke="{AMBER_DEEP}" stroke-width="2.5"/>')
    s.text(mx, my + 6, "M", 18, 700, AMBER_DEEP, "middle")
    s.text(mx, my + 50, "ERM 震動馬達", 13, 700, INK, "middle")
    s.length(172, my - 34, L["lra"], AMBER_DEEP, "start")
    s.text(mx, my + 68, "自帶的線剪到這個長度", 11, 400, MUTED, "middle")


def battery(s: Svg):
    # 背面 BAT+ 先經主電源滑動開關，再到電池；BAT− 直接到電池
    s.line([(545, BY1), (545, 606), (472, 606)], POWER, 3)
    s.line([(408, 606), (370, 606), (370, 667), (505, 667)], POWER, 3)
    s.line([(595, BY1), (595, 640)], INK, 3)
    # 滑動開關符號：本體＋撥桿
    s.rect(408, 594, 64, 24, "#FFFFFF", POWER, rx=4, sw=2)
    s.rect(424, 600, 16, 12, "#9AA1AA", INK, rx=2, sw=1)
    s.text(440, 640, "主電源滑動開關", 12, 700, POWER, "middle")
    s.text(440, 656, "SS12D00，下殼手腕側", 11, 400, MUTED, "middle")
    s.rect(505, 640, 130, 54, "#FFFFFF", LINE)
    s.text(570, 663, "鋰聚合物電池", 13, 700, INK, "middle")
    s.text(570, 682, "3.7 V", 12, 400, MUTED, "middle")
    s.text(537, 592, "BAT+", 11, 700, POWER, "end")
    s.text(603, 620, "BAT−", 11, 700, INK)
    s.length(508, 622, L["bat_sw"], POWER)
    s.length(450, 684, L["bat_cell"], POWER)
    s.length(632, 608, L["bat"], INK, "start")
    s.text(570, 712, "電池線剪到這個長度：一次剪一條，", 11, 400, POWER, "middle")
    s.text(570, 728, "剪刀同時碰到兩條會短路", 11, 400, POWER, "middle")


def power_pins(s: Svg):
    gnd_y, v_y = PIN_Y[1], PIN_Y[2]
    s.line([(BX1 + 9, gnd_y), (700, gnd_y)], INK, 2.5)
    s.ground(700, gnd_y)
    s.line([(BX1 + 9, v_y), (735, v_y)], POWER, 2.5)
    s.v33(781, v_y)
    s.text(790, v_y + 5, "供電給 DRV2605L、WS2812B", 12, 400, MUTED)


def divider_optional(s: Svg):
    y = PIN_Y[0]
    s.line([(BX0 - 9, y), (400, y)], MUTED, 2, dash="6 6")
    s.rect(250, y - 18, 150, 36, BG, MUTED, rx=8, sw=1.5, dash="5 5")
    s.text(325, y + 5, "1:2 分壓 → BAT+", 12, 700, MUTED, "middle")
    s.text(60, y - 2, "電池電壓（可選）", 15, 700, MUTED)
    s.text(60, y + 17, "預設不接，見注意事項", 12, 400, MUTED)


def notes(s: Svg, items, y0=330):
    x0, w = 720, 370
    h = 40 + 26 * len(items) + 10
    s.rect(x0, y0, w, h, "#FFFFFF", LINE, rx=14)
    s.text(x0 + 20, y0 + 30, "接線重點", 15, 700, AMBER_DEEP)
    for i, t in enumerate(items):
        s.text(x0 + 20, y0 + 60 + i * 26, "• " + t, 12.5, 400, INK)


def legend(s: Svg, x, y):
    s.ground(x + 10, y - 14)
    s.text(x + 30, y + 4, "＝ 接 XIAO 的 GND", 12, 400, MUTED)
    s.v33(x + 210, y)
    s.text(x + 220, y + 5, "＝ 接 XIAO 的 3V3", 12, 400, MUTED)


def make(side: str):
    global L
    L = WIRE_CM[side]
    s = Svg()
    s.rect(0, 0, W, H, BG, rx=0)
    left = side == "left"
    title = "左手手套接線圖" if left else "右手手套接線圖"
    sub = ("主控：拇指按鈕（播放）＋震動＋燈號，透過 BLE 連手機、ESP-NOW 和右手互傳" if left
           else "拇指按鈕（音量）＋震動＋燈號，透過 ESP-NOW 收左手的指令、把按鈕事件送給左手")
    s.text(60, 60, title, 26, 900)
    s.text(60, 90, sub, 14, 400, MUTED)
    s.text(W - 60, 60, "XIAO ESP32C3", 14, 700, AMBER_DEEP, "end")
    s.text(W - 60, 82, f"firmware/glove_{side}/config.h", 12, 400, MUTED, "end")

    used_left = {"D1", "D3", "D4", "D5"}
    board(s, used_left, {"GND", "3V3"})
    power_pins(s)
    divider_optional(s)
    if left:
        button(s, PIN_Y[1], PIN_Y[1], 455, C_BTN, "左手拇指按鈕", "播放／暫停、切歌")
    else:
        button(s, PIN_Y[1], PIN_Y[1], 455, C_BTN, "右手拇指按鈕", "音量、長按靜音")
    ws2812(s, PIN_Y[3])
    drv2605(s, PIN_Y[4], PIN_Y[5])
    battery(s)

    items = [
        "所有 GND 接在一起；3V3 由 XIAO 的 3V3 腳供電",
        "按鈕用晶片內部上拉，不用外加電阻（按下＝LOW）",
        "DRV2605L 的 IN/TRIG 不用接",
        "WS2812B 只有 1 顆、亮度 40/255，3.3 V 就夠",
        "D0（GPIO2）是開機腳：第一次燒錄先別接分壓電阻",
        "接好分壓後把 config.h 的 BATTERY_ENABLED 改成 1",
        "ESP32 DevKit 腳位對照見 firmware/README.md",
        "線長＝殼內走線＋約 1.5 cm 餘裕，依 anti/ 的 3D 配置估算",
        "3V3、GND 腳各要焊 2–3 條線，先上錫再一起焊",
        "BAT+ 串主電源開關；電池出線端朝小指側",
    ]
    if not left:
        items[1] = "接法與左手相同；按鈕事件經 ESP-NOW 交給左手"
    notes(s, items)
    legend(s, 735, 666)
    (OUT / f"wiring_{side}.svg").write_text(s.render(), encoding="utf-8")


if __name__ == "__main__":
    make("left")
    make("right")
    print("已產生", OUT / "wiring_left.svg", "與", OUT / "wiring_right.svg")
