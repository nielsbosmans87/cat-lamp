#!/usr/bin/env python3
"""Cat lamp shade, concept 1C "Happy cat with heart": parametric 3D model.

Run:  python3 cad/cat_shade.py
Out:  cad/out/cat_shade_body.stl, cad/out/cat_shade_head.stl, cad/out/pattern.svg

Two parts, both printed upright without supports:
- body (0 to 140 mm): stained-glass mosaic, heart on the chest, paws, tail, mounting ring on a 45-degree bowl.
- head (140 to 250 mm): lift-off head with happy closed eyes, ears and a ridge vent.

How the pattern works: every pattern is drawn in an unwrapped (u, z) plane (u = arc length on a
reference cylinder of radius RREF, u = 0 is the front). Each pattern shape becomes a radial wedge
that cuts the shell. Lead ribs keep the full wall WALL and stand EMBOSS proud on the outside.
Panels are thinned to SKIN from the inside. Open panels are cut through and have pointed tops.
Steps between thicknesses are made in 0.3 mm stages, so every ledge stays within 45 degrees.
Needs: numpy, shapely, scipy, manifold3d, trimesh.
"""
import math
import pathlib
import random
import sys

import numpy as np
import shapely
from shapely.affinity import translate
from shapely.geometry import LineString, MultiPoint, Point, Polygon, box
from shapely.ops import unary_union

import manifold3d as m3
from manifold3d import CrossSection, Manifold, Mesh

ROOT = pathlib.Path(__file__).resolve().parent
OUT = ROOT / "out"
sys.path.insert(0, str(ROOT.parent / "tools"))
import sketch as sk  # noqa: E402  (catmull, lens, teardrop helpers)

# ---- Parameters (mm) ---------------------------------------------------------------------
H = 250.0            # total height, ear tips
ENV_R = 80.0         # must fit in a cylinder of this radius (Ø160)
NECK = 140.0         # joint between body and head
RING_Z = 120.0       # top face of the mounting ring (round 6: sunk from 67, the cat covers more of the lamp)
RING_OD, RING_ID, RING_T = 47.0, 28.0, 5.0
WALL = 2.5           # lead / full wall thickness
SKIN = 1.0           # thin glowing panel thickness
EAR_WALL = 1.2       # ear wall: thin, so the ears glow like the panels
ROOF_Z0, ROOF_Z1 = 214.0, 222.0   # head roof: wall tapers from WALL to SKIN here (roof is too flat for panels)
SKIN_BRIGHT = 0.7    # extra thin, extra bright: eyes, mouth, nose, heart, inner ears (SKIN - one STEP)
EMBOSS = 0.9         # leads stand this far proud of the outside
STEP = 0.3           # max ledge width inside recesses and under embossing
STEP_DZ = 0.6        # vertical shift per step; > STEP so ledges stay within 45 degrees on sloped walls too
BOWL_T = 1.2         # normal thickness of the 45-degree bowl under the ring
BOWL_WINDOWS = 24    # light windows in the bowl, between radial spokes
SPOKE_W = 3.0        # spoke width between bowl windows
WIN_R0 = 27.0        # radius where the pointed inner end of each window starts
WIN_TAPER = 0.25     # half-width growth per mm of radius (keeps the window tops near 45 degrees)
RIB_T_BOTTOM = 4.0   # rib under each spoke: thickness where it starts on the bed at the wall
RIB_T_TOP = 2.4      # rib thickness where it meets the ring
RIB_EDGE = 40.0      # rib bottom edge, degrees from vertical (< 45: prints without supports)
ADAPTER_OD = 40.0    # separate adapter ring: flat bottom on the socket shoulder, cone on top
ADAPTER_BASE = 1.5   # adapter thickness at its outer edge
ADAPTER_GAP = 0.1    # clearance between adapter cone and shade cone
LIP_H, LIP_T, LIP_GAP = 6.0, 2.2, 0.4  # locating lip on the body for the head
SUPER_N = 2.2        # cross-section shape (2 = ellipse, higher = squarer)
RREF = 60.0          # reference radius for the unwrapped pattern
U_HALF = math.pi * RREF
N_RING = 192         # points per cross-section
DZ = 0.5             # loft step
TENT = 1.6           # opening tops: dz/du of the pointed top (>= 1.28 keeps 45 degrees on the real surface)
SEED = 57
VENT_L, VENT_W = 56.0, 15.0   # ridge vent between the ears (round 7: 3x larger, was 56 x 5)
BULB_D, BULB_L = 45.0, 70.0   # E14 bulb envelope (glass, without the screw base)
BULB_GAP = 8.0       # glass starts this far above the ring top
EGG_D, EGG_H = 105.0, 120.0   # ceramic lamp base, estimated from the owner's photo
SOCKET_LEN = 69.4    # socket from the top of the egg to the shoulder (estimated)

