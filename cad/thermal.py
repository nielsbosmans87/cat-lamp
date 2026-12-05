#!/usr/bin/env python3
"""Heat check of the cat shade: can PLA or PETG get soft with an LED or a CFL (energy-saving) bulb?

Run:  python3 cad/thermal.py
Out:  cad/out/thermal_report.md, cad/out/thermal_<case>.npz (face temperatures for the heat-map render)

Steady-state thermal-network model on the real exported mesh (cad/out/cat_shade_*.stl). Not full CFD:
- Bulb: glass at a typical surface temperature, sized to the E14 envelope. It radiates infrared to every
  triangle it can see (view factor, with a depth-map visibility test from the bulb centre) and heats the air.
  The base/electronics heat also goes into the air. Some of the light is absorbed by the white plastic.
- Air: chimney flow from the bowl windows to the ridge vent, solved against the heat it carries away.
  Hot layer under the head roof, plus the bulb's hot plume where it hits the roof (Heskestad plume).
- Wall: each triangle balances heat in (radiation, light, hot air) against conduction through its real
  local thickness and losses to the room (natural convection + radiation). Sideways spreading is ignored,
  which makes hot spots a little hotter than reality (the safe side).
- Inner parts (ring, bowl, ribs): air on both sides; the ring also touches the warm socket.
Expect roughly +/-10 to 15 degC. Confirm with a 2 h test run and a thermometer before leaving the lamp on.
"""
import math
import pathlib
import sys

import numpy as np
import trimesh
from scipy.spatial import cKDTree

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import cat_shade as cs  # noqa: E402

SIGMA = 5.670e-8
G = 9.81
CP, RHO = 1006.0, 1.18          # air
EPS_WALL, EPS_GLASS = 0.9, 0.9
H_IN, H_IN_PLUME, H_GLASS = 4.0, 7.0, 8.0   # W/m2K inside, under the plume, glass to air
CD = 0.6                         # discharge coefficient of the openings
DEBUG = False        # print solver steps (for checking)
LIGHT_ABS = 0.15                 # part of the visible light the white plastic absorbs

# Bulbs: power (W), part that leaves as light, glass surface temperature (degC), base temperature (degC)
# Sources: LED E14 surface 30-60 degC, tc max 70 degC (LEDVANCE datasheet, OliNo test);
# CFL tube wall 70-100 degC (OSRAM DULUX guide max ~100 degC; US patent 5769530: 70-100 degC typical).
# The base temperatures are assumptions (electronics inside the base), stated in the report.
BULBS = {
    "LED 5 W": dict(P=5.0, light=0.25, Tg=50.0, Tbase=60.0),
    "CFL 7 W": dict(P=7.0, light=0.17, Tg=80.0, Tbase=70.0),
    "CFL 11 W": dict(P=11.0, light=0.17, Tg=92.0, Tbase=80.0),
    "CFL 15 W": dict(P=15.0, light=0.17, Tg=100.0, Tbase=90.0),
    "Incandescent 25 W (reference only)": dict(P=25.0, light=0.03, Tg=150.0, Tbase=110.0),
}
# Heat deflection temperature at 0.45 MPa (ISO 75), safe end of the datasheet ranges
MATERIALS = {"PLA": dict(k=0.13, hdt=55.0), "PETG": dict(k=0.20, hdt=68.0)}
AMBIENTS = (25.0, 30.0)


# ---- Geometry --------------------------------------------------------------------------------
def load_faces():
    parts = []
    for name in ("body", "head"):
        tm = trimesh.load(ROOT / "out" / f"cat_shade_{name}.stl")
        parts.append((name, tm))
    c = np.vstack([tm.triangles_center for _, tm in parts]) / 1000.0
    n = np.vstack([tm.face_normals for _, tm in parts])
    a = np.maximum(np.concatenate([tm.area_faces for _, tm in parts]) / 1e6, 1e-12)  # no zero-area slivers
    part = np.concatenate([np.full(len(tm.faces), i) for i, (_, tm) in enumerate(parts)])
    return parts, c, n, a, part


