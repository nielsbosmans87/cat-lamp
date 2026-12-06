#!/usr/bin/env python3
"""Dimensioned 2D drawings of the v2 parts (true sections cut from the 3D model).

Run:  python3 "v2 lithophane/cad/drawings.py"   (after lithophane_shade.py)
Out:  v2 lithophane/cad/renders/section.png, joint_detail.png, spider_top.png, light.png
Needs: matplotlib, plus what lithophane_shade.py needs.
"""
import math

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Ellipse, Circle, Polygon as MPoly  # noqa: E402
import numpy as np  # noqa: E402
from shapely.geometry import Polygon  # noqa: E402
from shapely.ops import unary_union  # noqa: E402

import lithophane_shade as ls  # noqa: E402

REN = ls.ROOT / "renders"
COL = {"cylinder": "#d9d4c7", "spider": "#7da7d9", "adapter": "#e0a458"}
EDGE = "#333333"
DIM = "#c0392b"


def vsection(man, phi_deg=0.0):
    """Polygons of the vertical section through the axis at angle phi, as (x, z) rings."""
    m = man.rotate([0, 0, -phi_deg]).rotate([90, 0, 0])   # plane y = 0 becomes z = 0
    return [np.c_[p[:, 0], -p[:, 1]] for p in m.slice(0.0).to_polygons()]


def draw_polys(ax, polys, color, lw=0.6):
    for p in polys:
        ax.add_patch(MPoly(p, closed=True, fc=color, ec=EDGE, lw=lw))


def dim(ax, p1, p2, label, off=(0, 0), fs=9, text_off=(0, 0)):
    """Dimension line between p1 and p2, moved by off, with extension lines."""
    a, b = np.array(p1) + off, np.array(p2) + off
    for p, q in ((p1, a), (p2, b)):
        ax.plot([p[0], q[0]], [p[1], q[1]], color=DIM, lw=0.5, ls=":")
    ax.annotate("", xy=b, xytext=a, arrowprops=dict(arrowstyle="<->", color=DIM, lw=0.8, shrinkA=0, shrinkB=0))
    m = (a + b) / 2 + np.array(text_off)
    vertical = abs(b[0] - a[0]) < abs(b[1] - a[1])
    ax.text(m[0], m[1], label, color=DIM, fontsize=fs, ha="center", va="center", rotation=90 if vertical else 0,
            bbox=dict(fc="white", ec="none", pad=0.6))


def lamp(ax):
    """Egg, socket and bulb envelope (photo measurements, about +-10 mm)."""
    rs, ds = zip(*ls.EGG_PROFILE)
    right = [(r, ls.EGG_TOP_Z - d) for r, d in zip(rs, ds)]
    ax.add_patch(MPoly(right + [(-x, z) for x, z in right[::-1]], fc="#1a1a1a", ec="none", alpha=0.85))
    ax.add_patch(MPoly([(-13, ls.EGG_TOP_Z), (13, ls.EGG_TOP_Z), (13, ls.SHOULDER_Z), (-13, ls.SHOULDER_Z)],
                       fc="#555", ec="none"))
    zb = ls.RING_Z + ls.BULB_GAP
    ax.add_patch(Ellipse((0, zb + ls.BULB_L / 2), ls.BULB_D, ls.BULB_L, fc="#ffe9a8", ec="#c9a227", lw=0.8, ls="--"))
    ax.text(0, zb + ls.BULB_L / 2, "LED bulb\nenvelope\nØ45 × 70", ha="center", va="center", fontsize=8, color="#7a6210")


