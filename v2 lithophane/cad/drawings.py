#!/usr/bin/env python3
"""Dimensioned 2D drawings of the v2 parts (true sections cut from the 3D model).

Run:  python3 "v2 lithophane/cad/drawings.py"   (after lithophane_shade.py)
Out:  v2 lithophane/cad/renders/section.png, clip_detail.png, spider_top.png
Needs: matplotlib, plus what lithophane_shade.py needs.
"""
import math

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Ellipse, Polygon as MPoly  # noqa: E402
import numpy as np  # noqa: E402

import lithophane_shade as ls  # noqa: E402

REN = ls.ROOT / "renders"
COL = {"cylinder": "#d9d4c7", "spider": "#7da7d9", "adapter": "#e0a458"}
EDGE = "#333333"
DIM = "#c0392b"


def vsection(man, phi_deg=0.0):
    """Polygons of the vertical section through the axis at angle phi: list of (r_or_x, z) rings."""
    m = man.rotate([0, 0, -phi_deg]).rotate([90, 0, 0])   # plane y = 0 becomes z = 0
    return [np.c_[p[:, 0], -p[:, 1]] for p in m.slice(0.0).to_polygons()]


def draw_polys(ax, polys, color, lw=0.6):
    for p in polys:
        ax.add_patch(MPoly(p, closed=True, fc=color, ec=EDGE, lw=lw))


def dim(ax, p1, p2, label, off=(0, 0), fs=9, text_off=None):
    """Dimension line between p1 and p2, moved by off, with extension lines."""
    a = np.array(p1) + off
    b = np.array(p2) + off
    for p, q in ((p1, a), (p2, b)):
        ax.plot([p[0], q[0]], [p[1], q[1]], color=DIM, lw=0.5, ls=":")
    ax.annotate("", xy=b, xytext=a, arrowprops=dict(arrowstyle="<->", color=DIM, lw=0.8, shrinkA=0, shrinkB=0))
    m = (a + b) / 2 + (np.array(text_off) if text_off is not None else 0)
    vertical = abs(b[0] - a[0]) < abs(b[1] - a[1])
    ax.text(m[0], m[1], label, color=DIM, fontsize=fs, ha="center", va="center", rotation=90 if vertical else 0,
            bbox=dict(fc="white", ec="none", pad=0.6))


def section_drawing():
    cyl, spd, adp = ls.cylinder(), ls.spider(), ls.adapter()
    fig, ax = plt.subplots(figsize=(9, 9.5), dpi=150)
    # lamp: estimated egg and socket, bulb envelope
    sh = ls.SPIDER_Z0 - ls.ADAPTER_T
    egg_top = sh - ls.SOCKET_LEN
    ax.add_patch(Ellipse((0, egg_top - ls.EGG_H / 2), ls.EGG_D, ls.EGG_H, fc="#222", ec="none", alpha=0.18))
    ax.add_patch(MPoly([(-14, egg_top), (14, egg_top), (14, sh), (-14, sh)], fc="#888", ec="none", alpha=0.35))
    zb = ls.RING_Z + ls.BULB_GAP
    ax.add_patch(Ellipse((0, zb + ls.BULB_L / 2), ls.BULB_D, ls.BULB_L, fc="#ffe9a8", ec="#c9a227", lw=0.8, ls="--"))
    ax.text(0, zb + ls.BULB_L / 2, "E14 bulb\nenvelope\nØ45 × 70", ha="center", va="center", fontsize=8, color="#7a6210")
    ax.text(0, egg_top - 25, "lamp base\n(estimated\nØ105 × 120)", ha="center", fontsize=8, color="#555")
    draw_polys(ax, vsection(cyl), COL["cylinder"])
    draw_polys(ax, vsection(spd, 7.5), COL["spider"])      # cut between two spokes
    draw_polys(ax, vsection(spd, 0.0), COL["spider"], 0.3)  # and through a spoke (lighter edge)
    draw_polys(ax, vsection(adp), COL["adapter"])
    R = ls.R_O
    dim(ax, (-R, ls.CYL_H), (R, ls.CYL_H), "Ø140 outside", off=(0, 10))
    dim(ax, (R, 0), (R, ls.CYL_H), "160", off=(14, 0))
    dim(ax, (-R, 0), (-R, ls.RING_Z), "45 ring top", off=(-14, 0))
    dim(ax, (-R, ls.RING_Z), (-R, ls.CYL_H), "115", off=(-14, 0))
    dim(ax, (ls.BULB_D / 2, zb + ls.BULB_L), (ls.BULB_D / 2, ls.CYL_H), "37", off=(6, 0))
    dim(ax, (ls.BULB_D / 2, zb + ls.BULB_L / 2), (ls.R_O - ls.WALL_PICTURE, zb + ls.BULB_L / 2), "≈46 bulb to wall", off=(0, 0),
        text_off=(0, 4), fs=8)
    dim(ax, (-ls.RING_OD / 2, ls.RING_Z), (ls.RING_OD / 2, ls.RING_Z), "Ø47 ring", off=(0, 3), fs=8)
    dim(ax, (-ls.SP_RIM_RO, ls.SPIDER_Z0), (ls.SP_RIM_RO, ls.SPIDER_Z0), "Ø137 spider", off=(0, -12))
    dim(ax, (R, egg_top), (R, 0), "≈31 (estimated)", off=(14, 0))
    ax.text(-R, ls.CYL_H + 22, "Section through the axis, lamp position.  Grey: cylinder (placeholder wall, no picture yet).  "
            "Blue: spider.  Orange: adapter.", fontsize=8)
    ax.set_xlim(-R - 30, R + 30)
    ax.set_ylim(egg_top - ls.EGG_H - 5, ls.CYL_H + 28)
    ax.set_aspect("equal")
    ax.axis("off")
    fig.savefig(REN / "section.png", bbox_inches="tight")
    plt.close(fig)