# ---- Outline profiles (from the 1C sketch, mm): (z, value) ------------------------------------
XR = [(0, 70), (22, 73), (48, 73), (72, 70), (96, 63), (116, 53), (133, 44), (139, 41.5), (152, 52.5),
      (166, 64.5), (182, 70), (199, 68), (213, 62), (222, 55), (229, 46), (234, 38), (236, 33)]
YF = [(0, 54), (25, 57), (55, 56), (85, 50), (110, 42), (128, 36.5), (139, 37), (152, 46.5), (167, 54.5),
      (182, 57), (198, 53), (212, 44), (223, 33), (231, 18), (236, 4)]
YB = [(0, 72), (15, 75), (40, 74), (70, 68), (100, 58), (124, 46), (139, 40.5), (151, 42), (165, 47),
      (182, 49), (198, 45), (213, 35), (226, 22), (236, 4)]
Z_TOP = 236.0        # top of the head shell (ears go higher)


def make_profile(pts):
    sm = sk.catmull([(v, z) for z, v in pts], n=12)
    zs = np.array([p[1] for p in sm])
    vs = np.array([p[0] for p in sm])
    order = np.argsort(zs)
    zs, vs = zs[order], vs[order]
    grid = np.arange(-2.0, Z_TOP + 0.001, 0.05)
    val = np.interp(grid, zs, vs)
    der = np.gradient(val, grid)
    return grid, val, der


PROF = {k: make_profile(p) for k, p in (("xr", XR), ("yf", YF), ("yb", YB))}


def extents(z, d=0.0):
    """Half width, front and back extent at height z, moved inward by a normal offset d
    (negative d moves outward)."""
    out = []
    for k in ("xr", "yf", "yb"):
        g, v, dv = PROF[k]
        val = np.interp(z, g, v)
        slope = np.interp(z, g, dv)
        out.append(val - d * math.sqrt(1 + slope * slope))
    return out


def wall_d(z):
    """Wall thickness at height z: WALL, tapering to SKIN over the head roof so the top glows evenly."""
    if z <= ROOF_Z0:
        return WALL
    if z >= ROOF_Z1:
        return SKIN
    return WALL + (SKIN - WALL) * (z - ROOF_Z0) / (ROOF_Z1 - ROOF_Z0)


def check_profiles():
    """Outward-going slope must stay at or below 45 degrees (dr/dz <= 1) except at the bed."""
    worst = 0
    for k in ("xr", "yf", "yb"):
        g, v, dv = PROF[k]
        m = (g > 1) & (g < Z_TOP - 0.5)
        worst = max(worst, float(dv[m].max()))
    return math.degrees(math.atan(worst))


def ring_pts(z, d=0.0, min_e=0.35):
    xr, yf, yb = (max(e, min_e) for e in extents(z, d))
    a = np.linspace(0, 2 * np.pi, N_RING, endpoint=False)
    c, s = np.cos(a), np.sin(a)
    p = 2.0 / SUPER_N
    x = xr * np.sign(c) * np.abs(c) ** p
    y = np.sign(s) * np.abs(s) ** p * np.where(s > 0, yb, yf)
    return np.stack([x, y], axis=1)


def loft(d=0.0, z0=0.0, z1=Z_TOP, d_fn=None):
    """Closed solid between z0 and z1 whose sides follow the outline moved inward by d.
    Stops early where the shape gets thinner than 0.8 mm (closed with a flat cap)."""
    levels = list(np.arange(z0, z1 + 1e-6, DZ))
    if levels[-1] < z1 - 1e-6:
        levels.append(z1)
    rings, zs = [], []
    for z in levels:
        dd = d_fn(z) if d_fn else d
        e = extents(z, dd)
        if min(e) < 0.8 and zs:
            break
        rings.append(ring_pts(z, dd))
        zs.append(z)
    K, N = len(rings), N_RING
    verts = [np.column_stack([r, np.full(N, z)]) for r, z in zip(rings, zs)]
    verts = np.vstack(verts + [np.array([[0, 0, zs[0]], [0, 0, zs[-1]]])])
    cb, ct = K * N, K * N + 1
    tris = []
    j = np.arange(N)
    jn = (j + 1) % N
    for k in range(K - 1):
        a0, a1 = k * N + j, k * N + jn
        b0, b1 = (k + 1) * N + j, (k + 1) * N + jn
        tris.append(np.column_stack([a0, a1, b1]))
        tris.append(np.column_stack([a0, b1, b0]))
    tris.append(np.column_stack([np.full(N, cb), jn, j]))
    tris.append(np.column_stack([np.full(N, ct), (K - 1) * N + j, (K - 1) * N + jn]))
    mesh = Mesh(vert_properties=verts.astype(np.float32), tri_verts=np.vstack(tris).astype(np.uint32))
    man = Manifold(mesh)
    assert man.status() == m3.Error.NoError, man.status()
    return man


# ---- Pattern helpers (u, z plane) -------------------------------------------------------------
def x_to_u(x, z):
    """Front-view x at height z -> u on the unwrapped pattern (front half)."""
    xr, yf, _ = extents(z)
    t = min(abs(x) / xr, 0.999)
    c = t ** (SUPER_N / 2)
    s = math.sqrt(1 - c * c)
    y = -yf * s ** (2 / SUPER_N)
    th = math.atan2(y, math.copysign(xr * c ** (2 / SUPER_N), x))
    return RREF * (th + math.pi / 2)


