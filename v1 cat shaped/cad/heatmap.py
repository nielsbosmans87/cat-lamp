#!/usr/bin/env python3
"""Colour the shade by temperature for a heat-map render (input: cad/out/thermal_<case>.npz).

Run:  python3 cad/heatmap.py [case]      (default: cfl15_petg)
Out:  cad/out/heat_<case>_body.ply, cad/out/heat_<case>_head.ply (vertex colours, one colour per triangle)

Inside faces show the inside surface temperature; outside faces show the outside surface temperature
of the nearest inside face. Colour scale: 25 degC blue -> 45 green -> 55 yellow -> 68 degC and up red.
"""
import pathlib
import sys

import numpy as np
import trimesh
from scipy.spatial import cKDTree

ROOT = pathlib.Path(__file__).resolve().parent
STOPS = [(25, (0.15, 0.35, 0.85)), (45, (0.2, 0.75, 0.35)), (55, (0.98, 0.85, 0.2)), (68, (0.9, 0.15, 0.1))]


def colour(T):
    t = np.clip(T, STOPS[0][0], STOPS[-1][0])
    out = np.zeros((len(T), 3))
    for (t0, c0), (t1, c1) in zip(STOPS, STOPS[1:]):
        m = (t >= t0) & (t <= t1)
        f = ((t[m] - t0) / (t1 - t0))[:, None]
        out[m] = np.array(c0) * (1 - f) + np.array(c1) * f
    return (out * 255).astype(np.uint8)


def main(case="cfl15_petg"):
    d = np.load(ROOT / "out" / f"thermal_{case}.npz")
    T_in, T_out, outer, part, c = d["T_in"], d["T_out"], d["outer"], d["part"], d["c"]
    inside = ~outer
    tree = cKDTree(c[inside])
    _, nn = tree.query(c[outer])
    T = T_in.copy()
    T[outer] = T_out[inside][nn]
    col = colour(T)
    for i, name in enumerate(("body", "head")):
        tm = trimesh.load(ROOT / "out" / f"cat_shade_{name}.stl")
        sel = part == i
        tri = tm.triangles.reshape(-1, 3)
        vc = np.repeat(col[sel], 3, axis=0)
        faces = np.arange(len(tri)).reshape(-1, 3)
        out = trimesh.Trimesh(vertices=tri, faces=faces, vertex_colors=np.column_stack([vc, np.full(len(vc), 255)]),
                              process=False)
        out.export(ROOT / "out" / f"heat_{case}_{name}.ply")
    print("max", round(float(T.max()), 1), "degC")


if __name__ == "__main__":
    main(*sys.argv[1:])
