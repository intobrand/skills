#!/usr/bin/env python3
"""
Reusable Pure-Vector Fine-Crayon / Soft Oil-Pastel Brush Engine for Doodle Pals (v0.2.0).
Converts SVG paths into closed pure-vector <path> elements with organic hand wobble
and soft fine-crayon edge tooth (ZERO <filter>, ZERO bitmaps).
"""
import math
import re

# Retro-warm editorial crayon palette
INK = "#341F1A"       # Deep warm espresso
OCHRE = "#F6C873"     # Butter ochre
CORAL = "#EE5D36"     # Burnt coral orange
BERRY = "#E46590"     # Dusty berry rose
TEAL = "#5C9580"      # Muted sage pine teal
CREAM = "#FFFBF2"     # Warm cream paper
MUZZLE = "#FCE6B8"    # Soft warm butter-cream face patch
BLUSH = "#F594AE"     # Rosy cheek pink
GOLD = "#F8CE5B"      # Honey star gold
PEACH = "#F0A26E"     # Warm apricot patch
SAGE_LINE = "#A6B3A0" # Soft sage-grey scribble line
DOVE = "#B8B2BF"      # Warm dove grey


# ---------------------------------------------------------------------------
# Pure-Vector Fine-Crayon Geometry Engine
# ---------------------------------------------------------------------------
def _noise1d(t: float, seed: int) -> float:
    """Smooth deterministic pseudo-noise in [-1, 1] using layered sines."""
    return (
        0.52 * math.sin(t * 1.0 + seed * 1.73)
        + 0.30 * math.sin(t * 2.37 + seed * 3.11)
        + 0.18 * math.sin(t * 5.13 + seed * 5.89)
    )


def sample_cubic(p0, p1, p2, p3, steps=16):
    pts = []
    for i in range(steps):
        t = i / steps
        mt = 1.0 - t
        x = mt**3 * p0[0] + 3 * mt**2 * t * p1[0] + 3 * mt * t**2 * p2[0] + t**3 * p3[0]
        y = mt**3 * p0[1] + 3 * mt**2 * t * p1[1] + 3 * mt * t**2 * p2[1] + t**3 * p3[1]
        pts.append((x, y))
    return pts


def sample_quad(p0, p1, p2, steps=12):
    pts = []
    for i in range(steps):
        t = i / steps
        mt = 1.0 - t
        x = mt**2 * p0[0] + 2 * mt * t * p1[0] + t**2 * p2[0]
        y = mt**2 * p0[1] + 2 * mt * t * p1[1] + t**2 * p2[1]
        pts.append((x, y))
    return pts


def sample_line(p0, p1, steps=8):
    pts = []
    for i in range(steps):
        t = i / steps
        pts.append((p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t))
    return pts


PATH_TOK = re.compile(r"[MLCQZ]|[-+]?(?:\d*\.\d+|\d+)")


