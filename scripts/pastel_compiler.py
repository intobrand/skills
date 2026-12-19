#!/usr/bin/env python3
"""
pastel_compiler.py — Deterministic Pure-Vector Oil Pastel SVG Compiler & CLI
Zero external dependencies (Python 3 standard library only).

Compiles declarative JSON icon skeletons (strokes, closed loops, filled shapes,
true evenodd cutouts, and hand-dabbed dots) into pure-vector 48x48 SVG icons
with cotton-paper edge tooth, blunt wax-pastel caps, subtle dry-media pores,
and tight tangent-hugging flecks.

Zero SVG <filter>, zero raster <image>, zero transforms, Figma-native vectors.

CLI usage:
  python3 scripts/pastel_compiler.py icons.json --out-light out/light --out-dark out/dark
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any


# ---------------------------------------------------------------------------
# Curated 6-Pigment Studio Oil Pastel Palette (Light Paper & Dark Chalkboard)
# ---------------------------------------------------------------------------
PALETTE_LIGHT: dict[str, str] = {
    "charcoal": "#171717",
    "cobalt": "#2347B8",
    "marigold": "#F4C44E",
    "rose": "#EA83A8",
    "pine": "#215C33",
    "vermilion": "#DB5A2A",
}

PALETTE_DARK: dict[str, str] = {
    "charcoal": "#F2F0EA",
    "cobalt": "#5B84FF",
    "marigold": "#F7CC5C",
    "rose": "#F08FB2",
    "pine": "#44B56A",
    "vermilion": "#EA6D3E",
}

Pt = tuple[float, float]


# ---------------------------------------------------------------------------
# Deterministic Seeded PRNG & Multi-Octave Cotton-Paper Value Noise
# ---------------------------------------------------------------------------
def _seed_int(key: str) -> int:
    return int(hashlib.sha256(key.encode("utf-8")).hexdigest()[:12], 16)


class DeterministicRNG:
    def __init__(self, seed: int) -> None:
        self.state = (seed & 0xFFFFFFFFFFFFFFFF) or 0x9E3779B97F4A7C15

    def next_u32(self) -> int:
        x = self.state
        x ^= (x << 13) & 0xFFFFFFFFFFFFFFFF
        x ^= (x >> 7) & 0xFFFFFFFFFFFFFFFF
        x ^= (x << 17) & 0xFFFFFFFFFFFFFFFF
        self.state = x
        return x & 0xFFFFFFFF

    def uniform(self, a: float = 0.0, b: float = 1.0) -> float:
        return a + (self.next_u32() / 4294967295.0) * (b - a)


def _hash_1d(i: int, seed: int) -> float:
    n = (i * 374761393 + seed * 668265263) & 0xFFFFFFFF
    n = (n ^ (n >> 13)) * 1274126177 & 0xFFFFFFFF
    n = n ^ (n >> 16)
    return (n / 4294967295.0) * 2.0 - 1.0


def smooth_noise_1d(t: float, seed: int, period: int | None = None) -> float:
    i0 = math.floor(t)
    frac = t - i0
    u = 0.5 - 0.5 * math.cos(frac * math.pi)
    if period is not None and period > 0:
        a = _hash_1d(i0 % period, seed)
        b = _hash_1d((i0 + 1) % period, seed)
    else:
        a = _hash_1d(i0, seed)
        b = _hash_1d(i0 + 1, seed)
    return a * (1.0 - u) + b * u


def chalk_tooth(s: float, seed: int, closed_len: float | None = None) -> float:
    """Three-octave cotton-paper edge tooth in roughly [-1.15, +1.15]."""
    if closed_len is not None and closed_len > 0:
        p_low = max(4, int(round(closed_len / 7.2)))
        p_mid = max(10, int(round(closed_len / 2.2)))
        p_hi = max(18, int(round(closed_len / 1.05)))
        n_low = smooth_noise_1d((s / closed_len) * p_low, seed + 11, period=p_low)
        n_mid = smooth_noise_1d((s / closed_len) * p_mid, seed + 37, period=p_mid)
        n_hi = smooth_noise_1d((s / closed_len) * p_hi, seed + 73, period=p_hi)
    else:
        n_low = smooth_noise_1d(s / 7.2, seed + 11)
        n_mid = smooth_noise_1d(s / 2.2, seed + 37)
        n_hi = smooth_noise_1d(s / 1.05, seed + 73)

    skip = -0.42 if n_hi < -0.54 else (0.20 if n_hi > 0.62 else 0.0)
    return 0.28 * n_low + 0.40 * n_mid + 0.32 * n_hi + skip


# ---------------------------------------------------------------------------
# Parametric Curve & Shape Samplers (Python API + Declarative JSON Support)
# ---------------------------------------------------------------------------
def sample_cubic(p0: Pt, p1: Pt, p2: Pt, p3: Pt, steps: int = 24) -> list[Pt]:
    pts: list[Pt] = []
    for i in range(steps + 1):
        t = i / steps
        mt = 1.0 - t
        x = mt**3 * p0[0] + 3 * mt**2 * t * p1[0] + 3 * mt * t**2 * p2[0] + t**3 * p3[0]
        y = mt**3 * p0[1] + 3 * mt**2 * t * p1[1] + 3 * mt * t**2 * p2[1] + t**3 * p3[1]
        pts.append((x, y))
    return pts


def sample_quad(p0: Pt, p1: Pt, p2: Pt, steps: int = 18) -> list[Pt]:
    pts: list[Pt] = []
    for i in range(steps + 1):
        t = i / steps
        mt = 1.0 - t
        x = mt**2 * p0[0] + 2 * mt * t * p1[0] + t**2 * p2[0]
        y = mt**2 * p0[1] + 2 * mt * t * p1[1] + t**2 * p2[1]
        pts.append((x, y))
    return pts


def sample_ellipse(
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    start_deg: float = 0.0,
    end_deg: float = 360.0,
    steps: int = 48,
    tilt_deg: float = 0.0,
) -> list[Pt]:
    pts: list[Pt] = []
    tilt = math.radians(tilt_deg)
    ct, st = math.cos(tilt), math.sin(tilt)
    for i in range(steps + 1):
        ang = math.radians(start_deg + (end_deg - start_deg) * (i / steps))
        lx = rx * math.cos(ang)
        ly = ry * math.sin(ang)
        pts.append((cx + lx * ct - ly * st, cy + lx * st + ly * ct))
    return pts


def sample_rounded_rect(x: float, y: float, w: float, h: float, r: float = 4.0, steps_per_corner: int = 8) -> list[Pt]:
    r = max(0.0, min(r, w * 0.48, h * 0.48))
    if r < 0.2:
        return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
    corners = [
        (x + w - r, y + r, -90, 0),
        (x + w - r, y + h - r, 0, 90),
        (x + r, y + h - r, 90, 180),
        (x + r, y + r, 180, 270),
    ]
    pts: list[Pt] = []
    for cx, cy, a0, a1 in corners:
        arc = sample_ellipse(cx, cy, r, r, a0, a1, steps=steps_per_corner)
        pts.extend(arc if not pts else arc[1:])
    return pts


def sample_star(cx: float, cy: float, r_outer: float, r_inner: float, points: int = 5, start_deg: float = -90.0) -> list[Pt]:
    pts: list[Pt] = []
    for i in range(points * 2):
        r = r_outer if i % 2 == 0 else r_inner
        ang = math.radians(start_deg + i * (180.0 / points))
        pts.append((cx + math.cos(ang) * r, cy + math.sin(ang) * r))
    return pts


def resolve_geometry(geom: Any) -> list[Pt]:
    """
    Resolve either a raw point list [[x, y], ...] or a declarative geometry spec:
      - {"type": "ellipse", "cx": 24, "cy": 24, "rx": 16, "ry": 16, "start": 0, "end": 360, "tilt": 0, "steps": 48}
      - {"type": "rounded_rect", "x": 8, "y": 10, "w": 32, "h": 28, "r": 5}
      - {"type": "star", "cx": 24, "cy": 24, "r_outer": 17, "r_inner": 8, "points": 5, "start": -90}
      - {"type": "cubic", "p0": [...], "p1": [...], "p2": [...], "p3": [...], "steps": 20}
      - {"type": "quad", "p0": [...], "p1": [...], "p2": [...], "steps": 16}
      - {"type": "segments", "items": [ <segment specs>, ... ]}
    """
    if isinstance(geom, list):
        return [(float(p[0]), float(p[1])) for p in geom]
    if not isinstance(geom, dict):
        raise ValueError(f"Unsupported geometry definition: {geom!r}")

    gtype = geom.get("type", "")
    if gtype == "ellipse":
        s_deg = float(geom.get("start", 0.0))
        e_deg = float(geom.get("end", 360.0))
        pts = sample_ellipse(
            float(geom["cx"]),
            float(geom["cy"]),
            float(geom["rx"]),
            float(geom.get("ry", geom["rx"])),
            start_deg=s_deg,
            end_deg=e_deg,
            steps=int(geom.get("steps", 48)),
            tilt_deg=float(geom.get("tilt", 0.0)),
        )
        return pts[:-1] if abs(e_deg - s_deg) >= 359.9 else pts
    if gtype == "rounded_rect":
        return sample_rounded_rect(
            float(geom["x"]),
            float(geom["y"]),
            float(geom["w"]),
            float(geom["h"]),
            r=float(geom.get("r", 4.0)),
        )
    if gtype == "star":
        return sample_star(
            float(geom["cx"]),
            float(geom["cy"]),
            float(geom["r_outer"]),
            float(geom["r_inner"]),
            points=int(geom.get("points", 5)),
            start_deg=float(geom.get("start", -90.0)),
        )
    if gtype == "cubic":
        return sample_cubic(
            tuple(geom["p0"]), tuple(geom["p1"]), tuple(geom["p2"]), tuple(geom["p3"]), int(geom.get("steps", 20))
        )
    if gtype == "quad":
        return sample_quad(tuple(geom["p0"]), tuple(geom["p1"]), tuple(geom["p2"]), int(geom.get("steps", 16)))
    if gtype == "segments":
        pts: list[Pt] = []
        for seg in geom["items"]:
            seg_pts = resolve_geometry(seg)
            if not seg_pts:
                continue
            if pts and math.hypot(pts[-1][0] - seg_pts[0][0], pts[-1][1] - seg_pts[0][1]) < 0.05:
                pts.extend(seg_pts[1:])
            else:
                pts.extend(seg_pts)
        return pts
    if gtype == "polyline":
        return [(float(p[0]), float(p[1])) for p in geom["pts"]]
    raise ValueError(f"Unknown geometry type: {gtype!r}")


# ---------------------------------------------------------------------------
# Polygon & Offset Helpers
# ---------------------------------------------------------------------------
def polyline_length(pts: list[Pt], closed: bool = False) -> float:
    total = 0.0
    n = len(pts)
    limit = n if closed else n - 1
    for i in range(limit):
        a, b = pts[i], pts[(i + 1) % n]
        total += math.hypot(b[0] - a[0], b[1] - a[1])
    return total


def _split_sharp_open_polyline(pts: list[Pt], min_angle_deg: float = 105.0) -> list[list[Pt]]:
    if len(pts) < 3:
        return [pts]
    segments: list[list[Pt]] = []
    cur: list[Pt] = [pts[0]]
    for i in range(1, len(pts) - 1):
        a, v, b = pts[i - 1], pts[i], pts[i + 1]
        u1x, u1y = a[0] - v[0], a[1] - v[1]
        u2x, u2y = b[0] - v[0], b[1] - v[1]
        l1, l2 = math.hypot(u1x, u1y), math.hypot(u2x, u2y)
        cur.append(v)
        if l1 > 1e-4 and l2 > 1e-4:
            dot = max(-1.0, min(1.0, (u1x * u2x + u1y * u2y) / (l1 * l2)))
            if math.degrees(math.acos(dot)) < min_angle_deg:
                segments.append(cur)
                cur = [v]
    cur.append(pts[-1])
    segments.append(cur)
    return segments


def resample_polyline(pts: list[Pt], step: float = 0.62, closed: bool = False) -> tuple[list[Pt], list[float]]:
    if len(pts) < 2:
        return list(pts), [0.0] * len(pts)
    clean: list[Pt] = [pts[0]]
    for p in pts[1:]:
        if math.hypot(p[0] - clean[-1][0], p[1] - clean[-1][1]) > 1e-4:
            clean.append(p)
    if closed and len(clean) > 2 and math.hypot(clean[0][0] - clean[-1][0], clean[0][1] - clean[-1][1]) < 1e-4:
        clean.pop()

    seq = clean + [clean[0]] if closed else clean
    cum = [0.0]
    for a, b in zip(seq, seq[1:]):
        cum.append(cum[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    total = cum[-1]
    if total < 1e-4:
        return clean, [0.0] * len(clean)

    count = max(6 if closed else 2, int(round(total / step)))
    out_pts: list[Pt] = []
    out_s: list[float] = []
    seg_idx = 0
    num_samples = count if closed else count + 1
    for k in range(num_samples):
        target = (k / count) * total
        while seg_idx < len(cum) - 2 and cum[seg_idx + 1] < target:
            seg_idx += 1
        s0, s1 = cum[seg_idx], cum[seg_idx + 1]
        t = 0.0 if s1 - s0 < 1e-9 else (target - s0) / (s1 - s0)
        p0, p1 = seq[seg_idx], seq[seg_idx + 1]
        out_pts.append((p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t))
        out_s.append(target)
    return out_pts, out_s


def signed_area(poly: list[Pt]) -> float:
    a = 0.0
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        a += x1 * y2 - x2 * y1
    return 0.5 * a


def point_in_poly(pt: Pt, poly: list[Pt]) -> bool:
    x, y = pt
    inside = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi):
            inside = not inside
        j = i
    return inside


def min_dist_to_poly_edges(pt: Pt, poly: list[Pt]) -> float:
    px, py = pt
    best = float("inf")
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        dx, dy = x2 - x1, y2 - y1
        l2 = dx * dx + dy * dy
        if l2 < 1e-9:
            d = math.hypot(px - x1, py - y1)
        else:
            t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / l2))
            d = math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))
        if d < best:
            best = d
    return best


def clamp_pt(pt: Pt, lo: float, hi: float) -> Pt:
    return (max(lo, min(hi, pt[0])), max(lo, min(hi, pt[1])))


def _normals(pts: list[Pt], closed: bool = False) -> list[Pt]:
    n = len(pts)
    norms: list[Pt] = []
    for i in range(n):
        p_prev = pts[(i - 1) % n] if closed else pts[max(0, i - 1)]
        p_next = pts[(i + 1) % n] if closed else pts[min(n - 1, i + 1)]
        tx, ty = p_next[0] - p_prev[0], p_next[1] - p_prev[1]
        ln = math.hypot(tx, ty)
        norms.append((-ty / ln, tx / ln) if ln > 1e-6 else (0.0, 1.0))
    return norms


def _miter_normals(pts: list[Pt], closed: bool = False, max_miter: float = 1.22) -> list[tuple[float, float, float]]:
    n = len(pts)
    out: list[tuple[float, float, float]] = []
    for i in range(n):
        if not closed and i == 0:
            dx, dy = pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]
            ln = math.hypot(dx, dy) or 1.0
            out.append((-dy / ln, dx / ln, 1.0))
            continue
        if not closed and i == n - 1:
            dx, dy = pts[-1][0] - pts[-2][0], pts[-1][1] - pts[-2][1]
            ln = math.hypot(dx, dy) or 1.0
            out.append((-dy / ln, dx / ln, 1.0))
            continue
        p0, p1, p2 = pts[(i - 1) % n], pts[i], pts[(i + 1) % n]
        d1x, d1y = p1[0] - p0[0], p1[1] - p0[1]
        d2x, d2y = p2[0] - p1[0], p2[1] - p1[1]
        l1, l2 = math.hypot(d1x, d1y) or 1.0, math.hypot(d2x, d2y) or 1.0
        n1x, n1y = -d1y / l1, d1x / l1
        n2x, n2y = -d2y / l2, d2x / l2
        mx, my = n1x + n2x, n1y + n2y
        ml = math.hypot(mx, my)
        if ml < 1e-5:
            out.append((n1x, n1y, 1.0))
        else:
            mx, my = mx / ml, my / ml
            dot = max(0.45, mx * n1x + my * n1y)
            out.append((mx, my, min(max_miter, 1.0 / dot)))
    return out


def _seg_intersect(p1: Pt, p2: Pt, p3: Pt, p4: Pt) -> Pt | None:
    x1, y1 = p1
    x2, y2 = p2
    x3, y3 = p3
    x4, y4 = p4
    den = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
    if abs(den) < 1e-9:
        return None
    t = ((x1 - x3) * (y3 - y4) - (y1 - y3) * (x3 - x4)) / den
    u = -((x1 - x2) * (y1 - y3) - (y1 - y2) * (x1 - x3)) / den
    if 0.02 < t < 0.98 and 0.02 < u < 0.98:
        return (x1 + t * (x2 - x1), y1 + t * (y2 - y1))
    return None


def _unfold_closed_offset(poly: list[Pt], max_passes: int = 8) -> list[Pt]:
    pts = list(poly)
    for _ in range(max_passes):
        n = len(pts)
        if n < 6:
            break
        trimmed = False
        for i in range(n):
            a1, a2 = pts[i], pts[(i + 1) % n]
            for span in range(2, min(18, n - 2)):
                j = (i + span) % n
                b1, b2 = pts[j], pts[(j + 1) % n]
                hit = _seg_intersect(a1, a2, b1, b2)
                if hit is not None and span <= n // 2:
                    if i < j:
                        pts = pts[: i + 1] + [hit] + pts[j + 1 :]
                    else:
                        pts = [hit] + pts[j + 1 : i + 1]
                    trimmed = True
                    break
            if trimmed:
                break
        if not trimmed:
            break
    return pts


def _make_organic_blob(
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    tilt_deg: float,
    seed: int,
    sides: int,
    safe_lo: float,
    safe_hi: float,
) -> list[Pt]:
    tilt = math.radians(tilt_deg)
    ct, st = math.cos(tilt), math.sin(tilt)
    pts: list[Pt] = []
    for i in range(sides):
        ang = (i / sides) * 2.0 * math.pi
        rad_jit = 0.78 + 0.44 * (0.5 + 0.5 * _hash_1d(i, seed))
        lx = rx * rad_jit * math.cos(ang)
        ly = ry * rad_jit * math.sin(ang)
        pts.append(clamp_pt((cx + lx * ct - ly * st, cy + lx * st + ly * ct), safe_lo, safe_hi))
    return pts


# ---------------------------------------------------------------------------
# Pure-Vector Oil Pastel Shape Builders
# ---------------------------------------------------------------------------
def _build_single_open_ribbon(
    pts: list[Pt],
    width: float,
    seed: int,
    roughness: float,
    wobble: float,
    taper_ends: float,
    safe_lo: float,
    safe_hi: float,
) -> list[list[Pt]]:
    r_pts, s_vals = resample_polyline(pts, step=0.62, closed=False)
    total = s_vals[-1]
    if len(r_pts) < 2 or total < 0.4:
        return []

    base_norms = _normals(r_pts, closed=False)
    wobbled = [
        (x + nx * smooth_noise_1d(s / 8.5, seed + 101) * wobble, y + ny * smooth_noise_1d(s / 8.5, seed + 101) * wobble)
        for (x, y), (nx, ny), s in zip(r_pts, base_norms, s_vals)
    ]
    mnorms = _miter_normals(wobbled, closed=False, max_miter=1.22)
    half_w = width * 0.5

    left_edge: list[Pt] = []
    right_edge: list[Pt] = []
    for (x, y), (nx, ny, mscale), s in zip(wobbled, mnorms, s_vals):
        u = s / total if total > 0 else 0.5
        end_dist = min(u, 1.0 - u)
        taper = 1.0 - taper_ends * max(0.0, (0.14 - end_dist) / 0.14) ** 1.4
        pressure = 1.0 + 0.08 * smooth_noise_1d(s / 10.0, seed + 211)
        hw = half_w * taper * pressure
        n_left = chalk_tooth(s, seed + 307) * roughness
        n_right = chalk_tooth(s, seed + 509) * roughness
        left_edge.append(clamp_pt((x + nx * max(0.35, hw * mscale + n_left), y + ny * max(0.35, hw * mscale + n_left)), safe_lo, safe_hi))
        right_edge.append(clamp_pt((x - nx * max(0.35, hw * mscale + n_right), y - ny * max(0.35, hw * mscale + n_right)), safe_lo, safe_hi))

    cap_r = half_w * (1.0 - taper_ends) * 0.84
    end_cap: list[Pt] = []
    ex, ey = wobbled[-1]
    tx, ty = wobbled[-1][0] - wobbled[-2][0], wobbled[-1][1] - wobbled[-2][1]
    tl = math.hypot(tx, ty) or 1.0
    tx, ty = tx / tl, ty / tl
    enx, eny = -ty, tx
    for k in range(1, 5):
        ang = (k / 5.0) * math.pi
        jit = 1.0 + 0.22 * smooth_noise_1d(k * 1.7, seed + 701)
        end_cap.append(clamp_pt((ex + (enx * math.cos(ang) + tx * math.sin(ang) * 0.68) * cap_r * jit,
                                 ey + (eny * math.cos(ang) + ty * math.sin(ang) * 0.68) * cap_r * jit), safe_lo, safe_hi))

    start_cap: list[Pt] = []
    sx, sy = wobbled[0]
    stx, sty = wobbled[0][0] - wobbled[1][0], wobbled[0][1] - wobbled[1][1]
    stl = math.hypot(stx, sty) or 1.0
    stx, sty = stx / stl, sty / stl
    snx, sny = -sty, stx
    for k in range(1, 5):
        ang = (k / 5.0) * math.pi
        jit = 1.0 + 0.22 * smooth_noise_1d(k * 1.9, seed + 809)
        start_cap.append(clamp_pt((sx + (snx * math.cos(ang) + stx * math.sin(ang) * 0.68) * cap_r * jit,
                                   sy + (sny * math.cos(ang) + sty * math.sin(ang) * 0.68) * cap_r * jit), safe_lo, safe_hi))

    ribbon = left_edge + end_cap + list(reversed(right_edge)) + start_cap
    polys = [ribbon]

    rng = DeterministicRNG(seed + 919)
    if width >= 3.5 and total >= 11.0:
        n_pores = max(1, min(3, int(total // 15)))
        for _ in range(n_pores):
            idx = int(rng.uniform(0.18, 0.82) * (len(wobbled) - 1))
            px, py = wobbled[idx]
            nx, ny, _ = mnorms[idx]
            off = rng.uniform(-half_w * 0.34, half_w * 0.34)
            cx, cy = px + nx * off, py + ny * off
            if point_in_poly((cx, cy), ribbon) and min_dist_to_poly_edges((cx, cy), ribbon) > 0.65:
                pr = rng.uniform(0.24, 0.42)
                polys.append(_make_organic_blob(cx, cy, pr, pr * rng.uniform(0.65, 1.35), rng.uniform(0, 180), seed + idx * 17, 6, safe_lo, safe_hi))

    if total >= 8.0:
        frng = DeterministicRNG(seed + 1103)
        if frng.uniform() < 0.65:
            dist = cap_r * frng.uniform(0.88, 1.18)
            side = frng.uniform(-cap_r * 0.5, cap_r * 0.5)
            fx = ex + tx * dist - ty * side
            fy = ey + ty * dist + tx * side
            if safe_lo + 0.4 <= fx <= safe_hi - 0.4 and safe_lo + 0.4 <= fy <= safe_hi - 0.4:
                ang_deg = math.degrees(math.atan2(ty, tx))
                polys.append(_make_organic_blob(fx, fy, 0.42, 0.24, ang_deg, seed + 1123, 5, safe_lo, safe_hi))

    return polys


def build_chalk_open_strokes(
    pts: list[Pt],
    width: float,
    seed: int,
    roughness: float = 0.60,
    wobble: float = 0.24,
    taper_ends: float = 0.20,
    safe_lo: float = 4.15,
    safe_hi: float = 43.85,
) -> list[list[list[Pt]]]:
    segs = _split_sharp_open_polyline(pts, min_angle_deg=105.0)
    groups: list[list[list[Pt]]] = []
    for k, seg in enumerate(segs):
        eff_taper = taper_ends if len(segs) == 1 else min(taper_ends, 0.12)
        grp = _build_single_open_ribbon(
            seg, width=width, seed=seed + k * 419, roughness=roughness, wobble=wobble, taper_ends=eff_taper, safe_lo=safe_lo, safe_hi=safe_hi
        )
        if grp:
            groups.append(grp)
    return groups


def build_chalk_closed_stroke(
    pts: list[Pt],
    width: float,
    seed: int,
    roughness: float = 0.60,
    wobble: float = 0.28,
    safe_lo: float = 4.15,
    safe_hi: float = 43.85,
) -> list[list[Pt]]:
    r_pts, s_vals = resample_polyline(pts, step=0.62, closed=True)
    total = polyline_length(r_pts, closed=True)
    if len(r_pts) < 6 or total < 2.0:
        return []
    if signed_area(r_pts) < 0:
        r_pts = list(reversed(r_pts))
        r_pts, s_vals = resample_polyline(r_pts, step=0.62, closed=True)

    base_norms = _normals(r_pts, closed=True)
    p_wob = max(4, int(round(total / 10.0)))
    wobbled = [
        (x + nx * smooth_noise_1d((s / total) * p_wob, seed + 109, period=p_wob) * wobble,
         y + ny * smooth_noise_1d((s / total) * p_wob, seed + 109, period=p_wob) * wobble)
        for (x, y), (nx, ny), s in zip(r_pts, base_norms, s_vals)
    ]
    mnorms = _miter_normals(wobbled, closed=True, max_miter=1.22)
    half_w = width * 0.5
    p_press = max(3, int(round(total / 14.0)))

    cand_a: list[Pt] = []
    cand_b: list[Pt] = []
    for (x, y), (nx, ny, mscale), s in zip(wobbled, mnorms, s_vals):
        press = 1.0 + 0.08 * smooth_noise_1d((s / total) * p_press, seed + 223, period=p_press)
        hw = half_w * press
        n_a = chalk_tooth(s, seed + 331, closed_len=total) * roughness
        n_b = chalk_tooth(s, seed + 547, closed_len=total) * roughness
        cand_a.append(clamp_pt((x + nx * max(0.35, hw * mscale + n_a), y + ny * max(0.35, hw * mscale + n_a)), safe_lo, safe_hi))
        cand_b.append(clamp_pt((x - nx * max(0.35, hw * mscale + n_b), y - ny * max(0.35, hw * mscale + n_b)), safe_lo, safe_hi))

    outer, inner = (cand_a, cand_b) if abs(signed_area(cand_a)) >= abs(signed_area(cand_b)) else (cand_b, cand_a)
    inner = _unfold_closed_offset(inner)
    outer = _unfold_closed_offset(outer)
    polys = [outer, inner]

    rng = DeterministicRNG(seed + 977)
    if width >= 3.5:
        n_pores = max(2, min(5, int(total // 22)))
        for k in range(n_pores):
            idx = int(((k + rng.uniform(0.2, 0.8)) / n_pores) * len(wobbled)) % len(wobbled)
            px, py = wobbled[idx]
            nx, ny, _ = mnorms[idx]
            off = rng.uniform(-half_w * 0.28, half_w * 0.28)
            cx, cy = px + nx * off, py + ny * off
            if point_in_poly((cx, cy), outer) and not point_in_poly((cx, cy), inner):
                if min_dist_to_poly_edges((cx, cy), inner) > 0.75 and min_dist_to_poly_edges((cx, cy), outer) > 0.75:
                    pr = rng.uniform(0.24, 0.42)
                    polys.append(_make_organic_blob(cx, cy, pr, pr * rng.uniform(0.7, 1.35), rng.uniform(0, 180), seed + k * 53, 6, safe_lo, safe_hi))

    for k in range(2):
        idx = int(rng.uniform(0.0, 1.0) * len(outer)) % len(outer)
        ox, oy = outer[idx]
        wx, wy = wobbled[idx]
        dx, dy = ox - wx, oy - wy
        dl = math.hypot(dx, dy) or 1.0
        fx = ox + (dx / dl) * rng.uniform(0.28, 0.52)
        fy = oy + (dy / dl) * rng.uniform(0.28, 0.52)
        if safe_lo + 0.4 <= fx <= safe_hi - 0.4 and safe_lo + 0.4 <= fy <= safe_hi - 0.4:
            ang_deg = math.degrees(math.atan2(dx, -dy))
            polys.append(_make_organic_blob(fx, fy, 0.40, 0.22, ang_deg, seed + 1400 + k * 31, 5, safe_lo, safe_hi))

    return polys


def build_chalk_filled_shape(
    pts: list[Pt],
    seed: int,
    roughness: float = 0.62,
    wobble: float = 0.28,
    cutouts: list[list[Pt]] | None = None,
    pores: int = 5,
    flecks: int = 2,
    safe_lo: float = 4.15,
    safe_hi: float = 43.85,
) -> list[list[Pt]]:
    r_pts, s_vals = resample_polyline(pts, step=0.62, closed=True)
    total = polyline_length(r_pts, closed=True)
    if len(r_pts) < 4:
        return []
    if signed_area(r_pts) < 0:
        r_pts = list(reversed(r_pts))
        r_pts, s_vals = resample_polyline(r_pts, step=0.62, closed=True)

    norms = _normals(r_pts, closed=True)
    p_wob = max(4, int(round(total / 10.0)))
    outer = [
        clamp_pt((x + nx * (smooth_noise_1d((s / total) * p_wob, seed + 131, period=p_wob) * wobble + chalk_tooth(s, seed + 353, closed_len=total) * roughness),
                  y + ny * (smooth_noise_1d((s / total) * p_wob, seed + 131, period=p_wob) * wobble + chalk_tooth(s, seed + 353, closed_len=total) * roughness)),
                 safe_lo, safe_hi)
        for (x, y), (nx, ny), s in zip(r_pts, norms, s_vals)
    ]
    outer = _unfold_closed_offset(outer)
    polys = [outer]

    cutout_polys: list[list[Pt]] = []
    for c_idx, c_pts in enumerate(cutouts or []):
        cr, cs = resample_polyline(c_pts, step=0.62, closed=True)
        ctot = polyline_length(cr, closed=True)
        if len(cr) < 4:
            continue
        cnorms = _normals(cr, closed=True)
        cpoly = [
            clamp_pt((x + nx * chalk_tooth(s, seed + 601 + c_idx * 97, closed_len=ctot) * (roughness * 0.85),
                      y + ny * chalk_tooth(s, seed + 601 + c_idx * 97, closed_len=ctot) * (roughness * 0.85)),
                     safe_lo, safe_hi)
            for (x, y), (nx, ny), s in zip(cr, cnorms, cs)
        ]
        polys.append(cpoly)
        cutout_polys.append(cpoly)

    if pores > 0:
        xs, ys = [p[0] for p in outer], [p[1] for p in outer]
        min_x, max_x, min_y, max_y = min(xs), max(xs), min(ys), max(ys)
        rng = DeterministicRNG(seed + 1013)
        placed, tries = 0, 0
        while placed < pores and tries < pores * 28:
            tries += 1
            px, py = rng.uniform(min_x + 1.5, max_x - 1.5), rng.uniform(min_y + 1.5, max_y - 1.5)
            if not point_in_poly((px, py), outer) or min_dist_to_poly_edges((px, py), outer) < 1.15:
                continue
            if any(point_in_poly((px, py), cp) or min_dist_to_poly_edges((px, py), cp) < 1.35 for cp in cutout_polys):
                continue
            pr = rng.uniform(0.28, 0.50)
            polys.append(_make_organic_blob(px, py, pr, pr * rng.uniform(0.65, 1.4), rng.uniform(0, 180), seed + 1500 + tries * 19, 6, safe_lo, safe_hi))
            placed += 1

    if flecks > 0:
        rng = DeterministicRNG(seed + 1777)
        cx_avg = sum(p[0] for p in outer) / len(outer)
        cy_avg = sum(p[1] for p in outer) / len(outer)
        for k in range(flecks):
            idx = int(rng.uniform(0.0, 1.0) * len(outer)) % len(outer)
            ox, oy = outer[idx]
            dx, dy = ox - cx_avg, oy - cy_avg
            dl = math.hypot(dx, dy) or 1.0
            fx = ox + (dx / dl) * rng.uniform(0.28, 0.55)
            fy = oy + (dy / dl) * rng.uniform(0.28, 0.55)
            if safe_lo + 0.4 <= fx <= safe_hi - 0.4 and safe_lo + 0.4 <= fy <= safe_hi - 0.4:
                ang_deg = math.degrees(math.atan2(dx, -dy))
                polys.append(_make_organic_blob(fx, fy, 0.42, 0.24, ang_deg, seed + 1900 + k * 29, 5, safe_lo, safe_hi))

    return polys


def build_chalk_dot(
    cx: float, cy: float, r: float, seed: int, roughness: float = 0.46, safe_lo: float = 4.15, safe_hi: float = 43.85
) -> list[list[Pt]]:
    pts = sample_ellipse(cx, cy, r, r * (0.92 + 0.16 * (seed % 7) / 7.0), 0, 360, steps=18, tilt_deg=(seed % 180))
    return build_chalk_filled_shape(pts[:-1], seed=seed, roughness=roughness, wobble=0.14, pores=0, flecks=0, safe_lo=safe_lo, safe_hi=safe_hi)


# ---------------------------------------------------------------------------
# SVG Emitter & CLI Runner
# ---------------------------------------------------------------------------
def _fmt(v: float) -> str:
    s = f"{v:.1f}"
    return "0" if s in {"-0.0", "0.0"} else (s[:-2] if s.endswith(".0") else s)


def polys_to_path_d(polys: list[list[Pt]]) -> str:
    chunks: list[str] = []
    for poly in polys:
        if len(poly) < 3:
            continue
        p0 = poly[0]
        parts = [f"M{_fmt(p0[0])} {_fmt(p0[1])}"]
        for px, py in poly[1:]:
            parts.append(f"L{_fmt(px)} {_fmt(py)}")
        parts.append("Z")
        chunks.append("".join(parts))
    return "".join(chunks)


def compile_icon_svg(icon_def: dict[str, Any], theme: str = "light") -> str:
    palette = PALETTE_LIGHT if theme == "light" else PALETTE_DARK
    slug = icon_def["slug"]
    base_seed = _seed_int(slug)
    safe_lo = float(icon_def.get("safe_inset", 4.0)) + 0.15
    safe_hi = 48.0 - safe_lo

    defs_lines: list[str] = []
    path_lines: list[str] = []

    for l_idx, layer in enumerate(icon_def["layers"]):
        col_spec = layer["color"]
        if isinstance(col_spec, dict) and "gradient" in col_spec:
            gid = f"g{l_idx + 1}"
            c_stops = [palette.get(c, c) for c in col_spec["gradient"]]
            x1, y1, x2, y2 = col_spec.get("coords", (6, 42, 42, 6))
            stops_xml = "".join(
                f'<stop offset="{int(round(i / max(1, len(c_stops) - 1) * 100))}%" stop-color="{c}"/>'
                for i, c in enumerate(c_stops)
            )
            defs_lines.append(
                f'<linearGradient id="{gid}" gradientUnits="userSpaceOnUse" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}">{stops_xml}</linearGradient>'
            )
            fill_attr = f"url(#{gid})"
        else:
            fill_attr = palette.get(str(col_spec), str(col_spec))

        for s_idx, shp in enumerate(layer["shapes"]):
            s_seed = base_seed + l_idx * 1009 + s_idx * 257
            kind = shp["kind"]
            rough = float(shp.get("roughness", 0.58))
            wob = float(shp.get("wobble", 0.24))

            if kind == "stroke":
                pts = resolve_geometry(shp["pts"])
                w = float(shp.get("width", 3.8))
                if shp.get("closed", False):
                    grp = build_chalk_closed_stroke(pts, width=w, seed=s_seed, roughness=rough, wobble=wob, safe_lo=safe_lo, safe_hi=safe_hi)
                    d_str = polys_to_path_d(grp)
                    if d_str:
                        path_lines.append(f'  <path d="{d_str}" fill="{fill_attr}" fill-rule="evenodd"/>')
                else:
                    groups = build_chalk_open_strokes(
                        pts, width=w, seed=s_seed, roughness=rough, wobble=wob, taper_ends=float(shp.get("taper", 0.20)), safe_lo=safe_lo, safe_hi=safe_hi
                    )
                    for grp in groups:
                        d_str = polys_to_path_d(grp)
                        if d_str:
                            path_lines.append(f'  <path d="{d_str}" fill="{fill_attr}" fill-rule="evenodd"/>')
            elif kind == "fill":
                pts = resolve_geometry(shp["pts"])
                cutouts = [resolve_geometry(c) for c in shp.get("cutouts", [])]
                grp = build_chalk_filled_shape(
                    pts,
                    seed=s_seed,
                    roughness=rough,
                    wobble=wob,
                    cutouts=cutouts,
                    pores=int(shp.get("pores", 5)),
                    flecks=int(shp.get("flecks", 2)),
                    safe_lo=safe_lo,
                    safe_hi=safe_hi,
                )
                d_str = polys_to_path_d(grp)
                if d_str:
                    path_lines.append(f'  <path d="{d_str}" fill="{fill_attr}" fill-rule="evenodd"/>')
            elif kind == "dot":
                grp = build_chalk_dot(
                    float(shp["cx"]),
                    float(shp["cy"]),
                    float(shp["r"]),
                    seed=s_seed,
                    roughness=float(shp.get("roughness", 0.45)),
                    safe_lo=safe_lo,
                    safe_hi=safe_hi,
                )
                d_str = polys_to_path_d(grp)
                if d_str:
                    path_lines.append(f'  <path d="{d_str}" fill="{fill_attr}" fill-rule="evenodd"/>')

    out = ['<svg width="48" height="48" viewBox="0 0 48 48" fill="none" xmlns="http://www.w3.org/2000/svg">']
    if defs_lines:
        out.append("  <defs>")
        for dl in defs_lines:
            out.append(f"    {dl}")
        out.append("  </defs>")
    out.extend(path_lines)
    out.append("</svg>\n")
    return "\n".join(out)


def main() -> int:
    ap = argparse.ArgumentParser(description="Compile declarative JSON icon definitions into pure-vector Oil Pastel SVGs.")
    ap.add_argument("spec_json", help="Path to a JSON file containing one icon object or a list of icon objects")
    ap.add_argument("--out-light", required=True, help="Output directory for light-paper theme SVGs")
    ap.add_argument("--out-dark", default=None, help="Optional output directory for dark-chalkboard theme SVGs")
    args = ap.parse_args()

    data = json.loads(Path(args.spec_json).read_text(encoding="utf-8"))
    items = data if isinstance(data, list) else [data]

    out_light = Path(args.out_light)
    out_light.mkdir(parents=True, exist_ok=True)
    out_dark = Path(args.out_dark) if args.out_dark else None
    if out_dark:
        out_dark.mkdir(parents=True, exist_ok=True)

    for item in items:
        slug = item["slug"]
        svg_l = compile_icon_svg(item, theme="light")
        (out_light / f"{slug}.svg").write_text(svg_l, encoding="utf-8")
        if out_dark:
            svg_d = compile_icon_svg(item, theme="dark")
            (out_dark / f"{slug}.svg").write_text(svg_d, encoding="utf-8")
        print(f"OK: compiled {slug}.svg ({len(svg_l.encode('utf-8'))} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
