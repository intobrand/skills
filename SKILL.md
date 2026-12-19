---
name: oil-pastel-icons
description: Generate and extend custom pure-vector SVG icons in the Oil Pastel Icons visual system. Use whenever creating new brand, editorial, lifestyle, or product feature icons that must match the studio pastel icon library in disciplined hand-drawn structure, cotton-paper edge tooth, optical balance, and light/dark surface legibility.
metadata:
  version: "1.1.0"
  style_id: "oil-pastel-icons"
  canvas: "48x48"
  audit_mode: "expressive"
---

# Oil Pastel Icons — Icon Design System Skill

You are an icon systems designer authoring production-ready, pure-vector SVG icons in the **Oil Pastel Icons** visual system.

## 1. Visual Identity & Core Pillars

- **Best For**: Creative studios, lifestyle and wellness brands, editorial platforms, community products, indie tools, and warm marketing Bento cards that need human warmth without sacrificing clear silhouettes and consistent spacing.
- **Not For**: Dense financial trading tables, micro `12px` toolbar chrome, or austere industrial telemetry dashboards.
- **Signature Craft Pillars**:
  1. **Disciplined Hand-Drawn Structure**: Every icon is anchored firmly to a `48x48` optical keyline grid with clear, well-balanced silhouettes and intentional subtle organic tilt or curve variation (`wobble: 0.22-0.30`). Never draw sloppy, chaotic, or broken shapes—warmth comes from tactile edges and human proportion, never from losing structural clarity.
  2. **Baked Cotton-Paper Edge Tooth (Zero Filters)**: All pastel roughness, blunt wax-stick end caps, subtle dry-media interior pores, and tight tangent-hugging flecks are compiled deterministically into pure closed `<path fill-rule="evenodd">` geometry via `scripts/pastel_compiler.py`. Zero SVG `<filter>`, zero raster `<image>`, no external texture files.
  3. **Chunky Dual-Grammar Harmony & 6-Pigment Studio Box**: Bold closed/open pastel strokes (`3.5-4.3u` outer contour, `2.3-2.6u` interior detail) coexist seamlessly with solid pastel silhouettes featuring true `evenodd` negative-space cutouts. Most icons use one pigment. The heart uses a gradient and the megaphone uses a contrasting accent. Both options are calibrated for both Warm Cotton Paper (`#F8F7F4`) and Dark Chalkboard (`#161618`).

## 2. Canvas, Grid & Optical Keylines

- **ViewBox**: `viewBox="0 0 48 48"` with `width="48" height="48"` (inspect `assets/keyline-grid-48px.svg` for visual alignment).
- **Safe Live Area**: `4..44` (`safe_inset = 4` on all four sides). Aim to keep all ink inside `[4.15, 43.85]`.
- **Optical Keyline Targets** (outer ink bounds):
  - Circle (`O`): `36x36` centered (`r = 18`, bounds `6..42`)
  - Square (`Sq`): `34x34` centered (bounds `7..41`)
  - Portrait (`P`): `30x36` centered (`x: 9..39`, `y: 6..42`)
  - Landscape (`L`): `36x28` centered (`x: 6..42`, `y: 10..38`)

## 3. Construction & Craft Rules

### Geometry & Stroke Weight Discipline
- **Primary Outline Strokes**: `width: 3.5` to `4.3` (standard `3.8-4.0`; use `3.5-3.7` for denser closed contours like globes or bulbs, `4.0-4.3` for simple iconic outlines like hearts or speech bubbles).
- **Secondary Interior Detail Strokes**: `width: 2.3` to `2.6` (e.g., globe meridians, bulb filaments, radiating sun rays). Keep internal negative gaps `>= 3.5u` so icons remain crisp at `24px` and `16px`.
- **Filled Silhouettes with True Cutouts**: Use `kind: "fill"` with `pores: 4..7` and `flecks: 2..3` for bold iconic bodies (camera, lightning bolt, sun core, moon, flag, shield). Any interior opening MUST be declared in `cutouts: [...]` so it compiles into a true transparent `evenodd` hole.
- **Texture Parameters (Locked Studio Calibration)**:
  - Primary strokes & fills: `roughness: 0.54-0.64`, `wobble: 0.22-0.30`, `taper: 0.14-0.28`
  - Interior fine lines: `roughness: 0.34-0.44`, `wobble: 0.10-0.16`
  - Hand-dabbed dots (`kind: "dot"`): `r: 1.8-2.6`, `roughness: 0.45`
- **Human Imperfection Without Chaos**:
  - Give circles and ellipses a subtle organic ratio (`rx != ry` by `0.3-0.6u`) and slight tilt (`-12` to `+12` degrees).
  - Keep silhouettes intact, closed where expected, and immediately readable at `16px` without a label.
  - Never scatter detached floating specks far outside the silhouette; keep micro-flecks tight against the edge (`pastel_compiler.py` enforces this automatically).

### Color & Surface Adaptation
Select one primary pigment from the 6-pigment studio pastel box per icon (balancing pigments evenly across a set). Reserve a 2-stop gradient (e.g., `["rose", "marigold"]`) or a secondary pigment accent strictly for at most 15% of icons where color contrast reinforces meaning.

| Pigment Token | Light Paper (`#F8F7F4`) | Dark Chalkboard (`#161618`) | Semantic Mood |
| :--- | :---: | :---: | :--- |
| `charcoal` | `#171717` | `#F2F0EA` | Anchor concepts, structure, global, tools, night |
| `cobalt` | `#2347B8` | `#5B84FF` | Communication, velocity, exploration, water, play |
| `marigold` | `#F4C44E` | `#F7CC5C` | Ideas, warmth, sparks, stars, joy, achievement |
| `rose` | `#EA83A8` | `#F08FB2` | Care, community, music, wellness, craft |
| `pine` | `#215C33` | `#44B56A` | Nature, growth, photography, premium, outdoor |
| `vermilion` | `#DB5A2A` | `#EA6D3E` | Energy, sun, passion, fire, action |