def parse_subpaths(d: str):
    """Parse absolute M/L/C/Q/Z path into list of (points, is_closed)."""
    tokens = PATH_TOK.findall(d)
    subpaths = []
    pts = []
    cur = (0.0, 0.0)
    start = (0.0, 0.0)
    i = 0
    cmd = ""
    while i < len(tokens):
        tok = tokens[i]
        if tok in "MLCQZ":
            cmd = tok
            i += 1
            if cmd == "Z":
                if pts:
                    if math.hypot(cur[0] - start[0], cur[1] - start[1]) > 0.5:
                        pts.extend(sample_line(cur, start, max(4, int(math.hypot(cur[0] - start[0], cur[1] - start[1]) / 6))))
                    subpaths.append((pts, True))
                    pts = []
                    cur = start
            continue
        if cmd == "M":
            if pts:
                subpaths.append((pts, False))
                pts = []
            cur = (float(tokens[i]), float(tokens[i + 1]))
            start = cur
            pts = [cur]
            i += 2
            cmd = "L"
        elif cmd == "L":
            nxt = (float(tokens[i]), float(tokens[i + 1]))
            dist = math.hypot(nxt[0] - cur[0], nxt[1] - cur[1])
            pts.extend(sample_line(cur, nxt, max(4, int(dist / 5)))[1:])
            pts.append(nxt)
            cur = nxt
            i += 2
        elif cmd == "Q":
            p1 = (float(tokens[i]), float(tokens[i + 1]))
            p2 = (float(tokens[i + 2]), float(tokens[i + 3]))
            dist = math.hypot(p1[0] - cur[0], p1[1] - cur[1]) + math.hypot(p2[0] - p1[0], p2[1] - p1[1])
            pts.extend(sample_quad(cur, p1, p2, max(6, int(dist / 5)))[1:])
            pts.append(p2)
            cur = p2
            i += 4
        elif cmd == "C":
            p1 = (float(tokens[i]), float(tokens[i + 1]))
            p2 = (float(tokens[i + 2]), float(tokens[i + 3]))
            p3 = (float(tokens[i + 4]), float(tokens[i + 5]))
            dist = (
                math.hypot(p1[0] - cur[0], p1[1] - cur[1])
                + math.hypot(p2[0] - p1[0], p2[1] - p1[1])
                + math.hypot(p3[0] - p2[0], p3[1] - p2[1])
            )
            pts.extend(sample_cubic(cur, p1, p2, p3, max(8, int(dist / 5)))[1:])
            pts.append(p3)
            cur = p3
            i += 6
        else:
            i += 1
    if pts:
        subpaths.append((pts, False))
    return subpaths


def resample_polyline(pts, step=4.0, closed=False):
    if len(pts) < 2:
        return pts
    work = list(pts)
    if closed and math.hypot(work[-1][0] - work[0][0], work[-1][1] - work[0][1]) > 0.2:
        work.append(work[0])
    cum = [0.0]
    for k in range(1, len(work)):
        cum.append(cum[-1] + math.hypot(work[k][0] - work[k - 1][0], work[k][1] - work[k - 1][1]))
    total = cum[-1]
    if total < 1e-3:
        return pts
    n = max(6, int(round(total / step)))
    out = []
    seg_idx = 0
    for j in range(n if closed else n + 1):
        target = (j / n) * total
        while seg_idx < len(cum) - 2 and cum[seg_idx + 1] < target:
            seg_idx += 1
        seg_len = max(1e-6, cum[seg_idx + 1] - cum[seg_idx])
        u = (target - cum[seg_idx]) / seg_len
        x = work[seg_idx][0] + (work[seg_idx + 1][0] - work[seg_idx][0]) * u
        y = work[seg_idx][1] + (work[seg_idx + 1][1] - work[seg_idx][1]) * u
        out.append((x, y))
    return out


def pts_to_path_d(pts, closed=True):
    if not pts:
        return ""
    parts = [f"M {pts[0][0]:.1f} {pts[0][1]:.1f}"]
    for x, y in pts[1:]:
        parts.append(f"L {x:.1f} {y:.1f}")
    if closed:
        parts.append("Z")
    return " ".join(parts)


def crayon_fill(d: str, fill: str, seed: int = 1, wobble: float = 1.6, grain: float = 0.85, fill_rule: str = "") -> str:
    """
    Convert a filled vector shape into a warm, fine-grain soft-crayon silhouette:
    gentle low-frequency organic wobble + subtle fine crayon edge tooth.
    """
    subpaths = parse_subpaths(d)
    all_d = []
    for sp_idx, (pts, closed) in enumerate(subpaths):
        rpts = resample_polyline(pts, step=4.2, closed=True)
        n = len(rpts)
        new_pts = []
        s = seed * 31 + sp_idx * 17
        for i in range(n):
            p_prev = rpts[(i - 1) % n]
            p_cur = rpts[i]
            p_next = rpts[(i + 1) % n]
            tx = p_next[0] - p_prev[0]
            ty = p_next[1] - p_prev[1]
            tl = math.hypot(tx, ty) or 1.0
            nx, ny = -ty / tl, tx / tl
            # Low-frequency organic hand wobble + fine soft-crayon tooth
            ang = (i / n) * 2.0 * math.pi
            lf = math.sin(ang * 3.0 + s) * 0.55 + math.cos(ang * 5.0 - s * 0.7) * 0.45
            hf = _noise1d(i * 0.95, s + 7)
            off = lf * wobble + hf * grain
            new_pts.append((p_cur[0] + nx * off, p_cur[1] + ny * off))
        all_d.append(pts_to_path_d(new_pts, closed=True))
    fr_attr = f' fill-rule="{fill_rule}"' if fill_rule else ""
    return f'<path d="{" ".join(all_d)}" fill="{fill}"{fr_attr}/>'