def outer_radius_table():
    zs = np.arange(-1.0, cs.Z_TOP + 0.5, 0.5)
    angs = np.radians(np.arange(-180, 181, 1.0))
    tab = np.zeros((len(zs), len(angs)))
    for i, z in enumerate(zs):
        p = cs.ring_pts(min(max(z, 0.0), cs.Z_TOP), 0.0)
        th = np.arctan2(p[:, 1], p[:, 0])
        r = np.hypot(p[:, 0], p[:, 1])
        o = np.argsort(th)
        tab[i] = np.interp(angs, th[o], r[o], period=2 * np.pi)
    return zs, angs, tab


def classify(c, n):
    """outer = faces on the outside skin (lose heat to the room). Others face the inside."""
    zs, angs, tab = outer_radius_table()
    x, y, z = c[:, 0] * 1000, c[:, 1] * 1000, c[:, 2] * 1000
    r = np.hypot(x, y)
    th = np.arctan2(y, x)
    zi = np.clip(((z + 1.0) / 0.5).astype(int), 0, len(zs) - 1)
    ai = np.clip(((np.degrees(th) + 180)).round().astype(int), 0, len(angs) - 1)
    r_out = tab[zi, ai]
    radial = np.column_stack([x / np.maximum(r, 1e-6), y / np.maximum(r, 1e-6), np.zeros_like(r)])
    out_dir = (n * radial).sum(1) + np.where(z > cs.Z_TOP - 15, n[:, 2], 0)
    outer = (r > r_out - 1.3) & (out_dir > 0)
    # ears stick out of the loft: outer when the normal points away from the ear's own axis
    for s in (1, -1):
        e = (z > 205) & (np.abs(x - s * 49) < 20) & (y > -33) & (y < -5)
        v = np.column_stack([x - s * 49, y + 19, np.zeros_like(x)])
        outer[e] = ((n[e] * v[e]).sum(1) > 0) | (n[e, 2] > 0.6)
    return outer


def bulb_points(n_ring=24, n_z=14):
    """Sample points (m), outward normals and areas on the bulb ellipsoid."""
    a, b = cs.BULB_D / 2000, cs.BULB_L / 2000
    zc = (cs.RING_Z + cs.BULB_GAP) / 1000 + b
    pts, nrm, area = [], [], []
    for i in range(n_z):
        v0, v1 = math.pi * i / n_z, math.pi * (i + 1) / n_z
        v = (v0 + v1) / 2
        for j in range(n_ring):
            u = 2 * math.pi * (j + 0.5) / n_ring
            p = np.array([a * math.sin(v) * math.cos(u), a * math.sin(v) * math.sin(u), zc - b * math.cos(v)])
            nn = np.array([p[0] / a**2, p[1] / a**2, (p[2] - zc) / b**2])
            nn /= np.linalg.norm(nn)
            # area of the band patch (approximate)
            ds = math.hypot(a * (math.sin(v1) - math.sin(v0)), b * (math.cos(v1) - math.cos(v0)))
            area.append(2 * math.pi * a * math.sin(v) / n_ring * ds)
            pts.append(p)
            nrm.append(nn)
    return np.array(pts), np.array(nrm), np.array(area), zc


def visibility(c, n):
    """Depth map seen from the bulb centre: a face is lit when nothing nearer lies in its direction."""
    _, _, _, zc = bulb_points()
    d = c - np.array([0, 0, zc])
    dist = np.linalg.norm(d, axis=1)
    facing = (n * -d).sum(1) > 0
    th = np.arctan2(d[:, 1], d[:, 0])
    ph = np.arccos(np.clip(d[:, 2] / dist, -1, 1))
    nb_t, nb_p = 720, 360
    bi = np.clip(((th + np.pi) / (2 * np.pi) * nb_t).astype(int), 0, nb_t - 1)
    bj = np.clip((ph / np.pi * nb_p).astype(int), 0, nb_p - 1)
    key = bi * nb_p + bj
    depth = np.full(nb_t * nb_p, np.inf)
    np.minimum.at(depth, key[facing], dist[facing])
    return facing & (dist <= depth[key] + 0.0015)