def front_line(pts, step=1.0):
    ls = LineString(pts).segmentize(step)
    return LineString([(x_to_u(x, z), z) for x, z in ls.coords])


def front_poly(pts, step=1.0):
    pg = Polygon(pts).segmentize(step)
    return Polygon([(x_to_u(x, z), z) for x, z in pg.exterior.coords]).buffer(0)


def pointed(poly, k=TENT):
    """Cut a pointed top (slope dz/du = k) over an opening, peak at its highest point."""
    top = max(poly.exterior.coords, key=lambda q: q[1])
    tent = Polygon([(top[0] - 500, top[1] - 500 * k), (top[0], top[1]), (top[0] + 500, top[1] - 500 * k)])
    g = poly.intersection(tent)
    if g.geom_type != "Polygon":
        g = max(getattr(g, "geoms", []), key=lambda h: h.area, default=Polygon())
    return g


def lower_top(poly, dz):
    return poly.intersection(translate(poly, 0, -dz)) if dz else poly


def raise_bottom(poly, dz):
    return poly.intersection(translate(poly, 0, dz)) if dz else poly


def heart_pts(cx, cz, s):
    pts = []
    for i in range(120):
        t = 2 * math.pi * i / 120
        x = 16 * math.sin(t) ** 3
        z = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        pts.append((cx + x * s, cz + z * s))
    return pts


def design():
    """Return pattern geometry in (u, z): leads (thick + embossed), panels (thin), openings."""
    rng = random.Random(SEED)
    lead_lines, lead_polys = [], []   # (LineString, width) and filled shapes
    # -- body mosaic ------------------------------------------------------------------------
    BZ0, BZ1 = 3.0, 133.0
    dom = box(-U_HALF, BZ0, U_HALF, BZ1)
    heart = front_poly(heart_pts(0, 86, 1.4))
    paws_poly = unary_union([front_poly([(s * 4, 0.5), (s * 4, 12), (s * 9, 21), (s * 17, 23), (s * 25, 20),
                                         (s * 29, 11), (s * 29, 0.5)]) for s in (1, -1)])
    keep_out = unary_union([heart.buffer(4), paws_poly.buffer(3)])
    seeds = []
    while len(seeds) < 48:
        p = (rng.uniform(-U_HALF, U_HALF), rng.uniform(BZ0 + 4, BZ1 - 4))
        if not keep_out.buffer(8).contains(Point(p)):
            seeds.append(p)
    allp = seeds + [(x + 2 * U_HALF, z) for x, z in seeds] + [(x - 2 * U_HALF, z) for x, z in seeds]
    cells = shapely.voronoi_polygons(MultiPoint(allp), extend_to=box(-3 * U_HALF, BZ0 - 50, 3 * U_HALF, BZ1 + 50))
    seam = unary_union([LineString([(s * U_HALF, -10), (s * U_HALF, 300)]) for s in (-1, 1)]).buffer(0.05)
    edges = []
    for c in cells.geoms:
        cc = c.intersection(dom)
        if cc.is_empty:
            continue
        for g in getattr(cc, "geoms", [cc]):
            if g.geom_type == "Polygon":
                edges.append(g.exterior.difference(seam))
    mosaic = unary_union(edges).difference(unary_union([heart, paws_poly]))  # ribs end at the heart and paw outlines
    lead_lines.append((mosaic, WALL))
    lead_lines.append((heart.exterior, WALL * 1.2))
    for z in (BZ0, BZ1):
        lead_lines.append((LineString([(-U_HALF - 1, z), (U_HALF + 1, z)]), WALL))
    # paws and tail (below the mosaic: relief only)
    for s in (1, -1):
        paw = [(s * 4, 0.5), (s * 4, 12), (s * 9, 21), (s * 17, 23), (s * 25, 20), (s * 29, 11), (s * 29, 0.5)]
        lead_lines.append((front_line(sk.catmull(paw, n=6)), 2.0))
        for xt in (12, 21):
            lead_lines.append((front_line([(s * xt, 14), (s * xt, 20.5)]), 1.4))
    tail = sk.catmull([(68, 4), (62, 12), (50, 17), (39, 16), (33, 10)], n=10)
    lead_lines.append((front_line(tail), 2.4))
    # -- head ---------------------------------------------------------------------------------
    HZ0, HZ1 = 146.0, 220.0
    hdom = box(-U_HALF, HZ0, U_HALF, HZ1)
    w = 70.0
    face = []
    bright = [heart.buffer(-WALL * 0.6)]   # extra-bright features, each framed by a rib
    for s in (1, -1):
        ex, ez = 26, 180
        upper = sk.catmull([(s * ex - 11, ez - 3), (s * ex, ez + 7), (s * ex + 11, ez - 3)], n=10)
        lower = sk.catmull([(s * ex + 8, ez - 3.5), (s * ex, ez + 2.5), (s * ex - 8, ez - 3.5)], n=10)
        crescent = front_poly(upper + lower)
        bright.append(crescent)
        face.append((sk.catmull([(s * (w - 9), 171), (s * 30, 165), (s * 16, 150), (0, 145.5)], n=10), WALL))
        for k in range(3):
            face.append(([(s * 14, 160 + k * 3.5), (s * (w - 20), 157 + k * 7 - 4)], 1.3))
    face.append((sk.catmull([(-w + 4, 196), (-34, 203), (0, 206), (34, 203), (w - 4, 196)], n=10), WALL))
    face.append(([(0, 162.5), (0, 160)], 1.4))
    mouth = front_line(sk.catmull([(-9, 159.5), (-4.5, 156), (0, 159.5), (4.5, 156), (9, 159.5)], n=6))
    bright.append(mouth.buffer(1.5))
    bright.append(front_poly([(-5, 169.5), (5, 169.5), (0, 162.5)]))
    for x0 in (-7, 0, 7):
        face.append(([(x0, 220), (x0 * 0.8, 211)], 1.8))
    for pts, wd in face:
        lead_lines.append((front_line(pts), wd))
    # back of the head: brow ring continues round the back, plus meridians
    ub = x_to_u(w - 4, 196)
    for s in (1, -1):
        lead_lines.append((LineString([(s * ub, 196), (s * (U_HALF + 1), 196)]), WALL))
        for um in (110, 150):
            lead_lines.append((LineString([(s * um, HZ0), (s * um, HZ1)]), WALL))
    for z in (HZ0, HZ1):
        lead_lines.append((LineString([(-U_HALF - 1, z), (U_HALF + 1, z)]), WALL))

    bright_u = unary_union(bright)
    for g in getattr(bright_u, "geoms", [bright_u]):
        lead_lines.append((g.exterior, 1.6))    # rib frame round each bright feature
    leads = unary_union([g.buffer(wd / 2, cap_style=1, join_style=1) for g, wd in lead_lines] + lead_polys)
    bright_u = bright_u.difference(leads)
    ears_uz = unary_union([box(s * 44.0, 205.0, s * 91.0, 300.0) if s > 0 else box(-91.0, 205.0, -44.0, 300.0)
                           for s in (1, -1)])  # ear bases stay solid where they join the head
    panel_area = unary_union([dom.difference(heart.buffer(WALL * 0.6)), hdom]).difference(ears_uz)
    panels = panel_area.difference(leads).difference(bright_u.buffer(0.01))
    panels = [g for g in getattr(panels, "geoms", [panels]) if g.area > 3]
    bright_panels = [g for g in getattr(bright_u, "geoms", [bright_u]) if g.area > 2]
    return leads, panels, bright_panels, dict(body=(BZ0, BZ1), head=(HZ0, HZ1))


