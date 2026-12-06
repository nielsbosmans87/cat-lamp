#!/usr/bin/env python3
"""Cat lamp v2, Step 1 (round 2): lithophane cylinder, rising-spoke spider and adapter (no picture yet).

Run:  python3 "v2 lithophane/cad/lithophane_shade.py"
Out:  v2 lithophane/cad/out/  (STL + 3MF of each part, in its print orientation)
      v2 lithophane/cad/out/assembly/  (STL of each part in lamp position, for the renders)

Three parts:
- cylinder: one thin wall, Ø140 x 160 mm, open at top and bottom, white PETG. Printed upright and
  upside down. At the top rim (lamp position) there are 8 small lugs with a slot each; the cylinder
  hangs on the spider by these lugs. The wall is a vertex grid (angle x height), so Step 3 can move
  each vertex from the picture's height map. Step 1 uses a flat placeholder thickness.
- spider: mounting ring Ø47/Ø28 x 5 mm and 8 spokes that rise steeply (about 70 degrees) from the ring
  to the top rim. Each spoke is a thin blade in a plane through the lamp's axis, so it is edge-on to
  the bulb's light. Printed upright with the ring on the bed: every spoke leans at most 20 degrees.
- adapter: flat washer Ø40/Ø28 between the socket shoulder and the ring.

How the parts go together: the spider sits on the socket (shoulder -> adapter -> ring -> nut). The
cylinder is lowered straight down over it, turned so the 8 lug slots slide over the 8 spoke fins, until
the lugs rest on the flat spoke ends. The bulb sits near mid-height, as in most lithophane lamps.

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
RING_Z = 40.0         # top face of the mounting ring above the bottom edge: bulb near mid-height
RING_ID = 28.0        # mounting ring: same interface as v1
RING_OD = 47.0
RING_T = 5.0

# ---- Lithophane wall (white PETG, values used by lithophane lamp makers online) ---------------
T_MIN, T_MAX = 0.6, 3.0   # brightest / darkest picture thickness (calibration strip decides)
WALL_PLAIN = 1.6      # plain rims: never darker than the picture's dark areas, no dark bands
WALL_PICTURE = 1.8    # Step 1 placeholder for the picture band (middle of 0.6-3.0)
PIC_Z0, PIC_Z1 = 5.0, 148.0   # picture band; plain rims below and above (lugs at the top)
RAMP = 2.0            # thickness ramp between plain wall and picture band
N_THETA = 720         # grid columns (0.5 degree, 0.6 mm on the surface); Step 3 uses about 0.2 mm
DZ = 1.0              # grid row step; Step 3 uses about 0.2 mm

# ---- Spider -----------------------------------------------------------------------------------
N_SPOKES = 8          # few spokes: wide gaps at the top, so a hand reaches the bulb and the nut
SPOKE_W = 2.4         # blade width (seen from the bulb)
Z_SEAT = 154.0        # flat spoke ends: the cylinder's lugs rest here
R_END = 66.5          # outer corner of the spoke end: clears a 3.0 mm picture wall (inner r 67.0) while sliding
DEPTH_ROOT, DEPTH_END = 12.0, 8.0   # blade depth (vertical) at the ring and at the end
FIN_W, FIN_R0, FIN_R1, FIN_H = 2.0, 64.3, 66.3, 3.0   # locating fin on each spoke end
PAD_W = 6.0           # spoke end widens to this (45-degree chamfer below), the lug rests on it
PLAY = 0.3            # play between fin and pocket, every side
POCKET_GAP = 0.5      # free space above the fin top
LEAD_IN = 0.5         # chamfer at the pocket mouth and on the fin top
ADAPTER_OD = 40.0
ADAPTER_T = 2.0       # flat washer: flat top and flat bottom

# ---- Lugs on the cylinder (top rim) ------------------------------------------------------------
LUG_W = 10.0          # tangential width
LUG_RI = 61.0         # inner face (about 3 mm wall on the bulb side of the pocket)

# ---- Lamp (from the owner's photo with a ruler, 2026-12-06: about +-10 mm) -------------------
BULB_D, BULB_L, BULB_GAP = 45.0, 70.0, 8.0   # E14 bulb envelope, glass starts BULB_GAP above the ring top
SOCKET_LEN = 22.0     # egg top to socket shoulder (photo)
THREAD_FREE = 25.0    # free thread above the shoulder (photo)
EGG_H = 205.0         # egg height (photo)
# egg outline (radius, depth below the egg top), teardrop from the photo
EGG_PROFILE = [(22, 0), (27, 10), (36, 30), (50, 65), (61, 105), (67, 140), (67, 165), (60, 188), (45, 200), (30, 205)]

R_O = CYL_OD / 2
R_IN_PLAIN = R_O - WALL_PLAIN
SPIDER_Z0 = RING_Z - RING_T           # flat bottom of the ring
SHOULDER_Z = SPIDER_Z0 - ADAPTER_T
EGG_TOP_Z = SHOULDER_Z - SOCKET_LEN


def rev(prof, deg=360.0, seg=360):
    """Revolve an (r, z) outline around the z axis."""
    return Manifold.revolve(CrossSection([np.array(prof, float)], m3.FillRule.EvenOdd), seg, deg)


def annulus(ri, ro, z0, z1, seg=360):
    return rev([(ri, z0), (ro, z0), (ro, z1), (ri, z1)], seg=seg)


def arc_piece(prof, a0, a1, seg_per_deg=4):
    deg = a1 - a0
    return rev(prof, deg, max(4, int(deg * seg_per_deg))).rotate([0, 0, a0])


def radial_prism(prof, width, phi_deg):
    """Extrude an (r, z) outline to a given width, centred on the radial plane at angle phi."""
    cs = CrossSection([np.array(prof, float)], m3.FillRule.EvenOdd)
    m = Manifold.extrude(cs, width).translate([0, 0, -width / 2]).rotate([90, 0, 0])
    return m.rotate([0, 0, phi_deg])


def spoke_angles():
    return [k * 360.0 / N_SPOKES for k in range(N_SPOKES)]


# ---- Cylinder ----------------------------------------------------------------------------------
def wall_thickness(theta, z, t_picture=WALL_PICTURE):
    """Wall thickness map t(theta, z). Step 1: plain wall, placeholder band where the picture goes.
    Step 3 replaces the band with the picture's height map (T_MIN .. T_MAX)."""
    z = np.asarray(z, float)
    band = np.minimum(np.clip((z - PIC_Z0) / RAMP, 0, 1), np.clip((PIC_Z1 - z) / RAMP, 0, 1))
    return WALL_PLAIN + (t_picture - WALL_PLAIN) * band + 0 * theta