def view_factors(c, n, a, vis):
    """Fraction of the bulb's emitted radiation that each visible face receives (sums to <= 1)."""
    bp, bn, ba, _ = bulb_points()
    F = np.zeros(len(c))
    idx = np.where(vis)[0]
    for k0 in range(0, len(idx), 40000):
        k = idx[k0:k0 + 40000]
        d = c[k][:, None, :] - bp[None, :, :]                 # face - bulb point
        r2 = (d * d).sum(2)
        r = np.sqrt(r2)
        cb = np.clip((d * bn[None]).sum(2) / r, 0, None)
        cf = np.clip(-(d * n[k][:, None, :]).sum(2) / r, 0, None)
        dF = cb * cf / (math.pi * r2) * a[k][:, None]          # from bulb patch to face
        F[k] = (dF * ba[None, :]).sum(1) / ba.sum()
    return F


def wall_thickness(c, outer, part):
    """Local wall thickness (m) for inside faces: distance to the nearest outside face of the same part."""
    t = np.full(len(c), cs.WALL / 1000)
    for p in np.unique(part):
        o = outer & (part == p)
        i = (~outer) & (part == p)
        tree = cKDTree(c[o])
        d, _ = tree.query(c[i])
        t[i] = np.clip(d, cs.SKIN_BRIGHT / 1000, 0.006)
    return t


# ---- Physics ---------------------------------------------------------------------------------
def openings():
    """Inlet: horizontal open area of the bowl windows. Outlet: the ridge vent. (m2)"""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    pitch = 2 * math.pi / cs.BOWL_WINDOWS
    wall = Polygon(cs.ring_pts(cs.RING_Z - 45, cs.WALL + 4.0))
    wins = []
    for k in range(cs.BOWL_WINDOWS):
        left, right = [], []
        for r in np.arange(cs.WIN_R0, 100.0, 0.5):
            hw = min(cs.WIN_TAPER * (r - cs.WIN_R0), (pitch * r - cs.SPOKE_W) / 2)
            ang = hw / r
            left.append((r * math.cos(-ang), r * math.sin(-ang)))
            right.append((r * math.cos(ang), r * math.sin(ang)))
        p = Polygon(left + right[::-1][:-1])
        rot = k * pitch + pitch / 2
        cr, sr = math.cos(rot), math.sin(rot)
        wins.append(Polygon([(x * cr - y * sr, x * sr + y * cr) for x, y in p.exterior.coords]))
    a_in = unary_union(wins).intersection(wall).area / 1e6
    # vent: VENT_L x VENT_W slot through the ridge; open area where the slot meets the inside of the head
    from shapely.geometry import box as sbox
    z_slot = cs.Z_TOP - 10.0
    cavity = Polygon(cs.ring_pts(z_slot, cs.wall_d(z_slot)))
    a_out = sbox(-cs.VENT_L / 2, -cs.VENT_W / 2, cs.VENT_L / 2, cs.VENT_W / 2).intersection(cavity).area / 1e6
    return a_in, a_out


def solve_face(q_in, T_air, h_in, t, k, T_amb, h_out_conv, inner_only=False, Ti0=None, To0=None, iters=60):
    """Inside and outside surface temperature (K) of wall faces, vectorised Newton iteration."""
    Ti = np.full(len(q_in), T_amb + 20.0) if Ti0 is None else Ti0.copy()
    To = np.full(len(q_in), T_amb + 10.0) if To0 is None else To0.copy()
    for _ in range(iters):
        if inner_only:  # both sides inside: air on both sides, radiation to the cavity at air temperature
            f = q_in + h_in * (T_air - Ti) - h_in * (Ti - T_air) - EPS_WALL * SIGMA * (Ti**4 - T_air**4)
            df = -2 * h_in - 4 * EPS_WALL * SIGMA * Ti**3
            Ti = Ti - f / df
            To = Ti
            continue
        # inside: q_in + h_in (T_air - Ti) = k/t (Ti - To);  outside: k/t (Ti - To) = h_out (To - Tamb) + eps sigma (To^4 - Tamb^4)
        U = k / t
        fo = U * (Ti - To) - h_out_conv * (To - T_amb) - EPS_WALL * SIGMA * (To**4 - T_amb**4)
        dfo = -U - h_out_conv - 4 * EPS_WALL * SIGMA * To**3
        To = To - fo / dfo
        Ti = (q_in + h_in * T_air + U * To) / (h_in + U)
    return Ti, To


