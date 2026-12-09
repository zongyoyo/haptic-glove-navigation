"""Pure-Python 3D Z-Buffer Phong Software Renderer for visual CAD verification.

Renders our actual generated 3D meshes directly to crisp anti-aliased PNG images
(zero external dependencies: stdlib `math`, `struct`, `zlib` only).
"""
from __future__ import annotations

import math
import struct
import zlib
from pathlib import Path
from typing import Sequence

from build_models import (
    CABLE_Y,
    LED_CX,
    LED_CY,
    P,
    R_FINGER_SADDLE,
    Z_CEIL,
    Z_SPLIT,
    arrange_plate,
    build_button_cap,
    build_button_pod_base,
    build_button_pod_bezel,
    build_cable_grommet,
    build_dummy_electronics,
    build_housing_bottom,
    build_housing_top,
    build_knuckle_cable_clip,
    build_led_diffuser,
    build_reference_hand_left,
    build_routed_cable_left,
    build_tpu_base_pad,
    orient_for_print,
    place_button_pod_on_left_hand,
)
from cad_kernel import Mesh, Vec3, box, cylinder, v3_cross, v3_dot, v3_norm, v3_sub

OUT_DIR = Path(__file__).parent / "previews"


def hex_to_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def write_png(path: Path, width: int, height: int, rgb_bytes: bytearray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = bytearray()
    stride = width * 3
    for y in range(height):
        raw.append(0)
        raw.extend(rgb_bytes[y * stride : (y + 1) * stride])

    def chunk(ctype: bytes, data: bytes) -> bytes:
        c = ctype + data
        return struct.pack(">I", len(data)) + c + struct.pack(">I", zlib.crc32(c) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw), 6)) + chunk(b"IEND", b"")
    path.write_bytes(png)


class Canvas:
    def __init__(self, w: int, h: int, bg: tuple[int, int, int] = (247, 245, 240)):
        self.w = w
        self.h = h
        self.buf = bytearray(bytes(bg) * (w * h))

    def blit(self, sub_buf: bytearray, sw: int, sh: int, ox: int, oy: int) -> None:
        w = self.w
        for y in range(sh):
            dy = oy + y
            if dy < 0 or dy >= self.h:
                continue
            src0 = y * sw * 3
            dst0 = (dy * w + ox) * 3
            self.buf[dst0 : dst0 + sw * 3] = sub_buf[src0 : src0 + sw * 3]

    def draw_border(self, x: int, y: int, bw: int, bh: int, col: tuple[int, int, int] = (210, 205, 196)) -> None:
        w = self.w
        for ix in range(x, x + bw):
            for iy in (y, y + bh - 1):
                if 0 <= ix < self.w and 0 <= iy < self.h:
                    p = (iy * w + ix) * 3
                    self.buf[p : p + 3] = bytes(col)
        for iy in range(y, y + bh):
            for ix in (x, x + bw - 1):
                if 0 <= ix < self.w and 0 <= iy < self.h:
                    p = (iy * w + ix) * 3
                    self.buf[p : p + 3] = bytes(col)


def camera_basis(azim_deg: float, elev_deg: float) -> tuple[Vec3, Vec3, Vec3]:
    """(right, up, fwd) of the orthographic camera; fwd points toward the camera."""
    az = math.radians(azim_deg)
    el = math.radians(elev_deg)
    fwd = (math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el))
    up_world = (0.0, 0.0, 1.0) if abs(fwd[2]) < 0.99 else (0.0, 1.0, 0.0)
    right = v3_norm(v3_cross(up_world, fwd))
    up = v3_cross(fwd, right)
    return right, up, fwd


def ortho_projector(bound_meshes: Sequence[Mesh], w: int, h: int, azim_deg: float, elev_deg: float,
                    margin: float = 0.86):
    """Return project(p) -> (screen_x, screen_y), framing `bound_meshes` the same way render_ortho_view does.
    Used to place 2D labels and arrows on top of a rendered image."""
    right, up, _ = camera_basis(azim_deg, elev_deg)
    us = [x * right[0] + y * right[1] + z * right[2] for m in bound_meshes for x, y, z in m.verts]
    vs = [x * up[0] + y * up[1] + z * up[2] for m in bound_meshes for x, y, z in m.verts]
    scale = min(w / max(1e-3, max(us) - min(us)), h / max(1e-3, max(vs) - min(vs))) * margin
    cu, cv = (min(us) + max(us)) * 0.5, (min(vs) + max(vs)) * 0.5

    def project(p: Vec3) -> tuple[float, float]:
        u = p[0] * right[0] + p[1] * right[1] + p[2] * right[2]
        v = p[0] * up[0] + p[1] * up[1] + p[2] * up[2]
        return (w * 0.5 + (u - cu) * scale, h * 0.5 - (v - cv) * scale)

    return project