def _unused_openings(panels, heart, rng, BZ1):
    """Round 3 picked open panels here. The sides are now closed (owner's choice); kept for reference."""
    # -- openings: some body panels, plus the heart window ------------------------------------
    cand = []
    for g in panels:
        minx, minz, maxx, maxz = g.bounds
        if maxz > BZ1 or g.area < 60 or g.area > 900 or minx < -U_HALF + 1 or maxx > U_HALF - 1:
            continue
        if g.intersects(heart.buffer(2)):
            continue
        hole = pointed(g.buffer(-0.3, join_style=2))
        if hole.area > 45:
            cand.append(hole)
    rng.shuffle(cand)
    return cand[: int(len(cand) * 0.55)]


# ---- Pattern -> solids ------------------------------------------------------------------------
def to_cs(geom):
    polys = [g for g in getattr(geom, "geoms", [geom]) if g.geom_type == "Polygon" and not g.is_empty]
    rings = []
    for p in polys:
        p = shapely.geometry.polygon.orient(p.segmentize(1.0), 1.0)
        rings.append(np.array(p.exterior.coords[:-1]))
        rings += [np.array(r.coords[:-1]) for r in p.interiors]
    return CrossSection(rings, m3.FillRule.EvenOdd)


def _wedge(geom, r0, r1):
    cs = to_cs(geom)
    if cs.is_empty():
        return Manifold()
    ex = Manifold.extrude(cs, 1.0)

    def f(v):
        u, z, t = v[:, 0], v[:, 1], v[:, 2]
        th = -np.pi / 2 + u / RREF
        r = r0 + t * (r1 - r0)
        return np.column_stack([r * np.cos(th), r * np.sin(th), z])
    return ex.warp_batch(f)


def wedge(geom, r0=3.0, r1=115.0):
    """Radial solid of a (u, z) shape. Built from two halves that overlap by 1 mm at the front
    and at the back seam, so the solid never touches itself where the pattern wraps round."""
    zb = (-50, 400)
    left = geom.intersection(box(-U_HALF, zb[0], 0.5, zb[1]))
    right = unary_union([geom.intersection(box(-0.5, zb[0], U_HALF, zb[1])),
                         translate(geom.intersection(box(-U_HALF, zb[0], -U_HALF + 1.0, zb[1])), 2 * U_HALF)])
    return _wedge(left, r0, r1) + _wedge(right, r0, r1)


