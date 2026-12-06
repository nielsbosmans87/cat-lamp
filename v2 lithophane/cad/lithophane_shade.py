#!/usr/bin/env python3
"""Cat lamp v2, Step 1: lithophane cylinder, flat spider and adapter (no picture yet).

Run:  python3 "v2 lithophane/cad/lithophane_shade.py"
Out:  v2 lithophane/cad/out/  (STL + 3MF of each part, in its print orientation)
      v2 lithophane/cad/out/assembly/  (STL of each part in lamp position, for the renders)

Three parts:
- cylinder: one thin wall, Ø140 x 160 mm, open at top and bottom. Printed upright and upside down,
  so the seat ledge inside has its flat face up and its 45-degree chamfer below (no supports).
  The wall is a vertex grid (angle x height), so Step 3 can move each vertex from a height map.
  Step 1 uses a flat placeholder thickness where the picture will go.
- spider: mounting ring Ø47/Ø28 x 5 mm, 24 thin spokes, an outer rim and 3 snap clips.
  Printed flat. It is a stack of vertical extrusions, so nothing can overhang.
- adapter: flat washer Ø40/Ø28 between the socket shoulder and the ring.

How the parts go together: the spider sits on the socket (shoulder -> adapter -> ring -> nut).
The cylinder is lowered straight down over it. Its inside ledge lands on the spider rim, and the
3 clip hooks spring out over the ledge, so the cylinder does not fall off when the lamp is lifted.

Coordinates: lamp position, z = 0 at the bottom edge of the cylinder, z up. Units: mm.
Needs: numpy, shapely, manifold3d, trimesh (+ networkx, lxml for .3mf).
"""
import math
import pathlib

import numpy as np
from shapely.geometry import Polygon

import manifold3d as m3
from manifold3d import CrossSection, Manifold, Mesh

ROOT = pathlib.Path(__file__).resolve().parent
OUT = ROOT / "out"

# ---- Main sizes (owner's numbers) -----------------------------------------------------------
CYL_OD = 140.0        # cylinder outer diameter
CYL_H = 160.0         # cylinder height
RING_Z = 45.0         # top face of the mounting ring above the bottom edge (owner, 2026-12-06)
RING_ID = 28.0        # mounting ring: same interface as v1
RING_OD = 47.0
RING_T = 5.0

# ---- Cylinder wall ---------------------------------------------------------------------------
WALL_PLAIN = 1.2      # plain wall (rims, area around the ledge): thin, so no dark bands (PETG-GF)
WALL_PICTURE = 1.4    # Step 1 placeholder for the picture band (mean of the lithophane range)
RIM_H = 4.0           # plain rim height at top and bottom
PIC_Z0, PIC_Z1 = 49.0, CYL_H - RIM_H   # picture band (above the ledge, below the top rim)
RAMP = 2.0            # thickness ramp between plain wall and picture band
N_THETA = 720         # grid columns (0.5 degree, 0.6 mm on the surface); Step 3 uses about 0.2 mm
DZ = 1.0              # grid row step; Step 3 uses about 0.2 mm

# ---- Seat ledge (inside the cylinder) and spider rim -----------------------------------------
SPIDER_Z0 = RING_Z - RING_T   # flat bottom of the spider = bottom of the ring
SP_RIM_H = 3.0        # spider rim and spoke height at the rim
LEDGE_Z = SPIDER_Z0 + SP_RIM_H  # flat (lower) face of the ledge rests on the rim top
LEDGE_DEPTH = 2.0     # how far the ledge stands in from the plain inner wall
LEDGE_LIP = 0.4       # short vertical face at the ledge's inner edge
PLAY = 0.3            # radial play between spider rim and cylinder wall
SP_RIM_W = 3.0        # radial width of the spider rim