def clip_detail():
    cyl, spd = ls.cylinder(), ls.spider()
    a_root, a_post, a_end, _ = ls.clip_angles()[0]
    phi = (a_post + a_end) / 2
    fig, axs = plt.subplots(1, 2, figsize=(11, 5.4), dpi=170)
    for ax, (ph, title) in zip(axs, ((phi, "Through a clip (3 of these)"), (phi + 60, "Through the rim (cylinder rests here)"))):
        draw_polys(ax, vsection(cyl, ph), COL["cylinder"], 0.8)
        draw_polys(ax, vsection(spd, ph), COL["spider"], 0.8)
        ax.set_xlim(ls.R_O - 9, ls.R_O + 2.5)
        ax.set_ylim(ls.SPIDER_Z0 - 1.5, ls.SPIDER_Z0 + 9)
        ax.set_aspect("equal")
        ax.set_title(title, fontsize=10)
        ax.axis("off")
    z0, zl = ls.SPIDER_Z0, ls.LEDGE_Z
    ax = axs[1]
    dim(ax, (ls.R_IN_PLAIN, z0 - 0.5), (ls.R_O, z0 - 0.5), "1.2 wall", off=(0, -0.4), fs=8)
    dim(ax, (ls.LEDGE_R, zl + 3.2), (ls.R_IN_PLAIN, zl + 3.2), "2.0 ledge", off=(0, 0), fs=8)
    dim(ax, (ls.SP_RIM_RI - 0.4, z0), (ls.SP_RIM_RI - 0.4, zl), "3.0", off=(0, 0), fs=8)
    ax.text(ls.R_O - 8.5, z0 + 7.8, "Ledge flat face rests on the spider rim.\n45° chamfer above it "
            "(in print it is below:\nthe cylinder prints upside down).", fontsize=7.5)
    ax = axs[0]
    hp = ls.hook_profile()
    dim(ax, (ls.LEDGE_R, hp[2][1] + 1.5), (ls.CLIP_RO + ls.HOOK, hp[2][1] + 1.5), "0.6 catch", fs=8, text_off=(0, 0.6))
    dim(ax, (ls.CLIP_RI, z0 - 0.5), (ls.CLIP_RO, z0 - 0.5), "1.0", off=(0, -0.4), fs=8)
    ax.text(ls.R_O - 8.8, z0 + 7.8, "Hook springs out over the ledge.\nThe clip beam bends 0.7 mm inward\n"
            "while the cylinder goes down (strain ≈0.8 %).", fontsize=7.5)
    fig.savefig(REN / "clip_detail.png", bbox_inches="tight")
    plt.close(fig)


def spider_top():
    spd = ls.spider()
    fig, ax = plt.subplots(figsize=(8, 8), dpi=150)
    sec = ls.section(spd, ls.SPIDER_Z0 + 0.5)
    for g in getattr(sec, "geoms", [sec]):
        ax.add_patch(MPoly(np.array(g.exterior.coords), fc=COL["spider"], ec=EDGE, lw=0.5))
        for h in g.interiors:
            ax.add_patch(MPoly(np.array(h.coords), fc="white", ec=EDGE, lw=0.5))
    R = ls.SP_RIM_RO
    dim(ax, (-R, 0), (R, 0), "Ø137 (0.3 play to the wall)", off=(0, -R - 8))
    dim(ax, (-ls.RING_OD / 2, 0), (ls.RING_OD / 2, 0), "Ø47", off=(0, 30))
    dim(ax, (-ls.RING_ID / 2, 0), (ls.RING_ID / 2, 0), "Ø28", off=(0, 18))
    ax.text(0, -R - 20, "Spider, top view (as printed: flat, 7 mm high).  24 spokes 1.6 mm wide, ring 5 mm thick, rim 3 mm.\n"
            "The 3 clips sit in gaps in the rim; each beam bends inward to let the hook pass the ledge.",
            ha="center", fontsize=8)
    for a_root, a_post, a_end, _ in ls.clip_angles():
        a = math.radians((a_post + a_end) / 2)
        ax.annotate("clip", xy=(R * math.cos(a), R * math.sin(a)), xytext=((R + 14) * math.cos(a), (R + 14) * math.sin(a)),
                    fontsize=8, color=DIM, ha="center", arrowprops=dict(arrowstyle="->", color=DIM, lw=0.7))
    ax.set_xlim(-R - 22, R + 22)
    ax.set_ylim(-R - 26, R + 22)
    ax.set_aspect("equal")
    ax.axis("off")
    fig.savefig(REN / "spider_top.png", bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    REN.mkdir(exist_ok=True)
    section_drawing()
    clip_detail()
    spider_top()
    print("drawings written to", REN)