def ear(sign, inner=False):
    """Ear as the hull of a patch of head surface and a short tip ridge. inner=True gives the hollow.
    The patch is limited so the inner edge of the ear leans out at 45 degrees at most."""
    d = EAR_WALL + 0.6 if inner else 0.4
    tip_x, tip_y = 50.0, -19.0
    pts = []
    for z in np.arange(208, 235, 1.0):
        rp = ring_pts(z, d)
        x_min = max(30.0, tip_x - (H - z) + 3.0)
        sel = (rp[:, 0] * sign >= x_min) & (rp[:, 0] * sign <= 66) & (rp[:, 1] >= -31) & (rp[:, 1] <= -7)
        for x, y in rp[sel]:
            pts.append((x, y, z))
    pts = np.array(pts)
    tip = np.array([[sign * (tip_x - 1.5), tip_y - 3.5, H], [sign * (tip_x + 1.5), tip_y + 3.5, H]])
    if inner:
        c = np.array([sign * 49.0, tip_y])
        v = pts[:, :2] - c
        n = np.linalg.norm(v, axis=1, keepdims=True)
        pts[:, :2] = c + v * np.maximum(n - EAR_WALL, 0.5) / np.maximum(n, 1e-6)
        pts[:, 2] -= 1.5
        tip = np.array([[sign * tip_x, tip_y, H - EAR_WALL * 2.6]])
    return Manifold.hull_points(np.vstack([pts, tip]))


def ring_and_bowl():
    """Mounting ring with a 45-degree cone underneath that becomes a thin bowl to the wall."""
    ri, ro = RING_ID / 2, RING_OD / 2
    zl = RING_Z - RING_T                       # underside at the hole edge
    zo = zl - (ro - ri) + BOWL_T * math.sqrt(2)  # where the bowl's upper surface leaves the ring
    R = 140.0
    prof = [(ri, zl), (ri, RING_Z), (ro, RING_Z), (ro, zo), (R, zo - (R - ro)), (R, zl - (R - ri))]
    return Manifold.revolve(CrossSection([np.array(prof)], m3.FillRule.EvenOdd), 256)


def ear_glow(sign):
    """Cut that thins a triangle on the ear's front face to SKIN_BRIGHT from the inside."""
    tri = CrossSection([np.array([[sign * 40.0, 226.0], [sign * 59.0, 224.0], [sign * 50.0, 243.0]])],
                       m3.FillRule.EvenOdd)
    prism = Manifold.extrude(tri, 60.0).rotate([90, 0, 0]).translate([0, 20.0, 0])  # spans y -40..20
    out = ear(sign)
    slab = out.translate([0, SKIN_BRIGHT / math.cos(math.radians(18)), 0]) - out.translate([0, 3.2, 0])
    return prism ^ slab ^ out


def bowl_windows():
    """Light windows in the 45-degree bowl: one between each pair of radial spokes. The inner end
    is pointed (half-width grows WIN_TAPER per mm), so each layer still rests on the one below."""
    wins = []
    pitch = 2 * math.pi / BOWL_WINDOWS
    for k in range(BOWL_WINDOWS):
        left, right = [], []
        for r in np.arange(WIN_R0, 100.0, 0.5):
            hw = min(WIN_TAPER * (r - WIN_R0), (pitch * r - SPOKE_W) / 2)
            a = hw / r
            left.append((r * math.cos(-a), r * math.sin(-a)))
            right.append((r * math.cos(a), r * math.sin(a)))
        poly = np.array(left + right[::-1][:-1])
        cs = CrossSection([poly], m3.FillRule.EvenOdd).rotate(math.degrees(k * pitch + pitch / 2))
        wins.append(Manifold.extrude(cs, RING_Z + 20.0).translate([0, 0, -10.0]))
    return Manifold.batch_boolean(wins, m3.OpType.Add)