# ---- Spider ------------------------------------------------------------------------------------
N_SPOKES = 24
SPOKE_W = 1.6         # thin vertical blades: thin shadow lines on the wall below
CLIPS = 3             # snap clips, 120 degrees apart, each between two spokes
CLIP_T = 1.0          # radial thickness of the clip beam (it flexes inward)
CLIP_GAP = 0.4        # radial gap between clip and the ledge's inner edge
HOOK = 1.0            # how far the hook stands out from the clip (catches 0.6 mm over the ledge)
HOOK_SLOPE = 1.2      # dz/dr of the hook's lower face (> 1: steeper than 45 degrees, prints clean)
POST_TOP = 7.0        # clip post height above the spider bottom
ADAPTER_OD = 40.0
ADAPTER_T = 2.0       # flat washer: flat top and flat bottom

# ---- Lamp (from v1; egg and socket are estimates, owner to measure) -------------------------
BULB_D, BULB_L, BULB_GAP = 45.0, 70.0, 8.0   # E14 bulb envelope, glass starts BULB_GAP above the ring top
SOCKET_LEN = 69.4     # egg top to socket shoulder (estimated)
EGG_D, EGG_H = 105.0, 120.0                  # estimated
THREAD_FREE = 12.0    # free thread above the shoulder (owner: at least 12 mm)

R_O = CYL_OD / 2
R_IN_PLAIN = R_O - WALL_PLAIN
LEDGE_R = R_IN_PLAIN - LEDGE_DEPTH
SP_RIM_RO = R_IN_PLAIN - PLAY
SP_RIM_RI = SP_RIM_RO - SP_RIM_W
CLIP_RO = LEDGE_R - CLIP_GAP
CLIP_RI = CLIP_RO - CLIP_T


def rev(prof, deg=360.0, seg=360):
    """Revolve an (r, z) outline around the z axis."""
    return Manifold.revolve(CrossSection([np.array(prof, float)], m3.FillRule.EvenOdd), seg, deg)


def annulus(ri, ro, z0, z1, seg=360):
    return rev([(ri, z0), (ro, z0), (ro, z1), (ri, z1)], seg=seg)


# ---- Cylinder ----------------------------------------------------------------------------------
def wall_thickness(theta, z):
    """Wall thickness map t(theta, z). Step 1: plain wall, placeholder band where the picture goes.
    Step 3 replaces the band with the picture's height map."""
    z = np.asarray(z, float)
    up = np.clip((z - PIC_Z0) / RAMP, 0, 1)
    down = np.clip((PIC_Z1 - z) / RAMP, 0, 1)
    band = np.minimum(up, down)
    return WALL_PLAIN + (WALL_PICTURE - WALL_PLAIN) * band + 0 * theta


def tube_mesh(t_fn=wall_thickness, n_theta=N_THETA, dz=DZ):
    """Closed tube from a grid: smooth outer surface at R_O, inner surface at R_O - t(theta, z).
    Every vertex comes from the grid, so a height map gives a smooth surface (no stacked steps)."""
    th = np.linspace(0, 2 * math.pi, n_theta, endpoint=False)
    zs = np.linspace(0, CYL_H, int(round(CYL_H / dz)) + 1)
    T, Z = np.meshgrid(th, zs)                       # rows = z, columns = theta
    t = t_fn(T, Z)
    ro = np.full_like(T, R_O)
    ri = R_O - t
    c, s = np.cos(T), np.sin(T)
    outer = np.stack([ro * c, ro * s, Z], -1).reshape(-1, 3)
    inner = np.stack([ri * c, ri * s, Z], -1).reshape(-1, 3)
    nz, nt = T.shape
    verts = np.vstack([outer, inner])
    off = nz * nt
    idx = lambda i, j: i * nt + (j % nt)  # noqa: E731
    faces = []
    for i in range(nz - 1):
        for j in range(nt):
            a, b, cc, d = idx(i, j), idx(i, j + 1), idx(i + 1, j + 1), idx(i + 1, j)
            faces += [(a, b, cc), (a, cc, d)]                          # outer, normal out
            faces += [(off + a, off + cc, off + b), (off + a, off + d, off + cc)]  # inner, normal in
    for j in range(nt):
        a, b = idx(0, j), idx(0, j + 1)                                # bottom annulus
        faces += [(a, off + b, b), (a, off + a, off + b)]
        a, b = idx(nz - 1, j), idx(nz - 1, j + 1)                      # top annulus
        faces += [(a, b, off + b), (a, off + b, off + a)]
    mesh = Mesh(vert_properties=verts.astype(np.float32), tri_verts=np.array(faces, np.uint32))
    man = Manifold(mesh)
    assert man.status() == m3.Error.NoError, man.status()
    if man.volume() < 0:
        raise RuntimeError("tube faces point inward")
    return man


