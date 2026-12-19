---
name: doodle-pals-stickers
description: Create original hand-drawn crayon stickers and animate them in the Doodle Pals style. Use for new sticker designs, subtle motion, and export checks.
version: 1.1.0
category: sticker
title: Doodle Pals Stickers Style Skill
license: intobrand Free Commercial License v1.0
---

# Doodle Pals Stickers Style Skill (v1.1.0)

Author new hand-drawn crayon animated stickers in the **Doodle Pals** visual language using a two-phase pipeline: pure-vector fine-crayon static craft (`512x512` SVG) followed by restrained micro-motion export (`320x320` transparent Animated WebP, APNG, and GIF).

## 1. Phase 1 — Pure-Vector Fine-Crayon Static Craft (`512x512`)
1. **Pure-Vector Fine-Crayon Brush (`scripts/crayon_brush.py`)**: Zero `<filter>` elements, zero embedded rasters; organic low-frequency wobble with soft-crayon edge tooth on a `512x512` canvas (`>= 14%` safe margin).
2. **Plane + Line & Anti-Regularity**: Borderless warm color masses (`#F05832`, `#5E9481`, `#F5C36B`, `#E35D88`, `#FFF9EF`, `#E89962`, `#D96638`, `#BAB7C2`) paired with loose chocolate-ink (`#2C1B18`) crayon strokes and `2°–6°` natural tilts.
3. **Face-to-Head Proportion Law**:
   - Facial cluster (eyes + nose + blush) must occupy **26%–38% of head width** (`40–56 px` eye spacing on a `240–270 px` head, bold `10–14 px` jellybean eyes, plump `14–22 px` nose).
4. **Six Diverse Animal Face Archetypes**:
   - Rotate by species and silhouette rather than stamping the same oval muzzle patch onto every animal:
     1. *Clean Direct Face*: Bold eyes + plush nose + `///` 3-dash blush + tiny off-center smirk (`x03-scarf-polar-bear`).
     2. *Two-Tone Ragdoll / Bicolor Mask*: Sweeping lower cream fur rising between eyes (`x01-santa-hat-cat`).
     3. *Forehead & Cheek Tabby Stripes*: Organic fur stripes with zero center oval (`01-party-tabby-cat`).
     4. *Chin-Strap Hat Ribbon Framing*: Thin colored hat string looping around the face with a bottom bow (`01-party-tabby-cat`, `x03-scarf-polar-bear`).
     5. *Asymmetric Single-Eye Spot / Ear Patch*: Contrast spot around one eye only (`02-spot-ear-puppy`).
     6. *Organic Snout-Only Patch + Brow Dots*: Cream snout solely under nose/mouth while eyes sit on main fur (`03-apple-red-panda`).
5. **Inanimate Zero-Circle Gate**: Trees, stars, donuts, moons, clouds, mushrooms, cupcakes, pots, toast, snowmen, gingerbread, gift boxes, stockings, candy canes, and bells must NEVER use circular muzzle patches.
6. **Motion-Ready Semantic Layers**: Structure every SVG into `#fx`, `#main` -> `#limbs`, `#ears`, `#body`, `#hat`, `#face-a`, `#props`.

## 2. Phase 2 — Restrained Micro-Motion (`320x320`, `12 frames @ 10 fps`)
- **Grounded Weighty Body**: `<= 1.6%` cozy breath, `<= 1.8°` tilt/sway, planted feet, zero rubber-ball bouncing.
- **80% Secondary Charm**: Floating hats/hearts/stars, bouncing tiny companions, ear twitches, swaying scarves/sprouts, twinkling sparkles.
- **Stepped Line-Boil**: `0.65 px` every 3 frames (`0.35x` on `#face-a`).
- **Platform Export Standard**: `320x320` transparent background, `12 frames @ 10 fps` (`1.2 s` seamless loop) in Animated WebP, APNG, and GIF. Must pass **LINE APNG <= 300 KB** and **iMessage <= 500 KB**.

## 3. Strict Verification
Run the bundled auditor before shipping new stickers:
```bash
python3 scripts/sticker_audit.py assets/ --strict
```