def bowl_ribs():
    """A triangular rib under each spoke, in the radial plane. It starts on the inside wall and rises
    in a straight edge at RIB_EDGE degrees from vertical to the ring, so every layer rests on the one
    below. Thick at the wall (RIB_T_BOTTOM), thinner at the ring (RIB_T_TOP).
    Returns the ribs, the steepest bottom-edge angle and the lowest start height on the wall."""
    ri, ro = RING_ID / 2, RING_OD / 2
    zl = RING_Z - RING_T
    zo = zl - (ro - ri) + BOWL_T * math.sqrt(2)
    z_up = lambda r: zo - (r - ro)  # noqa: E731  bowl upper surface
    rp = ring_pts(0.0, WALL)
    ang = np.arctan2(rp[:, 1], rp[:, 0])
    rad = np.hypot(rp[:, 0], rp[:, 1])
    pitch = 2 * math.pi / BOWL_WINDOWS
    ribs, worst, lowest = [], 0.0, 1e9
    top_ring = (ro - 0.5, zo - 0.2)
    tan_e = math.tan(math.radians(RIB_EDGE))

    def wall_r(phi, z):
        rp_z = ring_pts(z, WALL)
        a_z = np.arctan2(rp_z[:, 1], rp_z[:, 0])
        dd = np.abs((a_z - phi + np.pi) % (2 * np.pi) - np.pi)
        return float(np.hypot(rp_z[:, 0], rp_z[:, 1])[np.argmin(dd)]) + 1.5
    for k in range(BOWL_WINDOWS):
        phi = k * pitch
        z_w = 0.0
        for _ in range(3):  # the wall leans, so find where the 40-degree edge meets it
            r_w = wall_r(phi, z_w)
            z_w = max(0.0, min(top_ring[1] - (r_w - top_ring[0]) / tan_e, z_up(r_w) - 3.0))
        r_w = wall_r(phi, z_w)
        e = np.array([math.cos(phi), math.sin(phi), 0.0])
        t = np.array([-math.sin(phi), math.cos(phi), 0.0])
        pts = []
        for (r, z), th in (((r_w, z_w), RIB_T_BOTTOM), ((r_w, z_up(r_w) - 0.3), RIB_T_BOTTOM),
                           (top_ring, RIB_T_TOP)):
            for sgn in (-1, 1):
                pts.append(r * e + sgn * th / 2 * t + np.array([0, 0, z]))
        ribs.append(Manifold.hull_points(np.array(pts)))
        worst = max(worst, math.degrees(math.atan2(r_w - top_ring[0], top_ring[1] - z_w)))
        lowest = min(lowest, z_w)
    return Manifold.batch_boolean(ribs, m3.OpType.Add), worst, lowest


def adapter_z0():
    """Height (body coordinates) of the adapter's flat bottom = the socket shoulder."""
    ri = RING_ID / 2
    zl = RING_Z - RING_T
    return zl - (ADAPTER_OD / 2 - ri) - ADAPTER_GAP - ADAPTER_BASE


def adapter():
    """Separate ring between the socket shoulder and the shade's 45-degree cone. Flat bottom,
    45-degree cone on top (ADAPTER_GAP below the shade cone), 0.5 mm flat at the bore.
    Built in body coordinates; printed upside up on its flat bottom."""
    ri, ro = RING_ID / 2, ADAPTER_OD / 2
    zl = RING_Z - RING_T
    z0 = adapter_z0()
    top = lambda r: zl - (r - ri) - ADAPTER_GAP  # noqa: E731
    prof = [(ri, z0), (ro, z0), (ro, top(ro)), (ri + 0.5, top(ri + 0.5)), (ri, top(ri + 0.5))]
    return Manifold.revolve(CrossSection([np.array(prof)], m3.FillRule.EvenOdd), 256)


def lip_and_support():
    """Lip on the body that locates the head, carried by a 45-degree ledge on the inside.
    The lip is a straight vertical wall cut from the head's inside outline at its rim (z = NECK),
    LIP_GAP smaller all round, so it is never wider than the head's smallest opening: the head
    slides straight down onto it. A 1 mm 45-degree bevel on the outer top edge guides the head."""
    head_rim = CrossSection([ring_pts(NECK, WALL)], m3.FillRule.EvenOdd)
    outer = head_rim.offset(-LIP_GAP, m3.JoinType.Round)
    inner = head_rim.offset(-(LIP_GAP + LIP_T), m3.JoinType.Round)
    z0, z1, bevel = NECK - 0.2, NECK + LIP_H, 1.0
    straight = Manifold.extrude(outer, z1 - bevel - z0).translate([0, 0, z0])
    top = Manifold.batch_hull([Manifold.extrude(outer, 0.01).translate([0, 0, z1 - bevel - 0.01]),
                               Manifold.extrude(outer.offset(-bevel, m3.JoinType.Round), 0.01).translate([0, 0, z1 - 0.01])])
    lip = (straight + top) - Manifold.extrude(inner, LIP_H + 4).translate([0, 0, z0 - 2])
    b = WALL + LIP_GAP + LIP_T + 0.3   # ledge reaches a little past the lip's inner face
    z_s = NECK - 6.0

    def d_in(z):
        return min(b, WALL + max(0.0, z - z_s))
    sup = loft(WALL - 0.3, z_s, NECK) - loft(0, z_s - 1, NECK + 1, d_fn=lambda z: d_in(z) if z >= z_s else WALL)
    return lip + sup