def run_case(geo, bulb, mat, T_amb_c):
    c, n, a, part, outer, vis, F, t, inner_struct, plume_r, plume_z = geo
    T_amb = T_amb_c + 273.15
    P = bulb["P"]
    Tg = bulb["Tg"] + 273.15
    A_g = sum(bulb_points()[2])
    P_light = P * bulb["light"]
    a_in, a_out = openings()
    A_eff = CD / math.sqrt(1 / a_in**2 + 1 / a_out**2)
    z_in, z_top = (cs.RING_Z - 20) / 1000, (cs.RING_Z + cs.BULB_GAP + cs.BULB_L) / 1000
    z_vent = cs.Z_TOP / 1000
    zc_b = (cs.RING_Z + cs.BULB_GAP + cs.BULB_L / 2) / 1000
    h_out_conv = 1.42 * (max(1.0, 25.0) / 0.25) ** 0.25 * 0.85   # vertical plate ~0.25 m, ~25 K
    inside = ~outer
    z = c[:, 2]

    def air_field(dT_out, dT_plume0):
        T = np.full(len(c), T_amb + 0.1 * dT_out)
        lin = (z >= z_in) & (z < z_top)
        T[lin] = T_amb + 0.1 * dT_out + 0.9 * dT_out * (z[lin] - z_in) / (z_top - z_in)
        T[z >= z_top] = T_amb + dT_out
        # plume above the bulb (Heskestad centreline, Gaussian width)
        above = (z > z_top) & (dT_plume0 > 0)
        zz = plume_z[above]
        b = 0.12 * zz
        T[above] += dT_plume0 * (0.105 / zz) ** (5 / 3) * np.exp(-(plume_r[above] / b) ** 2)
        return T

    # Solve the air temperature rise dT_out by bisection on the air energy balance:
    #   g(dT) = Q_conv - Q_walls(dT) - m(dT) cp dT = 0   (heat the air gets = heat it gives to walls + exhaust)
    lit = F > 0
    w = inside & ~inner_struct
    h_in = np.where(plume_r < 0.12 * np.maximum(plume_z, 1e-3), H_IN_PLUME, H_IN)
    Fs = F / max(F.sum(), 1e-12)
    st = dict(Ti=np.full(len(c), T_amb), To=np.full(len(c), T_amb), T_wall_mean=T_amb, warm=False)

    def evaluate(dT_out, plume_scale):
        for _ in range(3):  # glass radiation depends on the wall temperature it heats
            Q_rad = max(0.0, EPS_GLASS * SIGMA * A_g * (Tg**4 - st["T_wall_mean"]**4))
            Q_glass_conv = max(0.0, H_GLASS * A_g * (Tg - (T_amb + dT_out)))
            Q_heat = P - P_light
            scale = min(1.0, Q_heat / max(Q_rad + Q_glass_conv, 1e-9))   # glass cannot give more than the bulb makes
            Q_rad *= scale
            Q_conv = Q_heat - Q_rad   # glass convection + base/electronics, all into the air
            dT_plume0 = plume_scale * 25.2 * (max(Q_conv, 0) / 1000) ** (2 / 3) * 0.105 ** (-5 / 3)
            T_air = air_field(dT_out, dT_plume0)
            q_in = (Q_rad + LIGHT_ABS * P_light) * Fs / a
            Ti, To = st["Ti"], st["To"]
            it_n = 15 if st["warm"] else 40
            Ti[w], To[w] = solve_face(q_in[w], T_air[w], h_in[w], t[w], mat["k"], T_amb, h_out_conv,
                                      Ti0=Ti[w] if st["warm"] else None, To0=To[w] if st["warm"] else None, iters=it_n)
            Ti[inner_struct], To[inner_struct] = solve_face(
                q_in[inner_struct], T_air[inner_struct], h_in[inner_struct], t[inner_struct], mat["k"], T_amb,
                h_out_conv, inner_only=True, Ti0=Ti[inner_struct] if st["warm"] else None, iters=it_n)
            st["warm"] = True
            st["T_wall_mean"] = float((Ti[lit] * F[lit]).sum() / F[lit].sum())
        Q_walls = (h_in[w] * (T_air[w] - Ti[w]) * a[w]).sum() + \
            (2 * h_in[inner_struct] * (T_air[inner_struct] - Ti[inner_struct]) * a[inner_struct]).sum()
        m = RHO * A_eff * math.sqrt(2 * G * (z_vent - z_in) * max(0.55 * dT_out, 0.01) / T_amb)
        st.update(T_air=T_air, m=m, Q_rad=Q_rad, Q_conv=Q_conv, Q_walls=Q_walls)
        return Q_conv - Q_walls - m * CP * dT_out

    # The plume formula is for larger sources: if at almost no air rise the walls would already take more
    # heat than the bulb gives the air, weaken the plume until the balance can close (energy is conserved).
    plume_scale = 1.0
    for _ in range(30):
        if evaluate(0.05, plume_scale) >= 0 or P < 1e-3:
            break
        plume_scale *= 0.8
    lo, hi = 0.0, 250.0
    for _ in range(36):
        mid = 0.5 * (lo + hi)
        if evaluate(mid, plume_scale) > 0:
            lo = mid
        else:
            hi = mid
    dT_out = 0.5 * (lo + hi)
    evaluate(dT_out, plume_scale)
    Ti, To, T_air, m, Q_rad, Q_conv = st["Ti"], st["To"], st["T_air"], st["m"], st["Q_rad"], st["Q_conv"]
    if DEBUG:
        print("dT_out", round(dT_out, 2), "plume_scale", round(plume_scale, 3), "Q_walls", round(st["Q_walls"], 2))
    # energy check: what leaves through the shade + exhaust + light that escapes = bulb power
    U = mat["k"] / t[w]
    Q_through = (U * (Ti[w] - To[w]) * a[w]).sum()
    Q_ex = m * CP * dT_out
    Q_inner_loss = (EPS_WALL * SIGMA * (Ti[inner_struct]**4 - T_air[inner_struct]**4) * a[inner_struct]).sum()
    balance = (Q_through + Q_ex + P_light * (1 - LIGHT_ABS)) / P
    # ring/adapter: touch the socket, which the bulb base heats (assumption: socket = base - 15 K)
    ring = inner_struct & (np.hypot(c[:, 0], c[:, 1]) < (cs.RING_OD / 2 + 1) / 1000) & \
        (z > (cs.RING_Z - 16) / 1000) & (z < (cs.RING_Z + 1) / 1000)
    T_socket = bulb["Tbase"] - 15.0
    T_face = Ti.copy()
    T_face[ring] = np.maximum(T_face[ring], T_socket + 273.15)
    return dict(T_in=T_face - 273.15, T_out=To - 273.15, dT_air=dT_out, flow_lpm=m / RHO * 60000,
                Q_rad=Q_rad, Q_conv=Q_conv, balance=balance, T_socket=T_socket, ring=ring,
                a_in=a_in, a_out=a_out, Q_inner_loss=Q_inner_loss)


