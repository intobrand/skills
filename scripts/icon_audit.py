#!/usr/bin/env python3
"""
icon_audit.py — Zero-Dependency SVG Icon Engineering Auditor
Self-contained Python 3 validator suitable for both design validation and client icon skill packages.

Checks SVG files for vector purity, style consistency, and canvas hygiene:
  - Valid square viewBox
  - Zero forbidden elements (<image>, <foreignObject>, <script>, <iframe>, <video>, <audio>)
  - Zero external HTTP(S) references or embedded raster data URIs
  - Zero full-canvas opaque backdrop rectangles (icons must be transparent)
  - Zero fake-hole white solid fills covering silhouettes (configurable for multicolor/expressive)
  - Style-profile checks: line-rounded, line-sharp, solid, duotone, expressive (plus legacy aliases)
  - Primitive node-count budget & heuristic bounding-box / safe-area check
  - Supports individual files or whole directories (recursive *.svg scan)
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

PRIMITIVE_TAGS = {"path", "rect", "circle", "ellipse", "polygon", "polyline", "line"}
FORBIDDEN_TAGS = {"image", "foreignObject", "script", "iframe", "video", "audio"}
WHITE_HEXES = {"#fff", "#ffffff", "white", "rgb(255,255,255)"}
MODE_ALIASES = {
    "ui": "line-rounded",
    "line-rounded-32": "line-rounded",
    "line-sharp-32": "line-sharp",
}
VALID_MODES = [
    "line-rounded",
    "line-sharp",
    "solid",
    "duotone",
    "expressive",
    "ui",
    "line-rounded-32",
    "line-sharp-32",
]


def local_name(tag: str) -> str:
    return tag.split("}", 1)[-1] if "}" in tag else tag


def parse_viewbox(vb: str | None) -> tuple[float, float, float, float] | None:
    if not vb:
        return None
    parts = re.split(r"[\s,]+", vb.strip())
    if len(parts) != 4:
        return None
    try:
        return (float(parts[0]), float(parts[1]), float(parts[2]), float(parts[3]))
    except ValueError:
        return None


def _parse_float(val: str | None) -> float | None:
    if val is None:
        return None
    m = re.match(r"^\s*([-+]?(?:\d+\.?\d*|\.\d+))", val)
    return float(m.group(1)) if m else None


def _estimate_path_bbox(d: str) -> tuple[float, float, float, float] | None:
    """Lightweight heuristic bounding box for absolute/relative SVG path commands."""
    tokens = re.findall(r"[A-Za-z]|[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?", d)
    if not tokens:
        return None
    xs: list[float] = []
    ys: list[float] = []
    cx, cy = 0.0, 0.0
    sx, sy = 0.0, 0.0
    idx = 0
    cmd = ""

    def next_num() -> float | None:
        nonlocal idx
        if idx >= len(tokens):
            return None
        try:
            v = float(tokens[idx])
            idx += 1
            return v
        except ValueError:
            return None

    while idx < len(tokens):
        if re.match(r"^[A-Za-z]$", tokens[idx]):
            cmd = tokens[idx]
            idx += 1
            if cmd in {"Z", "z"}:
                cx, cy = sx, sy
                continue
        if not cmd:
            break

        if cmd in {"M", "L", "T"}:
            x, y = next_num(), next_num()
            if x is None or y is None:
                break
            cx, cy = x, y
            if cmd == "M":
                sx, sy = cx, cy
                cmd = "L"
            xs.append(cx)
            ys.append(cy)
        elif cmd in {"m", "l", "t"}:
            dx, dy = next_num(), next_num()
            if dx is None or dy is None:
                break
            cx += dx
            cy += dy
            if cmd == "m":
                sx, sy = cx, cy
                cmd = "l"
            xs.append(cx)
            ys.append(cy)
        elif cmd == "H":
            x = next_num()
            if x is None:
                break
            cx = x
            xs.append(cx)
            ys.append(cy)
        elif cmd == "h":
            dx = next_num()
            if dx is None:
                break
            cx += dx
            xs.append(cx)
            ys.append(cy)
        elif cmd == "V":
            y = next_num()
            if y is None:
                break
            cy = y
            xs.append(cx)
            ys.append(cy)
        elif cmd == "v":
            dy = next_num()
            if dy is None:
                break
            cy += dy
            xs.append(cx)
            ys.append(cy)
        elif cmd in {"C", "S", "Q"}:
            pairs = 3 if cmd == "C" else 2
            ok = True
            for _ in range(pairs):
                x, y = next_num(), next_num()
                if x is None or y is None:
                    ok = False
                    break
                xs.append(x)
                ys.append(y)
                cx, cy = x, y
            if not ok:
                break
        elif cmd in {"c", "s", "q"}:
            pairs = 3 if cmd == "c" else 2
            bx, by = cx, cy
            ok = True
            for p_i in range(pairs):
                dx, dy = next_num(), next_num()
                if dx is None or dy is None:
                    ok = False
                    break
                px, py = bx + dx, by + dy
                xs.append(px)
                ys.append(py)
                if p_i == pairs - 1:
                    cx, cy = px, py
            if not ok:
                break
        elif cmd in {"A", "a"}:
            vals = [next_num() for _ in range(7)]
            if any(v is None for v in vals):
                break
            ex, ey = float(vals[5]), float(vals[6])  # type: ignore[arg-type]
            if cmd == "A":
                cx, cy = ex, ey
            else:
                cx += ex
                cy += ey
            xs.append(cx)
            ys.append(cy)
        else:
            idx += 1

    if not xs or not ys:
        return None
    return (min(xs), min(ys), max(xs), max(ys))


def _estimate_svg_bbox(root: ET.Element, default_sw: float) -> tuple[float, float, float, float] | None:
    """Estimate outer ink bounds (including half stroke width) for untransformed primitives."""
    min_x, min_y = float("inf"), float("inf")
    max_x, max_y = float("-inf"), float("-inf")
    found = False

    def expand(x0: float, y0: float, x1: float, y1: float, pad: float) -> None:
        nonlocal min_x, min_y, max_x, max_y, found
        found = True
        min_x = min(min_x, x0 - pad)
        min_y = min(min_y, y0 - pad)
        max_x = max(max_x, x1 + pad)
        max_y = max(max_y, y1 + pad)

    for elem in root.iter():
        tag = local_name(elem.tag)
        if tag not in PRIMITIVE_TAGS:
            continue
        if elem.attrib.get("transform"):
            continue
        stroke = (elem.attrib.get("stroke") or root.attrib.get("stroke") or "none").strip().lower()
        sw = _parse_float(elem.attrib.get("stroke-width"))
        if sw is None:
            sw = default_sw if stroke not in {"none", "transparent", ""} else 0.0
        pad = sw / 2.0 if stroke not in {"none", "transparent", ""} else 0.0

        if tag == "rect":
            x = _parse_float(elem.attrib.get("x")) or 0.0
            y = _parse_float(elem.attrib.get("y")) or 0.0
            w = _parse_float(elem.attrib.get("width"))
            h = _parse_float(elem.attrib.get("height"))
            if w is not None and h is not None:
                expand(x, y, x + w, y + h, pad)
        elif tag == "circle":
            cx = _parse_float(elem.attrib.get("cx")) or 0.0
            cy = _parse_float(elem.attrib.get("cy")) or 0.0
            r = _parse_float(elem.attrib.get("r"))
            if r is not None:
                expand(cx - r, cy - r, cx + r, cy + r, pad)
        elif tag == "ellipse":
            cx = _parse_float(elem.attrib.get("cx")) or 0.0
            cy = _parse_float(elem.attrib.get("cy")) or 0.0
            rx = _parse_float(elem.attrib.get("rx"))
            ry = _parse_float(elem.attrib.get("ry"))
            if rx is not None and ry is not None:
                expand(cx - rx, cy - ry, cx + rx, cy + ry, pad)
        elif tag == "line":
            x1 = _parse_float(elem.attrib.get("x1"))
            y1 = _parse_float(elem.attrib.get("y1"))
            x2 = _parse_float(elem.attrib.get("x2"))
            y2 = _parse_float(elem.attrib.get("y2"))
            if None not in {x1, y1, x2, y2}:
                expand(min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2), pad)  # type: ignore[type-var]
        elif tag in {"polyline", "polygon"}:
            nums = [float(n) for n in re.findall(r"[-+]?(?:\d+\.?\d*|\.\d+)", elem.attrib.get("points", ""))]
            if len(nums) >= 2:
                pxs = nums[0::2]
                pys = nums[1::2]
                expand(min(pxs), min(pys), max(pxs), max(pys), pad)
        elif tag == "path":
            bb = _estimate_path_bbox(elem.attrib.get("d", ""))
            if bb is not None:
                expand(bb[0], bb[1], bb[2], bb[3], pad)

    return (round(min_x, 2), round(min_y, 2), round(max_x, 2), round(max_y, 2)) if found else None


def _parse_path_subpaths(d: str) -> list[dict[str, Any]]:
    """Extract ordered anchor points and closed status for each subpath in a path `d` attribute."""
    tokens = re.findall(r"[A-Za-z]|[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?", d)
    idx, cmd = 0, ""
    cx = cy = sx = sy = 0.0
    subpaths: list[dict[str, Any]] = []
    cur: dict[str, Any] | None = None

    def next_num() -> float | None:
        nonlocal idx
        if idx >= len(tokens):
            return None
        try:
            v = float(tokens[idx])
            idx += 1
            return v
        except ValueError:
            return None

    while idx < len(tokens):
        if re.match(r"^[A-Za-z]$", tokens[idx]):
            cmd = tokens[idx]
            idx += 1
            if cmd in {"Z", "z"}:
                if cur is not None:
                    cur["pts"].append((sx, sy))
                    cur["closed"] = True
                    cx, cy = sx, sy
                continue
        if not cmd:
            break

        if cmd in {"M", "L", "T"}:
            x, y = next_num(), next_num()
            if x is None or y is None:
                break
            if cmd == "M":
                cur = {"pts": [(x, y)], "closed": False}
                subpaths.append(cur)
                sx, sy = x, y
                cmd = "L"
            elif cur is not None:
                cur["pts"].append((x, y))
            cx, cy = x, y
        elif cmd in {"m", "l", "t"}:
            dx, dy = next_num(), next_num()
            if dx is None or dy is None:
                break
            nx, ny = cx + dx, cy + dy
            if cmd == "m":
                cur = {"pts": [(nx, ny)], "closed": False}
                subpaths.append(cur)
                sx, sy = nx, ny
                cmd = "l"
            elif cur is not None:
                cur["pts"].append((nx, ny))
            cx, cy = nx, ny
        elif cmd == "H":
            x = next_num()
            if x is None:
                break
            cx = x
            if cur is not None:
                cur["pts"].append((cx, cy))
        elif cmd == "h":
            dx = next_num()
            if dx is None:
                break
            cx += dx
            if cur is not None:
                cur["pts"].append((cx, cy))
        elif cmd == "V":
            y = next_num()
            if y is None:
                break
            cy = y
            if cur is not None:
                cur["pts"].append((cx, cy))
        elif cmd == "v":
            dy = next_num()
            if dy is None:
                break
            cy += dy
            if cur is not None:
                cur["pts"].append((cx, cy))
        elif cmd in {"A", "a"}:
            vals = [next_num() for _ in range(7)]
            if any(v is None for v in vals):
                break
            ex, ey = float(vals[5]), float(vals[6])  # type: ignore[arg-type]
            if cmd == "a":
                ex, ey = cx + ex, cy + ey
            if cur is not None:
                cur["pts"].append((ex, ey))
            cx, cy = ex, ey
        elif cmd in {"C", "S", "Q", "c", "s", "q"}:
            pairs = 3 if cmd in {"C", "c"} else 2
            bx, by = cx, cy
            ok = True
            for p_i in range(pairs):
                x, y = next_num(), next_num()
                if x is None or y is None:
                    ok = False
                    break
                if cmd.islower():
                    x, y = bx + x, by + y
                if p_i == pairs - 1:
                    if cur is not None:
                        cur["pts"].append((x, y))
                    cx, cy = x, y
            if not ok:
                break
        else:
            idx += 1

    return subpaths


def _pt_seg_dist(px: float, py: float, x1: float, y1: float, x2: float, y2: float) -> tuple[float, float]:
    dx, dy = x2 - x1, y2 - y1
    l2 = dx * dx + dy * dy
    if l2 < 1e-9:
        return math.hypot(px - x1, py - y1), 0.0
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / l2))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy)), t


def _audit_micro_craft(
    root: ET.Element,
    default_sw: float,
    root_cap: str,
) -> tuple[list[str], list[str]]:
    """Detect disconnected butt-capped stroke corners, stepped shoulders, and micro-sliver corner gaps."""
    mc_errors: list[str] = []
    mc_warnings: list[str] = []

    open_ends: list[tuple[int, tuple[float, float], tuple[float, float], float, str]] = []
    stroked_corners: list[tuple[tuple[float, float], tuple[float, float], tuple[float, float], float]] = []
    stroked_segs: list[tuple[float, float, float, float, float]] = []
    filled_circles: list[tuple[float, float, float]] = []

    def _unit_dir(p_from: tuple[float, float], p_to: tuple[float, float]) -> tuple[float, float]:
        dx, dy = p_to[0] - p_from[0], p_to[1] - p_from[1]
        ln = math.hypot(dx, dy)
        return (dx / ln, dy / ln) if ln > 1e-6 else (0.0, 0.0)

    sp_uid = 0
    for elem in root.iter():
        tag = local_name(elem.tag)
        if tag not in PRIMITIVE_TAGS or elem.attrib.get("transform"):
            continue
        stroke = (elem.attrib.get("stroke") or root.attrib.get("stroke") or "none").strip().lower()
        fill = (elem.attrib.get("fill") or "").strip().lower()
        has_stroke = stroke not in {"none", "transparent", ""}
        has_fill = fill not in {"none", "transparent", ""}

        if has_stroke:
            sw = _parse_float(elem.attrib.get("stroke-width"))
            if sw is None:
                sw = default_sw
            cap = (elem.attrib.get("stroke-linecap") or root_cap or "butt").strip().lower()
            if tag == "line":
                x1 = _parse_float(elem.attrib.get("x1"))
                y1 = _parse_float(elem.attrib.get("y1"))
                x2 = _parse_float(elem.attrib.get("x2"))
                y2 = _parse_float(elem.attrib.get("y2"))
                if None not in {x1, y1, x2, y2}:
                    sp_uid += 1
                    p_a, p_b = (x1, y1), (x2, y2)
                    open_ends.append((sp_uid, p_a, _unit_dir(p_a, p_b), sw, cap))  # type: ignore[arg-type]
                    open_ends.append((sp_uid, p_b, _unit_dir(p_b, p_a), sw, cap))  # type: ignore[arg-type]
                    stroked_segs.append((x1, y1, x2, y2, sw))  # type: ignore[arg-type]
            elif tag == "path":
                for sp in _parse_path_subpaths(elem.attrib.get("d", "")):
                    pts = sp["pts"]
                    if len(pts) < 2:
                        continue
                    sp_uid += 1
                    if not sp["closed"]:
                        open_ends.append((sp_uid, pts[0], _unit_dir(pts[0], pts[1]), sw, cap))
                        open_ends.append((sp_uid, pts[-1], _unit_dir(pts[-1], pts[-2]), sw, cap))
                    for a, b in zip(pts, pts[1:]):
                        stroked_segs.append((a[0], a[1], b[0], b[1], sw))
                    for a, v, b in zip(pts, pts[1:], pts[2:]):
                        stroked_corners.append((a, v, b, sw))
            elif tag in {"polyline", "polygon"}:
                nums = [float(n) for n in re.findall(r"[-+]?(?:\d+\.?\d*|\.\d+)", elem.attrib.get("points", ""))]
                pts = [(nums[i], nums[i + 1]) for i in range(0, len(nums) - 1, 2)]
                if len(pts) >= 2:
                    sp_uid += 1
                    if tag == "polyline":
                        open_ends.append((sp_uid, pts[0], _unit_dir(pts[0], pts[1]), sw, cap))
                        open_ends.append((sp_uid, pts[-1], _unit_dir(pts[-1], pts[-2]), sw, cap))
                    else:
                        pts = pts + [pts[0]]
                    for a, b in zip(pts, pts[1:]):
                        stroked_segs.append((a[0], a[1], b[0], b[1], sw))
                    for a, v, b in zip(pts, pts[1:], pts[2:]):
                        stroked_corners.append((a, v, b, sw))
        elif has_fill and tag == "circle":
            cx = _parse_float(elem.attrib.get("cx"))
            cy = _parse_float(elem.attrib.get("cy"))
            r = _parse_float(elem.attrib.get("r"))
            if None not in {cx, cy, r}:
                filled_circles.append((cx, cy, r))  # type: ignore[arg-type]

    # 1. Disconnected or near-coincident butt-capped stroke endpoints (corner notches / stepped shoulders)
    seen_pairs: set[tuple[int, int]] = set()
    for i in range(len(open_ends)):
        for j in range(i + 1, len(open_ends)):
            id1, p1, t1, sw1, cap1 = open_ends[i]
            id2, p2, t2, sw2, cap2 = open_ends[j]
            if id1 == id2:
                continue
            if cap1 != "butt" and cap2 != "butt":
                continue
            key = (min(id1, id2), max(id1, id2))
            d = math.hypot(p1[0] - p2[0], p1[1] - p2[1])
            near_limit = min(2.2, max(sw1, sw2) * 0.65)
            collinear = abs(t1[0] * t2[0] + t1[1] * t2[1]) > 0.96
            if d <= 0.5 and not collinear:
                mc_errors.append(
                    f"Disconnected butt-capped strokes meet at ({p1[0]:.1f}, {p1[1]:.1f}) — "
                    f"merge into a single continuous <path> with stroke-linejoin to eliminate corner notches/steps."
                )
            elif 0.5 < d <= near_limit and key not in seen_pairs:
                seen_pairs.add(key)
                mc_warnings.append(
                    f"Near-coincident butt-capped endpoints (d={d:.2f}px) near ({p1[0]:.1f}, {p1[1]:.1f}) & "
                    f"({p2[0]:.1f}, {p2[1]:.1f}) — inspect at 10x zoom for stepped shoulders or protruding stubs."
                )

    # 2. Micro-sliver corner pocket between filled circle and stroked sharp/right V-corner
    for cx, cy, r in filled_circles:
        for a, v, b, sw in stroked_corners:
            u1x, u1y = a[0] - v[0], a[1] - v[1]
            u2x, u2y = b[0] - v[0], b[1] - v[1]
            l1, l2 = math.hypot(u1x, u1y), math.hypot(u2x, u2y)
            if l1 < 1e-3 or l2 < 1e-3:
                continue
            u1x, u1y = u1x / l1, u1y / l1
            u2x, u2y = u2x / l2, u2y / l2
            dot = max(-1.0, min(1.0, u1x * u2x + u1y * u2y))
            theta = math.acos(dot)
            if not (math.radians(20) <= theta <= math.radians(115)):
                continue
            bx, by = u1x + u2x, u1y + u2y
            bl = math.hypot(bx, by)
            if bl < 1e-3:
                continue
            bx, by = bx / bl, by / bl
            # Circle must lie on the interior side of the corner
            if (cx - v[0]) * bx + (cy - v[1]) * by <= 0:
                continue
            d1, _ = _pt_seg_dist(cx, cy, a[0], a[1], v[0], v[1])
            d2, _ = _pt_seg_dist(cx, cy, v[0], v[1], b[0], b[1])
            if d1 <= r + sw / 2.0 + 1.2 and d2 <= r + sw / 2.0 + 1.2:
                miter_offset = (sw / 2.0) / math.sin(theta / 2.0)
                vix, viy = v[0] + bx * miter_offset, v[1] + by * miter_offset
                sliver_gap = math.hypot(cx - vix, cy - viy) - r
                if 0.15 < sliver_gap < 2.8:
                    mc_warnings.append(
                        f"Micro-sliver corner gap (~{sliver_gap:.2f}px) between filled circle and stroke corner at "
                        f"({v[0]:.1f}, {v[1]:.1f}) — tuck a seam-matched polygon under the stroke centerline or widen gap >= 2.5px."
                    )

    return mc_errors, mc_warnings


def audit_svg(
    path: Path,
    mode: str = "line-rounded",
    expected_stroke: float | None = None,
    safe_inset: float | None = None,
) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []
    canonical_mode = MODE_ALIASES.get(mode, mode)

    raw = path.read_text(encoding="utf-8", errors="replace")
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as exc:
        return {
            "file": str(path),
            "mode": mode,
            "passed": False,
            "errors": [f"XML parse error: {exc}"],
            "warnings": [],
            "metrics": {},
        }

    if local_name(root.tag) != "svg":
        errors.append(f"Root tag is <{local_name(root.tag)}>, expected <svg>.")

    vb = parse_viewbox(root.attrib.get("viewBox"))
    if vb is None:
        errors.append("Missing or invalid 'viewBox' attribute.")
    else:
        vx, vy, vw, vh = vb
        if vw <= 0 or vh <= 0:
            errors.append(f"Invalid viewBox dimensions: {vw}x{vh}.")
        elif abs(vw - vh) > 1e-3:
            warnings.append(f"Non-square viewBox ({vw}x{vh}); icon libraries normally use square canvases.")
        if mode == "ui" and (vw != 24 or vh != 24):
            warnings.append(f"UI alias recommends 24x24 viewBox (got {vw}x{vh}).")
        elif mode in {"line-rounded-32", "line-sharp-32"} and (vw != 32 or vh != 32):
            errors.append(f"{mode} requires 32x32 viewBox (got {vw}x{vh}).")

    if re.search(r"data:image/", raw, flags=re.IGNORECASE):
        errors.append("Embedded raster data URI (data:image/...) detected — not pure vector.")
    if re.search(r'href\s*=\s*["\']https?://', raw, flags=re.IGNORECASE):
        errors.append("External HTTP(S) asset reference detected inside SVG.")

    node_count = 0
    filter_count = 0
    gradient_count = 0
    stroke_widths: set[str] = set()
    linecaps: set[str] = set()
    linejoins: set[str] = set()
    white_fills = 0
    full_bg_rects = 0

    root_sw = root.attrib.get("stroke-width")
    root_cap = root.attrib.get("stroke-linecap")
    root_join = root.attrib.get("stroke-linejoin")
    if root_sw:
        stroke_widths.add(root_sw.strip())
    if root_cap:
        linecaps.add(root_cap.strip().lower())
    if root_join:
        linejoins.add(root_join.strip().lower())

    for elem in root.iter():
        tag = local_name(elem.tag)
        if tag in FORBIDDEN_TAGS:
            errors.append(f"Forbidden tag <{tag}> found (breaks pure vector / design-tool import).")
        if tag == "filter" or tag.startswith("fe"):
            filter_count += 1
        if tag in {"linearGradient", "radialGradient"}:
            gradient_count += 1
        if tag in PRIMITIVE_TAGS:
            node_count += 1
            fill = (elem.attrib.get("fill") or "").strip().lower().replace(" ", "")
            if fill in WHITE_HEXES:
                white_fills += 1
            sw = elem.attrib.get("stroke-width")
            if sw:
                stroke_widths.add(sw.strip())
            cap = elem.attrib.get("stroke-linecap")
            if cap:
                linecaps.add(cap.strip().lower())
            join = elem.attrib.get("stroke-linejoin")
            if join:
                linejoins.add(join.strip().lower())
            if tag == "rect" and vb is not None:
                w_attr = elem.attrib.get("width", "")
                h_attr = elem.attrib.get("height", "")
                try:
                    if (w_attr == "100%" and h_attr == "100%") or (
                        float(w_attr) >= vb[2] and float(h_attr) >= vb[3]
                    ):
                        if not (elem.attrib.get("id") or "").startswith("swatch-"):
                            full_bg_rects += 1
                except ValueError:
                    pass

    if filter_count > 0:
        if canonical_mode == "expressive":
            warnings.append(f"Detected {filter_count} SVG <filter>/fe* node(s); verify Figma/browser portability.")
        else:
            errors.append(
                f"Detected {filter_count} SVG <filter>/fe* node(s). Filters drop or corrupt across design tools."
            )

    if gradient_count > 0 and canonical_mode in {"line-rounded", "line-sharp", "solid"}:
        errors.append(f"Detected {gradient_count} gradient(s); {canonical_mode} mode expects flat vector fills/strokes.")

    if full_bg_rects > 0:
        errors.append(f"Detected {full_bg_rects} full-canvas background <rect>; icons must have transparent background.")

    if canonical_mode in {"line-rounded", "line-sharp", "solid", "duotone"}:
        if white_fills > 0:
            msg = f"Detected {white_fills} solid white fill(s) — suspect fake cutout hole."
            if canonical_mode in {"duotone"}:
                warnings.append(msg)
            else:
                errors.append(msg)

    if canonical_mode in {"line-rounded", "line-sharp"}:
        if len(stroke_widths) > 1:
            errors.append(f"Inconsistent stroke widths in icon: {sorted(stroke_widths)}")
        elif expected_stroke is not None and stroke_widths:
            actual = _parse_float(next(iter(stroke_widths)))
            if actual is not None and abs(actual - expected_stroke) > 1e-3:
                errors.append(f"Stroke width {actual} != expected {expected_stroke}.")
        if node_count > 80:
            errors.append(f"Icon has {node_count} primitives (> 80 budget).")
        elif node_count > 16:
            warnings.append(f"Icon has {node_count} primitives (recommended <= 16 for small-size clarity).")
    elif canonical_mode in {"solid", "duotone"}:
        if expected_stroke is not None and stroke_widths:
            for sw_s in stroke_widths:
                actual = _parse_float(sw_s)
                if actual is not None and abs(actual - expected_stroke) > 1e-3:
                    errors.append(f"Stroke width {actual} != expected {expected_stroke}.")
        if node_count > 80:
            errors.append(f"Icon has {node_count} primitives (> 80 budget).")
    elif canonical_mode == "expressive":
        if node_count > 200:
            errors.append(f"Expressive icon has {node_count} primitives (> 200 budget).")
        elif node_count > 80:
            warnings.append(f"Expressive icon has {node_count} primitives; check rendering weight.")

    if canonical_mode == "line-rounded":
        if "butt" in linecaps or "square" in linecaps:
            errors.append(f"line-rounded forbids butt/square linecap (got {sorted(linecaps)}).")
        if "miter" in linejoins or "bevel" in linejoins:
            errors.append(f"line-rounded forbids miter/bevel linejoin (got {sorted(linejoins)}).")
    elif canonical_mode == "line-sharp":
        if "square" in linecaps or "round" in linecaps:
            errors.append(f"line-sharp requires butt linecap only (got {sorted(linecaps)}).")
        if "round" in linejoins:
            errors.append(f"line-sharp forbids round linejoin (got {sorted(linejoins)}).")

    default_sw = _parse_float(next(iter(stroke_widths))) if stroke_widths else 0.0
    bbox = _estimate_svg_bbox(root, default_sw or 0.0)
    if vb is not None and bbox is not None:
        vx, vy, vw, vh = vb
        bx0, by0, bx1, by1 = bbox
        tol = 0.25
        if bx0 < vx - tol or by0 < vy - tol or bx1 > vx + vw + tol or by1 > vy + vh + tol:
            errors.append(
                f"Estimated ink bounds {list(bbox)} exceed viewBox [{vx}, {vy}, {vx + vw}, {vy + vh}]."
            )
        elif safe_inset is not None and safe_inset > 0:
            if (
                bx0 < vx + safe_inset - tol
                or by0 < vy + safe_inset - tol
                or bx1 > vx + vw - safe_inset + tol
                or by1 > vy + vh - safe_inset + tol
            ):
                warnings.append(
                    f"Estimated ink bounds {list(bbox)} intrude on safe_inset={safe_inset} "
                    f"(live area [{vx + safe_inset}, {vy + safe_inset}, {vx + vw - safe_inset}, {vy + vh - safe_inset}])."
                )

    if node_count == 0:
        errors.append("SVG contains zero drawable vector primitives.")

    mc_errors, mc_warnings = _audit_micro_craft(root, default_sw or 0.0, (root_cap or "butt").strip().lower())
    errors.extend(mc_errors)
    warnings.extend(mc_warnings)

    passed = len(errors) == 0
    return {
        "file": str(path),
        "mode": mode,
        "passed": passed,
        "errors": errors,
        "warnings": warnings,
        "metrics": {
            "viewBox": list(vb) if vb else None,
            "estimated_bbox": list(bbox) if bbox else None,
            "primitive_nodes": node_count,
            "filter_nodes": filter_count,
            "gradient_nodes": gradient_count,
            "stroke_widths": sorted(stroke_widths),
            "linecaps": sorted(linecaps),
            "linejoins": sorted(linejoins),
            "bytes": len(raw.encode("utf-8")),
        },
    }


def collect_svg_paths(inputs: list[str]) -> list[Path]:
    collected: list[Path] = []
    for raw in inputs:
        p = Path(raw)
        if p.is_dir():
            collected.extend(sorted(p.rglob("*.svg")))
        else:
            collected.append(p)
    return collected


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit SVG icons for vector purity, style rules, and canvas bounds.")
    parser.add_argument("svgs", nargs="+", help="One or more .svg file paths or directories containing .svg files")
    parser.add_argument(
        "--mode",
        default="line-rounded",
        choices=VALID_MODES,
        help="Audit profile (default: line-rounded)",
    )
    parser.add_argument("--expected-stroke", type=float, default=None, help="Enforce exact stroke width")
    parser.add_argument("--safe-inset", type=float, default=None, help="Warn if estimated ink bounds breach safe inset")
    parser.add_argument("--strict", action="store_true", help="Fail on warnings as well as errors")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Output JSON report")
    args = parser.parse_args()

    paths = collect_svg_paths(args.svgs)
    if not paths:
        sys.stderr.write("ERROR: No .svg files found in the given paths.\n")
        return 2

    reports = []
    passed_count = 0
    for p in paths:
        if not p.is_file():
            sys.stderr.write(f"ERROR: SVG not found: {p}\n")
            return 2
        rep = audit_svg(
            p,
            mode=args.mode,
            expected_stroke=args.expected_stroke,
            safe_inset=args.safe_inset,
        )
        ok = rep["passed"] and (not args.strict or not rep["warnings"])
        if ok:
            passed_count += 1
        reports.append(rep)

    all_ok = passed_count == len(reports)

    if args.as_json:
        print(
            json.dumps(
                {
                    "passed": all_ok,
                    "passed_count": passed_count,
                    "total_count": len(reports),
                    "reports": reports,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        for r in reports:
            ok = r["passed"] and (not args.strict or not r["warnings"])
            tag = "PASS" if ok else "FAIL"
            m = r["metrics"]
            print(
                f"[{tag}] {Path(r['file']).name} ({r['mode']}) — "
                f"nodes={m.get('primitive_nodes', 0)} sw={','.join(m.get('stroke_widths', []))} "
                f"cap={','.join(m.get('linecaps', []))} join={','.join(m.get('linejoins', []))} "
                f"bytes={m.get('bytes', 0)} err={len(r['errors'])} warn={len(r['warnings'])}"
            )
            for e in r["errors"]:
                print(f"  ERROR: {e}")
            for w in r["warnings"]:
                print(f"  WARN : {w}")
        print(f"SUMMARY: {passed_count}/{len(reports)} PASS")

    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