def tube_mesh(t_fn=wall_thickness, n_theta=N_THETA, dz=DZ):
    """Closed tube from a grid: smooth outer surface at R_O, inner surface at R_O - t(theta, z).
    Every vertex comes from the grid, so a height map gives a smooth surface (no stacked steps)."""
    th = np.linspace(0, 2 * math.pi, n_theta, endpoint=False)
    zs = np.linspace(0, CYL_H, int(round(CYL_H / dz)) + 1)
    T, Z = np.meshgrid(th, zs)                       # rows = z, columns = theta
    ri = R_O - t_fn(T, Z)
    c, s = np.cos(T), np.sin(T)
    outer = np.stack([R_O * c, R_O * s, Z], -1).reshape(-1, 3)
    inner = np.stack([ri * c, ri * s, Z], -1).reshape(-1, 3)
    nz, nt = T.shape
    off = nz * nt
    i, j = np.meshgrid(np.arange(nz - 1), np.arange(nt), indexing="ij")
    a, b = i * nt + j, i * nt + (j + 1) % nt
    cc, d = (i + 1) * nt + (j + 1) % nt, (i + 1) * nt + j
    quads = [np.stack(f, -1).reshape(-1, 3) for f in
             ((a, b, cc), (a, cc, d), (off + a, off + cc, off + b), (off + a, off + d, off + cc))]
    jj = np.arange(nt)
    b0, b1 = jj, (jj + 1) % nt
    t0, t1 = (nz - 1) * nt + jj, (nz - 1) * nt + (jj + 1) % nt
    caps = [np.stack(f, -1) for f in ((b0, off + b1, b1), (b0, off + b0, off + b1),
                                      (t0, t1, off + t1), (t0, off + t1, off + t0))]
    faces = np.vstack(quads + caps).astype(np.uint32)
    verts = np.vstack([outer, inner]).astype(np.float32)
    man = Manifold(Mesh(vert_properties=verts, tri_verts=faces))
    assert man.status() == m3.Error.NoError, man.status()
    assert man.volume() > 0, "tube faces point inward"
    return man