def section_drawing():
    cyl, spd, adp = ls.cylinder(), ls.spider(), ls.adapter()
    fig, ax = plt.subplots(figsize=(9, 13), dpi=150)
    lamp(ax)
    draw_polys(ax, vsection(cyl), COL["cylinder"])
    draw_polys(ax, vsection(spd), COL["spider"])
    draw_polys(ax, vsection(adp), COL["adapter"])
    R, zb = ls.R_O, ls.RING_Z + ls.BULB_GAP
    dim(ax, (-R, ls.CYL_H), (R, ls.CYL_H), "Ø140", off=(0, 9))
    dim(ax, (R, 0), (R, ls.CYL_H), "160", off=(16, 0))
    dim(ax, (-R, 0), (-R, ls.RING_Z), "40 ring top", off=(-16, 0))
    dim(ax, (ls.BULB_D / 2, zb + ls.BULB_L), (ls.BULB_D / 2, ls.CYL_H), "42", off=(-30, 0))
    dim(ax, (R, ls.EGG_TOP_Z), (R, 0), "11", off=(5, 0), fs=8)
    ax.text(-R - 30, ls.EGG_TOP_Z - 95, "lamp base\n(from your photo,\n≈ Ø134 × 205)", fontsize=8, color="#444", ha="center")
    ax.text(30, 95, "spoke ≈ 70°\n(20° from vertical)", fontsize=8, color=DIM)
    ax.text(R - 2, ls.CYL_H + 22, "Section through a spoke, lamp position. Grey: cylinder (placeholder wall, no picture yet). "
            "Blue: spider. Orange: adapter.", fontsize=8, ha="right")
    ax.set_xlim(-R - 48, R + 30)
    ax.set_ylim(ls.EGG_TOP_Z - ls.EGG_H - 5, ls.CYL_H + 28)
    ax.set_aspect("equal")
    ax.axis("off")
    fig.savefig(REN / "section.png", bbox_inches="tight")
    plt.close(fig)


def joint_detail():
    cyl, spd = ls.cylinder(), ls.spider()
    fig, axs = plt.subplots(1, 2, figsize=(11, 5.6), dpi=170)
    ax = axs[0]
    draw_polys(ax, vsection(cyl), COL["cylinder"], 0.8)
    draw_polys(ax, vsection(spd), COL["spider"], 0.8)
    ax.set_xlim(ls.R_O - 14, ls.R_O + 1.5)
    ax.set_ylim(ls.Z_SEAT - 10, ls.CYL_H + 1.5)
    ax.set_title("Through a spoke (8 of these): side view", fontsize=10)
    dim(ax, (ls.R_IN_PLAIN, ls.Z_SEAT - 8), (ls.R_O, ls.Z_SEAT - 8), "1.6 wall", fs=8, text_off=(0, -0.8))
    ax.text(0.5, -0.02, "Lug with a blind pocket, closed toward the bulb.\nThe fin slides in from below; the lug rests on the spoke end.",
            transform=ax.transAxes, fontsize=8, ha="center", va="top")
    # view from the axis outward, cut at r = 65: shows pad chamfer and slot
    ax = axs[1]
    rcut = 65.0
    for man, col in ((cyl, COL["cylinder"]), (spd, COL["spider"])):
        m = man.rotate([0, -90, 0])                    # new z = old x (radial for the spoke at 0 degrees)
        for p in m.slice(rcut).to_polygons():
            ax.add_patch(MPoly(np.c_[p[:, 1], -p[:, 0]], fc=col, ec=EDGE, lw=0.8))
    ax.set_xlim(-8, 8)
    ax.set_ylim(ls.Z_SEAT - 10, ls.CYL_H + 1.5)
    ax.set_title("Same joint, seen from the bulb (cut at r 65)", fontsize=10)
    dim(ax, (-ls.PAD_W / 2, ls.Z_SEAT - 7), (ls.PAD_W / 2, ls.Z_SEAT - 7), "6 pad", fs=8)
    dim(ax, (-ls.SPOKE_W / 2, ls.Z_SEAT - 9), (ls.SPOKE_W / 2, ls.Z_SEAT - 9), "2.4", fs=8)
    ax.text(0.5, -0.02, "Pocket roof: 45° gable, so it prints without support.\nThe spoke end widens at 45° for the same reason.",
            transform=ax.transAxes, fontsize=8, ha="center", va="top")
    for a in axs:
        a.set_aspect("equal")
        a.axis("off")
    fig.savefig(REN / "joint_detail.png", bbox_inches="tight")
    plt.close(fig)