def build():
    leads, panels, bright, doms = design()
    print(f"pattern: {len(panels)} panels, {len(bright)} bright features, no side openings")
    outer = loft(0.0, 0.0, Z_TOP)
    inner = loft(0.0, -1.0, Z_TOP, d_fn=wall_d)
    shell = (outer + ear(1) + ear(-1)) - (inner + ear(1, True) + ear(-1, True))
    # thin panels, recessed from the inside in STEP stages; bright features go one stage deeper
    P = unary_union(panels)
    PB = unary_union(bright)
    cut = Manifold()
    depths = np.arange(SKIN_BRIGHT, WALL - 1e-6, STEP)
    for d in depths:
        band = loft(d, -1.0, Z_TOP) - loft(d + STEP, -1.0, Z_TOP) if d + STEP < WALL - 1e-6 else loft(d, -1.0, Z_TOP)
        ib = int(round((d - SKIN_BRIGHT) / STEP))
        geom = lower_top(PB, ib * STEP_DZ)
        if d >= SKIN - 1e-6:
            geom = unary_union([geom, lower_top(P, int(round((d - SKIN) / STEP)) * STEP_DZ)])
        cut += wedge(geom) ^ band
    shell -= cut
    shell -= ear_glow(1) + ear_glow(-1)
    # embossed leads, with a stepped underside
    emb = Manifold()
    lead_area = leads.intersection(box(-U_HALF, 0.0, U_HALF, Z_TOP - 4))
    steps = np.arange(0.0, EMBOSS - 1e-6, STEP)
    for i, d in enumerate(steps):
        band = loft(-(d + STEP), 0.0, Z_TOP - 0.5) - loft(-d - 0.0, -1.0, Z_TOP)
        emb += wedge(raise_bottom(lead_area, (i + 1) * STEP_DZ)) ^ band
    emb = (emb + (wedge(lead_area) ^ loft(-0.01, 0.0, Z_TOP))) - inner - (ear(1, True) + ear(-1, True))
    shell += emb
    # ridge vent between the ears
    shell -= Manifold.cube([VENT_L, VENT_W, 20], True).translate([0, 0, Z_TOP])
    body = shell.trim_by_plane([0, 0, -1], -NECK)
    head = shell.trim_by_plane([0, 0, 1], NECK)
    bowl = ring_and_bowl() ^ loft(0.4, 0.0, NECK)
    bowl -= bowl_windows() ^ loft(WALL + 4.0, -1.0, NECK)
    ribs, rib_angle, rib_low = bowl_ribs()
    print(f"bowl ribs: start on the wall from z {rib_low:.1f}, steepest bottom edge {rib_angle:.1f} deg from vertical (limit 45)")
    bowl += ribs ^ loft(0.4, 0.0, NECK)
    body = body + bowl + lip_and_support()
    return main_solid(body), main_solid(head), adapter(), (leads, panels, bright, doms)


def main_solid(man):
    """Keep the largest connected solid; drops zero-volume slivers where pattern wedges touch."""
    parts = man.decompose()
    big = max(parts, key=lambda p: p.volume())
    dropped = sum(p.volume() for p in parts) - big.volume()
    assert dropped < 2.0, f"dropped {dropped:.1f} mm3: real pieces are loose"
    return big


# ---- Checks -----------------------------------------------------------------------------------
def to_trimesh(man):
    import trimesh
    m = man.to_mesh()
    return trimesh.Trimesh(vertices=np.asarray(m.vert_properties)[:, :3], faces=np.asarray(m.tri_verts), process=True)


def section(man, z):
    """Horizontal section of a solid as a shapely geometry (even-odd rings)."""
    rings = man.slice(float(z)).to_polygons()
    g = Polygon()
    for r in rings:
        if len(r) >= 3:
            g = g.symmetric_difference(Polygon(r).buffer(0))
    return g


def layer_check(man, z0, z1, layer=0.2):
    """Print-without-supports check: every layer must sit on the layer below, grown by one
    layer height (45 degrees). Reports material that overhangs more than about 0.6 mm."""
    zs = np.arange(z0 + layer / 2, z1, layer)
    prev, worst = None, []
    for z in zs:
        cur = section(man, z)
        if prev is not None and not cur.is_empty:
            bad = cur.difference(prev.buffer(layer + 0.02)).buffer(-0.3).buffer(0.3)
            if bad.area > 0.05:
                c = bad.centroid
                worst.append((round(float(z), 1), round(bad.area, 1), (round(c.x), round(c.y))))
        prev = cur
    return worst


def export_clean(man, path):
    """Write an STL that slicers read cleanly: simplify away sub-0.03 mm slivers, write,
    read back the float32 file and simplify once more. Returns the final solid."""
    import trimesh
    to_trimesh(man.as_original().simplify(0.03)).export(path)
    tm = trimesh.load(path)
    again = Manifold(Mesh(vert_properties=tm.vertices.astype(np.float32), tri_verts=tm.faces.astype(np.uint32)))
    final = again.simplify(0.03)
    out = to_trimesh(final)
    out.export(path)
    out.export(path.with_suffix(".3mf"))
    return final, out