def crayon_stroke(d: str, color: str, width: float = 14.0, seed: int = 1, wobble: float = 1.1, grain: float = 0.9, taper: float = 0.16) -> str:
    """
    Expand an open or closed centerline stroke into a closed filled vector path
    with soft-crayon edge tooth, gentle organic pressure variation, and soft rounded caps.
    """
    subpaths = parse_subpaths(d)
    elems = []
    for sp_idx, (pts, closed) in enumerate(subpaths):
        rpts = resample_polyline(pts, step=3.6, closed=closed)
        n = len(rpts)
        if n < 2:
            continue
        s = seed * 43 + sp_idx * 19
        half_w = width * 0.5
        left_side = []
        right_side = []

        for i in range(n):
            if closed:
                p_prev = rpts[(i - 1) % n]
                p_next = rpts[(i + 1) % n]
            else:
                p_prev = rpts[max(0, i - 1)]
                p_next = rpts[min(n - 1, i + 1)]
            p_cur = rpts[i]
            tx = p_next[0] - p_prev[0]
            ty = p_next[1] - p_prev[1]
            tl = math.hypot(tx, ty) or 1.0
            nx, ny = -ty / tl, tx / tl

            # Organic hand-drawn pressure & gentle end taper
            u = i / max(1, n - 1)
            end_factor = 1.0
            if not closed and taper > 0:
                edge_d = min(u, 1.0 - u)
                if edge_d < 0.14:
                    end_factor = 1.0 - taper * (1.0 - edge_d / 0.14)

            pressure = 1.0 + 0.08 * math.sin(u * 2.0 * math.pi * 2.0 + s)
            w_l = half_w * end_factor * pressure + _noise1d(i * 1.1, s + 3) * grain
            w_r = half_w * end_factor * pressure + _noise1d(i * 1.1, s + 11) * grain
            center_shift = _noise1d(i * 0.25, s + 29) * wobble

            cx = p_cur[0] + nx * center_shift
            cy = p_cur[1] + ny * center_shift
            left_side.append((cx + nx * w_l, cy + ny * w_l))
            right_side.append((cx - nx * w_r, cy - ny * w_r))

        if closed:
            # Build outer + inner compound path (evenodd)
            d_out = pts_to_path_d(left_side, closed=True)
            d_in = pts_to_path_d(list(reversed(right_side)), closed=True)
            elems.append(f'<path d="{d_out} {d_in}" fill="{color}" fill-rule="evenodd"/>')
        else:
            # Build rounded end-caps organically
            def round_cap(p_end, p_l, p_r, cap_seed):
                cx = (p_l[0] + p_r[0]) * 0.5
                cy = (p_l[1] + p_r[1]) * 0.5
                rx = p_l[0] - cx
                ry = p_l[1] - cy
                rad = math.hypot(rx, ry)
                a0 = math.atan2(ry, rx)
                cap_pts = []
                for k in range(1, 6):
                    ang = a0 - (k / 6.0) * math.pi
                    r_j = rad + _noise1d(k * 1.3, cap_seed) * (grain * 0.5)
                    cap_pts.append((cx + math.cos(ang) * r_j, cy + math.sin(ang) * r_j))
                return cap_pts

            end_cap = round_cap(rpts[-1], left_side[-1], right_side[-1], s + 51)
            start_cap = round_cap(rpts[0], right_side[0], left_side[0], s + 73)
            poly = left_side + end_cap + list(reversed(right_side)) + start_cap
            elems.append(f'<path d="{pts_to_path_d(poly, closed=True)}" fill="{color}"/>')

    return "\n      ".join(elems)


def wrap_svg(body: str, title: str) -> str:
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">
  <title>{title}</title>
{body}
</svg>
'''


# ---------------------------------------------------------------------------
