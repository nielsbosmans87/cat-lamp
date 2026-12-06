# Architecture

Short map of this repository. Update when the layout, start points, or main parts change.
Write this file in B2 English. Follow `.agents/rules/communication.md`.

## Purpose

A 3D-printed lamp shade for an E14 table lamp. It replaces a fabric shade. Printed in white, without supports,
for an LED bulb only.

- **v2 (current): lithophane cylinder.** Ø140 × 160 mm, one thin wall with a picture of two sleeping cats.
  A separate spoke-and-ring part ("spider", printed upright, 122 mm high) holds it on the socket: 8 thin
  spokes rise at 70° from the ring to the cylinder's top rim. Mounting ring Ø47 / Ø28 mm, 5 mm thick, top face
  40 mm above the cylinder's bottom edge. Filament: white PETG.
- **v1 (old): cat-shaped shade.** 250 mm high, in a Ø160 mm envelope, ring at 120 mm. Kept for reference.

## Repository layout

| Path | Role |
| ---- | ---- |
| `v2 lithophane/cad/lithophane_shade.py` | v2 model: cylinder, spider, adapter. Builds, checks (overhang, assembly, clearances) and exports |
| `v2 lithophane/cad/calibration_strip.py` | Curved test strip with 14 thickness steps (0.6–3.2 mm) for the owner's printer and filament |
| `v2 lithophane/cad/drawings.py` | Dimensioned 2D drawings (true sections from the model) |
| `v2 lithophane/cad/render_views.mjs` | Shaded 3D review views (three.js in headless Chromium) |
| `v2 lithophane/cad/out/` | v2 print files (.stl and .3mf, in print orientation); `assembly/` holds parts in lamp position |
| `v2 lithophane/cad/renders/` | v2 review images |
| `v1 cat shaped/cad/` | v1 model (`cat_shade.py`), heat check (`thermal.py`, `heatmap.py`), lit renders (`render_lit.py`), `out/`, `renders/` |
| `v1 cat shaped/tools/`, `v1 cat shaped/sketches/` | v1 concept sketches and the code that made them |
| `.agents/` | Shared agent kit (git submodule, refaqt/refaqt-agents) |
| `docs/` | Log, decisions, mistakes (for both versions) |

## Start points

- v2: run `python3 "v2 lithophane/cad/lithophane_shade.py"` (about 10 seconds), then
  `python3 "v2 lithophane/cad/calibration_strip.py"` and `python3 "v2 lithophane/cad/drawings.py"`.
  Parameters are at the top of `lithophane_shade.py`. The wall thickness comes from `wall_thickness(theta, z)`:
  Step 3 replaces it with the picture's height map.
- v2 renders: `npm install three@0.160.0` in a scratch folder, then
  `THREE_DIR=<that folder>/node_modules/three node "v2 lithophane/cad/render_views.mjs"`.
- v1: run the scripts from inside `v1 cat shaped/` (for example `python3 cad/cat_shade.py`, about 5 minutes).
- Python needs numpy, shapely, scipy, manifold3d and trimesh (plus networkx and lxml for .3mf, matplotlib for
  the drawings). Lit renders (v1): `pip install bpy` (Blender 5.3 as a Python module).
- Folder names contain a space: quote paths in shell commands.