def hull_box(pts, phi_deg):
    """Convex hull of local points (x = radial, y = tangential, z), turned to angle phi."""
    return Manifold.hull_points([list(map(float, q)) for q in pts]).rotate([0, 0, phi_deg])


def rect(r0, r1, hw, z):
    return [(r0, -hw, z), (r1, -hw, z), (r1, hw, z), (r0, hw, z)]


def lug(phi_deg):
    """Small block on the inside of the top rim, with a blind pocket for a spoke fin. The pocket is open
    only at the bottom. Its roof is a 45-degree gable, so it prints without support (cylinder upside down);
    its mouth has a 0.5 mm lead-in chamfer."""
    r_w = R_O - 0.3
    block = radial_prism([(LUG_RI, Z_SEAT), (r_w, Z_SEAT), (r_w, CYL_H), (LUG_RI, CYL_H)], LUG_W, phi_deg)
    p0, p1, hw = FIN_R0 - PLAY, FIN_R1 + PLAY, FIN_W / 2 + PLAY
    z_wall = Z_SEAT + FIN_H + POCKET_GAP
    body = hull_box(rect(p0, p1, hw, Z_SEAT - 1) + rect(p0, p1, hw, z_wall)
                    + [(p0, 0, z_wall + hw), (p1, 0, z_wall + hw)], phi_deg)
    c = LEAD_IN
    mouth = hull_box(rect(p0 - c, p1 + c, hw + c, Z_SEAT - 1) + rect(p0 - c, p1 + c, hw + c, Z_SEAT)
                     + rect(p0, p1, hw, Z_SEAT + c), phi_deg)
    return block - body - mouth


def cylinder(t_picture=WALL_PICTURE):
    tube = tube_mesh(lambda T, Z: wall_thickness(T, Z, t_picture))
    return Manifold.batch_boolean([tube] + [lug(a) for a in spoke_angles()], m3.OpType.Add)


# ---- Spider ------------------------------------------------------------------------------------
def spoke_lines():
    """Lower and upper edge of a blade as (r0, z0, r1, z1). The lower edge starts on the bed at the
    ring and ends at the outer corner of the flat end; the upper edge is DEPTH_* higher."""
    r0, z0 = RING_OD / 2, SPIDER_Z0
    slope = (Z_SEAT - z0) / (R_END - r0)
    r_up_end = R_END - DEPTH_END / slope
    return (r0, z0, R_END, Z_SEAT), (RING_OD / 2 - 1.5, z0 + DEPTH_ROOT, r_up_end, Z_SEAT), slope