def build_geometry():
    parts, c, n, a, part = load_faces()
    outer = classify(c, n)
    vis = visibility(c, n) & ~outer
    F = view_factors(c, n, a, vis)
    t = wall_thickness(c, outer, part)
    # inner structure: bowl, ribs, ring, lip far from the outside skin
    zs, angs, tab = outer_radius_table()
    x, y, z = c[:, 0] * 1000, c[:, 1] * 1000, c[:, 2] * 1000
    zi = np.clip(((z + 1.0) / 0.5).astype(int), 0, len(zs) - 1)
    ai = np.clip(np.degrees(np.arctan2(y, x)).round().astype(int) + 180, 0, len(angs) - 1)
    inner_struct = (~outer) & (np.hypot(x, y) < tab[zi, ai] - 6.0) & (z < cs.RING_Z + 1) & (part == 0)
    _, _, _, zc = bulb_points()
    z0 = zc - 0.034                                     # Heskestad virtual origin below the bulb centre
    plume_r = np.hypot(c[:, 0], c[:, 1])
    plume_z = np.maximum(c[:, 2] - z0, 1e-3)
    return parts, (c, n, a, part, outer, vis, F, t, inner_struct, plume_r, plume_z)


def verdict(T, limit_ok, limit_marg):
    return "OK" if T <= limit_ok else ("marginal" if T <= limit_marg else "NOT SAFE")


