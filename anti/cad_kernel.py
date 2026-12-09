"""Pure-Python watertight 3D manifold CAD kernel, STL/3MF exporter, and verifier.

Zero external dependencies (Python standard library only).
All meshes are constructed with exact half-edge topology so every exported solid
is strictly watertight (manifold), outward-oriented, and ready for 3D printing
(Bambu Studio, Creality Print, PrusaSlicer) or CAD import (SolidWorks, Blender).
"""
from __future__ import annotations

import math
import struct
import zipfile
from collections import defaultdict
from pathlib import Path
from typing import Callable, Iterable, Sequence

Vec2 = tuple[float, float]
Vec3 = tuple[float, float, float]
Tri = tuple[int, int, int]


# ===================================================================== Math
def v3_add(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def v3_sub(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def v3_scale(a: Vec3, s: float) -> Vec3:
    return (a[0] * s, a[1] * s, a[2] * s)


def v3_cross(a: Vec3, b: Vec3) -> Vec3:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def v3_dot(a: Vec3, b: Vec3) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def v3_norm(a: Vec3) -> Vec3:
    l = math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])
    if l < 1e-12:
        return (0.0, 0.0, 1.0)
    return (a[0] / l, a[1] / l, a[2] / l)


# ===================================================================== Mesh
class Mesh:
    """Indexed triangle mesh with exact vertex deduplication & manifold checks."""

    def __init__(self, name: str = "part", color: str = "#3B4252"):
        self.name = name
        self.color = color
        self.verts: list[Vec3] = []
        self.tris: list[Tri] = []
        self._vmap: dict[tuple[int, int, int], int] = {}

    def add_vert(self, p: Vec3) -> int:
        key = (round(p[0] * 100000), round(p[1] * 100000), round(p[2] * 100000))
        idx = self._vmap.get(key)
        if idx is None:
            idx = len(self.verts)
            self.verts.append((float(p[0]), float(p[1]), float(p[2])))
            self._vmap[key] = idx
        return idx

    def add_tri(self, i0: int, i1: int, i2: int) -> None:
        if i0 == i1 or i1 == i2 or i2 == i0:
            return
        a, b, c = self.verts[i0], self.verts[i1], self.verts[i2]
        cr = v3_cross(v3_sub(b, a), v3_sub(c, a))
        if v3_dot(cr, cr) < 1e-18:
            return
        self.tris.append((i0, i1, i2))

    def add_tri_pts(self, p0: Vec3, p1: Vec3, p2: Vec3) -> None:
        self.add_tri(self.add_vert(p0), self.add_vert(p1), self.add_vert(p2))

    def add_quad_pts(self, p0: Vec3, p1: Vec3, p2: Vec3, p3: Vec3) -> None:
        i0, i1, i2, i3 = (
            self.add_vert(p0),
            self.add_vert(p1),
            self.add_vert(p2),
            self.add_vert(p3),
        )
        self.add_tri(i0, i1, i2)
        self.add_tri(i0, i2, i3)

    def copy(self, name: str | None = None, color: str | None = None) -> "Mesh":
        m = Mesh(name or self.name, color or self.color)
        m.verts = list(self.verts)
        m.tris = list(self.tris)
        m._vmap = dict(self._vmap)
        return m

    def merge(self, other: "Mesh") -> "Mesh":
        remap = [self.add_vert(p) for p in other.verts]
        for a, b, c in other.tris:
            self.add_tri(remap[a], remap[b], remap[c])
        return self

    def transform(self, fn: Callable[[Vec3], Vec3], flip_winding: bool = False) -> "Mesh":
        m = Mesh(self.name, self.color)
        remap = [m.add_vert(fn(p)) for p in self.verts]
        for a, b, c in self.tris:
            if flip_winding:
                m.add_tri(remap[a], remap[c], remap[b])
            else:
                m.add_tri(remap[a], remap[b], remap[c])
        return m

    def translate(self, dx: float, dy: float, dz: float) -> "Mesh":
        return self.transform(lambda p: (p[0] + dx, p[1] + dy, p[2] + dz))

    def scale(self, sx: float, sy: float, sz: float) -> "Mesh":
        flip = (sx * sy * sz) < 0
        return self.transform(lambda p: (p[0] * sx, p[1] * sy, p[2] * sz), flip_winding=flip)

    def mirror_x(self, name: str | None = None) -> "Mesh":
        m = self.transform(lambda p: (-p[0], p[1], p[2]), flip_winding=True)
        if name:
            m.name = name
        return m

    def rotate_x(self, deg: float) -> "Mesh":
        r = math.radians(deg)
        c, s = math.cos(r), math.sin(r)
        return self.transform(lambda p: (p[0], p[1] * c - p[2] * s, p[1] * s + p[2] * c))

    def rotate_y(self, deg: float) -> "Mesh":
        r = math.radians(deg)
        c, s = math.cos(r), math.sin(r)
        return self.transform(lambda p: (p[0] * c + p[2] * s, p[1], -p[0] * s + p[2] * c))

    def rotate_z(self, deg: float) -> "Mesh":
        r = math.radians(deg)
        c, s = math.cos(r), math.sin(r)
        return self.transform(lambda p: (p[0] * c - p[1] * s, p[0] * s + p[1] * c, p[2]))

    def bounds(self) -> tuple[Vec3, Vec3]:
        xs = [p[0] for p in self.verts]
        ys = [p[1] for p in self.verts]
        zs = [p[2] for p in self.verts]
        return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))

    def size(self) -> Vec3:
        lo, hi = self.bounds()
        return (hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2])

    def drop_to_z0(self) -> "Mesh":
        lo, _ = self.bounds()
        return self.translate(0.0, 0.0, -lo[2])

    def signed_volume(self) -> float:
        vol = 0.0
        verts = self.verts
        for a, b, c in self.tris:
            va, vb, vc = verts[a], verts[b], verts[c]
            vol += v3_dot(va, v3_cross(vb, vc)) / 6.0
        return vol

    def verify(self) -> dict:
        """Check strict watertightness (every directed half-edge has an opposite twin)."""
        half_edges: dict[tuple[int, int], int] = defaultdict(int)
        for a, b, c in self.tris:
            half_edges[(a, b)] += 1
            half_edges[(b, c)] += 1
            half_edges[(c, a)] += 1
        duplicate_he = sum(1 for v in half_edges.values() if v > 1)
        boundary_he = sum(1 for (a, b), v in half_edges.items() if half_edges.get((b, a), 0) != v)
        vol = self.signed_volume()
        lo, hi = self.bounds()
        return {
            "name": self.name,
            "verts": len(self.verts),
            "tris": len(self.tris),
            "volume_mm3": round(vol, 2),
            "size_mm": tuple(round(hi[i] - lo[i], 2) for i in range(3)),
            "bounds_min": tuple(round(lo[i], 2) for i in range(3)),
            "bounds_max": tuple(round(hi[i], 2) for i in range(3)),
            "duplicate_half_edges": duplicate_he,
            "boundary_half_edges": boundary_he,
            "watertight": (duplicate_he == 0 and boundary_he == 0 and vol > 0),
        }

    def export_stl(self, path: Path | str) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        header = f"Antigravity HapticGlove CAD - {self.name}".encode("ascii", errors="ignore")[:80]
        header = header.ljust(80, b"\x00")
        chunks = [header, struct.pack("<I", len(self.tris))]
        verts = self.verts
        pack = struct.Struct("<12fH").pack
        for a, b, c in self.tris:
            va, vb, vc = verts[a], verts[b], verts[c]
            n = v3_norm(v3_cross(v3_sub(vb, va), v3_sub(vc, va)))
            chunks.append(pack(
                n[0], n[1], n[2],
                va[0], va[1], va[2],
                vb[0], vb[1], vb[2],
                vc[0], vc[1], vc[2],
                0,
            ))
        path.write_bytes(b"".join(chunks))