def outline_xy(man):
    tm = ls.to_trimesh(man)
    tris = [Polygon(t[:, :2]) for t in tm.triangles if Polygon(t[:, :2]).area > 1e-6]
    return unary_union([t.buffer(0.01) for t in tris])


def spider_top():
    spd = ls.spider()
    fig, ax = plt.subplots(figsize=(8, 8), dpi=150)
    ax.add_patch(Circle((0, 0), ls.R_O, fc="none", ec="#999", lw=1.0, ls="--"))
    g = outline_xy(spd)
    for p in getattr(g, "geoms", [g]):
        ax.add_patch(MPoly(np.array(p.exterior.coords), fc=COL["spider"], ec=EDGE, lw=0.5))
        for h in p.interiors:
            ax.add_patch(MPoly(np.array(h.coords), fc="white", ec=EDGE, lw=0.5))
    ax.add_patch(Circle((0, 0), ls.BULB_D / 2, fc="none", ec="#c9a227", lw=1.0, ls="--"))
    dim(ax, (-ls.RING_OD / 2, 0), (ls.RING_OD / 2, 0), "Ø47", off=(0, -30))
    dim(ax, (-ls.RING_ID / 2, 0), (ls.RING_ID / 2, 0), "Ø28", off=(0, -20), fs=8)
    a = math.radians(360 / ls.N_SPOKES / 2)
    ax.text(58 * math.cos(a), 58 * math.sin(a), "≈ 49 mm\nhand gap", ha="center", va="center", fontsize=8, color=DIM)
    ax.text(0, -ls.R_O - 10, "Spider, top view (printed upright, ring on the bed, 122 mm high). 8 spokes, 2.4 mm wide.\n"
            "Dashed: cylinder Ø140 and the bulb.", ha="center", fontsize=8)
    ax.set_xlim(-ls.R_O - 6, ls.R_O + 6)
    ax.set_ylim(-ls.R_O - 16, ls.R_O + 6)
    ax.set_aspect("equal")
    ax.axis("off")
    fig.savefig(REN / "spider_top.png", bbox_inches="tight")
    plt.close(fig)


def light_chart():
    zs, e = ls.light_profile()
    zs2, e2 = ls.light_profile(bulb=(ls.RING_Z + ls.BULB_GAP - 85, ls.RING_Z + ls.BULB_GAP - 15))
    fig, ax = plt.subplots(figsize=(5.2, 6), dpi=150)
    ax.plot(e, zs, color="#b8650a", lw=2.2, label="this design (bulb mid-height)")
    ax.plot(e2, zs2, color="#888", lw=1.4, ls="--", label="spokes to the bottom edge\n(bulb at the bottom)")
    ax.axhspan(ls.RING_Z + ls.BULB_GAP, ls.RING_Z + ls.BULB_GAP + ls.BULB_L, color="#ffe9a8", alpha=0.5, lw=0)
    ax.text(0.03, ls.RING_Z + ls.BULB_GAP + 3, "bulb glass", fontsize=8, color="#7a6210")
    ax.set_xlim(0, 1.05)
    ax.set_ylim(0, ls.CYL_H)
    ax.set_xlabel("light on the wall (1 = brightest spot)", fontsize=9)
    ax.set_ylabel("height on the cylinder (mm)", fontsize=9)
    ax.legend(fontsize=7.5, loc="upper right", frameon=False)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.set_title("Estimated light on the wall", fontsize=10)
    fig.savefig(REN / "light.png", bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    REN.mkdir(exist_ok=True)
    for old in ("clip_detail.png",):
        (REN / old).unlink(missing_ok=True)
    section_drawing()
    joint_detail()
    spider_top()
    light_chart()
    print("drawings written to", REN)