def render_ortho_view(
    meshes: Sequence[Mesh],
    w: int,
    h: int,
    azim_deg: float,
    elev_deg: float,
    bg: tuple[int, int, int] = (252, 251, 248),
    margin: float = 0.86,
    focus: Sequence[Mesh] | None = None,
) -> bytearray:
    """Fast orthographic software z-buffer rasterizer with studio two-point Phong shading.
    `focus`: frame the view on these meshes only (others are still drawn, possibly cropped)."""
    right, up, fwd = camera_basis(azim_deg, elev_deg)

    # Light directions (key + fill + rim)
    l_key = v3_norm((
        right[0] * 0.45 + up[0] * 0.65 + fwd[0] * 0.60,
        right[1] * 0.45 + up[1] * 0.65 + fwd[1] * 0.60,
        right[2] * 0.45 + up[2] * 0.65 + fwd[2] * 0.60,
    ))
    l_fill = v3_norm((
        -right[0] * 0.65 + up[0] * 0.25 + fwd[0] * 0.45,
        -right[1] * 0.65 + up[1] * 0.25 + fwd[1] * 0.45,
        -right[2] * 0.65 + up[2] * 0.25 + fwd[2] * 0.45,
    ))

    # Project all vertices to find bounds
    proj_meshes = []
    min_u = min_v = float("inf")
    max_u = max_v = -float("inf")
    r0, r1, r2 = right
    u0, u1, u2 = up
    f0, f1, f2 = fwd

    for m in meshes:
        pv = []
        for x, y, z in m.verts:
            u = x * r0 + y * r1 + z * r2
            v = x * u0 + y * u1 + z * u2
            d = x * f0 + y * f1 + z * f2
            if u < min_u: min_u = u
            if u > max_u: max_u = u
            if v < min_v: min_v = v
            if v > max_v: max_v = v
            pv.append((u, v, d))
        proj_meshes.append((m, pv))

    if focus is not None:
        min_u = min(x * r0 + y * r1 + z * r2 for m in focus for x, y, z in m.verts)
        max_u = max(x * r0 + y * r1 + z * r2 for m in focus for x, y, z in m.verts)
        min_v = min(x * u0 + y * u1 + z * u2 for m in focus for x, y, z in m.verts)
        max_v = max(x * u0 + y * u1 + z * u2 for m in focus for x, y, z in m.verts)
    span_u = max(1e-3, max_u - min_u)
    span_v = max(1e-3, max_v - min_v)
    scale = min(w / span_u, h / span_v) * margin
    cu = (min_u + max_u) * 0.5
    cv = (min_v + max_v) * 0.5
    hw, hh = w * 0.5, h * 0.5

    buf = bytearray(bytes(bg) * (w * h))
    zbuf = [-1e30] * (w * h)

    for m, pv in proj_meshes:
        br, bgc, bb = hex_to_rgb(m.color)
        verts = m.verts
        # Pre-transform to screen coords
        sv = [(hw + (u - cu) * scale, hh - (v - cv) * scale, d) for u, v, d in pv]

        for a, b, c in m.tris:
            x0, y0, z0 = sv[a]
            x1, y1, z1 = sv[b]
            x2, y2, z2 = sv[c]

            # Screen-space signed area (backface cull: in screen Y-down, CCW front-facing has area < 0)
            area = (x1 - x0) * (y2 - y0) - (y1 - y0) * (x2 - x0)
            if area >= -1e-4:
                continue

            # World normal & Phong shading
            va, vb, vc = verts[a], verts[b], verts[c]
            n = v3_norm(v3_cross(v3_sub(vb, va), v3_sub(vc, va)))
            nd_k = max(0.0, v3_dot(n, l_key))
            nd_f = max(0.0, v3_dot(n, l_fill))
            # Half-vector specular
            hv = v3_norm((l_key[0] + f0, l_key[1] + f1, l_key[2] + f2))
            spec = (max(0.0, v3_dot(n, hv)) ** 24) * 0.22
            shade = 0.28 + 0.62 * nd_k + 0.22 * nd_f
            cr = min(255, int(br * shade + 255 * spec))
            cg = min(255, int(bgc * shade + 255 * spec))
            cb = min(255, int(bb * shade + 255 * spec))

            min_x = max(0, int(math.floor(min(x0, x1, x2))))
            max_x = min(w - 1, int(math.ceil(max(x0, x1, x2))))
            min_y = max(0, int(math.floor(min(y0, y1, y2))))
            max_y = min(h - 1, int(math.ceil(max(y0, y1, y2))))
            inv_area = 1.0 / area

            for py in range(min_y, max_y + 1):
                py_c = py + 0.5
                row_off = py * w
                for px in range(min_x, max_x + 1):
                    px_c = px + 0.5
                    w0 = ((x1 - px_c) * (y2 - py_c) - (y1 - py_c) * (x2 - px_c)) * inv_area
                    if w0 < -1e-5:
                        continue
                    w1 = ((x2 - px_c) * (y0 - py_c) - (y2 - py_c) * (x0 - px_c)) * inv_area
                    if w1 < -1e-5:
                        continue
                    w2 = 1.0 - w0 - w1
                    if w2 < -1e-5:
                        continue
                    z = w0 * z0 + w1 * z1 + w2 * z2
                    idx = row_off + px
                    if z > zbuf[idx]:
                        zbuf[idx] = z
                        p3 = idx * 3
                        buf[p3] = cr
                        buf[p3 + 1] = cg
                        buf[p3 + 2] = cb
    return buf