def ledge():
    """Inside seat ledge. Lamp position: flat face down at LEDGE_Z (it rests on the spider rim),
    45-degree chamfer above. Printed upside down, so the flat face points up: no overhang."""
    r_w = R_O - 0.3   # reach into the wall, so the union is solid
    return rev([(LEDGE_R, LEDGE_Z), (r_w, LEDGE_Z), (r_w, LEDGE_Z + LEDGE_LIP + (r_w - LEDGE_R)),
                (LEDGE_R, LEDGE_Z + LEDGE_LIP)], seg=N_THETA)


def cylinder():
    return tube_mesh() + ledge()


# ---- Spider ------------------------------------------------------------------------------------
def spoke(phi_deg):
    """Thin vertical blade from the ring to the rim: 5 mm high at the ring, SP_RIM_H at the rim."""
    r0, r1 = RING_OD / 2 - 0.5, SP_RIM_RI + 0.5
    z0 = SPIDER_Z0
    prof = [(r0, z0), (r1, z0), (r1, z0 + SP_RIM_H), (r0 + 0.5, z0 + RING_T), (r0, z0 + RING_T)]
    cs = CrossSection([np.array(prof)], m3.FillRule.EvenOdd)
    blade = Manifold.extrude(cs, SPOKE_W).translate([0, 0, -SPOKE_W / 2]).rotate([90, 0, 0])
    return blade.rotate([0, 0, phi_deg])


def clip_angles():
    """(start, post start, end) angles in degrees of each clip, inside one spoke gap."""
    pitch = 360.0 / N_SPOKES
    out = []
    for k in range(CLIPS):
        a = k * 360.0 / CLIPS
        out.append((a + 0.8, a + 9.0, a + 12.0, a + pitch - 0.8))
    return out


def hook_profile():
    """(r, z) outline of the hook on the clip post (lamp position). Lower face is HOOK_SLOPE steep,
    so it prints without support and sits clear of the ledge's 45-degree chamfer."""
    z_lo = LEDGE_Z + LEDGE_LIP + (CLIP_RO - LEDGE_R) + 0.4   # just above the chamfer line
    rt = CLIP_RO + HOOK
    z_tip = z_lo + HOOK * HOOK_SLOPE
    return [(CLIP_RO - 0.3, z_lo), (CLIP_RO, z_lo), (rt, z_tip), (rt, z_tip + 0.2),
            (CLIP_RO, z_tip + 0.2 + HOOK * HOOK_SLOPE), (CLIP_RO - 0.3, z_tip + 0.2 + HOOK * HOOK_SLOPE)]


def arc_piece(prof, a0, a1, seg_per_deg=4):
    deg = a1 - a0
    return rev(prof, deg, max(4, int(deg * seg_per_deg))).rotate([0, 0, a0])


def clip(a_root, a_post, a_end):
    """Snap clip: a thin arc beam (flexes inward) from the rim stub to a post with a hook on top."""
    z0 = SPIDER_Z0
    beam = arc_piece([(CLIP_RI, z0), (CLIP_RO, z0), (CLIP_RO, z0 + SP_RIM_H), (CLIP_RI, z0 + SP_RIM_H)],
                     a_root - 2.5, a_end)
    post = arc_piece([(CLIP_RI, z0), (CLIP_RO, z0), (CLIP_RO, z0 + POST_TOP), (CLIP_RI, z0 + POST_TOP)],
                     a_post, a_end)
    hook = arc_piece(hook_profile(), a_post, a_end)
    return beam + post + hook


