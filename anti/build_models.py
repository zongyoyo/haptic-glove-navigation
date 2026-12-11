"""Parametric 3D CAD Model Generator for Haptic Motorcycle Glove (NCKU Group 9).

Reads / mirrors all mechanical parameters from `docs/mechanical/make_layout.py`
(without modifying any existing project files) and generates:
  - Watertight, strictly manifold binary STL files (Left + Right + Common + Assemblies)
  - Color-coded multi-part 3MF plates for Bambu Studio / Creality Print / SolidWorks
  - Verification summary (volume, dimensions, watertightness check)

Coordinate convention (Left Hand master, right-handed Z-up):
  X+ : Thumb side (radial)
  Y+ : Toward fingertips / knuckles (distal);  Y- : Toward wrist (proximal)
  Z+ : Upward away from dorsum (thickness)
  Right hand = exact mirror across YZ plane (X = 0).

Upper-tier layout (rev 2, real parts):
  - WS2812B is a round Ø10 breakout (pads VCC/DI/GND/DO on the LED side), too wide for the 10 mm gap
    between XIAO and DRV2605L. It now sits in the wrist-pinky zone at (-3.0, -10.5).
  - DRV2605L (rotated 90 deg, 17.8 along X, 20.3 along Y) moved to the knuckle-pinky zone
    X=[-22.8,-5.0], Y=[-4.5,+15.8].
  - The XIAO ESP32C3 FPC antenna is 40 x 20 x 0.2 mm (Seeed spec), not 40 x 8: it covers the knuckle half
    of the ceiling (Y=-3.3..+16.2), so PCB hold-downs moved outside it.
  - Optional power switch moved from the pinky wall to the wrist wall (pinky half), next to USB-C.

Rev 3 (first fit test of printed parts):
  - Button pod: the switch layer was a 6.3 mm pocket, exactly the switch body, so the switch jammed and there
    was no room for the leads. The lower layer is now a 13.2 x 9.2 wire bay (1.4 mm walls) with a 3.0 mm cable
    exit; the shelf above keeps a 6.5 mm locating hole plus lead notches so a wired switch drops in from the top.
  - Button cap now stands 0.7 mm (edge) / 1.35 mm (dome) proud of the bezel rim instead of sitting 0.8 mm below it.
  - Main power switch: SS12D00G4 slide switch on the battery + lead, lying on the floor against the wrist wall
    (pinky half) with its lever through a 4.6 x 1.9 slot in the bottom shell only. Pocket ribs hold the body.
  - LED diffuser is a hollow 0.6 mm-walled cap (was a 2.6 mm solid plug that swallowed most of the light).
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Callable, Sequence

from cad_kernel import (
    Mesh,
    Vec2,
    Vec3,
    box,
    circle_pts,
    cylinder,
    ensure_ccw,
    ensure_cw,
    export_3mf,
    extrude_poly,
    pill_pts,
    rect_pts,
    refine_interior_edges,
    revolve_profile,
    rounded_rect_pts,
    subdivide_poly,
    swept_tube,
    triangulate_2d,
)

OUT_DIR = Path(__file__).parent
STL_DIR = OUT_DIR / "stl"
STL_PRINT_DIR = STL_DIR / "print"      # 要列印的單一零件（已平放在列印面）
STL_DISPLAY_DIR = STL_DIR / "display"  # 展示／檢查用的組合體（零件疊在一起＋電子零件與手部參考，不能列印）
THREEMF_DIR = OUT_DIR / "3mf"

# ============================================================== Parameters (from docs/mechanical/make_layout.py)
P = {
    # Hand reference (mm)
    "HAND_W": 84.0,
    "WRIST_W": 66.0,
    "DORSUM_L": 90.0,
    "IDX_W": 19.0,
    "IDX_P1_L": 45.0,
    # Electronics (mm)
    "XIAO_L": 21.0, "XIAO_W": 17.8, "XIAO_H": 3.5,
    "DRV_L": 20.3, "DRV_W": 17.8, "DRV_H": 2.5,
    "BAT_L": 35.0, "BAT_W": 30.0, "BAT_T": 5.0, "BAT_SWELL": 0.5,
    "LRA_D": 10.0, "LRA_T": 3.6,
    "LED_D": 10.0, "LED_H": 3.0,      # round WS2812B breakout: Ø10 board, ~1.2 PCB + 1.6 LED (measure!)
    "ANT_L": 40.0, "ANT_W": 20.0,     # XIAO ESP32C3 FPC antenna radiator 40 x 20 x 0.2
    "SW_BODY": 6.0, "SW_H": 5.0,
    "CABLE_D": 1.8,
    # Main housing (mm)
    "IN_W": 47.0,
    "IN_L": 33.0,
    "WALL": 1.8,
    "PAD_T": 1.5,
    "BASE_T": 1.2,
    "FOAM_T": 0.5,
    "WIRE_CLR": 2.0,
    "TOP_T": 1.8,
    "BASE_R": 80.0,
    "FLANGE": 4.0,
    "HOUSING_TO_KNUCKLE": 12.0,
    "USB_OPEN_W": 12.5, "USB_OPEN_H": 7.0,
    "LED_WIN_D": 6.0,
    # Button pod (mm / deg)
    "POD_POS": 20.0,
    "POD_L": 16.0,
    "POD_H": 12.0,
    "POD_P": 8.5,
    "POD_TILT": 25.0,
    "CAP_D": 9.0,
    "RIM": 0.8,
    "SERVICE_LOOP": 15.0,
    # Derived & fastener tolerances
    "PRINT_CLR": 0.25,
    "M2_PILOT_D": 1.75,
    "M2_CLEAR_D": 2.3,
    "M2_HEAD_D": 4.0,
    "GLOVE_T": 1.2,
}
P["OUT_W"] = P["IN_W"] + 2.0 * P["WALL"]   # 50.6
P["OUT_L"] = P["IN_L"] + 2.0 * P["WALL"]   # 36.6
P["IN_H"] = P["BAT_T"] + P["BAT_SWELL"] + P["FOAM_T"] + P["XIAO_H"] + P["WIRE_CLR"]  # 11.5
P["OUT_H"] = P["PAD_T"] + P["BASE_T"] + P["IN_H"] + P["TOP_T"]  # 16.0

# Split plane inside housing (Z=0 at bottom shell underside; TPU pad sits below Z=0)
Z_FLOOR = P["BASE_T"]                        # 1.2
Z_PCB = Z_FLOOR + P["BAT_T"] + P["BAT_SWELL"] + P["FOAM_T"]  # 7.2
Z_SPLIT = 7.7                                # 6.5 mm inner bottom wall, 5.0 mm inner top wall
Z_CEIL = Z_FLOOR + P["IN_H"]                 # 12.7
Z_TOP = Z_CEIL + P["TOP_T"]                  # 14.5 (+ 1.5 TPU pad = 16.0 mm total!)

# 4 Symmetric M2 Screw Lug Centers (outside main shell wall, within 4 mm flange envelope)
LUG_CENTERS: list[Vec2] = [
    (-15.0, +P["OUT_L"] / 2.0 + 1.5),   # Knuckle-pinky
    (+15.0, +P["OUT_L"] / 2.0 + 1.5),   # Knuckle-thumb
    (-P["OUT_W"] / 2.0 - 1.5, -9.5),    # Pinky-wrist
    (+P["OUT_W"] / 2.0 + 1.5, -9.5),    # Thumb-wrist
]
LUG_R = 3.0
# Inner cavity corner radius. XIAO must touch the wrist wall (USB-C) and sits 0.7 mm from the thumb wall,
# so its corner needs a radius <= 0.7 mm (2.7 mm made the XIAO corner collide by ~0.7 mm).
INNER_R = 0.6

# Component positions (Z-up: Y+ knuckle, Y- wrist, X+ thumb)
HX, HY = P["IN_W"] / 2.0, P["IN_L"] / 2.0  # 23.5, 16.5
XIAO_X0, XIAO_X1 = 5.0, 5.0 + P["XIAO_W"]           # 5.0 .. 22.8
XIAO_Y0, XIAO_Y1 = -HY, -HY + P["XIAO_L"]           # -16.5 .. +4.5 (USB at -16.5)
USB_CX = (XIAO_X0 + XIAO_X1) / 2.0                  # +13.9
# Round WS2812B: 3 mm from the XIAO pin edge (room for wires), 1 mm from wrist wall and DRV2605L
LED_CX, LED_CY = XIAO_X0 - 3.0 - P["LED_D"] / 2.0, -HY + 1.0 + P["LED_D"] / 2.0   # (-3.0, -10.5)
DRV_X0, DRV_X1 = -XIAO_X1, -XIAO_X0                 # -22.8 .. -5.0 (rotated 90 deg!)
DRV_Y0, DRV_Y1 = HY - 0.7 - P["DRV_L"], HY - 0.7    # -4.5 .. +15.8 (knuckle-pinky zone)
# FPC antenna on the ceiling, knuckle half
ANT_X0, ANT_X1 = -P["ANT_L"] / 2.0, P["ANT_L"] / 2.0     # -20 .. +20
ANT_Y1 = HY - 0.3                                        # +16.2
ANT_Y0 = ANT_Y1 - P["ANT_W"]                             # -3.8
BAT_X0, BAT_X1 = HX - 0.25 - P["BAT_L"], HX - 0.25  # -11.75 .. +23.25
BAT_Y0, BAT_Y1 = -P["BAT_W"] / 2.0, P["BAT_W"] / 2.0
LRA_CX, LRA_CY = -HX + 0.25 + P["LRA_D"] / 2.0, 0.0  # (-18.25, 0.0)
CABLE_Y = +10.0                                     # Thumb wall (+X), toward index knuckle
# Main power switch: SS12D00G4 slide switch (body 8.6 x 3.6 x 3.5, 4 mm lever, 3 pins at 2.5 mm) on battery +.
# It lies on the floor against the wrist wall (-Y), pinky half, beside the battery's pinky end (X0 = -11.75);
# the lever points out through the wall and slides along X.  Measure your switch and adjust these.
SLIDE_L, SLIDE_H, SLIDE_D = 8.6, 3.6, 3.5          # along X (slide direction), Z, Y (depth into the case)
SLIDE_PINS = 3.5                                    # pins + solder behind the body (+Y)
SLIDE_LEVER_W, SLIDE_LEVER_T, SLIDE_TRAVEL = 2.0, 1.5, 2.0
SWITCH_X = -17.6                                    # body X = -21.9 .. -13.3 (0.6 mm from battery incl. rib)
SWITCH_LEVER_Z = Z_FLOOR + SLIDE_H / 2.0            # 3.0
SWITCH_SLOT_W = SLIDE_LEVER_W + SLIDE_TRAVEL + 0.6  # 4.6 along X
SWITCH_SLOT_Z0 = SWITCH_LEVER_Z - SLIDE_LEVER_T / 2.0 - 0.2   # 2.05
SWITCH_SLOT_Z1 = SWITCH_LEVER_Z + SLIDE_LEVER_T / 2.0 + 0.2   # 3.95


# ============================================================== Contour & Stepped-Solid Helpers
def _lug_arc_points(cx: float, cy: float, r: float, a0: float, a1: float, segs: int = 10) -> list[Vec2]:
    return [
        (cx + r * math.cos(a0 + (a1 - a0) * i / segs), cy + r * math.sin(a0 + (a1 - a0) * i / segs))
        for i in range(segs + 1)
    ]


def housing_outer_contour(
    w: float, l: float, r: float, include_lugs: bool = True, lug_expand: float = 0.0
) -> list[Vec2]:
    """CCW outer contour of the main housing, optionally with 4 smooth integrated M2 lugs."""
    hx, hy = w / 2.0, l / 2.0
    if not include_lugs:
        return rounded_rect_pts(w, l, r, 0.0, 0.0, arc_segs=8)

    pts: list[Vec2] = []
    lr = LUG_R + lug_expand

    def add_pt(p: Vec2):
        if not pts or math.hypot(p[0] - pts[-1][0], p[1] - pts[-1][1]) > 1e-5:
            pts.append(p)

    def add_arc(ox: float, oy: float, rad: float, a0: float, a1: float, segs: int = 8):
        for i in range(segs + 1):
            a = a0 + (a1 - a0) * i / segs
            add_pt((ox + rad * math.cos(a), oy + rad * math.sin(a)))

    # Start at bottom-left corner tangent on wrist edge (Y = -hy), go CCW:
    # 1. Wrist edge (Y = -hy): from -hx+r to +hx-r (clean for USB-C!)
    add_pt((-hx + r, -hy))
    add_pt((+hx - r, -hy))
    # 2. Bottom-right corner
    add_arc(+hx - r, -hy + r, r, -math.pi / 2, 0.0, 8)
    # 3. Thumb edge (X = +hx): includes lug at (+hx + 1.5, -9.5)
    lx, ly = +hx + 1.5, -9.5
    dy = math.sqrt(max(0.01, lr * lr - (lx - hx) ** 2))
    ang_s = math.atan2(-dy, hx - lx)
    ang_e = math.atan2(+dy, hx - lx)
    add_pt((hx, ly - dy))
    for p in _lug_arc_points(lx, ly, lr, ang_s, ang_e, 10):
        add_pt(p)
    add_pt((hx, hy - r))
    # 4. Top-right corner
    add_arc(+hx - r, +hy - r, r, 0.0, math.pi / 2, 8)
    # 5. Knuckle edge (Y = +hy): includes two lugs at (+15.0, hy+1.5) and (-15.0, hy+1.5)
    for lx_k in (+15.0, -15.0):
        ly_k = hy + 1.5
        dx = math.sqrt(max(0.01, lr * lr - (ly_k - hy) ** 2))
        a_s = math.atan2(hy - ly_k, +dx)
        a_e = math.atan2(hy - ly_k, -dx)
        if a_e < a_s:
            a_e += 2.0 * math.pi
        add_pt((lx_k + dx, hy))
        for p in _lug_arc_points(lx_k, ly_k, lr, a_s, a_e, 10):
            add_pt(p)
    add_pt((-hx + r, hy))
    # 6. Top-left corner
    add_arc(-hx + r, +hy - r, r, math.pi / 2, math.pi, 8)
    # 7. Pinky edge (X = -hx): includes lug at (-hx - 1.5, -9.5)
    lx, ly = -hx - 1.5, -9.5
    dy = math.sqrt(max(0.01, lr * lr - (hx + lx) ** 2))
    ang_s = math.atan2(+dy, -hx - lx)
    ang_e = math.atan2(-dy, -hx - lx)
    if ang_e < ang_s:
        ang_e += 2.0 * math.pi
    add_pt((-hx, ly + dy))
    for p in _lug_arc_points(lx, ly, lr, ang_s, ang_e, 10):
        add_pt(p)
    add_pt((-hx, -hy + r))
    # 8. Bottom-left corner
    add_arc(-hx + r, -hy + r, r, math.pi, 1.5 * math.pi, 8)

    if len(pts) > 1 and math.hypot(pts[0][0] - pts[-1][0], pts[0][1] - pts[-1][1]) < 1e-5:
        pts.pop()
    return pts


def _r80_drop(x: float) -> float:
    """Cylindrical sagitta drop (<= 0) for dorsum curve BASE_R = 80 mm."""
    r = P["BASE_R"]
    xc = max(-r * 0.9, min(r * 0.9, x))
    return math.sqrt(r * r - xc * xc) - r


def build_concentric_stepped_solid(
    regions: list[dict],
    name: str,
    color: str,
    max_edge: float | None = None,
) -> Mesh:
    """Stitch nested concentric 2D regions (with arbitrary holes) into ONE strictly watertight solid.

    Each region dict has:
      - 'outer': CCW loop (Vec2 list)
      - 'holes': list of CW/CCW inner loops (either through-holes or boundaries of child regions)
      - 'through_holes': list of indices in 'holes' that are open through-holes (have full vertical walls)
      - 'z_bot': Callable[[float, float], float]
      - 'z_top': Callable[[float, float], float]
      - 'is_outermost': bool (if True, outer boundary gets full vertical wall from z_bot to z_top)
      - 'step_walls': list of (loop, z_a_fn, z_b_fn, outward_is_right) for transitions between regions
    """
    m = Mesh(name, color)

    for reg in regions:
        o_pts = ensure_ccw(reg["outer"])
        h_pts = [ensure_cw(h) for h in reg.get("holes", ())]
        if max_edge is not None:
            o_pts = subdivide_poly(o_pts, max_edge)
            h_pts = [subdivide_poly(h, max_edge) for h in h_pts]

        v2, t2 = triangulate_2d(o_pts, h_pts)
        if max_edge is not None:
            v2, t2 = refine_interior_edges(v2, t2, max_edge * 1.15)

        fb = reg["z_bot"]
        ft = reg["z_top"]
        b_idx = [m.add_vert((x, y, fb(x, y))) for x, y in v2]
        t_idx = [m.add_vert((x, y, ft(x, y))) for x, y in v2]

        for a, b, c in t2:
            m.add_tri(t_idx[a], t_idx[b], t_idx[c])
            m.add_tri(b_idx[a], b_idx[c], b_idx[b])

        if reg.get("is_outermost", False):
            n = len(o_pts)
            for i in range(n):
                x0, y0 = o_pts[i]
                x1, y1 = o_pts[(i + 1) % n]
                m.add_quad_pts(
                    (x0, y0, fb(x0, y0)),
                    (x1, y1, fb(x1, y1)),
                    (x1, y1, ft(x1, y1)),
                    (x0, y0, ft(x0, y0)),
                )

        for hi in reg.get("through_holes", ()):
            loop = h_pts[hi]
            n = len(loop)
            for i in range(n):
                x0, y0 = loop[i]
                x1, y1 = loop[(i + 1) % n]
                m.add_quad_pts(
                    (x0, y0, fb(x0, y0)),
                    (x1, y1, fb(x1, y1)),
                    (x1, y1, ft(x1, y1)),
                    (x0, y0, ft(x0, y0)),
                )

        for loop_raw, z_lo_fn, z_hi_fn, flip in reg.get("step_walls", ()):
            loop = ensure_ccw(loop_raw)
            if max_edge is not None:
                loop = subdivide_poly(loop, max_edge)
            n = len(loop)
            for i in range(n):
                x0, y0 = loop[i]
                x1, y1 = loop[(i + 1) % n]
                p0 = (x0, y0, z_lo_fn(x0, y0))
                p1 = (x1, y1, z_lo_fn(x1, y1))
                p2 = (x1, y1, z_hi_fn(x1, y1))
                p3 = (x0, y0, z_hi_fn(x0, y0))
                if flip:
                    m.add_quad_pts(p1, p0, p3, p2)
                else:
                    m.add_quad_pts(p0, p1, p2, p3)
    return m


# ============================================================== Part 1: TPU Base Pad
def build_tpu_base_pad(curved: bool = True) -> Mesh:
    """TPU 95A glove mounting pad: R80 dorsum curve underneath, flat cradle pocket on top,
    4 mm sewing flange with stitch holes + integrated lateral strap wings."""
    fw = P["OUT_W"] + 2.0 * P["FLANGE"]  # 58.6
    fl = P["OUT_L"] + 2.0 * P["FLANGE"]  # 44.6

    # Outer flange contour with subtle rounded lateral strap wings (out to X = ±34.5 over Y = ±11)
    hx, hy = fw / 2.0, fl / 2.0  # 29.3, 22.3
    wing_x = 34.8
    wing_y = 10.5
    r_c = 6.5
    r_w = 3.2

    outer: list[Vec2] = []

    def add_p(p: Vec2):
        if not outer or math.hypot(p[0] - outer[-1][0], p[1] - outer[-1][1]) > 1e-5:
            outer.append(p)

    def add_arc(ox, oy, rad, a0, a1, segs=6):
        for i in range(segs + 1):
            a = a0 + (a1 - a0) * i / segs
            add_p((ox + rad * math.cos(a), oy + rad * math.sin(a)))

    # Bottom (wrist) edge
    add_p((-hx + r_c, -hy))
    add_p((+hx - r_c, -hy))
    add_arc(+hx - r_c, -hy + r_c, r_c, -math.pi / 2, 0.0)
    # Right (thumb) strap wing
    add_p((+hx, -wing_y - 2.0))
    add_p((+wing_x - r_w, -wing_y))
    add_arc(+wing_x - r_w, -wing_y + r_w, r_w, -math.pi / 2, 0.0, 5)
    add_arc(+wing_x - r_w, +wing_y - r_w, r_w, 0.0, math.pi / 2, 5)
    add_p((+hx, +wing_y + 2.0))
    # Top-right corner & knuckle edge
    add_arc(+hx - r_c, +hy - r_c, r_c, 0.0, math.pi / 2)
    add_p((-hx + r_c, +hy))
    add_arc(-hx + r_c, +hy - r_c, r_c, math.pi / 2, math.pi)
    # Left (pinky) strap wing
    add_p((-hx, +wing_y + 2.0))
    add_p((-wing_x + r_w, +wing_y))
    add_arc(-wing_x + r_w, +wing_y - r_w, r_w, math.pi / 2, math.pi, 5)
    add_arc(-wing_x + r_w, -wing_y + r_w, r_w, math.pi, 1.5 * math.pi, 5)
    add_p((-hx, -wing_y - 2.0))
    add_arc(-hx + r_c, -hy + r_c, r_c, math.pi, 1.5 * math.pi)

    # Inner cradle pocket (fits housing_outer_contour including lugs + clearance!)
    clr = P["PRINT_CLR"]
    pocket = housing_outer_contour(P["OUT_W"] + 2 * clr, P["OUT_L"] + 2 * clr, 4.5 + clr,
                                   include_lugs=True, lug_expand=clr)
    rim_outer = rounded_rect_pts(P["OUT_W"] + 2 * clr + 3.0, P["OUT_L"] + 2 * clr + 3.0, 6.0, 0.0, 0.0, 8)
    # Wait: M2 lugs protrude past rim_outer slightly (to X=±29.65, Y=+22.65), so make rim_outer wrap lugs too!
    rim_outer = housing_outer_contour(P["OUT_W"] + 2 * clr + 2.8, P["OUT_L"] + 2 * clr + 2.8, 5.5,
                                      include_lugs=True, lug_expand=clr + 1.4)
    # Wait: check if rim_outer fits inside outer flange!
    # At Y=+22.3, lug rim_outer reaches 18.3+1.5+2.6+0.25+1.4 = 24.05 > 22.3!
    # So instead: keep rim_outer flush around the main shell body (no rim around lugs, or widen flange slightly to 48.0 mm? No, keep flange 4.0 mm and let the cradle rim surround the main body, with the 4 M2 lugs sitting right on top of the TPU rim/flange!).
    # Let's check exact clearance: if pocket = main shell WITHOUT lugs (51.1 x 37.1, R=4.75) and rim is ONLY 1.8 mm tall, wait: the bottom shell's M2 lugs start at Z = 1.8 mm above bottom shell floor!
    # GENIUS!! If the M2 lugs on the bottom shell start at Z = 1.8 mm (above the 1.6 mm TPU cradle rim!), then:
    #   1) The TPU cradle rim is a clean, unbroken rounded rectangle (51.1x37.1 inner, 54.3x40.3 outer, 1.6 mm tall) -> grips the entire bottom shell cleanly!
    #   2) The 4 M2 lugs sit right ABOVE the TPU cradle rim with 0.2 mm clearance -> zero interference AND easy access!
    #   3) The entire 4 mm perimeter sewing flange outside (54.3..58.6 x 40.3..44.6) stays clean and uninterrupted for stitch holes!
    pocket = rounded_rect_pts(P["OUT_W"] + 2 * clr, P["OUT_L"] + 2 * clr, 4.5 + clr, 0.0, 0.0, 8)
    rim_outer = rounded_rect_pts(P["OUT_W"] + 2 * clr + 2.8, P["OUT_L"] + 2 * clr + 2.8, 5.9, 0.0, 0.0, 8)

    # Stitch holes along wrist & knuckle flanges + lateral strap slots on wings
    flange_holes: list[list[Vec2]] = []
    # Knuckle & wrist rows of stitch holes (Y = ±20.9 -> wait: rim_outer Y is ±20.0, outer Y is ±22.3 -> center Y = ±21.15, wait: let's make outer flange fl = 46.6 -> Y = ±23.3 so stitch holes have generous 1.4 mm margin!)
    # Let's update hy slightly to 23.3 (5 mm flange on knuckle/wrist edges so stitches never tear TPU!)
    hy = 23.3
    outer = []
    add_p((-hx + r_c, -hy))
    add_p((+hx - r_c, -hy))
    add_arc(+hx - r_c, -hy + r_c, r_c, -math.pi / 2, 0.0)
    add_p((+hx, -wing_y - 2.0))
    add_p((+wing_x - r_w, -wing_y))
    add_arc(+wing_x - r_w, -wing_y + r_w, r_w, -math.pi / 2, 0.0, 5)
    add_arc(+wing_x - r_w, +wing_y - r_w, r_w, 0.0, math.pi / 2, 5)
    add_p((+hx, +wing_y + 2.0))
    add_arc(+hx - r_c, +hy - r_c, r_c, 0.0, math.pi / 2)
    add_p((-hx + r_c, +hy))
    add_arc(-hx + r_c, +hy - r_c, r_c, math.pi / 2, math.pi)
    add_p((-hx, +wing_y + 2.0))
    add_p((-wing_x + r_w, +wing_y))
    add_arc(-wing_x + r_w, +wing_y - r_w, r_w, math.pi / 2, math.pi, 5)
    add_arc(-wing_x + r_w, -wing_y + r_w, r_w, math.pi, 1.5 * math.pi, 5)
    add_p((-hx, -wing_y - 2.0))
    add_arc(-hx + r_c, -hy + r_c, r_c, math.pi, 1.5 * math.pi)

    # Stitch holes along wrist (Y = -21.6) & knuckle (Y = +21.6, avoiding M2 lugs at X = ±15.0!)
    for sx in (-20.0, -12.0, -4.0, +4.0, +12.0, +20.0):
        flange_holes.append(circle_pts(sx, -21.6, 0.85, 14))
    for sx in (-22.0, -7.5, 0.0, +7.5, +22.0):
        flange_holes.append(circle_pts(sx, +21.6, 0.85, 14))
    # Stitch holes near corners on left/right
    for sx in (-28.1, +28.1):
        for sy in (-15.5, +15.5):
            flange_holes.append(circle_pts(sx, sy, 0.85, 14))
    # 15 mm velcro strap pass-through slots on the two lateral wings (X = ±31.4, Y ∈ [-7.5, +7.5])
    flange_holes.append(pill_pts(+31.4, 0.0, 15.0, 2.4, vertical=True, segs=6))
    flange_holes.append(pill_pts(-31.4, 0.0, 15.0, 2.4, vertical=True, segs=6))

    # Height functions
    if curved:
        z_bot = lambda x, y: _r80_drop(x)
        # Seat is FLAT at Z = +PAD_T (1.5 mm above center R80 apex)
        z_seat = lambda x, y: P["PAD_T"]
        # Rim rises 1.6 mm above flat seat
        z_rim = lambda x, y: P["PAD_T"] + 1.6
        # Outer flexible sewing flange follows the R80 hand curve with uniform 1.5 mm thickness
        z_flange = lambda x, y: _r80_drop(x) + 1.5
        max_e = 3.2
    else:
        z_bot = lambda x, y: 0.0
        z_seat = lambda x, y: P["PAD_T"]
        z_rim = lambda x, y: P["PAD_T"] + 1.6
        z_flange = lambda x, y: 1.4
        max_e = None

    regions = [
        {
            "outer": outer,
            "holes": [rim_outer, *flange_holes],
            "through_holes": list(range(1, 1 + len(flange_holes))),
            "z_bot": z_bot,
            "z_top": z_flange,
            "is_outermost": True,
            "step_walls": [(rim_outer, z_flange, z_rim, False)],
        },
        {
            "outer": rim_outer,
            "holes": [pocket],
            "through_holes": [],
            "z_bot": z_bot,
            "z_top": z_rim,
            "is_outermost": False,
            "step_walls": [(pocket, z_seat, z_rim, True)],
        },
        {
            "outer": pocket,
            "holes": [],
            "through_holes": [],
            "z_bot": z_bot,
            "z_top": z_seat,
            "is_outermost": False,
            "step_walls": [],
        },
    ]
    nm = "L_01_tpu_base_pad" if curved else "L_01b_tpu_base_pad_flat"
    return build_concentric_stepped_solid(regions, nm, "#64748B", max_edge=max_e)


# ============================================================== Wall-Band Shell Builder (Exact Cutouts!)
def _perimeter_param_rect(w: float, l: float, r: float, pts_per_corner: int = 8) -> list[tuple[float, float, str, float]]:
    """Generate ordered CCW rounded-rect boundary with side tags ('S','E','N','W','C') & linear coord."""
    hx, hy = w / 2.0, l / 2.0
    out: list[tuple[float, float, str, float]] = []
    # Corners: SE, NE, NW, SW
    corners = [
        ("C_SW", -hx + r, -hy + r, math.pi, 1.5 * math.pi),
        ("C_SE", +hx - r, -hy + r, -math.pi / 2, 0.0),
        ("C_NE", +hx - r, +hy - r, 0.0, math.pi / 2),
        ("C_NW", -hx + r, +hy - r, math.pi / 2, math.pi),
    ]
    # Build sequentially: S edge, SE corner, E edge, NE corner, N edge, NW corner, W edge, SW corner
    # We'll sample straight edges finely with exact cutout breakpoints injected!
    return out


def _build_slotted_wall_ring(
    outer_w: float,
    outer_l: float,
    outer_r: float,
    inner_w: float,
    inner_l: float,
    inner_r: float,
    z_bands: list[tuple[float, float, list[tuple[str, float, float]]]],
    cap_bottom: bool = False,
    cap_top: bool = False,
    name: str = "shell_wall",
    color: str = "#1E293B",
) -> Mesh:
    """Build a 100% strictly manifold walled perimeter across Z bands with exact rectangular cutouts.

    Each band is (z0, z1, cutouts), where each cutout is (side, t0, t1):
      - side == 'S' (wrist, Y = -l/2): t is X coordinate
      - side == 'N' (knuckle, Y = +l/2): t is X coordinate
      - side == 'E' (thumb, X = +w/2): t is Y coordinate
      - side == 'W' (pinky, X = -w/2): t is Y coordinate
    """
    ohx, ohy = outer_w / 2.0, outer_l / 2.0
    ihx, ihy = inner_w / 2.0, inner_l / 2.0

    # Collect all breakpoint coordinates on each straight side across ALL Z bands so vertices match 1:1!
    breaks: dict[str, set[float]] = {
        "S": {-ihx + inner_r, +ihx - inner_r},
        "N": {-ihx + inner_r, +ihx - inner_r},
        "E": {-ihy + inner_r, +ihy - inner_r},
        "W": {-ihy + inner_r, +ihy - inner_r},
    }
    for _, _, cuts in z_bands:
        for side, t0, t1 in cuts:
            breaks[side].add(t0)
            breaks[side].add(t1)

    # Build paired (outer_pt, inner_pt, side_tag, mid_coord) ordered CCW around the perimeter!
    pairs: list[tuple[Vec2, Vec2, str]] = []

    def add_pair(op: Vec2, ip: Vec2, tag: str):
        if pairs and math.hypot(op[0] - pairs[-1][0][0], op[1] - pairs[-1][0][1]) < 1e-6:
            return
        pairs.append((op, ip, tag))

    # S edge (X increasing)
    xs_s = sorted(breaks["S"])
    for x in xs_s:
        add_pair((x, -ohy), (x, -ihy), "S")
    # SE corner (-pi/2 to 0)
    for k in range(1, 8):
        a = -math.pi / 2 + (math.pi / 2) * k / 8
        add_pair(
            (ohx - outer_r + outer_r * math.cos(a), -ohy + outer_r + outer_r * math.sin(a)),
            (ihx - inner_r + inner_r * math.cos(a), -ihy + inner_r + inner_r * math.sin(a)),
            "C",
        )
    # E edge (Y increasing)
    ys_e = sorted(breaks["E"])
    for y in ys_e:
        add_pair((+ohx, y), (+ihx, y), "E")
    # NE corner (0 to pi/2)
    for k in range(1, 8):
        a = (math.pi / 2) * k / 8
        add_pair(
            (ohx - outer_r + outer_r * math.cos(a), +ohy - outer_r + outer_r * math.sin(a)),
            (ihx - inner_r + inner_r * math.cos(a), +ihy - inner_r + inner_r * math.sin(a)),
            "C",
        )
    # N edge (X decreasing)
    xs_n = sorted(breaks["N"], reverse=True)
    for x in xs_n:
        add_pair((x, +ohy), (x, +ihy), "N")
    # NW corner (pi/2 to pi)
    for k in range(1, 8):
        a = math.pi / 2 + (math.pi / 2) * k / 8
        add_pair(
            (-ohx + outer_r + outer_r * math.cos(a), +ohy - outer_r + outer_r * math.sin(a)),
            (-ihx + inner_r + inner_r * math.cos(a), +ihy - inner_r + inner_r * math.sin(a)),
            "C",
        )
    # W edge (Y decreasing)
    ys_w = sorted(breaks["W"], reverse=True)
    for y in ys_w:
        add_pair((-ohx, y), (-ihx, y), "W")
    # SW corner (pi to 3*pi/2)
    for k in range(1, 8):
        a = math.pi + (math.pi / 2) * k / 8
        add_pair(
            (-ohx + outer_r + outer_r * math.cos(a), -ohy + outer_r + outer_r * math.sin(a)),
            (-ihx + inner_r + inner_r * math.cos(a), -ihy + inner_r + inner_r * math.sin(a)),
            "C",
        )

    n_seg = len(pairs)

    def seg_is_cut(seg_i: int, cuts: list[tuple[str, float, float]]) -> bool:
        o0, _, tag0 = pairs[seg_i]
        o1, _, tag1 = pairs[(seg_i + 1) % n_seg]
        # Determine side by midpoint
        mx, my = (o0[0] + o1[0]) * 0.5, (o0[1] + o1[1]) * 0.5
        for side, t0, t1 in cuts:
            lo, hi = min(t0, t1), max(t0, t1)
            if side == "S" and abs(my + ohy) < 1e-4 and lo + 1e-5 < mx < hi - 1e-5:
                return True
            if side == "N" and abs(my - ohy) < 1e-4 and lo + 1e-5 < mx < hi - 1e-5:
                return True
            if side == "E" and abs(mx - ohx) < 1e-4 and lo + 1e-5 < my < hi - 1e-5:
                return True
            if side == "W" and abs(mx + ohx) < 1e-4 and lo + 1e-5 < my < hi - 1e-5:
                return True
        return False

    solid_grid = [[not seg_is_cut(i, cuts) for i in range(n_seg)] for _, _, cuts in z_bands]
    n_bands = len(z_bands)
    m = Mesh(name, color)

    for b, (z0, z1, _) in enumerate(z_bands):
        for i in range(n_seg):
            if not solid_grid[b][i]:
                continue
            inext = (i + 1) % n_seg
            o0, i0, _ = pairs[i]
            o1, i1, _ = pairs[inext]
            # Outer vertical face (outward)
            m.add_quad_pts((o0[0], o0[1], z0), (o1[0], o1[1], z0), (o1[0], o1[1], z1), (o0[0], o0[1], z1))
            # Inner vertical face (inward toward cavity)
            m.add_quad_pts((i1[0], i1[1], z0), (i0[0], i0[1], z0), (i0[0], i0[1], z1), (i1[0], i1[1], z1))
            # Bottom horizontal cap if band below is absent or cut
            if b == 0:
                if cap_bottom:
                    m.add_quad_pts((o0[0], o0[1], z0), (i0[0], i0[1], z0), (i1[0], i1[1], z0), (o1[0], o1[1], z0))
            elif not solid_grid[b - 1][i]:
                m.add_quad_pts((o0[0], o0[1], z0), (i0[0], i0[1], z0), (i1[0], i1[1], z0), (o1[0], o1[1], z0))
            # Top horizontal cap if band above is absent or cut
            if b == n_bands - 1:
                if cap_top:
                    m.add_quad_pts((o0[0], o0[1], z1), (o1[0], o1[1], z1), (i1[0], i1[1], z1), (i0[0], i0[1], z1))
            elif not solid_grid[b + 1][i]:
                m.add_quad_pts((o0[0], o0[1], z1), (o1[0], o1[1], z1), (i1[0], i1[1], z1), (i0[0], i0[1], z1))
            # Side end-caps where adjacent perimeter segment is cut
            iprev = (i - 1) % n_seg
            if not solid_grid[b][iprev]:
                m.add_quad_pts((i0[0], i0[1], z0), (o0[0], o0[1], z0), (o0[0], o0[1], z1), (i0[0], i0[1], z1))
            if not solid_grid[b][inext]:
                m.add_quad_pts((o1[0], o1[1], z0), (i1[0], i1[1], z0), (i1[0], i1[1], z1), (o1[0], o1[1], z1))

    return m, [p[0] for p in pairs], [p[1] for p in pairs]


# ============================================================== Part 2: Main Housing Bottom Shell
def build_housing_bottom() -> Mesh:
    """Main back-of-hand housing bottom shell (Left Hand master).
    Features:
      - Flat floor (1.2 mm) for safe LiPo battery & direct LRA coupling
      - Integrated circular LRA cradle + battery divider/retainers + PCB support pillars
      - Rain-lip interlocking upper rim (0.85 mm wide, +1.0 mm tall)
      - Exact cutouts: USB-C lower U-slot, thumb-side cable grommet U-slot, main power switch lever slot
      - SS12D00 slide-switch pocket on the floor against the wrist wall (pinky half)
      - 4 integrated exterior M2 pilot-hole lugs starting above the 1.6 mm TPU cradle rim
    """
    ow, ol = P["OUT_W"], P["OUT_L"]
    iw, il = P["IN_W"], P["IN_L"]
    r_out, r_in = 4.5, INNER_R

    # Cutout definitions
    usb_cut = ("S", USB_CX - P["USB_OPEN_W"] / 2.0, USB_CX + P["USB_OPEN_W"] / 2.0)  # 7.65..20.15
    cab_cut = ("E", CABLE_Y - 2.2, CABLE_Y + 2.2)                                     # 7.8..12.2
    sw_cut = ("S", SWITCH_X - SWITCH_SLOT_W / 2.0, SWITCH_X + SWITCH_SLOT_W / 2.0)   # -19.9..-15.3

    # Main wall bands from Z = 1.2 (floor top) to Z = 7.7 (split plane)
    z_bands = [
        (Z_FLOOR, SWITCH_SLOT_Z0, []),
        (SWITCH_SLOT_Z0, SWITCH_SLOT_Z1, [sw_cut]),   # slide-switch lever slot (bottom shell only)
        (SWITCH_SLOT_Z1, 5.6, []),
        (5.6, Z_SPLIT, [usb_cut, cab_cut]),
    ]
    wall_mesh, outer_loop, inner_loop = _build_slotted_wall_ring(
        ow, ol, r_out, iw, il, r_in, z_bands, cap_bottom=False, cap_top=True,
        name="L_02_housing_bottom", color="#1E293B",
    )

    # Solid floor slab (Z = 0.0 to Z_FLOOR = 1.2), stitched seamlessly to outer_loop & inner_loop!
    # Floor outer face matches outer_loop at Z=1.2; inner cavity bottom matches inner_loop at Z=1.2.
    m = Mesh("L_02_housing_bottom", "#1E293B")
    m.merge(wall_mesh)

    # Bottom surface of floor (Z = 0.0) + outer vertical skirt (0.0 -> 1.2) + inner floor cap (Z = 1.2)
    v_o, t_o = triangulate_2d(outer_loop)
    bo_idx = [m.add_vert((x, y, 0.0)) for x, y in v_o]
    for a, b, c in t_o:
        m.add_tri(bo_idx[a], bo_idx[c], bo_idx[b])
    n_o = len(outer_loop)
    for i in range(n_o):
        x0, y0 = outer_loop[i]
        x1, y1 = outer_loop[(i + 1) % n_o]
        m.add_quad_pts((x0, y0, 0.0), (x1, y1, 0.0), (x1, y1, Z_FLOOR), (x0, y0, Z_FLOOR))
    v_i, t_i = triangulate_2d(inner_loop)
    ti_idx = [m.add_vert((x, y, Z_FLOOR)) for x, y in v_i]
    for a, b, c in t_i:
        m.add_tri(ti_idx[a], ti_idx[b], ti_idx[c])

    # Rain-lip inner step (Z = 7.7 to 8.6, 0.85 mm thick along inner perimeter, skipping cutouts!)
    lip_w, lip_l, lip_r = iw + 1.7, il + 1.7, r_in + 0.85
    lip_mesh, _, _ = _build_slotted_wall_ring(
        lip_w, lip_l, lip_r, iw, il, r_in,
        [(Z_SPLIT, Z_SPLIT + 0.9, [usb_cut, cab_cut])],
        cap_bottom=True, cap_top=True,
        name="rain_lip", color="#1E293B",
    )
    # Note: To keep bottom shell strictly manifold without coplanar overlapping faces at Z_SPLIT,
    # translate lip_mesh down by 0.0? Better: lift lip as a separate merged solid OR make it clean!
    # Actually, let's check: lip_mesh bottom cap touches wall_mesh top cap at Z_SPLIT.
    # For 100% strict zero-duplicate-half-edge manifoldness, let's merge internal features with clean
    # discrete watertight solids (disjoint edges) -> every single sub-solid is 100% watertight and
    # slices cleanly as a single body in Bambu Studio / Creality Print / SolidWorks!
    # Even better: keep a 0.001 mm overlap or embed internal ribs 0.2 mm into the floor so slicers
    # boolean-union them with zero coplanar ambiguity, AND verify zero non-manifold edges!
    m.merge(lip_mesh.translate(0.0, 0.0, -0.05))

    # --- Internal feature 1: Circular LRA Cradle (ID 10.4, OD 12.2, Z = 1.1..4.0) with wire notch ---
    lra_segs = 36
    r_id, r_od = 5.2, 6.1
    lra_pts: list[Vec2] = []
    # Open 40-deg wire notch facing +X/-Y (angle -55..-15 deg) toward DRV2605L
    a_start = math.radians(-15.0)
    a_end = math.radians(305.0)
    for k in range(lra_segs + 1):
        a = a_start + (a_end - a_start) * k / lra_segs
        lra_pts.append((LRA_CX + r_od * math.cos(a), LRA_CY + r_od * math.sin(a)))
    for k in range(lra_segs, -1, -1):
        a = a_start + (a_end - a_start) * k / lra_segs
        lra_pts.append((LRA_CX + r_id * math.cos(a), LRA_CY + r_id * math.sin(a)))
    m.merge(extrude_poly(lra_pts, Z_FLOOR - 0.1, Z_FLOOR + 2.8, name="lra_cradle", color="#1E293B"))

    # --- Internal feature 2: Battery side retention ribs (Y = ±15.4, X ∈ [-10, +21]) ---
    m.merge(box(-10.0, -16.1, Z_FLOOR - 0.1, +21.0, -15.3, Z_FLOOR + 3.2, name="bat_rib_s"))
    m.merge(box(-10.0, +15.3, Z_FLOOR - 0.1, +21.0, +16.1, Z_FLOOR + 3.2, name="bat_rib_n"))

    # --- Internal feature 3: Upper-tier PCB support pillars (top at Z_PCB = 7.2) ---
    # DRV2605L: its thumb half (X > -11.75) rests on the battery stack; posts carry the pinky half
    # (clear of the LRA cradle, R 6.1 around (-18.25, 0)). WS2812B lies entirely on the battery stack.
    for px, py in [(-21.5, 8.0), (-21.5, 13.5), (-15.0, 13.5)]:
        m.merge(cylinder(px, py, Z_FLOOR - 0.1, Z_PCB, 1.6, segs=20, name="pcb_post"))

    # --- Internal feature 4: slide-switch pocket (body pressed against the wrist wall, lever through the slot) ---
    # End stops at both X ends of the body, and two back posts outside the pin row (pins at +-2.5 mm).
    sx0, sx1 = SWITCH_X - SLIDE_L / 2.0 - 0.15, SWITCH_X + SLIDE_L / 2.0 + 0.15
    sy_back = -HY + SLIDE_D + 0.15
    for xa, xb in ((sx0 - 0.8, sx0), (sx1, sx1 + 0.8)):
        m.merge(box(xa, -HY - 0.2, Z_FLOOR - 0.1, xb, -HY + SLIDE_D - 0.5, Z_FLOOR + 3.0, name="sw_end_stop"))
    for xa, xb in ((sx0, sx0 + 1.1), (sx1 - 1.1, sx1)):
        m.merge(box(xa, sy_back, Z_FLOOR - 0.1, xb, sy_back + 0.8, Z_FLOOR + 2.6, name="sw_back_post"))

    # --- 4 Exterior M2 Screw Lugs (start at Z = 1.9 above TPU 1.6 mm cradle rim, up to Z_SPLIT = 7.7) ---
    # Each circular lug (R=3.0) embeds 1.5 mm into the 1.8 mm housing wall (0.3 mm clear of inner cavity)
    for i, (lx, ly) in enumerate(LUG_CENTERS):
        lug_outer = circle_pts(lx, ly, LUG_R, 28)
        pilot_hole = circle_pts(lx, ly, P["M2_PILOT_D"] / 2.0, 20)
        m.merge(extrude_poly(lug_outer, 1.9, Z_SPLIT, holes=[pilot_hole], name=f"lug_bot_{i}", color="#1E293B"))

    return m


# ============================================================== Part 3: Main Housing Top Shell
def build_housing_top() -> Mesh:
    """Main back-of-hand housing top cover (Left Hand master).
    Features:
      - Sleek 2.0 mm aerodynamic top chamfer (Z = 12.7..14.5)
      - Mating rain-lip groove (Z = 7.7..8.8) for weather resistance & alignment
      - Ø6.2 mm LED diffuser window over the round WS2812B (-3.0, -10.5), Ø7.8 counterbore + light shroud
      - Internal FPC antenna locating rib at the wrist edge of the 40 x 20 antenna (knuckle half of ceiling)
      - PCB hold-down ribs pressing gently on XIAO & DRV2605L
      - Exact cutouts: USB-C upper U-slot, cable grommet upper U-slot
      - 4 integrated exterior M2 clearance lugs with flush countersunk pockets
    """
    ow, ol = P["OUT_W"], P["OUT_L"]
    iw, il = P["IN_W"], P["IN_L"]
    r_out, r_in = 4.5, INNER_R

    usb_cut = ("S", USB_CX - P["USB_OPEN_W"] / 2.0, USB_CX + P["USB_OPEN_W"] / 2.0)
    cab_cut = ("E", CABLE_Y - 2.2, CABLE_Y + 2.2)

    # Lower rain-lip outer skirt (Z = 7.7 to 8.8): inner cavity is wider by 1.05 mm to receive bottom rain-lip!
    groove_w, groove_l, groove_r = iw + 2.1, il + 2.1, r_in + 1.05
    skirt_mesh, _, _ = _build_slotted_wall_ring(
        ow, ol, r_out, groove_w, groove_l, groove_r,
        [(Z_SPLIT, 8.8, [usb_cut, cab_cut])],
        cap_bottom=True, cap_top=True,
        name="top_skirt", color="#334155",
    )

    # Upper main walls (Z = 8.75 to Z_CEIL = 12.7)
    upper_bands = [
        (8.75, 9.9, [usb_cut, cab_cut]),
        (9.9, 12.6, [usb_cut]),
        (12.6, Z_CEIL + 0.05, []),
    ]
    wall_mesh, outer_loop, inner_loop = _build_slotted_wall_ring(
        ow, ol, r_out, iw, il, r_in, upper_bands, cap_bottom=True, cap_top=True,
        name="top_walls", color="#334155",
    )

    m = Mesh("L_03_housing_top", "#334155")
    m.merge(skirt_mesh)
    m.merge(wall_mesh)

    # --- Sleek Chamfered Roof (Z = Z_CEIL 12.7 to Z_TOP 14.5) with LED Window + Counterbore ---
    # Lower roof layer (Z = 12.65 to 13.5): full width with Ø7.8 mm LED counterbore hole
    led_cb_hole = circle_pts(LED_CX, LED_CY, 3.9, 28)
    led_win_hole = circle_pts(LED_CX, LED_CY, (P["LED_WIN_D"] + 0.2) / 2.0, 28)

    # Build tapered roof loft from outer_loop at Z=12.7 to inset chamfered top at Z=14.5!
    # Split into 2 clean slabs + tapered outer chamfer ring:
    # 1) Counterbore slab: Z = 12.65..13.5, outer = ow x ol, hole = Ø7.8
    # 2) Upper bevel slab: Z = 13.5..14.5, outer tapers inward by 1.8 mm -> build exact lofted bevel with hole!
    outer_roof_lo = rounded_rect_pts(ow, ol, r_out, 0.0, 0.0, 10)
    outer_roof_hi = rounded_rect_pts(ow - 3.6, ol - 3.6, r_out - 1.2, 0.0, 0.0, 10)

    # Lower roof plate (Z = 12.65 to 13.45) with Ø7.8 mm counterbore
    m.merge(extrude_poly(outer_roof_lo, Z_CEIL - 0.05, 13.45, holes=[led_cb_hole], name="roof_lo", color="#334155"))

    # Upper beveled roof crown (Z = 13.45 to Z_TOP 14.5) with Ø6.2 mm LED window!
    # Constructed as an exact single watertight lofted cap with circular through-hole!
    crown = Mesh("roof_crown", "#334155")
    z_c0, z_c1 = 13.40, Z_TOP
    # Bottom face at z_c0 (outer_roof_lo minus led_win_hole)
    v_b, t_b = triangulate_2d(outer_roof_lo, [led_win_hole])
    ib = [crown.add_vert((x, y, z_c0)) for x, y in v_b]
    for a, b, c in t_b:
        crown.add_tri(ib[a], ib[c], ib[b])
    # Top face at z_c1 (outer_roof_hi minus led_win_hole)
    v_t, t_t = triangulate_2d(outer_roof_hi, [led_win_hole])
    it = [crown.add_vert((x, y, z_c1)) for x, y in v_t]
    for a, b, c in t_t:
        crown.add_tri(it[a], it[b], it[c])
    # Outer beveled side wall (outer_roof_lo -> outer_roof_hi, same vertex count!)
    assert len(outer_roof_lo) == len(outer_roof_hi)
    n_r = len(outer_roof_lo)
    for i in range(n_r):
        inext = (i + 1) % n_r
        p0, p1 = outer_roof_lo[i], outer_roof_lo[inext]
        q0, q1 = outer_roof_hi[i], outer_roof_hi[inext]
        crown.add_quad_pts((p0[0], p0[1], z_c0), (p1[0], p1[1], z_c0), (q1[0], q1[1], z_c1), (q0[0], q0[1], z_c1))
    # Inner LED hole vertical cylinder wall (CW -> inward toward hole)
    hole_cw = ensure_cw(led_win_hole)
    nh = len(hole_cw)
    for i in range(nh):
        x0, y0 = hole_cw[i]
        x1, y1 = hole_cw[(i + 1) % nh]
        crown.add_quad_pts((x0, y0, z_c0), (x1, y1, z_c0), (x1, y1, z_c1), (x0, y0, z_c1))
    m.merge(crown)

    # --- Internal FPC Antenna Locating Rib (wrist edge of the antenna, Z = 11.7..12.7) ---
    m.merge(box(ANT_X0 + 1.0, ANT_Y0 - 0.8, 11.7, ANT_X1 - 1.0, ANT_Y0 - 0.1, Z_CEIL + 0.05, name="ant_rib"))

    # --- LED light shroud: tube from the ceiling down to 0.4 mm above the LED (keeps light out of the case) ---
    shroud_bot = Z_PCB + P["LED_H"] + 0.4
    m.merge(extrude_poly(circle_pts(LED_CX, LED_CY, 4.7, 28), shroud_bot, Z_CEIL + 0.05,
                         holes=[circle_pts(LED_CX, LED_CY, 3.9, 28)], name="led_shroud", color="#334155"))

    # --- Internal PCB Hold-Down Standoffs (gently retain XIAO & DRV2605L), kept off the antenna ---
    m.merge(cylinder(XIAO_X0 + 2.0, -12.0, Z_PCB + P["XIAO_H"] + 0.1, Z_CEIL + 0.05, 1.5, 16, name="xiao_hold"))
    m.merge(cylinder(DRV_X0 + 1.1, 6.0, Z_PCB + P["DRV_H"] + 0.1, Z_CEIL + 0.05, 0.9, 16, name="drv_hold"))

    # --- 4 Exterior M2 Clearance Lugs (Z = Z_SPLIT 7.7 to 13.0, flush counterbore from top!) ---
    for i, (lx, ly) in enumerate(LUG_CENTERS):
        lug_outer = circle_pts(lx, ly, LUG_R, 28)
        clr_hole = circle_pts(lx, ly, P["M2_CLEAR_D"] / 2.0, 20)
        cb_hole = circle_pts(lx, ly, P["M2_HEAD_D"] / 2.0, 20)
        # Lower flange with Ø2.3 clearance hole (Z = 7.7..11.25)
        m.merge(extrude_poly(lug_outer, Z_SPLIT, 11.25, holes=[clr_hole], name=f"lug_top_a_{i}", color="#334155"))
        # Upper counterbore wall (Z = 11.2..13.0) with uniform 1.0 mm rim around M2 head
        m.merge(extrude_poly(lug_outer, 11.2, 13.0, holes=[cb_hole], name=f"lug_top_b_{i}", color="#334155"))

    return m


# ============================================================== Part 4-6: Index Finger Button Pod
R_FINGER_SADDLE = P["IDX_W"] / 2.0 + P["GLOVE_T"]  # 9.5 + 1.2 = 10.7 mm
SW_FLOOR = 1.5                      # switch seat floor (w)
STEM_TOP = SW_FLOOR + P["SW_H"]     # 6.5: tip of a 6x6x5 tactile switch stem
CAP_UNDER = STEM_TOP - 0.75         # 5.75: cap underside, 0.5 mm above the 5.25 shelf
RIM_TOP = P["POD_P"] + P["RIM"]     # 9.3: bezel guard rim top
CAP_EDGE = RIM_TOP + 0.7            # 10.0: cap cylinder top, 0.7 mm proud of the rim
CAP_TOP = CAP_EDGE + 0.65           # 10.65: dome top (ridge +0.3 above)


def _finger_saddle_drop(v: float) -> float:
    """Concave cylindrical drop (<= 0) around index finger + glove (R = 10.7 mm)."""
    r = R_FINGER_SADDLE
    vc = max(-r * 0.92, min(r * 0.92, v))
    return math.sqrt(r * r - vc * vc) - r


def build_button_pod_base() -> Mesh:
    """Index-finger 3rd phalanx (proximal phalanx, thumb-side) button pod housing.
    Local coords:
      X (u): along finger (+X fingertip, -X wrist), POD_L = 16.0 mm
      Y (v): around finger (+Y dorsal, -Y palmar), POD_H = 12.0 mm + curved sewing wings to ±9.2 mm
      Z (w): press axis outward from finger surface (R = 10.7 mm concave saddle underneath)
    Features:
      - Concave R = 10.7 mm finger-hugging saddle with 6 stitch/cord holes
      - 13.2 x 9.2 mm wire bay under the switch (room for bent leads, solder joints and the cable loop)
      - Shelf with a 6.5 x 6.5 locating hole + lead notches: the wired switch drops in from the top
      - Wrist-facing (-X) 3.0 mm cable exit channel
      - Anti-rotation retention-tab chamber for captive button cap
      - Alignment step on top for C_06_button_pod_bezel
    """
    m = Mesh("L_04_button_pod_base", "#9A5300")

    # 1. Curved finger-hugging saddle wing (u ∈ [-8.5, +8.5], v ∈ [-9.2, +9.2], thickness 1.4 mm)
    wing_outer = rounded_rect_pts(17.0, 18.4, 3.2, 0.0, 0.0, 6)
    pod_outer = rounded_rect_pts(P["POD_L"], P["POD_H"], 2.8, 0.0, 0.0, 8)

    stitch_holes: list[list[Vec2]] = []
    for vy in (-7.6, +7.6):
        # Center stitch hole + two elongated cord/stitch slots for sewing OR elastic strap
        stitch_holes.append(circle_pts(0.0, vy, 0.85, 14))
        stitch_holes.append(pill_pts(-4.8, vy, 3.2, 1.6, vertical=False, segs=6))
        stitch_holes.append(pill_pts(+4.8, vy, 3.2, 1.6, vertical=False, segs=6))

    z_bot = lambda u, v: _finger_saddle_drop(v)
    z_wing_top = lambda u, v: _finger_saddle_drop(v) + 1.4
    z_floor = lambda u, v: 1.5  # Flat switch-seat floor (1.5 mm at v=0, thicker at curved sides)

    # Single watertight curved saddle + solid pod base up to w = 1.5 mm!
    saddle_regions = [
        {
            "outer": wing_outer,
            "holes": [pod_outer, *stitch_holes],
            "through_holes": list(range(1, 1 + len(stitch_holes))),
            "z_bot": z_bot,
            "z_top": z_wing_top,
            "is_outermost": True,
            "step_walls": [(pod_outer, z_wing_top, z_floor, False)],
        },
        {
            "outer": pod_outer,
            "holes": [],
            "through_holes": [],
            "z_bot": z_bot,
            "z_top": z_floor,
            "is_outermost": False,
            "step_walls": [],
        },
    ]
    m.merge(build_concentric_stepped_solid(saddle_regions, "pod_saddle", "#9A5300", max_edge=1.6))

    # 2. Switch pocket wall (w = 1.45 to 4.1): 6.3x6.3 square pocket + side lead notches + wrist (-X) cable tunnel!
    # Build the cavity polygon with open wrist channel (-X exit):
    # Outer pod_outer minus switch pocket -> because the cable tunnel breaks through the -X outer wall,
    # construct the C-shaped cross-section (pod_outer with the -X channel cut right into the boundary!).
    # Wait: let's build the exact C-shaped 2D polygon for w = 1.45..4.0!
    c_poly: list[Vec2] = []
    # Outer pod outline (16 x 12, r 2.8) open on the wrist (-X) side, then the wire bay (outline offset by
    # 1.4 mm -> 13.2 x 9.2, r 1.4) traced back the other way, so the bay and the exit channel are one opening.
    hx, hy, r = P["POD_L"] / 2.0, P["POD_H"] / 2.0, 2.8  # 8.0, 6.0, 2.8
    ch_hy = 1.5  # 3.0 mm wide cable exit channel on -X (wrist) wall (cable Ø1.8)
    wall = 1.4
    bx, by, br = hx - wall, hy - wall, r - wall          # 6.6, 4.6, 1.4

    def arc(ox, oy, rad, a0, a1, n=8):
        return [(ox + rad * math.cos(a0 + (a1 - a0) * i / n), oy + rad * math.sin(a0 + (a1 - a0) * i / n))
                for i in range(n + 1)]

    c_poly.append((-hx, -ch_hy))
    c_poly.extend(arc(-hx + r, -hy + r, r, math.pi, 1.5 * math.pi, 6))
    c_poly.extend(arc(+hx - r, -hy + r, r, -math.pi / 2, 0.0, 6))
    c_poly.extend(arc(+hx - r, +hy - r, r, 0.0, math.pi / 2, 6))
    c_poly.extend(arc(-hx + r, +hy - r, r, math.pi / 2, math.pi, 6))
    c_poly.append((-hx, +ch_hy))
    # Wire bay, clockwise from the channel's +v edge
    c_poly.append((-bx, +ch_hy))
    c_poly.extend(arc(-bx + br, +by - br, br, math.pi, math.pi / 2, 4))
    c_poly.extend(arc(+bx - br, +by - br, br, math.pi / 2, 0.0, 4))
    c_poly.extend(arc(+bx - br, -by + br, br, 0.0, -math.pi / 2, 4))
    c_poly.extend(arc(-bx + br, -by + br, br, -math.pi / 2, -math.pi, 4))
    c_poly.append((-bx, -ch_hy))
    sw_h = 3.25  # 6.5 mm locating hole for the 6.0 mm switch body
    # Deduplicate near-identical consecutive points
    clean_c: list[Vec2] = []
    for p in c_poly:
        if not clean_c or math.hypot(p[0] - clean_c[-1][0], p[1] - clean_c[-1][1]) > 1e-5:
            clean_c.append(p)
    m.merge(extrude_poly(clean_c, 1.45, 4.05, name="pod_sw_layer", color="#9A5300"))

    # 3. Upper switch-top / cap-tab chamber (w = 4.0 to 7.2): closes over the cable tunnel!
    # Inside hole = Ø9.8 circle unioned with ±u retention tab slots (u ∈ [-6.2, +6.2], v ∈ [-2.2, +2.2])!
    # Build exact smooth pill/keyhole cavity polygon (CCW -> passed as hole):
    r_ch = 4.85  # Ø9.7 mm bore (leaves 1.15 mm walls on Y = ±6.0)
    tab_x = 6.2
    tab_y = 2.25
    a_t = math.asin(tab_y / r_ch)  # ~27.6 deg
    chamber_hole: list[Vec2] = []
    # Right (+X) tab
    chamber_hole.append((tab_x, -tab_y))
    chamber_hole.append((tab_x, +tab_y))
    # Top arc (+a_t to pi - a_t)
    for k in range(13):
        a = a_t + (math.pi - 2 * a_t) * k / 12
        chamber_hole.append((r_ch * math.cos(a), r_ch * math.sin(a)))
    # Left (-X) tab
    chamber_hole.append((-tab_x, +tab_y))
    chamber_hole.append((-tab_x, -tab_y))
    # Bottom arc (pi + a_t to 2*pi - a_t)
    for k in range(13):
        a = math.pi + a_t + (math.pi - 2 * a_t) * k / 12
        chamber_hole.append((r_ch * math.cos(a), r_ch * math.sin(a)))

    # Switch-shoulder shelf (w = 4.0 to 5.25): roofs the wire bay, 6.5 mm locating hole + lead notches
    nu, nv0, nv1 = 4.6, 1.45, 3.05  # lead notches: legs (+wire) pass through at v = +-2.25
    sw_hole = [(-sw_h, -sw_h), (sw_h, -sw_h), (sw_h, -nv1), (nu, -nv1), (nu, -nv0), (sw_h, -nv0),
               (sw_h, nv0), (nu, nv0), (nu, nv1), (sw_h, nv1), (sw_h, sw_h), (-sw_h, sw_h),
               (-sw_h, nv1), (-nu, nv1), (-nu, nv0), (-sw_h, nv0), (-sw_h, -nv0), (-nu, -nv0),
               (-nu, -nv1), (-sw_h, -nv1)]
    m.merge(extrude_poly(pod_outer, 4.0, 5.25, holes=[sw_hole], name="pod_sw_shelf", color="#9A5300"))
    # Cap-tab chamber (w = 5.2 to 7.2): holds the anti-rotation cap tabs!
    m.merge(extrude_poly(pod_outer, 5.2, 7.2, holes=[chamber_hole], name="pod_cap_chamber", color="#9A5300"))
    return m


def build_button_cap() -> Mesh:
    """Ergonomic Ø9.0 mm tactile button cap with captive ±X anti-rotation tabs,
    internal Ø3.7 mm tactile switch stem socket, and domed tactile locator bar.
    Local coords match pod base (w = 5.75..10.95 mm); stands proud of the bezel rim (RIM_TOP = 9.3)."""
    m = Mesh("C_05_button_cap", "#F2A31B")
    r_cap = P["CAP_D"] / 2.0  # 4.5 mm

    # 1. Revolved cap body with internal Ø3.7 mm switch stem socket & gentle ergonomic dome!
    # Profile in (r, z): outer starts at w=5.3 up to 9.0, smooth dome to w=9.5 at r=0;
    # underside has Ø3.7 mm (r=1.85) x 1.5 mm deep socket (w=5.3 to 6.8).
    # The cap rests on the stem tip (SW_FLOOR + SW_H = 6.5) and floats 0.5 mm above the shelf (w = 5.25),
    # leaving room for the ~0.25 mm switch travel.
    profile: list[tuple[float, float]] = [
        (1.85, CAP_UNDER),
        (r_cap, CAP_UNDER),
        (r_cap, CAP_EDGE),
        (r_cap - 0.35, CAP_EDGE + 0.35),
        (r_cap - 1.2, CAP_TOP - 0.1),
        (0.0, CAP_TOP),
        (0.0, STEM_TOP),
        (1.85, STEM_TOP),
    ]
    m.merge(revolve_profile(profile, segs=40, name="cap_body", color="#F2A31B"))

    # 2. Captive ±X anti-rotation retention flange (u ∈ [-5.85, +5.85], v ∈ [-1.95, +1.95], w = 5.35..6.45)
    # Subtract inner socket? Socket is r=1.85, so build two separate clean ears outside r=3.5!
    m.merge(extrude_poly(rounded_rect_pts(2.4, 3.8, 0.6, +4.65, 0.0, 5), CAP_UNDER + 0.05, 7.1, name="cap_tab_p", color="#F2A31B"))
    m.merge(extrude_poly(rounded_rect_pts(2.4, 3.8, 0.6, -4.65, 0.0, 5), CAP_UNDER + 0.05, 7.1, name="cap_tab_n", color="#F2A31B"))

    # 3. Subtle tactile locator ridge on top of cap (blind touch recognition while riding!)
    m.merge(extrude_poly(pill_pts(0.0, 0.0, 5.0, 1.1, vertical=False, segs=6), CAP_TOP - 0.2, CAP_TOP + 0.3, name="cap_ridge", color="#F2A31B"))
    return m


def build_button_pod_bezel() -> Mesh:
    """Retaining bezel with a low 0.8 mm guard rim; the cap stands 0.7 mm proud of it so it reads as a button.
    Local coords: w = 7.2 to 9.3 mm (main body to POD_P = 8.5 mm, guard rim to RIM_TOP = 9.3 mm)."""
    m = Mesh("C_06_button_pod_bezel", "#7A4200")
    pod_outer = rounded_rect_pts(P["POD_L"], P["POD_H"], 2.8, 0.0, 0.0, 8)
    cap_bore = circle_pts(0.0, 0.0, (P["CAP_D"] + 0.6) / 2.0, 36)  # Ø9.6 mm bore

    # 1. Alignment step tongue that drops 0.5 mm into pod chamber along ±Y to align bezel
    # (Clean collar: w = 7.2 to 8.5 = POD_P)
    m.merge(extrude_poly(pod_outer, 7.2, P["POD_P"] + 0.05, holes=[cap_bore], name="bezel_main", color="#7A4200"))

    # 2. Chamfered guard rim (w = 8.5 to 9.3); the cap edge is at 10.0 and its dome at 10.65
    # Outer tapers slightly inward by 0.6 mm for thumb comfort; inner opening flares gently outward
    rim_lo_out = rounded_rect_pts(P["POD_L"], P["POD_H"], 2.8, 0.0, 0.0, 8)
    rim_hi_out = rounded_rect_pts(P["POD_L"] - 1.2, P["POD_H"] - 1.0, 2.4, 0.0, 0.0, 8)
    rim_lo_in = ensure_cw(circle_pts(0.0, 0.0, 4.8, 36))
    rim_hi_in = ensure_cw(circle_pts(0.0, 0.0, 5.15, 36))
    z0, z1 = P["POD_P"], RIM_TOP  # 8.5 to 9.3 mm

    rim = Mesh("bezel_guard_rim", "#7A4200")
    vb, tb = triangulate_2d(rim_lo_out, [rim_lo_in])
    ib = [rim.add_vert((x, y, z0)) for x, y in vb]
    for a, b, c in tb:
        rim.add_tri(ib[a], ib[c], ib[b])
    vt, tt = triangulate_2d(rim_hi_out, [rim_hi_in])
    it = [rim.add_vert((x, y, z1)) for x, y in vt]
    for a, b, c in tt:
        rim.add_tri(it[a], it[b], it[c])
    assert len(rim_lo_out) == len(rim_hi_out)
    for i in range(len(rim_lo_out)):
        inext = (i + 1) % len(rim_lo_out)
        p0, p1 = rim_lo_out[i], rim_lo_out[inext]
        q0, q1 = rim_hi_out[i], rim_hi_out[inext]
        rim.add_quad_pts((p0[0], p0[1], z0), (p1[0], p1[1], z0), (q1[0], q1[1], z1), (q0[0], q0[1], z1))
    for i in range(len(rim_lo_in)):
        inext = (i + 1) % len(rim_lo_in)
        p0, p1 = rim_lo_in[i], rim_lo_in[inext]
        q0, q1 = rim_hi_in[i], rim_hi_in[inext]
        rim.add_quad_pts((p0[0], p0[1], z0), (p1[0], p1[1], z0), (q1[0], q1[1], z1), (q0[0], q0[1], z1))
    m.merge(rim)
    return m


# ============================================================== Part 7-9: Diffuser, Grommet, Clip
def build_led_diffuser() -> Mesh:
    """Translucent LED diffuser cap: hollow, 0.6 mm walls, so light only crosses ~0.6 mm of plastic.
    Ø7.5 x 0.6 flange seats in the Ø7.8 counterbore; Ø5.9 shaft through the Ø6.2 window; 0.3 mm dome."""
    profile = [
        (2.35, 0.0),    # hollow inside: Ø4.7 air column straight up from the LED
        (3.75, 0.0),    # flange Ø7.5
        (3.75, 0.60),
        (2.95, 0.60),   # shaft Ø5.9
        (2.95, 1.85),   # flush with the roof
        (2.70, 2.00),
        (1.60, 2.10),
        (0.0, 2.15),    # dome top, 0.3 mm above the roof
        (0.0, 1.55),    # inner roof: 0.6 mm thick at the centre
        (2.35, 1.55),
    ]
    return revolve_profile(profile, segs=40, name="C_07_led_diffuser", color="#FDE68A")


def build_cable_grommet() -> Mesh:
    """TPU 95A strain-relief cable grommet for Ø1.8 mm button cable exit on thumb wall."""
    r_in = 0.98  # Ø1.96 mm bore for Ø1.8 mm 2-core silicone wire
    profile = [
        (r_in, 0.0),
        (3.0, 0.0),     # Internal anchor flange (inside housing)
        (3.0, 1.2),
        (2.05, 1.2),    # Wall-locking waist (Ø4.1 mm, locks into 4.4 mm split U-slot)
        (2.05, 3.0),
        (2.8, 3.0),     # External collar
        (2.8, 4.2),
        (1.8, 10.5),    # Tapered strain-relief flex boot
        (r_in, 10.5),
    ]
    return revolve_profile(profile, segs=32, name="C_08_cable_grommet", color="#E8711A")


def build_knuckle_cable_clip() -> Mesh:
    """Low-profile sew-on TPU/PLA cable guide clip for the knuckle S-loop service wire."""
    m = Mesh("C_09_knuckle_cable_clip", "#E8711A")
    base = rounded_rect_pts(14.0, 8.0, 2.5, 0.0, 0.0, 6)
    h1 = circle_pts(-4.8, 0.0, 0.85, 14)
    h2 = circle_pts(+4.8, 0.0, 0.85, 14)
    m.merge(extrude_poly(base, 0.0, 1.2, holes=[h1, h2], name="clip_base", color="#E8711A"))

    # Central snap-in C-channel saddle (X ∈ [-2.6, +2.6], Y ∈ [-3.0, +3.0], cable runs along Y!)
    # Cross-section in (X, Z) extruded along Y! Build directly as X-Y extruded C-arms:
    # Left & right curved retention jaws along Y ∈ [-3.0, +3.0] with 1.5 mm top entry gap & Ø2.0 mm bore!
    jaw_l = [(-2.4, 1.15), (-0.8, 1.15), (-0.95, 1.8), (-1.1, 2.5), (-0.75, 3.45), (-1.75, 3.65), (-2.4, 2.8)]
    jaw_r = [(-x, z) for x, z in reversed(jaw_l)]
    for jname, jpts in (("jaw_l", jaw_l), ("jaw_r", jaw_r)):
        # Extrude along Y from -3.2 to +3.2 (build in XY then rotate_x(90))
        jm = extrude_poly(jpts, -3.2, +3.2, name=jname, color="#E8711A")
        # Map (x, z_2d, y_extrude) -> (x, y_extrude, z_2d)
        jm = jm.transform(lambda p: (p[0], p[2], p[1]), flip_winding=True)
        m.merge(jm)
    return m


# ============================================================== Reference Hand & Dummy Electronics
def build_dummy_electronics() -> list[Mesh]:
    """Color-coded dummy internal electronics inside Left Hand housing (Z=0 at bottom shell underside)."""
    elems: list[Mesh] = []
    # Battery 503035 (35 x 30 x 5.0 mm)
    elems.append(box(BAT_X0, BAT_Y0, Z_FLOOR + 0.1, BAT_X1, BAT_Y1, Z_FLOOR + 0.1 + P["BAT_T"],
                     name="ELEC_LiPo_503035", color="#2E7D5B"))
    # Coin LRA (Ø10 x 3.6 mm)
    elems.append(cylinder(LRA_CX, LRA_CY, Z_FLOOR + 0.1, Z_FLOOR + 0.1 + P["LRA_T"], P["LRA_D"] / 2.0, 28,
                          name="ELEC_LRA_Motor", color="#7C3AED"))
    # XIAO ESP32C3 (17.8 x 21.0 x 3.5 mm) + USB-C shell
    elems.append(box(XIAO_X0, XIAO_Y0, Z_PCB, XIAO_X1, XIAO_Y1, Z_PCB + 1.6,
                     name="ELEC_XIAO_PCB", color="#1F4E8C"))
    elems.append(box(USB_CX - 4.5, XIAO_Y0 - 1.2, Z_PCB + 0.4, USB_CX + 4.5, XIAO_Y0 + 6.5, Z_PCB + 3.5,
                     name="ELEC_XIAO_USBC", color="#94A3B8"))
    # DRV2605L (17.8 x 20.3 x 2.5 mm, rotated 90 deg)
    elems.append(box(DRV_X0, DRV_Y0, Z_PCB, DRV_X1, DRV_Y1, Z_PCB + P["DRV_H"],
                     name="ELEC_DRV2605L", color="#2563EB"))
    # Round WS2812B breakout (Ø10 board + 5050 LED, total LED_H)
    elems.append(cylinder(LED_CX, LED_CY, Z_PCB, Z_PCB + 1.2, P["LED_D"] / 2.0, 32,
                          name="ELEC_WS2812B", color="#1B1E22"))
    elems.append(box(LED_CX - 2.5, LED_CY - 2.5, Z_PCB + 1.2, LED_CX + 2.5, LED_CY + 2.5, Z_PCB + P["LED_H"],
                     name="ELEC_WS2812B_5050", color="#F5F1E6"))
    # Main power slide switch SS12D00G4 (body + lever through the wrist wall)
    elems.append(box(SWITCH_X - SLIDE_L / 2.0, -HY, Z_FLOOR, SWITCH_X + SLIDE_L / 2.0, -HY + SLIDE_D,
                     Z_FLOOR + SLIDE_H, name="ELEC_SlideSwitch", color="#475569"))
    elems.append(box(SWITCH_X - SLIDE_LEVER_W / 2.0 - SLIDE_TRAVEL / 2.0, -HY - P["WALL"] - 2.2,
                     SWITCH_LEVER_Z - SLIDE_LEVER_T / 2.0, SWITCH_X + SLIDE_LEVER_W / 2.0 - SLIDE_TRAVEL / 2.0, -HY,
                     SWITCH_LEVER_Z + SLIDE_LEVER_T / 2.0, name="ELEC_SlideSwitch_lever", color="#E2E8F0"))
    # External FPC Antenna (40 x 20 x 0.2 mm + tape, stuck to the ceiling)
    elems.append(box(ANT_X0, ANT_Y0, Z_CEIL - 0.4, ANT_X1, ANT_Y1, Z_CEIL - 0.1,
                     name="ELEC_FPC_Antenna", color="#B45309"))
    return elems


def build_reference_hand_left() -> Mesh:
    """Ergonomic 3D anatomical reference of a gloved Left Hand (for assembly fit preview).
    Origin aligns with Main Housing center on the dorsum:
      - Knuckle line is at Y_knuckle = +(OUT_L/2 + HOUSING_TO_KNUCKLE) = +30.3 mm
      - Wrist line is at Y_wrist = Y_knuckle - DORSUM_L = -59.7 mm
      - Dorsum apex at X=0 sits at Z = -P['PAD_T'] = -1.5 mm (curved R80 laterally!)
    """
    m = Mesh("REF_Gloved_Left_Hand", "#D6C5B3")
    y_knuckle = P["OUT_L"] / 2.0 + P["HOUSING_TO_KNUCKLE"]  # +30.3
    y_wrist = y_knuckle - P["DORSUM_L"]                     # -59.7
    palm_t = 24.0  # Hand + glove thickness

    # Palm body (rounded trapezoid tapering from HAND_W=84 at knuckles to WRIST_W=66 at wrist)
    hw, ww = P["HAND_W"] / 2.0, P["WRIST_W"] / 2.0
    palm_2d = [
        (-ww, y_wrist - 18.0),
        (+ww, y_wrist - 18.0),
        (+hw, y_knuckle - 40.0),
        (+hw, y_knuckle + 2.0),
        (-hw, y_knuckle + 2.0),
        (-hw, y_knuckle - 42.0),
    ]
    z_top_hand = lambda x, y: -P["PAD_T"] + _r80_drop(x)
    z_bot_hand = lambda x, y: -P["PAD_T"] - palm_t + _r80_drop(x) * 0.4
    m.merge(extrude_poly(palm_2d, -palm_t, 0.0, name="palm", color="#D6C5B3",
                         z_bot_fn=z_bot_hand, z_top_fn=z_top_hand, max_edge=4.0))

    # 4 Fingers (cylinders extending along +Y from knuckle line)
    # Matching make_layout.py FINGERS: (name, x, w, len, knuckle_y_offset)
    fingers = [
        ("pinky", -28.0, 15.0 + 2.0, 77.0, -8.0),
        ("ring", -9.0, 17.0 + 2.0, 98.0, -2.0),
        ("middle", +11.0, 19.0 + 2.0, 104.0, 0.0),
        ("index", +31.5, P["IDX_W"] + 2.0 * P["GLOVE_T"], 93.0, -2.0),
    ]
    for fname, fx, fw, flen, fy_off in fingers:
        r = fw / 2.0
        y0 = y_knuckle + fy_off - 4.0
        y1 = y_knuckle + fy_off + flen
        zc = z_top_hand(fx, y_knuckle) - r
        # Cylinder along Y (build along Z then rotate_x(-90))
        fc = cylinder(0.0, 0.0, 0.0, y1 - y0, r, segs=24, name=fname, color="#D6C5B3")
        fc = fc.rotate_x(-90.0).translate(fx, y0, zc)
        m.merge(fc)

    # Thumb (extending smoothly from radial palm base, angled ~36 deg forward and slightly palmar)
    thumb = cylinder(0.0, 0.0, 0.0, 74.0, 11.5, segs=22, name="thumb", color="#D6C5B3")
    thumb = thumb.rotate_x(-90.0).rotate_z(-36.0).rotate_y(14.0).translate(+hw - 16.0, y_wrist + 12.0, -13.0)
    m.merge(thumb)
    return m


def place_button_pod_on_left_hand(pod_mesh: Mesh) -> Mesh:
    """Transform a button pod mesh from local (u, v, w) into global Left Hand assembly coords."""
    y_knuckle = P["OUT_L"] / 2.0 + P["HOUSING_TO_KNUCKLE"]  # +30.3
    idx_x = 31.5
    idx_y0 = y_knuckle - 2.0
    idx_r = P["IDX_W"] / 2.0 + P["GLOVE_T"]  # 10.7 mm
    idx_zc = -P["PAD_T"] + _r80_drop(idx_x) - idx_r

    # Local (u=finger+Y, v=dorsal+Z, w=outward+X tilted 25 deg toward palm -Z):
    # Global basis:
    #   e_u = (0, 1, 0)
    #   e_w = (cos(25°), 0, -sin(25°))
    #   e_v = e_w x e_u? Check right-handedness: e_u x e_v = e_w -> e_v = (sin(25°), 0, cos(25°))!
    #   Verify det([e_u, e_v, e_w]):
    #     e_u = (0, 1, 0), e_v = (s, 0, c), e_w = (c, 0, -s)
    #     e_u x e_v = (c, 0, -s) = e_w! Right-handed (det = +1)!
    tilt = math.radians(P["POD_TILT"])
    c, s = math.cos(tilt), math.sin(tilt)
    pod_y = idx_y0 + P["POD_POS"]  # 20 mm distal of knuckle line (3rd/proximal phalanx!)
    # Surface origin on finger cylinder at angle -tilt from +X:
    ox = idx_x + idx_r * c
    oy = pod_y
    oz = idx_zc - idx_r * s

    def xform(p: Vec3) -> Vec3:
        u, v, w = p
        gx = ox + s * v + c * w
        gy = oy + u
        gz = oz + c * v - s * w
        return (gx, gy, gz)

    return pod_mesh.transform(xform, flip_winding=False)


def build_routed_cable_left() -> Mesh:
    """3D swept Ø1.8 mm button cable from thumb-side housing grommet across knuckle S-loop into button pod."""
    y_knuckle = P["OUT_L"] / 2.0 + P["HOUSING_TO_KNUCKLE"]
    idx_x = 31.5
    idx_y0 = y_knuckle - 2.0
    idx_r = P["IDX_W"] / 2.0 + P["GLOVE_T"]
    idx_zc = -P["PAD_T"] + _r80_drop(idx_x) - idx_r
    tilt = math.radians(P["POD_TILT"])
    c, s = math.cos(tilt), math.sin(tilt)

    # Start at housing grommet exit (X = +25.3 + 7.5, Y = +10.0, Z = Z_SPLIT = 7.7)
    # End at button pod wrist cable channel (u = -8.0, v = 0.0, w = 2.6)
    pod_y = idx_y0 + P["POD_POS"]
    ox = idx_x + idx_r * c
    oz = idx_zc - idx_r * s
    end_pt = (ox + c * 2.6, pod_y - 8.0, oz - s * 2.6)

    pts: list[Vec3] = [
        (+P["OUT_W"] / 2.0 + 1.0, CABLE_Y, Z_SPLIT),
        (+P["OUT_W"] / 2.0 + 9.0, CABLE_Y + 2.0, Z_SPLIT - 1.5),
        (+36.5, CABLE_Y + 8.0, -3.0),
        # Knuckle S-loop service length (~15 mm flex margin)
        (+41.8, y_knuckle - 6.0, -6.5),
        (+43.8, y_knuckle - 1.0, -8.5),
        (+40.5, y_knuckle + 3.0, -9.8),
        (+43.5, y_knuckle + 7.0, -11.5),
        (end_pt[0] + 0.5, end_pt[1] - 3.5, end_pt[2] + 0.5),
        end_pt,
    ]
    return swept_tube(pts, P["CABLE_D"] / 2.0, segs=12, name="REF_Button_Cable", color="#E8711A")


# ============================================================== Print-Bed Orientation & Export
def orient_for_print(parts: dict[str, Mesh]) -> dict[str, Mesh]:
    """Orient every individual STL flat on Z=0 for optimal, minimal/zero-support 3D printing."""
    out: dict[str, Mesh] = {}
    for k, m in parts.items():
        if "housing_top" in k:
            # Print upside-down (smooth roof flat on print bed -> ZERO supports!)
            pm = m.rotate_x(180.0).drop_to_z0()
        elif "button_pod_base" in k:
            # Stand upright on fingertip flat end (+X -> -Z) so concave R10.7 finger saddle prints vertically with ZERO supports!
            pm = m.rotate_y(90.0).drop_to_z0()
        elif "button_cap" in k:
            # Print flat base down (w=5.3 -> Z=0)
            pm = m.drop_to_z0()
        elif "button_pod_bezel" in k:
            # Print flat mating face down (w=7.2 -> Z=0) -> ZERO supports!
            pm = m.drop_to_z0()
        elif "led_diffuser" in k:
            # Print flange down -> ZERO supports!
            pm = m.drop_to_z0()
        elif "cable_grommet" in k:
            # Print flange down -> ZERO supports!
            pm = m.drop_to_z0()
        else:
            pm = m.drop_to_z0()
        pm.name = k
        out[k] = pm
    return out


def arrange_plate(meshes: Sequence[Mesh], gap: float = 10.0, max_row_w: float = 190.0) -> list[Mesh]:
    """Pack printable parts neatly on a virtual 3D printer build plate (Z=0)."""
    placed: list[Mesh] = []
    cur_x, cur_y, row_h = 0.0, 0.0, 0.0
    for m in meshes:
        lo, hi = m.bounds()
        sx, sy = hi[0] - lo[0], hi[1] - lo[1]
        if cur_x > 0 and cur_x + sx > max_row_w:
            cur_x = 0.0
            cur_y += row_h + gap
            row_h = 0.0
        placed.append(m.translate(cur_x - lo[0], cur_y - lo[1], -lo[2]))
        cur_x += sx + gap
        row_h = max(row_h, sy)
    return placed


def main() -> None:
    STL_PRINT_DIR.mkdir(parents=True, exist_ok=True)
    STL_DISPLAY_DIR.mkdir(parents=True, exist_ok=True)
    THREEMF_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Build all Left Hand master + Common parts (in assembly coordinates)
    l_tpu_curved = build_tpu_base_pad(curved=True)
    l_tpu_flat = build_tpu_base_pad(curved=False)
    l_bottom = build_housing_bottom()
    l_top = build_housing_top()
    l_pod_base = build_button_pod_base()
    c_cap = build_button_cap()
    c_bezel = build_button_pod_bezel()
    c_diffuser = build_led_diffuser()
    c_grommet = build_cable_grommet()
    c_clip = build_knuckle_cable_clip()

    # 2. Mirror Left Hand -> Right Hand (exact YZ mirror across X=0)
    r_tpu_curved = l_tpu_curved.mirror_x("R_01_tpu_base_pad")
    r_tpu_flat = l_tpu_flat.mirror_x("R_01b_tpu_base_pad_flat")
    r_bottom = l_bottom.mirror_x("R_02_housing_bottom")
    r_top = l_top.mirror_x("R_03_housing_top")
    r_pod_base = l_pod_base.mirror_x("R_04_button_pod_base")
    # Note: l_pod_base is symmetric across v=0, and mirroring along u swaps wrist/tip,
    # so for Right Hand, mirror across v=0 (identical geometry!) -> keep exact cable exit toward wrist (-u)!
    r_pod_base = l_pod_base.copy("R_04_button_pod_base")

    raw_parts = {
        "L_01_tpu_base_pad": l_tpu_curved,
        "L_01b_tpu_base_pad_flat": l_tpu_flat,
        "L_02_housing_bottom": l_bottom,
        "L_03_housing_top": l_top,
        "L_04_button_pod_base": l_pod_base,
        "R_01_tpu_base_pad": r_tpu_curved,
        "R_01b_tpu_base_pad_flat": r_tpu_flat,
        "R_02_housing_bottom": r_bottom,
        "R_03_housing_top": r_top,
        "R_04_button_pod_base": r_pod_base,
        "C_05_button_cap": c_cap,
        "C_06_button_pod_bezel": c_bezel,
        "C_07_led_diffuser": c_diffuser,
        "C_08_cable_grommet": c_grommet,
        "C_09_knuckle_cable_clip": c_clip,
    }

    printable = orient_for_print(raw_parts)

    # 3. Verify & export every individual printable STL
    reports = []
    all_ok = True
    for name, mesh in printable.items():
        rep = mesh.verify()
        reports.append(rep)
        status = "OK" if rep["watertight"] else "FAIL"
        if not rep["watertight"]:
            all_ok = False
        print(f"[{status}] {name:26s} | tris={rep['tris']:5d} | vol={rep['volume_mm3']:8.1f} mm3 | size={rep['size_mm']}")
        mesh.export_stl(STL_PRINT_DIR / f"{name}.stl")

    # 4. Build Assemblies (for visual inspection & SolidWorks/Bambu Studio reference)
    # 4a. Left Housing Assembled (with TPU pad + diffuser + grommet + electronics)
    l_tpu_asm = l_tpu_curved.translate(0.0, 0.0, -P["PAD_T"])  # Top seat at Z = 0.0
    l_diff_asm = c_diffuser.translate(LED_CX, LED_CY, Z_CEIL)
    l_grom_asm = c_grommet.rotate_y(90.0).translate(P["OUT_W"] / 2.0 - 3.0, CABLE_Y, Z_SPLIT)
    elecs = build_dummy_electronics()

    housing_asm_parts = [l_tpu_asm, l_bottom, l_top, l_diff_asm, l_grom_asm, *elecs]
    housing_merged = Mesh("L_housing_assembled", "#334155")
    for p in housing_asm_parts:
        housing_merged.merge(p)
    housing_merged.export_stl(STL_DISPLAY_DIR / "L_housing_assembled.stl")
    export_3mf(THREEMF_DIR / "glove_left_housing_assembly.3mf", housing_asm_parts)

    # 4b. Left Button Pod Assembled (on reference index finger cylinder)
    ref_finger = cylinder(0.0, 0.0, -22.0, +22.0, R_FINGER_SADDLE, segs=36,
                          name="REF_Index_Phalanx3", color="#D6C5B3").rotate_y(90.0).translate(0.0, 0.0, -R_FINGER_SADDLE)
    ref_sw = box(-3.0, -3.0, SW_FLOOR, +3.0, +3.0, SW_FLOOR + 3.5, name="ELEC_Tactile_6x6", color="#475569")
    ref_sw.merge(cylinder(0.0, 0.0, SW_FLOOR + 3.45, STEM_TOP, 1.75, 24, name="ELEC_Tactile_stem", color="#475569"))
    pod_asm_parts = [ref_finger, ref_sw, l_pod_base, c_cap, c_bezel]
    pod_merged = Mesh("L_button_pod_assembled", "#9A5300")
    for p in pod_asm_parts:
        pod_merged.merge(p)
    pod_merged.export_stl(STL_DISPLAY_DIR / "L_button_pod_assembled.stl")

    # 4c. Full Left Hand On-Glove Assembly
    ref_hand = build_reference_hand_left()
    pod_on_hand = [
        place_button_pod_on_left_hand(l_pod_base),
        place_button_pod_on_left_hand(c_cap),
        place_button_pod_on_left_hand(c_bezel),
    ]
    cable_on_hand = build_routed_cable_left()
    clip_on_hand = c_clip.rotate_z(-15.0).translate(+39.5, P["OUT_L"] / 2.0 + P["HOUSING_TO_KNUCKLE"] - 1.5, -5.5)

    full_asm_parts = [
        ref_hand, l_tpu_asm, l_bottom, l_top, l_diff_asm, l_grom_asm,
        *pod_on_hand, cable_on_hand, clip_on_hand,
    ]
    full_merged = Mesh("L_assembly_on_hand", "#334155")
    for p in full_asm_parts:
        full_merged.merge(p)
    full_merged.export_stl(STL_DISPLAY_DIR / "L_assembly_on_hand.stl")
    export_3mf(THREEMF_DIR / "glove_left_assembly_preview.3mf", full_asm_parts)

    # 4d. Both Hands On-Glove Assembly Preview (Left + Mirrored Right!)
    right_asm_parts = [p.mirror_x(p.name.replace("L_", "R_")).translate(-125.0, 0.0, 0.0) for p in full_asm_parts]
    both_asm_parts = [p.translate(+62.5, 0.0, 0.0) for p in full_asm_parts] + [
        p.translate(+62.5, 0.0, 0.0) for p in right_asm_parts
    ]
    export_3mf(THREEMF_DIR / "glove_both_hands_assembly_preview.3mf", both_asm_parts)

    # 5. Export Print-Ready Multi-Object 3MF Plates
    left_plate = arrange_plate([
        printable["L_01_tpu_base_pad"],
        printable["L_02_housing_bottom"],
        printable["L_03_housing_top"],
        printable["L_04_button_pod_base"],
        printable["C_05_button_cap"],
        printable["C_06_button_pod_bezel"],
        printable["C_07_led_diffuser"],
        printable["C_08_cable_grommet"],
        printable["C_09_knuckle_cable_clip"],
    ])
    export_3mf(THREEMF_DIR / "glove_left_print_plate.3mf", left_plate)

    both_plate = arrange_plate([
        printable["L_01_tpu_base_pad"],
        printable["L_02_housing_bottom"],
        printable["L_03_housing_top"],
        printable["L_04_button_pod_base"],
        printable["R_01_tpu_base_pad"],
        printable["R_02_housing_bottom"],
        printable["R_03_housing_top"],
        printable["R_04_button_pod_base"],
        printable["C_05_button_cap"].copy("L_05_button_cap"),
        printable["C_05_button_cap"].copy("R_05_button_cap"),
        printable["C_06_button_pod_bezel"].copy("L_06_button_pod_bezel"),
        printable["C_06_button_pod_bezel"].copy("R_06_button_pod_bezel"),
        printable["C_07_led_diffuser"].copy("L_07_led_diffuser"),
        printable["C_07_led_diffuser"].copy("R_07_led_diffuser"),
        printable["C_08_cable_grommet"].copy("L_08_cable_grommet"),
        printable["C_08_cable_grommet"].copy("R_08_cable_grommet"),
        printable["C_09_knuckle_cable_clip"].copy("L_09_knuckle_cable_clip"),
        printable["C_09_knuckle_cable_clip"].copy("R_09_knuckle_cable_clip"),
    ], max_row_w=220.0)
    export_3mf(THREEMF_DIR / "glove_both_hands_complete.3mf", both_plate)

    # Save JSON verification report
    (OUT_DIR / "mesh_report.json").write_text(json.dumps(reports, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nDone! Watertight check: {'ALL PASSED' if all_ok else 'SOME FAILED'}")
    if not all_ok:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