# ===================================================================== 3MF Exporter
def export_3mf(path: Path | str, meshes: Sequence[Mesh]) -> None:
    """Write a multi-object, color-coded 3MF archive (Bambu Studio / Creality Print / SolidWorks)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    # Unique colors -> basematerials
    colors: list[str] = []
    color_idx: dict[str, int] = {}
    for m in meshes:
        c = m.color.upper()
        if len(c) == 7 and c.startswith("#"):
            c = c + "FF"
        if c not in color_idx:
            color_idx[c] = len(colors)
            colors.append(c)

    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">',
        '  <metadata name="Title">Haptic Motorcycle Glove 3D Model</metadata>',
        '  <metadata name="Designer">Antigravity CAD Generator</metadata>',
        '  <resources>',
        '    <basematerials id="1">',
    ]
    for i, c in enumerate(colors):
        lines.append(f'      <base name="mat_{i}" displaycolor="{c}" />')
    lines.append('    </basematerials>')

    obj_ids: list[int] = []
    for idx, m in enumerate(meshes):
        oid = idx + 2
        obj_ids.append(oid)
        c = m.color.upper()
        if len(c) == 7 and c.startswith("#"):
            c = c + "FF"
        mid = color_idx[c]
        safe_name = m.name.replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;")
        lines.append(f'    <object id="{oid}" name="{safe_name}" type="model" pid="1" pindex="{mid}">')
        lines.append('      <mesh>')
        lines.append('        <vertices>')
        for x, y, z in m.verts:
            lines.append(f'          <vertex x="{x:.4f}" y="{y:.4f}" z="{z:.4f}" />')
        lines.append('        </vertices>')
        lines.append('        <triangles>')
        for a, b, c_ in m.tris:
            lines.append(f'          <triangle v1="{a}" v2="{b}" v3="{c_}" />')
        lines.append('        </triangles>')
        lines.append('      </mesh>')
        lines.append('    </object>')

    lines.append('  </resources>')
    lines.append('  <build>')
    for oid in obj_ids:
        lines.append(f'    <item objectid="{oid}" />')
    lines.append('  </build>')
    lines.append('</model>')
    model_xml = "\n".join(lines).encode("utf-8")

    content_types = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\n'
        '  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml" />\n'
        '  <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml" />\n'
        '</Types>\n'
    ).encode("utf-8")

    rels = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
        '  <Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel" />\n'
        '</Relationships>\n'
    ).encode("utf-8")

    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("3D/3dmodel.model", model_xml)


# ===================================================================== 2D Geometry
def poly_area(pts: Sequence[Vec2]) -> float:
    a = 0.0
    n = len(pts)
    for i in range(n):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % n]
        a += x0 * y1 - x1 * y0
    return 0.5 * a


def ensure_ccw(pts: Sequence[Vec2]) -> list[Vec2]:
    return list(pts) if poly_area(pts) > 0 else list(reversed(pts))


def ensure_cw(pts: Sequence[Vec2]) -> list[Vec2]:
    return list(pts) if poly_area(pts) < 0 else list(reversed(pts))


def circle_pts(cx: float, cy: float, r: float, segs: int = 36) -> list[Vec2]:
    return [
        (cx + r * math.cos(2 * math.pi * i / segs), cy + r * math.sin(2 * math.pi * i / segs))
        for i in range(segs)
    ]


def rect_pts(x0: float, y0: float, x1: float, y1: float) -> list[Vec2]:
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def rounded_rect_pts(
    w: float, h: float, r: float, cx: float = 0.0, cy: float = 0.0, arc_segs: int = 8
) -> list[Vec2]:
    r = min(r, w * 0.499, h * 0.499)
    hx, hy = w / 2.0, h / 2.0
    corners = [
        (cx + hx - r, cy - hy + r, -math.pi / 2, 0.0),
        (cx + hx - r, cy + hy - r, 0.0, math.pi / 2),
        (cx - hx + r, cy + hy - r, math.pi / 2, math.pi),
        (cx - hx + r, cy - hy + r, math.pi, 1.5 * math.pi),
    ]
    pts: list[Vec2] = []
    for ox, oy, a0, a1 in corners:
        for i in range(arc_segs + 1):
            a = a0 + (a1 - a0) * i / arc_segs
            p = (ox + r * math.cos(a), oy + r * math.sin(a))
            if not pts or math.hypot(p[0] - pts[-1][0], p[1] - pts[-1][1]) > 1e-6:
                pts.append(p)
    if len(pts) > 1 and math.hypot(pts[0][0] - pts[-1][0], pts[0][1] - pts[-1][1]) < 1e-6:
        pts.pop()
    return pts


def pill_pts(cx: float, cy: float, length: float, width: float, vertical: bool = False, segs: int = 10) -> list[Vec2]:
    if vertical:
        return rounded_rect_pts(width, length, width * 0.499, cx, cy, segs)
    return rounded_rect_pts(length, width, width * 0.499, cx, cy, segs)


def subdivide_poly(pts: Sequence[Vec2], max_len: float) -> list[Vec2]:
    out: list[Vec2] = []
    n = len(pts)
    for i in range(n):
        p0 = pts[i]
        p1 = pts[(i + 1) % n]
        d = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        steps = max(1, int(math.ceil(d / max_len)))
        for s in range(steps):
            t = s / steps
            out.append((p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t))
    return out


# ===================================================================== 2D Triangulation (Polygon + Holes)
def _cross2(a: Vec2, b: Vec2, c: Vec2) -> float:
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _pt_in_tri(p: Vec2, a: Vec2, b: Vec2, c: Vec2) -> bool:
    c1 = _cross2(a, b, p)
    c2 = _cross2(b, c, p)
    c3 = _cross2(c, a, p)
    return (c1 >= -1e-9) and (c2 >= -1e-9) and (c3 >= -1e-9)


def _bridge_holes(outer: list[Vec2], holes: list[list[Vec2]]) -> list[Vec2]:
    """Connect all CW holes into a single CCW simple polygon via valid horizontal-ray bridges."""
    poly = ensure_ccw(outer)
    if not holes:
        return poly

    # Sort holes by maximum X descending so each bridge only hits already-merged outer edges
    sorted_holes = sorted([ensure_cw(h) for h in holes], key=lambda h: max(p[0] for p in h), reverse=True)

    for hole in sorted_holes:
        # Pick rightmost vertex M of hole
        m_idx = max(range(len(hole)), key=lambda i: (hole[i][0], hole[i][1]))
        mx, my = hole[m_idx]

        # Cast ray +X from M to find closest intersection I on poly
        best_x = float("inf")
        best_edge = -1
        n = len(poly)
        for i in range(n):
            a = poly[i]
            b = poly[(i + 1) % n]
            if (a[1] <= my < b[1]) or (b[1] <= my < a[1]):
                t = (my - a[1]) / (b[1] - a[1])
                ix = a[0] + t * (b[0] - a[0])
                if ix >= mx - 1e-9 and ix < best_x:
                    best_x = ix
                    best_edge = i
        if best_edge == -1:
            # Fallback: nearest visible vertex in poly
            p_idx = min(range(n), key=lambda i: math.hypot(poly[i][0] - mx, poly[i][1] - my))
        else:
            a = poly[best_edge]
            b = poly[(best_edge + 1) % n]
            # Candidate P = endpoint of edge with larger X
            p_idx = best_edge if a[0] >= b[0] else (best_edge + 1) % n
            px, py = poly[p_idx]
            # Check if any reflex vertex of poly falls strictly inside triangle (M, I, P)
            ix_pt = (best_x, my)
            best_cand = p_idx
            best_angle = float("inf")
            best_dist = float("inf")
            for j in range(n):
                if j == p_idx:
                    continue
                vj = poly[j]
                # Check if inside triangle (M, I, P)
                tri_pts = [(mx, my), ix_pt, (px, py)]
                if poly_area(tri_pts) < 0:
                    tri_pts = [(mx, my), (px, py), ix_pt]
                if abs(poly_area(tri_pts)) > 1e-10 and _pt_in_tri(vj, tri_pts[0], tri_pts[1], tri_pts[2]):
                    # Check reflex
                    prev_v = poly[(j - 1) % n]
                    next_v = poly[(j + 1) % n]
                    if _cross2(prev_v, vj, next_v) < 1e-9:
                        ang = abs(math.atan2(vj[1] - my, vj[0] - mx))
                        dist = math.hypot(vj[0] - mx, vj[1] - my)
                        if ang < best_angle - 1e-9 or (abs(ang - best_angle) <= 1e-9 and dist < best_dist):
                            best_angle = ang
                            best_dist = dist
                            best_cand = j
            p_idx = best_cand

        # Splice hole into poly at p_idx and m_idx
        hole_rot = hole[m_idx:] + hole[:m_idx]
        poly = poly[: p_idx + 1] + hole_rot + [hole_rot[0], poly[p_idx]] + poly[p_idx + 1 :]

    return poly


def triangulate_2d(outer: Sequence[Vec2], holes: Sequence[Sequence[Vec2]] = ()) -> tuple[list[Vec2], list[Tri]]:
    """Ear-clipping triangulation of a 2D polygon with optional holes. Returns (verts, tris)."""
    poly = _bridge_holes(list(outer), [list(h) for h in holes])
    verts = list(poly)
    indices = list(range(len(verts)))
    tris: list[Tri] = []

    def is_ear(pos: int) -> bool:
        n = len(indices)
        i_prev = indices[(pos - 1) % n]
        i_curr = indices[pos]
        i_next = indices[(pos + 1) % n]
        a, b, c = verts[i_prev], verts[i_curr], verts[i_next]
        area2 = _cross2(a, b, c)
        if area2 <= 1e-10:
            return False
        for k in indices:
            if k == i_prev or k == i_curr or k == i_next:
                continue
            vk = verts[k]
            # Skip duplicate bridge vertices coinciding with triangle vertices
            if (
                math.hypot(vk[0] - a[0], vk[1] - a[1]) < 1e-9
                or math.hypot(vk[0] - b[0], vk[1] - b[1]) < 1e-9
                or math.hypot(vk[0] - c[0], vk[1] - c[1]) < 1e-9
            ):
                continue
            if _pt_in_tri(vk, a, b, c):
                return False
        return True

    guard = len(indices) * len(indices) + 100
    while len(indices) > 3 and guard > 0:
        guard -= 1
        ear_found = False
        n = len(indices)
        # Prefer ears with best minimum angle (avoids slivers)
        best_pos = -1
        best_score = -1.0
        for pos in range(n):
            if is_ear(pos):
                a = verts[indices[(pos - 1) % n]]
                b = verts[indices[pos]]
                c = verts[indices[(pos + 1) % n]]
                area = abs(_cross2(a, b, c))
                perim2 = (
                    (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2
                    + (b[0] - c[0]) ** 2 + (b[1] - c[1]) ** 2
                    + (c[0] - a[0]) ** 2 + (c[1] - a[1]) ** 2
                )
                score = area / (perim2 + 1e-12)
                if score > best_score:
                    best_score = score
                    best_pos = pos
        if best_pos != -1:
            n = len(indices)
            tris.append((indices[(best_pos - 1) % n], indices[best_pos], indices[(best_pos + 1) % n]))
            indices.pop(best_pos)
            ear_found = True
        if not ear_found:
            # Remove collinear / zero-area ear if any
            removed = False
            for pos in range(len(indices)):
                n = len(indices)
                a = verts[indices[(pos - 1) % n]]
                b = verts[indices[pos]]
                c = verts[indices[(pos + 1) % n]]
                if abs(_cross2(a, b, c)) <= 1e-8:
                    indices.pop(pos)
                    removed = True
                    break
            if not removed:
                # Fallback: pick least-bad convex vertex
                for pos in range(len(indices)):
                    n = len(indices)
                    a = verts[indices[(pos - 1) % n]]
                    b = verts[indices[pos]]
                    c = verts[indices[(pos + 1) % n]]
                    if _cross2(a, b, c) > 0:
                        tris.append((indices[(pos - 1) % n], indices[pos], indices[(pos + 1) % n]))
                        indices.pop(pos)
                        removed = True
                        break
            if not removed:
                break

    if len(indices) == 3:
        a, b, c = verts[indices[0]], verts[indices[1]], verts[indices[2]]
        if _cross2(a, b, c) > 1e-10:
            tris.append((indices[0], indices[1], indices[2]))

    # Deduplicate vertices (bridge vertices were duplicated in the spliced loop)
    vmap: dict[tuple[int, int], int] = {}
    clean_verts: list[Vec2] = []
    remap: list[int] = []
    for vx, vy in verts:
        key = (round(vx * 100000), round(vy * 100000))
        idx = vmap.get(key)
        if idx is None:
            idx = len(clean_verts)
            clean_verts.append((vx, vy))
            vmap[key] = idx
        remap.append(idx)

    clean_tris: list[Tri] = []
    for a, b, c in tris:
        ra, rb, rc = remap[a], remap[b], remap[c]
        if ra != rb and rb != rc and rc != ra:
            if _cross2(clean_verts[ra], clean_verts[rb], clean_verts[rc]) > 1e-10:
                clean_tris.append((ra, rb, rc))
    return clean_verts, clean_tris


def refine_interior_edges(verts: list[Vec2], tris: list[Tri], max_edge: float) -> tuple[list[Vec2], list[Tri]]:
    """Bisect interior edges longer than max_edge without ever touching boundary edges.

    Guarantees zero T-junctions and preserves boundary vertices 1:1 for curved 3D shells!
    """
    verts = list(verts)
    tris = list(tris)

    for _ in range(12):
        # Find half-edge adjacency
        edge_tris: dict[tuple[int, int], list[int]] = defaultdict(list)
        for ti, (a, b, c) in enumerate(tris):
            for u, v in ((a, b), (b, c), (c, a)):
                key = (min(u, v), max(u, v))
                edge_tris[key].append(ti)

        # Find longest interior edge > max_edge
        best_edge = None
        best_len = max_edge
        for (u, v), tlist in edge_tris.items():
            if len(tlist) != 2:
                continue  # boundary edge: do not split!
            d = math.hypot(verts[u][0] - verts[v][0], verts[u][1] - verts[v][1])
            if d > best_len:
                best_len = d
                best_edge = (u, v)

        if best_edge is None:
            break

        # Split all interior edges > max_edge that don't share triangles in this pass
        candidates = []
        for (u, v), tlist in edge_tris.items():
            if len(tlist) != 2:
                continue
            d = math.hypot(verts[u][0] - verts[v][0], verts[u][1] - verts[v][1])
            if d > max_edge:
                candidates.append((d, u, v, tlist[0], tlist[1]))
        candidates.sort(reverse=True)

        used_tris: set[int] = set()
        new_tris: list[Tri] = []
        splits: dict[int, list[Tri]] = {}
        for _, u, v, t0, t1 in candidates:
            if t0 in used_tris or t1 in used_tris:
                continue
            used_tris.add(t0)
            used_tris.add(t1)
            mid = len(verts)
            verts.append(((verts[u][0] + verts[v][0]) * 0.5, (verts[u][1] + verts[v][1]) * 0.5))
            for ti in (t0, t1):
                a, b, c = tris[ti]
                # Rotate triangle so (u, v) or (v, u) is the first edge
                if (a == u and b == v) or (a == v and b == u):
                    p0, p1, opp = a, b, c
                elif (b == u and c == v) or (b == v and c == u):
                    p0, p1, opp = b, c, a
                else:
                    p0, p1, opp = c, a, b
                splits[ti] = [(p0, mid, opp), (mid, p1, opp)]

        for ti, tri in enumerate(tris):
            if ti in splits:
                new_tris.extend(splits[ti])
            else:
                new_tris.append(tri)
        tris = new_tris

    return verts, tris


# ===================================================================== 3D Solid Primitives
def extrude_poly(
    outer: Sequence[Vec2],
    z0: float,
    z1: float,
    holes: Sequence[Sequence[Vec2]] = (),
    name: str = "extrude",
    color: str = "#3B4252",
    z_bot_fn: Callable[[float, float], float] | None = None,
    z_top_fn: Callable[[float, float], float] | None = None,
    max_edge: float | None = None,
) -> Mesh:
    """Create a strictly watertight 3D prism (or smoothly curved 3D slab) with holes."""
    o_pts = ensure_ccw(outer)
    h_pts = [ensure_cw(h) for h in holes]
    if max_edge is not None:
        o_pts = subdivide_poly(o_pts, max_edge)
        h_pts = [subdivide_poly(h, max_edge) for h in h_pts]

    verts2d, tris2d = triangulate_2d(o_pts, h_pts)
    if max_edge is not None:
        verts2d, tris2d = refine_interior_edges(verts2d, tris2d, max_edge * 1.15)

    fb = z_bot_fn or (lambda x, y: z0)
    ft = z_top_fn or (lambda x, y: z1)

    m = Mesh(name, color)
    bot_idx = [m.add_vert((x, y, fb(x, y))) for x, y in verts2d]
    top_idx = [m.add_vert((x, y, ft(x, y))) for x, y in verts2d]

    for a, b, c in tris2d:
        m.add_tri(top_idx[a], top_idx[b], top_idx[c])
        m.add_tri(bot_idx[a], bot_idx[c], bot_idx[b])

    # Side walls for outer (CCW -> outward normal) and each hole (CW -> inward-toward-hole normal)
    for loop in [o_pts, *h_pts]:
        n = len(loop)
        for i in range(n):
            x0, y0 = loop[i]
            x1, y1 = loop[(i + 1) % n]
            b0 = (x0, y0, fb(x0, y0))
            b1 = (x1, y1, fb(x1, y1))
            t1 = (x1, y1, ft(x1, y1))
            t0 = (x0, y0, ft(x0, y0))
            m.add_quad_pts(b0, b1, t1, t0)
    return m


def box(
    x0: float, y0: float, z0: float, x1: float, y1: float, z1: float,
    name: str = "box", color: str = "#3B4252",
) -> Mesh:
    return extrude_poly(rect_pts(x0, y0, x1, y1), z0, z1, name=name, color=color)


def cylinder(
    cx: float, cy: float, z0: float, z1: float, r: float, segs: int = 36,
    name: str = "cyl", color: str = "#3B4252",
) -> Mesh:
    return extrude_poly(circle_pts(cx, cy, r, segs), z0, z1, name=name, color=color)


def revolve_profile(
    profile_rz: Sequence[tuple[float, float]],
    segs: int = 48,
    cx: float = 0.0,
    cy: float = 0.0,
    name: str = "revolve",
    color: str = "#3B4252",
) -> Mesh:
    """Revolve a closed (r >= 0, z) profile around the Z axis through (cx, cy).

    Profile should be ordered CCW in the (r, z) plane (so outward normal points away from interior).
    Vertices with r == 0 become exact axial pole vertices (no zero-area degenerate triangles).
    """
    pts = list(profile_rz)
    if poly_area(pts) < 0:
        pts = list(reversed(pts))
    n = len(pts)
    m = Mesh(name, color)

    ring_ids: list[list[int] | int] = []
    for r, z in pts:
        if r <= 1e-7:
            ring_ids.append(m.add_vert((cx, cy, z)))
        else:
            ring = []
            for k in range(segs):
                ang = 2.0 * math.pi * k / segs
                ring.append(m.add_vert((cx + r * math.cos(ang), cy + r * math.sin(ang), z)))
            ring_ids.append(ring)

    for i in range(n):
        a = ring_ids[i]
        b = ring_ids[(i + 1) % n]
        if isinstance(a, int) and isinstance(b, int):
            continue
        elif isinstance(a, int) and isinstance(b, list):
            for k in range(segs):
                m.add_tri(a, b[(k + 1) % segs], b[k])
        elif isinstance(a, list) and isinstance(b, int):
            for k in range(segs):
                m.add_tri(a[k], a[(k + 1) % segs], b)
        else:
            assert isinstance(a, list) and isinstance(b, list)
            for k in range(segs):
                kn = (k + 1) % segs
                m.add_tri(a[k], a[kn], b[kn])
                m.add_tri(a[k], b[kn], b[k])
    return m


def loft_rings(
    rings: Sequence[Sequence[Vec3]],
    cap_bottom: bool = True,
    cap_top: bool = True,
    name: str = "loft",
    color: str = "#3B4252",
) -> Mesh:
    """Loft a sequence of equal-length CCW 3D rings into a watertight solid."""
    m = Mesh(name, color)
    n_rings = len(rings)
    n_pts = len(rings[0])
    idx_rings = [[m.add_vert(p) for p in ring] for ring in rings]

    for r in range(n_rings - 1):
        r0 = idx_rings[r]
        r1 = idx_rings[r + 1]
        for i in range(n_pts):
            inext = (i + 1) % n_pts
            m.add_tri(r0[i], r0[inext], r1[inext])
            m.add_tri(r0[i], r1[inext], r1[i])

    if cap_bottom:
        b2d = [(p[0], p[1]) for p in rings[0]]
        zb = rings[0][0][2]
        v2, t2 = triangulate_2d(b2d)
        # Map back to exact ring z
        bmap = [m.add_vert((x, y, zb)) for x, y in v2]
        for a, b, c in t2:
            m.add_tri(bmap[a], bmap[c], bmap[b])

    if cap_top:
        t2d = [(p[0], p[1]) for p in rings[-1]]
        zt = rings[-1][0][2]
        v2, t2 = triangulate_2d(t2d)
        tmap = [m.add_vert((x, y, zt)) for x, y in v2]
        for a, b, c in t2:
            m.add_tri(tmap[a], tmap[b], tmap[c])

    return m


def swept_tube(
    path_3d: Sequence[Vec3],
    radius: float,
    segs: int = 16,
    name: str = "tube",
    color: str = "#E8711A",
) -> Mesh:
    """Sweep a circular cross-section along a 3D polyline with parallel-transport frames."""
    pts = list(path_3d)
    if len(pts) < 2:
        raise ValueError("path needs >= 2 points")

    tangents: list[Vec3] = []
    for i in range(len(pts)):
        if i == 0:
            t = v3_norm(v3_sub(pts[1], pts[0]))
        elif i == len(pts) - 1:
            t = v3_norm(v3_sub(pts[-1], pts[-2]))
        else:
            t = v3_norm(v3_add(v3_norm(v3_sub(pts[i], pts[i - 1])), v3_norm(v3_sub(pts[i + 1], pts[i]))))
        tangents.append(t)

    # Initial frame
    t0 = tangents[0]
    ref = (0.0, 0.0, 1.0) if abs(t0[2]) < 0.9 else (1.0, 0.0, 0.0)
    n_vec = v3_norm(v3_cross(t0, ref))
    b_vec = v3_cross(t0, n_vec)

    rings: list[list[Vec3]] = []
    for i, p in enumerate(pts):
        if i > 0:
            # Parallel transport n_vec onto plane perpendicular to tangents[i]
            ti = tangents[i]
            proj = v3_sub(n_vec, v3_scale(ti, v3_dot(n_vec, ti)))
            if v3_dot(proj, proj) > 1e-12:
                n_vec = v3_norm(proj)
            b_vec = v3_cross(ti, n_vec)
        ring = []
        for k in range(segs):
            ang = 2.0 * math.pi * k / segs
            offset = v3_add(v3_scale(n_vec, radius * math.cos(ang)), v3_scale(b_vec, radius * math.sin(ang)))
            ring.append(v3_add(p, offset))
        rings.append(ring)

    m = Mesh(name, color)
    idx_rings = [[m.add_vert(p) for p in ring] for ring in rings]
    for r in range(len(rings) - 1):
        r0, r1 = idx_rings[r], idx_rings[r + 1]
        for k in range(segs):
            kn = (k + 1) % segs
            m.add_tri(r0[k], r0[kn], r1[kn])
            m.add_tri(r0[k], r1[kn], r1[k])

    # End caps
    c0 = m.add_vert(pts[0])
    for k in range(segs):
        m.add_tri(c0, idx_rings[0][(k + 1) % segs], idx_rings[0][k])
    c1 = m.add_vert(pts[-1])
    for k in range(segs):
        m.add_tri(c1, idx_rings[-1][k], idx_rings[-1][(k + 1) % segs])
    return m