def spider(with_clips=True):
    z0 = SPIDER_Z0
    parts = [annulus(RING_ID / 2, RING_OD / 2, z0, z0 + RING_T)]
    parts += [spoke(k * 360.0 / N_SPOKES) for k in range(N_SPOKES)]
    rim = annulus(SP_RIM_RI, SP_RIM_RO, z0, z0 + SP_RIM_H)
    cuts = []
    for a_root, a_post, a_end, a_gap in clip_angles():
        # the rim is open over the clip, so the beam can flex and the hook can pass the ledge
        cuts.append(arc_piece([(SP_RIM_RI - 0.1, z0 - 1), (SP_RIM_RO + 1, z0 - 1),
                               (SP_RIM_RO + 1, z0 + SP_RIM_H + 1), (SP_RIM_RI - 0.1, z0 + SP_RIM_H + 1)],
                              a_root, a_gap))
    rim = rim - Manifold.batch_boolean(cuts, m3.OpType.Add)
    parts.append(rim)
    if with_clips:
        parts += [clip(a, p, e) for a, p, e, _ in clip_angles()]
    return Manifold.batch_boolean(parts, m3.OpType.Add)


def adapter():
    """Flat washer under the ring: flat bottom on the socket shoulder, flat top under the ring."""
    return annulus(RING_ID / 2, ADAPTER_OD / 2, SPIDER_Z0 - ADAPTER_T, SPIDER_Z0)


# ---- Checks (helpers copied from v1 cad/cat_shade.py) ---------------------------------------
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


def strict_overhang(man, z0, z1, layer=0.1):
    """Stricter check than layer_check (which ignores ledges under about 0.6 mm wide): the widest
    bit of each layer that sticks out more than 45 degrees past the layer below, in mm."""
    from shapely.geometry import Point
    prev, worst = None, 0.0
    for z in np.arange(z0 + layer / 2, z1, layer):
        cur = section(man, z)
        if prev is not None and not cur.is_empty:
            bad = cur.difference(prev.buffer(layer + 0.02))
            if bad.area > 0.02:
                pts = [Point(c) for g in getattr(bad, "geoms", [bad]) for c in g.exterior.coords]
                worst = max(worst, max(prev.distance(q) for q in pts))
        prev = cur
    return round(worst, 2)


def export_clean(man, path):
    """Write STL and 3MF that slicers read cleanly. Returns (solid, trimesh)."""
    import trimesh
    to_trimesh(man.as_original().simplify(0.01)).export(path)
    tm = trimesh.load(path)
    again = Manifold(Mesh(vert_properties=tm.vertices.astype(np.float32), tri_verts=tm.faces.astype(np.uint32)))
    final = again.simplify(0.01)
    out = to_trimesh(final)
    out.export(path)
    out.export(path.with_suffix(".3mf"))
    return final, out


def slide_check(cyl, spd, start=20.0, step=0.25):
    """Lower the cylinder straight down onto the spider; return the worst overlap (mm3) on the way."""
    return max((cyl.translate([0, 0, dz]) ^ spd).volume() for dz in np.arange(start, -0.001, -step))


def clip_numbers():
    """Snap: how far each clip must bend, and the bending strain of the beam (simple cantilever)."""
    deflect = (CLIP_RO + HOOK) - LEDGE_R + 0.1          # hook tip must pass the ledge edge
    a_root, a_post, a_end, _ = clip_angles()[0]
    L = math.radians((a_post + a_end) / 2 - a_root) * (CLIP_RO + CLIP_RI) / 2
    strain = 1.5 * CLIP_T * deflect / L ** 2           # eps = 3 t d / (2 L^2)
    catch = CLIP_RO + HOOK - LEDGE_R
    return dict(deflection_mm=round(deflect, 2), beam_length_mm=round(L, 1),
                strain_pct=round(100 * strain, 2), catch_over_ledge_mm=round(catch, 2))


