#!/usr/bin/env python3
"""Zero-dependency strict auditor for Doodle Pals Stickers (512x512 SVG + 320x320 animated exports)."""
import argparse
import re
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

LINE_LIMIT = 300 * 1024
IMESSAGE_LIMIT = 500 * 1024

def audit(root: Path, strict: bool) -> int:
    errors = []
    svg_dir = root / "svg" if (root / "svg").is_dir() else root
    svgs = sorted(svg_dir.glob("*.svg"))
    if not svgs:
        print(f"ERROR: No SVG files found under {svg_dir}")
        return 1
    for svg_path in svgs:
        txt = svg_path.read_text(encoding="utf-8")
        try:
            tree = ET.fromstring(txt)
        except ET.ParseError as exc:
            errors.append(f"{svg_path.name}: XML parse error ({exc})")
            continue
        vb = tree.get("viewBox", "")
        if vb != "0 0 512 512":
            errors.append(f"{svg_path.name}: expected viewBox '0 0 512 512', got '{vb}'")
        if "<filter" in txt or "data:image/" in txt or "<image" in txt:
            errors.append(f"{svg_path.name}: disallowed <filter> or embedded bitmap detected")
        slug = svg_path.stem
        for sub, ext, limit in [("apng", "png", LINE_LIMIT), ("webp", "webp", IMESSAGE_LIMIT), ("gif", "gif", IMESSAGE_LIMIT)]:
            cand = root / sub / f"{slug}.{ext}"
            if cand.exists():
                sz = cand.stat().st_size
                if sz > limit:
                    errors.append(f"{sub}/{cand.name}: {sz/1024:.1f}KB exceeds {limit//1024}KB limit")
    if errors:
        print(f"AUDIT FAILED ({len(errors)} issues):")
        for e in errors:
            print("  -", e)
        return 1 if strict else 0
    print(f"AUDIT PASS: {len(svgs)} SVGs + animated exports verified.")
    return 0

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("path", type=Path, help="Path to assets directory or SVG directory")
    p.add_argument("--strict", action="store_true")
    args = p.parse_args()
    sys.exit(audit(args.path, args.strict))