def spoke(phi_deg):
    (r0, z0, r1, z1), (u0, w0, u1, w1), _ = spoke_lines()
    blade = radial_prism([(u0, z0), (r0, z0), (r1, z1), (u1, w1), (u0, w0)], SPOKE_W, phi_deg)
    # pad: the blade end widens to PAD_W with a 45-degree chamfer underneath (prints without support)
    hw, z_top = SPOKE_W / 2, Z_SEAT
    z_ch = z_top - 1.0                      # straight part 1 mm, chamfer below it
    z_bot = z_ch - (PAD_W / 2 - hw)
    trap = CrossSection([np.array([(-hw, z_bot), (hw, z_bot), (PAD_W / 2, z_ch), (PAD_W / 2, z_top),
                                   (-PAD_W / 2, z_top), (-PAD_W / 2, z_ch)])], m3.FillRule.EvenOdd)
    wedge = Manifold.extrude(trap, 40.0).translate([0, 0, 40.0]).rotate([90, 0, 0]).rotate([0, 0, 90 + phi_deg])
    wide = radial_prism([(u0, z0), (r0, z0), (r1, z1), (u1, w1), (u0, w0)], PAD_W, phi_deg)
    blade = blade + (wide ^ wedge)
    c, hw = LEAD_IN, FIN_W / 2      # fin with a 0.5 mm chamfer on top: it finds the pocket more easily
    fin = hull_box(rect(FIN_R0, FIN_R1, hw, Z_SEAT - 0.5) + rect(FIN_R0, FIN_R1, hw, Z_SEAT + FIN_H - c)
                   + rect(FIN_R0 + c, FIN_R1 - c, hw - c, Z_SEAT + FIN_H), phi_deg)
    return blade + fin


def spider():
    parts = [annulus(RING_ID / 2, RING_OD / 2, SPIDER_Z0, RING_Z)] + [spoke(a) for a in spoke_angles()]
    return Manifold.batch_boolean(parts, m3.OpType.Add)


def adapter():
    """Flat washer under the ring: flat bottom on the socket shoulder, flat top under the ring."""
    return annulus(RING_ID / 2, ADAPTER_OD / 2, SHOULDER_Z, SPIDER_Z0)


# ---- Checks ----------------------------------------------------------------------------------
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
    """v1 print check: every layer must sit on the layer below, grown by one layer height
    (45 degrees). Reports material that overhangs more than about 0.6 mm."""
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


def trapped_check(cyl, spd, shift=1.0, turn=2.0):
    """Seated cylinder moved sideways in 8 directions and turned both ways: each move must hit the fins
    (overlap > 0), so the fins cannot slip out of the pockets. Returns the smallest overlap in mm3."""
    moves = [cyl.translate([shift * math.cos(math.radians(a)), shift * math.sin(math.radians(a)), 0])
             for a in range(0, 360, 45)] + [cyl.rotate([0, 0, t]) for t in (-turn, turn)]
    return round(min((m ^ spd).volume() for m in moves), 2)


def bulb_r(z):
    zb0 = RING_Z + BULB_GAP
    t = (z - (zb0 + BULB_L / 2)) / (BULB_L / 2)
    return BULB_D / 2 * math.sqrt(max(0.0, 1 - t * t))


def egg_r(z):
    """Egg radius at height z (lamp coordinates), from the photo outline."""
    d = EGG_TOP_Z - z
    rs, ds = zip(*EGG_PROFILE)
    return float(np.interp(d, ds, rs, left=0.0, right=0.0))


def light_profile(zs=None, bulb=(None, None)):
    """Relative light on the wall from the bulb as a line on the axis (1.0 = brightest spot)."""
    zs = np.arange(1.0, CYL_H, 1.0) if zs is None else zs
    b0 = RING_Z + BULB_GAP if bulb[0] is None else bulb[0]
    b1 = b0 + BULB_L if bulb[1] is None else bulb[1]
    src = np.linspace(b0, b1, 200)
    R = R_IN_PLAIN
    e = np.array([np.mean(R / (R ** 2 + (z - src) ** 2) ** 1.5) for z in zs])
    return zs, e / e.max()