def main():
    parts, geo = build_geometry()
    c, n, a, part, outer, vis, F, t, inner_struct, plume_r, plume_z = geo
    print(f"faces {len(c)}, outside {outer.sum()}, lit by the bulb {vis.sum()}, inner parts {inner_struct.sum()}, "
          f"view factor sum {F.sum():.2f}")
    rows, worst = [], None
    for bname, bulb in BULBS.items():
        for mname, mat in MATERIALS.items():
            for Ta in AMBIENTS:
                r = run_case(geo, bulb, mat, Ta)
                shell = ~inner_struct
                i_hot = np.argmax(np.where(shell, r["T_in"], -1e9))
                T_shell = r["T_in"][i_hot]
                T_load = max(r["T_in"][inner_struct].max(), r["T_socket"])
                where = "head roof" if c[i_hot, 2] > (cs.RING_Z + cs.BULB_GAP + cs.BULB_L) / 1000 else (
                    "beside the bulb" if c[i_hot, 2] > cs.RING_Z / 1000 else "lower body")
                hdt = mat["hdt"]
                v_shell = verdict(T_shell, hdt - 10, hdt)
                v_load = verdict(T_load, hdt - 20, hdt - 10)
                order = ["OK", "marginal", "NOT SAFE"]
                v = order[max(order.index(v_shell), order.index(v_load))]
                rows.append((bname, mname, Ta, T_shell, where, T_load, r["dT_air"], r["flow_lpm"], v, r["balance"],
                             v_shell, v_load))
                print(f"{bname:36s} {mname:4s} {Ta:4.0f}C  shell max {T_shell:5.1f}C ({where}), "
                      f"ring/bowl max {T_load:5.1f}C, air +{r['dT_air']:4.1f}K, flow {r['flow_lpm']:4.1f} l/min, "
                      f"balance {r['balance']:.3f} -> {v}")
                if bname == "CFL 15 W" and mname == "PETG" and Ta == 25.0:
                    worst = r
                if bname == "LED 5 W" and mname == "PLA" and Ta == 25.0:
                    led = r
    # sanity: bulb off -> room temperature
    off = run_case(geo, dict(P=0.0001, light=0.0, Tg=25.0, Tbase=25.0), MATERIALS["PLA"], 25.0)
    print(f"bulb off: max wall {off['T_in'].max():.2f} C (should be ~25)")
    print(f"openings: bowl windows {worst['a_in'] * 1e6:.0f} mm2, ridge vent {worst['a_out'] * 1e6:.0f} mm2")
    np.savez_compressed(ROOT / "out" / "thermal_cfl15_petg.npz", T_in=worst["T_in"], T_out=worst["T_out"],
                        outer=outer, part=part, c=c)
    np.savez_compressed(ROOT / "out" / "thermal_led5_pla.npz", T_in=led["T_in"], T_out=led["T_out"],
                        outer=outer, part=part, c=c)
    write_report(rows, worst)


def write_report(rows, worst):
    L = ["# Heat check: cat shade with LED or CFL bulb", "",
         "Generated by `cad/thermal.py`. Steady state, still room. Estimate +/-10 to 15 degC.", "",
         "Limits (heat deflection at 0.45 MPa, safe end of datasheet ranges): PLA 55 degC, PETG 68 degC.",
         "Shell: OK at least 10 degC below the limit. Ring, bowl and ribs carry load: OK at least 20 degC below.", "",
         "Ring/bowl temperature assumes the socket runs 15 degC below the bulb base (main uncertainty).", "",
         "| Bulb | Material | Room | Hottest shell (where) | Shell | Ring/bowl | Ring | Air rise |",
         "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for b, m, Ta, Ts, wh, Tl, dT, fl, v, bal, vs, vl in rows:
        L.append(f"| {b} | {m} | {Ta:.0f} degC | {Ts:.0f} degC ({wh}) | {vs} | {Tl:.0f} degC | {vl} | +{dT:.0f} K |")
    L += ["", f"Energy balance (heat out / bulb power): {min(r[9] for r in rows):.3f} to {max(r[9] for r in rows):.3f}."]
    (ROOT / "out" / "thermal_report.md").write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