def clearances():
    """Bulb, neck opening and estimated egg clearances (mm). Prints and returns them."""
    zb0 = RING_Z + BULB_GAP
    lip_d = WALL + LIP_GAP + LIP_T
    side = []
    for z in np.arange(zb0, zb0 + BULB_L, 1.0):
        t = (z - (zb0 + BULB_L / 2)) / (BULB_L / 2)
        rb = BULB_D / 2 * math.sqrt(max(0.0, 1 - t * t))
        d = lip_d if NECK - 6 <= z <= NECK + LIP_H else WALL
        side.append(min(extents(z, d)) - rb)
    inner_top = max(z for z in np.arange(NECK, Z_TOP, 0.5) if min(extents(z, WALL)) > 0.8)
    neck = min(min(2 * extents(z, lip_d)[0], sum(extents(z, lip_d)[1:])) for z in np.arange(NECK, NECK + LIP_H, 0.5))
    egg_top = adapter_z0() - SOCKET_LEN
    a, c = EGG_D / 2, EGG_H / 2
    egg_wall = 99.0
    for z in np.arange(0.0, max(0.0, egg_top), 0.5):
        u = (egg_top - c - z) / c
        r_egg = a * math.sqrt(max(0.0, 1 - u * u))
        egg_wall = min(egg_wall, min(extents(z, WALL)) - r_egg)
    out = dict(bulb_side=round(min(side), 1), bulb_top=round(inner_top - (zb0 + BULB_L), 1),
               neck_opening=round(neck, 1), egg_top_inside_cat=round(egg_top, 1), egg_clearance=round(egg_wall, 1))
    print("clearances:", out)
    return out


def main():
    OUT.mkdir(exist_ok=True)
    print(f"profile: steepest outward slope {check_profiles():.1f} deg (limit 45)")
    clearances()
    body, head, adp, pat = build()
    report = []
    fit = (adp ^ body).volume()
    print(f"adapter: shoulder at z {adapter_z0():.1f}, overlap with body {fit:.3f} mm3 (must be 0), "
          f"stack at the hole {RING_Z - adapter_z0():.1f} mm")
    adp_flat = adp.translate([0, 0, -adapter_z0()])
    # assembly: slide the head straight down onto the body; it must never overlap on the way
    slide = [(dz, (head.translate([0, 0, dz]) ^ body).volume()) for dz in np.arange(12.0, -0.01, -0.5)]
    worst = max(v for _, v in slide)
    print(f"assembly: head slides down onto the body from +12 mm, worst overlap {worst:.4f} mm3 (must be 0)")
    for name, man in (("body", body), ("head", head), ("adapter", adp_flat)):
        man, tm = export_clean(man, OUT / f"cat_shade_{name}.stl")
        _, uses = np.unique(tm.edges_sorted, axis=0, return_counts=True)
        r = np.linalg.norm(tm.vertices[:, :2], axis=1).max()
        zmin, zmax = tm.vertices[:, 2].min(), tm.vertices[:, 2].max()
        bad = layer_check(man, zmin, zmax)
        report.append(dict(part=name, valid=str(man.status()), triangles=len(tm.faces),
                           nonmanifold_edges=int((uses != 2).sum()), volume_cm3=round(tm.volume / 1000, 1),
                           max_radius=round(float(r), 1), z=(round(float(zmin), 2), round(float(zmax), 2)),
                           overhang_spots=bad))
    for rp in report:
        print(rp)
    write_pattern_svg(*pat)
    return report


def write_pattern_svg(leads, panels, bright, doms):
    s = 2.0
    W = 2 * U_HALF * s + 40
    Hh = (H + 10) * s + 40

    def path(g):
        out = []
        for p in getattr(g, "geoms", [g]):
            if p.geom_type != "Polygon":
                continue
            for ring in [p.exterior, *p.interiors]:
                out.append("M" + " L".join(f"{20 + (x + U_HALF) * s:.1f},{20 + (H + 5 - z) * s:.1f}" for x, z in ring.coords) + " Z")
        return " ".join(out)
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W:.0f} {Hh:.0f}" font-family="Inter, sans-serif">',
           f'<rect width="{W:.0f}" height="{Hh:.0f}" fill="#fbfaf7"/>']
    svg.append(f'<path d="{path(unary_union(panels))}" fill="#f7c46c" fill-rule="evenodd"/>')
    svg.append(f'<path d="{path(unary_union(bright))}" fill="#fff3c4" fill-rule="evenodd"/>')
    svg.append(f'<path d="{path(leads.intersection(box(-U_HALF, 0, U_HALF, H)))}" fill="#2b2620" fill-rule="evenodd"/>')
    for z in (NECK, RING_Z):
        y = 20 + (H + 5 - z) * s
        svg.append(f'<line x1="20" x2="{W - 20:.0f}" y1="{y:.1f}" y2="{y:.1f}" stroke="#c0392b" stroke-dasharray="6 4"/>')
    for u, lab in ((0, "front"), (U_HALF / 2, "right side"), (-U_HALF / 2, "left side"), (U_HALF - 1, "back")):
        svg.append(f'<text x="{20 + (u + U_HALF) * s:.0f}" y="{Hh - 6:.0f}" font-size="14" text-anchor="middle">{lab}</text>')
    svg.append("</svg>")
    (OUT / "pattern.svg").write_text("\n".join(svg))


if __name__ == "__main__":
    main()