def make_2x2_sheet(out_path: Path, meshes: Sequence[Mesh], views: list[tuple[float, float]]) -> None:
    pw, ph, pad = 480, 380, 14
    W, H = pw * 2 + pad * 3, ph * 2 + pad * 3
    canvas = Canvas(W, H)
    for idx, (az, el) in enumerate(views):
        col = idx % 2
        row = idx // 2
        ox = pad + col * (pw + pad)
        oy = pad + row * (ph + pad)
        img = render_ortho_view(meshes, pw, ph, az, el)
        canvas.blit(img, pw, ph, ox, oy)
        canvas.draw_border(ox, oy, pw, ph)
    write_png(out_path, W, H, canvas.buf)
    print("Rendered:", out_path.name)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    l_tpu = build_tpu_base_pad(curved=True)
    l_bottom = build_housing_bottom()
    l_top = build_housing_top()
    l_pod = build_button_pod_base()
    c_cap = build_button_cap()
    c_bezel = build_button_pod_bezel()
    c_diff = build_led_diffuser()
    c_grom = build_cable_grommet()
    c_clip = build_knuckle_cable_clip()
    elecs = build_dummy_electronics()

    # 1. Full Left-Hand On-Glove Assembly (4 views: Iso-Front, Top, Side-Thumb, Rear-Wrist)
    ref_hand = build_reference_hand_left()
    l_tpu_asm = l_tpu.translate(0.0, 0.0, -P["PAD_T"])
    l_diff_asm = c_diff.translate(LED_CX, LED_CY, Z_CEIL)
    l_grom_asm = c_grom.rotate_y(90.0).translate(P["OUT_W"] / 2.0 - 3.0, CABLE_Y, Z_SPLIT)
    pod_on_hand = [
        place_button_pod_on_left_hand(l_pod),
        place_button_pod_on_left_hand(c_cap),
        place_button_pod_on_left_hand(c_bezel),
    ]
    cable = build_routed_cable_left()
    clip_on_hand = c_clip.rotate_z(-15.0).translate(+39.5, P["OUT_L"] / 2.0 + P["HOUSING_TO_KNUCKLE"] - 1.5, -5.5)

    full_asm = [ref_hand, l_tpu_asm, l_bottom, l_top, l_diff_asm, l_grom_asm, *pod_on_hand, cable, clip_on_hand]
    make_2x2_sheet(
        OUT_DIR / "01_full_hand_assembly.png",
        full_asm,
        [(-50, 38), (-90, 88), (15, 22), (-125, 30)],
    )

    # 2. Main Housing Exploded View (with internal electronics!)
    exploded = [
        l_tpu_asm.translate(0.0, 0.0, -16.0),
        l_bottom,
        *[e.translate(0.0, 0.0, 12.0 if "LiPo" in e.name or "LRA" in e.name else 25.0) for e in elecs],
        l_top.translate(0.0, 0.0, 38.0),
        l_diff_asm.translate(0.0, 0.0, 50.0),
        l_grom_asm.translate(14.0, 0.0, 12.0),
    ]
    make_2x2_sheet(
        OUT_DIR / "02_housing_exploded.png",
        exploded,
        [(-55, 32), (35, 30), (-145, 28), (-90, 88)],
    )

    # 3. Index-Finger Button Pod Detail & Exploded View
    ref_finger = cylinder(0.0, 0.0, -16.0, +16.0, R_FINGER_SADDLE, segs=36,
                          name="REF_Index", color="#D6C5B3").rotate_y(90.0).translate(0.0, 0.0, -R_FINGER_SADDLE)
    ref_sw = box(-3.0, -3.0, 1.5, +3.0, +3.0, 5.0, name="SW", color="#475569")
    pod_exploded = [
        ref_finger.translate(0.0, 0.0, -6.0),
        l_pod,
        ref_sw.translate(0.0, 0.0, 9.0),
        c_cap.translate(0.0, 0.0, 16.0),
        c_bezel.translate(0.0, 0.0, 24.0),
    ]
    make_2x2_sheet(
        OUT_DIR / "03_button_pod_detail.png",
        pod_exploded,
        [(-45, 30), (0, 10), (-135, 28), (-90, 88)],
    )

    # 4. Left-Hand Printable Plate Overview (Exact Z=0 build plate orientation)
    printable = orient_for_print({
        "L_01_tpu_base_pad": l_tpu,
        "L_02_housing_bottom": l_bottom,
        "L_03_housing_top": l_top,
        "L_04_button_pod_base": l_pod,
        "C_05_button_cap": c_cap,
        "C_06_button_pod_bezel": c_bezel,
        "C_07_led_diffuser": c_diff,
        "C_08_cable_grommet": c_grom,
        "C_09_knuckle_cable_clip": c_clip,
    })
    plate = arrange_plate(list(printable.values()), gap=8.0, max_row_w=175.0)
    make_2x2_sheet(
        OUT_DIR / "04_print_plate_overview.png",
        plate,
        [(-60, 42), (-90, 88), (35, 35), (-135, 35)],
    )


if __name__ == "__main__":
    main()
