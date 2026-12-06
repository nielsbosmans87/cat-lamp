#!/usr/bin/env python3
"""Lithophane calibration strip for the v2 shade.

Run:  python3 "v2 lithophane/cad/calibration_strip.py"
Out:  v2 lithophane/cad/out/v2_calibration_strip.stl / .3mf

A curved strip with the same radius as the shade (R70), printed upright like the shade, in the
same filament and with the same slicer settings. It has 14 columns, 0.6 to 3.2 mm thick in
0.2 mm steps. The outside is smooth; the steps are on the inside, as on the shade.
A foot on the outside keeps it standing; each column's thickness is cut into the top of the foot
as two small digits (06, 08, ... 32 = tenths of a mm). Hold it in front of the lit lamp and
take a photo: the thinnest step that still looks different from its neighbour, and the
thickest step that is still not black, set the picture's thickness range.
"""
import math
import pathlib

import numpy as np
from shapely.geometry import LineString
from shapely.ops import unary_union

import manifold3d as m3
from manifold3d import CrossSection, Manifold

import lithophane_shade as ls

OUT = ls.OUT
R = ls.R_O
STEPS = [round(0.6 + 0.2 * i, 1) for i in range(14)]   # white PETG: online lamp range 0.6-3.0, plus one step
COL_W = 8.0          # column width on the outer surface
H = 30.0             # light area height
FOOT_H, FOOT_D = 3.0, 6.0   # foot height, and how far it stands out from the outer surface
TOP_T = 1.2          # thin bar on top, so the thin columns do not wobble while printing
DIGIT_H, STROKE, DEPTH = 3.6, 0.6, 0.6

SEG = {  # seven-segment digits: segments a..g
    "0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc",
    "5": "afgcd", "6": "afgedc", "7": "abc", "8": "abcdefg", "9": "abcfgd"}


def digit_lines(ch, x0, y0, w, h):
    p = {"a": ((0, h), (w, h)), "b": ((w, h), (w, h / 2)), "c": ((w, h / 2), (w, 0)),
         "d": ((0, 0), (w, 0)), "e": ((0, 0), (0, h / 2)), "f": ((0, h / 2), (0, h)),
         "g": ((0, h / 2), (w, h / 2))}
    return [LineString([(x0 + a[0], y0 + a[1]), (x0 + b[0], y0 + b[1])]) for a, b in (p[s] for s in SEG[ch])]


def strip():
    dphi = math.degrees(COL_W / R)
    total = dphi * len(STEPS)
    a0 = -total / 2
    parts = []
    for i, t in enumerate(STEPS):
        prof = [(R - t, FOOT_H), (R, FOOT_H), (R, FOOT_H + H), (R - t, FOOT_H + H)]
        parts.append(ls.arc_piece(prof, a0 + i * dphi - 0.01, a0 + (i + 1) * dphi + 0.01))
    # foot (full thickness, stands out to the outside) and thin top bar
    parts.append(ls.arc_piece([(R - STEPS[-1], 0), (R + FOOT_D, 0), (R + FOOT_D, FOOT_H), (R - STEPS[-1], FOOT_H)],
                              a0 - 2, a0 + total + 2))
    # the bar starts as thin as the thinnest column and grows inward at 45 degrees (no overhang)
    zt = FOOT_H + H
    parts.append(ls.arc_piece([(R - STEPS[0], zt), (R, zt), (R, zt + 2), (R - TOP_T, zt + 2),
                               (R - TOP_T, zt + TOP_T - STEPS[0])], a0, a0 + total))
    body = Manifold.batch_boolean(parts, m3.OpType.Add)
    # labels: engraved into the top face of the foot, in front of each column
    marks = []
    for i, t in enumerate(STEPS):
        txt = f"{int(round(t * 10)):02d}"
        ang = math.radians(a0 + (i + 0.5) * dphi)
        w = 1.6
        lines = digit_lines(txt[0], -w - 0.5, 0, w, DIGIT_H) + digit_lines(txt[1], 0.5, 0, w, DIGIT_H)
        g = unary_union([ln.buffer(STROKE / 2, cap_style=2) for ln in lines])
        polys = [np.array(p.exterior.coords)[:-1] for p in getattr(g, "geoms", [g])]
        cs = CrossSection(polys, m3.FillRule.NonZero)
        # local x = along the arc, local y = outward; place at radius R + 1.0 .. R + 4.6
        m = Manifold.extrude(cs, DEPTH + 0.5).translate([0, 0, FOOT_H - DEPTH])
        m = m.rotate([0, 0, -90]).translate([R + 1.0 + DIGIT_H, 0, 0])   # digits read from outside
        marks.append(m.rotate([0, 0, math.degrees(ang)]))
    return body - Manifold.batch_boolean(marks, m3.OpType.Add)


def main():
    OUT.mkdir(exist_ok=True)
    man = strip()
    man, tm = ls.export_clean(man, OUT / "v2_calibration_strip.stl")
    zmin, zmax = tm.vertices[:, 2].min(), tm.vertices[:, 2].max()
    _, uses = np.unique(tm.edges_sorted, axis=0, return_counts=True)
    bb = tm.bounds
    print(dict(part="v2_calibration_strip", steps_mm=STEPS, valid=str(man.status()), watertight=bool(tm.is_watertight),
               nonmanifold_edges=int((uses != 2).sum()), size_mm=tuple(round(float(v), 1) for v in bb[1] - bb[0]),
               mass_petg_g=round(tm.volume / 1000 * 1.30, 1), overhang_spots=ls.layer_check(man, zmin, zmax),
               strict_overhang_mm=ls.strict_overhang(man, zmin, zmax)))


if __name__ == "__main__":
    main()