def clearances():
    """Bulb, thread and (estimated) egg clearances in mm."""
    zb0 = RING_Z + BULB_GAP
    shoulder = SPIDER_Z0 - ADAPTER_T
    return dict(
        bulb_to_wall=round(LEDGE_R - BULB_D / 2, 1) if zb0 < LEDGE_Z + 3 else round(R_O - WALL_PICTURE - 1.0 - BULB_D / 2, 1),
        bulb_top_to_cylinder_top=round(CYL_H - (zb0 + BULB_L), 1),
        bulb_glass_z=(zb0, zb0 + BULB_L),
        ring_top_to_bulb=BULB_GAP,
        stack_on_thread=round(RING_T + ADAPTER_T, 1),
        thread_left_for_nut=round(THREAD_FREE - RING_T - ADAPTER_T, 1),
        shoulder_z=shoulder,
        egg_top_z_estimated=round(shoulder - SOCKET_LEN, 1),
        gap_cylinder_bottom_to_egg_top_estimated=round(-(shoulder - SOCKET_LEN), 1),
    )


def main():
    OUT.mkdir(exist_ok=True)
    (OUT / "assembly").mkdir(exist_ok=True)
    cyl, spd, spd_rigid, adp = cylinder(), spider(), spider(with_clips=False), adapter()

    print("clearances:", clearances())
    print("clips:", clip_numbers())
    seated = (cyl ^ spd).volume()
    slide = slide_check(cyl, spd_rigid)
    print(f"assembly: seated overlap cylinder/spider {seated:.4f} mm3 (must be 0)")
    print(f"assembly: cylinder lowered from +20 mm onto the spider without clips, worst overlap {slide:.4f} mm3 (must be 0)")
    print(f"assembly: adapter/spider {(adp ^ spd).volume():.4f}, adapter/cylinder {(adp ^ cyl).volume():.4f} mm3 (must be 0)")
    # The hooks are meant to touch the ledge on the way down (that is the snap). Show where.
    hits = [(round(float(dz), 2), round((cyl.translate([0, 0, dz]) ^ spd).volume(), 2))
            for dz in np.arange(6.0, -0.001, -0.25)]
    print("assembly: hook contact while lowering (dz, mm3):", [h for h in hits if h[1] > 0] or "none")

    for name, man in (("cylinder", cyl), ("spider", spd), ("adapter", adp)):
        to_trimesh(man).export(OUT / "assembly" / f"{name}.stl")

    # print orientation: cylinder upside down; spider and adapter flat on their bottoms
    prints = {
        "v2_cylinder_placeholder": cyl.mirror([0, 0, 1]).translate([0, 0, CYL_H]),
        "v2_spider": spd.translate([0, 0, -SPIDER_Z0]),
        "v2_adapter": adp.translate([0, 0, -(SPIDER_Z0 - ADAPTER_T)]),
    }
    report = []
    for name, man in prints.items():
        man, tm = export_clean(man, OUT / f"{name}.stl")
        _, uses = np.unique(tm.edges_sorted, axis=0, return_counts=True)
        zmin, zmax = tm.vertices[:, 2].min(), tm.vertices[:, 2].max()
        bb = tm.bounds
        report.append(dict(part=name, valid=str(man.status()), triangles=len(tm.faces),
                           nonmanifold_edges=int((uses != 2).sum()), watertight=bool(tm.is_watertight),
                           volume_cm3=round(tm.volume / 1000, 1), mass_petg_g=round(tm.volume / 1000 * 1.30, 0),
                           size_mm=tuple(round(float(v), 1) for v in bb[1] - bb[0]),
                           overhang_spots=layer_check(man, zmin, zmax),
                           strict_overhang_mm=strict_overhang(man, zmin, zmax)))
    for r in report:
        print(r)
    return report


if __name__ == "__main__":
    main()