def clearances():
    """Bulb, spoke, thread and egg clearances in mm."""
    (r0, z0, r1, z1), (u0, w0, u1, w1), slope = spoke_lines()
    zb0 = RING_Z + BULB_GAP
    gaps = []
    for z in np.arange(zb0, zb0 + BULB_L, 0.5):
        r_in = u0 + (z - w0) * (u1 - u0) / (w1 - w0)      # blade inner (upper) edge at this height
        gaps.append(r_in - bulb_r(z))
    egg = min(R_O - WALL_PLAIN - egg_r(z) for z in np.arange(0, max(0.0, EGG_TOP_Z) + 0.01, 0.5))
    r_mid = 45.0
    zs, e = light_profile()
    return dict(
        bulb_glass_z=(zb0, zb0 + BULB_L),
        bulb_to_wall=round(R_O - T_MAX - BULB_D / 2, 1),
        bulb_top_to_cylinder_top=round(CYL_H - (zb0 + BULB_L), 1),
        bulb_to_spokes_min=round(min(gaps), 1),
        spoke_angle_from_horizontal_deg=round(math.degrees(math.atan(slope)), 1),
        spoke_lean_from_vertical_deg=round(90 - math.degrees(math.atan(slope)), 1),
        hand_gap_between_spokes_at_top=round(2 * math.pi * 66 / N_SPOKES - SPOKE_W, 1),
        spoke_shadow_width_on_wall_point_source=round(SPOKE_W * R_IN_PLAIN / r_mid, 1),
        stack_on_thread=RING_T + ADAPTER_T,
        thread_left_for_nut_photo=round(THREAD_FREE - RING_T - ADAPTER_T, 1),
        egg_top_z_photo=round(EGG_TOP_Z, 1),
        cylinder_to_egg_min_photo=round(egg, 1),
        light_bottom_mid_top=[round(float(e[i]), 2) for i in (0, len(e) // 2, -1)],
    )


def main():
    OUT.mkdir(exist_ok=True)
    (OUT / "assembly").mkdir(exist_ok=True)
    for old in OUT.glob("v2_*"):
        if "calibration" not in old.name:
            old.unlink()
    cyl, spd, adp = cylinder(), spider(), adapter()
    worst = cylinder(T_MAX)    # thickest possible picture: the spokes must still pass

    print("clearances:", clearances())
    print(f"assembly: seated overlap cylinder/spider {(cyl ^ spd).volume():.4f} mm3 (must be 0)")
    print(f"assembly: cylinder lowered from +20 mm onto the spider, worst overlap {slide_check(cyl, spd):.4f} mm3 (must be 0)")
    print(f"assembly: same with a {T_MAX} mm picture everywhere, worst overlap {slide_check(worst, spd):.4f} mm3 (must be 0)")
    print(f"assembly: adapter/spider {(adp ^ spd).volume():.4f}, adapter/cylinder {(adp ^ cyl).volume():.4f} mm3 (must be 0)")
    lift = [(dz, round((cyl.translate([0, 0, -dz]) ^ spd).volume(), 1)) for dz in (0.5, 1.0)]
    print("assembly: cylinder pushed 0.5 / 1.0 mm lower than seated hits the spoke ends (mm3):", lift)
    print("assembly: trapped check, seated cylinder moved 1 mm sideways or turned 2 deg (every value must be > 0):",
          trapped_check(cyl, spd))

    for name, man in (("cylinder", cyl), ("spider", spd), ("adapter", adp)):
        to_trimesh(man).export(OUT / "assembly" / f"{name}.stl")

    prints = {
        "v2_cylinder_placeholder": cyl.mirror([0, 0, 1]).translate([0, 0, CYL_H]),   # upside down
        "v2_spider": spd.translate([0, 0, -SPIDER_Z0]),                               # ring on the bed
        "v2_adapter": adp.translate([0, 0, -SHOULDER_Z]),
    }
    report = []
    for name, man in prints.items():
        man, tm = export_clean(man, OUT / f"{name}.stl")
        _, uses = np.unique(tm.edges_sorted, axis=0, return_counts=True)
        zmin, zmax = tm.vertices[:, 2].min(), tm.vertices[:, 2].max()
        bb = tm.bounds
        report.append(dict(part=name, valid=str(man.status()), triangles=len(tm.faces),
                           nonmanifold_edges=int((uses != 2).sum()), watertight=bool(tm.is_watertight),
                           volume_cm3=round(tm.volume / 1000, 1), mass_petg_g=round(tm.volume / 1000 * 1.27),
                           size_mm=tuple(round(float(v), 1) for v in bb[1] - bb[0]),
                           overhang_spots=layer_check(man, zmin, zmax),
                           strict_overhang_mm=strict_overhang(man, zmin, zmax)))
    for r in report:
        print(r)
    return report


if __name__ == "__main__":
    main()