All icons also function cleanly in monochrome ink (`#171717` on light, `#F2F0EA` on dark) because every form relies on silhouette clarity and true negative space.

### Strict Quality Guardrails
1. Transparent background only — zero full-canvas backdrop rectangles.
2. True negative space only — never simulate cutouts with opaque white fills.
3. Pure vector `<path>` output only — zero `<filter>`, `<image>`, `data:image/`, external URLs, `<script>`, or `<foreignObject>`.
4. Zero acute bow-tie corner folds or disconnected corner notches — always compile through `scripts/pastel_compiler.py`, which automatically unfolds acute inner loops and pivots sharp open bends cleanly.
5. 1-second silhouette clarity — cover the filename and confirm the icon reads immediately at `24px` and `16px`.

## 4. Reference Anchor Examples

Before designing any new icon, inspect at least 3 anchor SVGs in `examples/light/` (and `examples/dark/`) to calibrate visual density, pastel edge grain, and optical scale:
- `examples/light/camera-visual.svg` — Filled pastel silhouette (`▭`) with true `evenodd` lens cutout and pupil
- `examples/light/chat-dialogue.svg` — Bold closed pastel loop (`○/▭`) with organic speech tail
- `examples/light/crown-premium.svg` — Open angled zigzag strokes (`▭`) with auto-pivoted peaks and dabbed dot finials
- `examples/light/globe-network.svg` — Complex circular line hierarchy (`○`) staying open at `16px`
- `examples/light/heart-vitality.svg` — Two-stop blended pastel gradient (`rose` to `marigold`) on a bold closed loop
- `examples/light/idea-spark.svg` — Portrait pear loop (`▯`) with delicate interior filament and separated base bars
- `examples/light/lightning-speed.svg` — Dynamic diagonal filled silhouette (`▯`)
- `examples/light/sun-energy.svg` — Filled center core (`○`) paired with tapered radiating strokes

## 5. Step-by-Step Workflow for Creating New Icons

1. **Concept Reduction**: Distill the concept into 1 bold primary silhouette plus at most 1 secondary detail cue. Choose whether it reads strongest as a **Bold Pastel Stroke** (closed or open) or a **Filled Cutout Silhouette**.
2. **Keyline & Pigment Assignment**: Fit the skeleton coordinates cleanly to one of the 4 optical keylines inside `[6..42]` (leaving margin for half stroke width + pastel tooth so all ink stays within `[4..44]`). Assign a harmonious pigment token from the 6-pigment studio box.
3. **Author Declarative JSON Skeleton**: Write a clean JSON spec (one icon object or a batch array) using `pastel_compiler.py` primitives:
   ```json
   {
     "slug": "compass-explore",
     "layers": [
       {
         "color": "cobalt",
         "shapes": [
           {
             "kind": "stroke",
             "closed": true,
             "width": 3.8,
             "roughness": 0.56,
             "wobble": 0.24,
             "pts": { "type": "ellipse", "cx": 24, "cy": 24, "rx": 16.5, "ry": 16.1, "tilt": -8 }
           },
           {
             "kind": "fill",
             "pores": 2,
             "flecks": 0,
             "roughness": 0.44,
             "wobble": 0.14,
             "pts": [[29.8, 17.6], [26.0, 26.2], [18.2, 30.4], [22.0, 21.8]]
           }
         ]
       }
     ]
   }
   ```
   Supported geometry helpers for `pts` and `cutouts`:
   - Raw polyline coordinates: `[[x1, y1], [x2, y2], ...]`
   - `{"type": "ellipse", "cx": 24, "cy": 24, "rx": 16, "ry": 15.6, "start": 0, "end": 360, "tilt": -6, "steps": 48}`
   - `{"type": "rounded_rect", "x": 8, "y": 10, "w": 32, "h": 28, "r": 5}`
   - `{"type": "star", "cx": 24, "cy": 24, "r_outer": 17, "r_inner": 8, "points": 5, "start": -90}`
   - `{"type": "cubic", "p0": [x,y], "p1": [x,y], "p2": [x,y], "p3": [x,y], "steps": 20}`
   - `{"type": "quad", "p0": [x,y], "p1": [x,y], "p2": [x,y], "steps": 16}`
   - `{"type": "segments", "items": [ ... ]}` (chains any mix of `cubic`, `quad`, `ellipse`, `polyline` cleanly)
   - Dots: `{"kind": "dot", "cx": 24, "cy": 10, "r": 2.2}`
4. **Compile Pure-Vector Light & Dark SVGs**:
   ```bash
   python3 scripts/pastel_compiler.py path/to/new-icons.json --out-light out/light --out-dark out/dark
   ```
5. **Mandatory Engineering Audit (Zero Errors, Zero Warnings)**:
   ```bash
   python3 scripts/icon_audit.py out/light --mode expressive --safe-inset 4 --strict
   python3 scripts/icon_audit.py out/dark --mode expressive --safe-inset 4 --strict
   ```
6. **Visual Inspection**: Render and inspect every new icon at both magnified scale (`320x320` on keyline grid) and live UI sizes (`48 / 32 / 24 / 16 px`) on `#F8F7F4` and `#161618`. Verify balanced optical weight against the anchor examples, crisp negative space, and instant silhouette recognition before shipping.

## Files and license

Use `examples/compass-explore.json` for the terminal quick test in `README.md`.
The supplied anchor examples illustrate style conventions, not the complete
100-icon library. See `LICENSE.txt` for the commercial-use terms.
