"""Coat (north wall, right of the clock): the clockmaker's long wool work coat hung by its collar loop on a brass
double hook, on a short walnut hook rail. Examinable scenery; nothing moves. The player sees it close, at the edge
of the zoom_clock view (about 690 px tall at 1080p), so it is judged from that pose (render shot zoom_clock).

    KIT_EXPORT_DIR=tools/blender/out/models tools/blender/run.sh coat build check export render

Blender frame (kit docstring): metres, Z up, the room is -Y, +X the viewer's right; the origin is on the floor at
the wall plane (y = 0). The hem stops above room_shell's dado rail (top 0.80 m).

Construction: the rail and its three cast hooks (back plate, upper prong, lower prong, ball ends). The coat hangs
from the centre hook's lower prong by a cloth hanging loop sewn into the back of the collar. The body is a loft of
measured sections (monotone cubic between them): a pinched peak under the loop, straight shoulder lines falling at
about 48 degrees to the shoulder points, chest, waist, and a flared skirt with a gently uneven hem. Diagonal drag
folds fan from the peak to the shoulder points and the chest; drape folds run down from the shoulders and deepen
toward the hem. The neck opening between the fronts is a recess, pinched shut at the hook and closing at the top
button. The collar and the notched lapels are separate cloth layers lying on the fronts (ray-cast onto the body,
4 and 3.5 mm thick), so their edges cast shadow lines. The right front overlaps the left and carries four brass
buttons; flap pockets at the hips follow the cloth. Oil stains (obj.coat) are `aging` decals draped a millimetre
off the cloth on an object of their own (stains()). The sleeves are flat, empty wool tubes (depth 0.4 of their
width) sewn on along a seam over the shoulder point and hanging close in front of the body's sides: every sleeve
vertex is kept 2 mm off the body, pockets and lapels (pushed out along the surface normal, never forward as a
whole). Turned-back cuffs; cuffs and hem turn in to a lining so nothing reads as a hollow shell from below. build()
raises if a sleeve or a cloth layer crosses another part of the coat, or the loop the hook.
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import kit

ID = "coat"

# ---------- dimensions (metres, Blender frame) ----------
RAIL = (0.48, 0.022, (1.69, 1.78))          # length, thickness, z range
HOOK_X = (-0.16, 0.0, 0.16)
HOOK_Z = 1.735
ROD_R, BALL_R = 0.0032, 0.0055
UPPER = [(-0.0215, 1.742), (-0.032, 1.7465), (-0.042, 1.7535), (-0.051, 1.7625), (-0.058, 1.7715),
         (-0.0625, 1.7785)]                 # (y, z) along the upper prong
LOWER = [(-0.0215, 1.728), (-0.034, 1.7245), (-0.045, 1.7175), (-0.053, 1.7135), (-0.0590, 1.7165),
         (-0.0615, 1.7235)]                 # the coat's loop hangs at its lowest point
LOOP_Y, LOOP_W, LOOP_T, LOOP_R = -0.053, 0.007, 0.0012, 0.0042   # loop: centre y, width, thickness, inner radius
LOOP_Z = 1.71445                            # loop centre: its inside touches the rod's top at the strip's edges
HEM = 0.825                                 # props.json bottom
PEAK = 1.702                                # top of the cloth, under the loop
# Body sections (z, half-width, y of the section's middle, front depth, back depth): hem to the peak.
KEYS = [(HEM, 0.252, -0.052, 0.066, 0.046), (0.95, 0.240, -0.054, 0.064, 0.043), (1.10, 0.221, -0.056, 0.062, 0.040),
        (1.30, 0.199, -0.057, 0.060, 0.036), (1.42, 0.206, -0.059, 0.062, 0.031), (1.455, 0.207, -0.059, 0.060, 0.029),
        (1.48, 0.200, -0.058, 0.056, 0.027), (1.51, 0.183, -0.058, 0.051, 0.025), (1.55, 0.150, -0.057, 0.045, 0.021),
        (1.60, 0.104, -0.056, 0.036, 0.016), (1.645, 0.060, -0.055, 0.025, 0.011), (1.675, 0.032, -0.054, 0.016, 0.008),
        (1.692, 0.017, -0.053, 0.011, 0.006), (PEAK, 0.008, -0.053, 0.007, 0.004)]
SHOULDER = (0.200, 1.465)                   # the shoulder point: where the sleeve seam starts, on the silhouette
RING = 48                                   # vertices round a body section
FOLDS = [(-0.175, 1.0), (-0.11, -0.7), (-0.045, 1.0), (0.05, -0.6), (0.125, 0.9), (0.19, -0.5)]
# Drag folds from the peak (|x|, z) to the shoulder point and the chest: (start, end, depth, width).
DRAG = [((0.006, 1.698), SHOULDER, 0.0055, 0.011), ((0.006, 1.698), (0.105, 1.450), 0.0042, 0.012),
        ((0.006, 1.698), (0.150, 1.475), -0.0035, 0.010)]       # the chest ones end above the sleeve seam
OVERLAP_X = 0.012                           # the right front's edge
V_BOTTOM, V_TOP, V_HALF = 1.405, 1.685, 0.042   # neck opening: break point, where it closes at the hook, half width
LAPEL_TOP, LAPEL_POINT, COLLAR_POINT = 1.59, (0.115, 1.575), 1.600
COLLAR_T, LAPEL_T = 0.004, 0.0035
BUTTONS_Z = (1.385, 1.275, 1.165, 1.055)
POCKET = (0.06, 0.15, 1.012, 1.058)         # x range (mirrored), z range of the flaps
SLEEVE_RING = 32
ARMPIT = (0.115, 1.36)                      # the seam's inner (front armhole) end
HANG_X = (0.232, 0.245)                     # the hanging sleeve's outer edge: below the shoulder, at the cuff
INNER_X = (0.115, 0.125)                    # its inner edge: at the armhole, at the cuff
CUFF_Z, CUFF_H, CUFF_T = 0.93, 0.065, 0.0035
# Oil stains (obj.coat: "기름 얼룩이 밴 작업복"): (atlas region of kit.AGING, x, z, size) of `aging` decals draped on
# the cloth in front: below each pocket flap where hands were wiped, on the right sleeve above the cuff, on the left
# front. Each lies on one surface (clear of flap edges, sleeve edges and buttons).
STAINS = (("oil0", 0.06, 0.90, 0.11), ("oil1", -0.07, 0.97, 0.09), ("oil2", 0.18, 1.06, 0.065),
          ("oil3", -0.05, 1.22, 0.08))
STAIN_OFF, STAIN_STEP, STAIN_STEP_DEPTH = 0.001, 0.006, 0.003   # off the cloth; grid step; largest depth step


def smooth(e0, e1, x):
    t = min(max((x - e0) / (e1 - e0), 0.0), 1.0)
    return t * t * (3 - 2 * t)


def pchip(xs, ys, x):
    """Monotone cubic through (xs, ys) (Fritsch-Carlson): smooth outlines with no overshoot and no flat spots."""
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    n = len(xs)
    h = [xs[i + 1] - xs[i] for i in range(n - 1)]
    d = [(ys[i + 1] - ys[i]) / h[i] for i in range(n - 1)]

    def slope(i):
        if i == 0:
            return d[0]
        if i == n - 1:
            return d[-1]
        if d[i - 1] * d[i] <= 0:
            return 0.0
        w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
        return (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])

    k = max(i for i in range(n - 1) if xs[i] <= x)
    t = (x - xs[k]) / h[k]
    return ((2 * t ** 3 - 3 * t ** 2 + 1) * ys[k] + (t ** 3 - 2 * t ** 2 + t) * h[k] * slope(k)
            + (-2 * t ** 3 + 3 * t ** 2) * ys[k + 1] + (t ** 3 - t ** 2) * h[k] * slope(k + 1))


_ZS = [k[0] for k in KEYS]
_COLS = [[k[i] for k in KEYS] for i in range(1, 5)]


def section(z):
    """(half-width, middle y, front depth, back depth) at height z."""
    return [pchip(_ZS, col, z) for col in _COLS]


def centre_x(z):
    """x of the line between the fronts: the right front overlaps, until the opening closes at the hook."""
    return 0.006 * (1 - smooth(1.55, 1.68, z))


def v_half(z):
    """Half width of the neck opening at z (0 at the break point and where it is pinched at the hook)."""
    if z <= V_BOTTOM or z >= V_TOP:
        return 0.0
    return V_HALF * math.sin(math.pi * (z - V_BOTTOM) / (V_TOP - V_BOTTOM)) ** 0.8


def segment_distance(p, a, b):
    ab = (b[0] - a[0], b[1] - a[1])
    s = ((p[0] - a[0]) * ab[0] + (p[1] - a[1]) * ab[1]) / (ab[0] ** 2 + ab[1] ** 2)
    s = min(max(s, 0.0), 1.0)
    return math.hypot(p[0] - a[0] - s * ab[0], p[1] - a[1] - s * ab[1]), s


def body_point(theta, z, inset=0.0, detail=True):
    """A point on the body at angle theta (0 = right side, -pi/2 = centre front) and height z, with its outward
    normal in plan; `inset` moves it inward along that normal (the lining)."""
    w, ym, df, db = section(z)
    c, s = math.cos(theta), math.sin(theta)
    d = df if s < 0 else db
    p = Vector((w * c, ym + d * s, z))
    n = Vector((d * c, w * s, 0)).normalized()
    off = -inset
    if detail and s < 0.45:
        front = min(max(-s * 1.2 + 0.55, 0.0), 1.0)
        prog = smooth(1.50, HEM, z)
        spread = 0.35 + 0.65 * min(max((1.5 - z) / (1.5 - HEM), 0.0), 1.0)
        sigma = 0.022 + 0.012 * prog
        fold = sum(a * math.exp(-((p.x - x0 * spread) / sigma) ** 2) for x0, a in FOLDS)
        # Under the hanging sleeves (above the cuffs, outboard) the drape folds are hidden: kept low there so the
        # sleeve cloth can lie on them.
        under = smooth(CUFF_Z - 0.03, CUFF_Z + 0.02, z) * smooth(0.11, 0.15, abs(p.x))
        off += front * 0.019 * prog * fold * (1 - 0.85 * under)
        for a, b, depth, width in DRAG:
            dist, u = segment_distance((abs(p.x), z), a, b)
            off += front * depth * math.exp(-(dist / width) ** 2) * (1 - u) ** 0.6 * smooth(0.0, 0.12, u)
        if s < 0:                                 # the front: the overlap step, the neck opening
            cf = -s
            dx = abs(p.x - centre_x(z))
            # The right front lies 4 mm over the left (up to the collar, where the fronts meet under the hook).
            off += cf * 0.004 * smooth(OVERLAP_X - 0.002, OVERLAP_X + 0.002, p.x) * (1 - smooth(1.58, 1.64, z))
            v = v_half(z)
            if v > 0:
                off -= cf * 0.018 * (1 - smooth(v - 0.004, v, dx)) * smooth(0.0, 0.004, v)
    return p + n * off, n


# ---------- the garment ----------

def hem_z(theta):
    return HEM + 0.0045 * (1 + math.sin(5 * theta + 1.3)) + 0.003 * (1 + math.sin(3 * theta - 0.4))


def body(lining=True):
    """The body; lining=False gives its outer skin alone (what cloth laid on the coat rests on)."""
    bm = bmesh.new()
    thetas = [2 * math.pi * i / RING - math.pi / 2 for i in range(RING)]
    levels = [None] + [HEM + 0.035 + i * 0.025 for i in range(22)]
    levels += [levels[-1] + 0.012 * (i + 1) for i in range(int((PEAK - 0.004 - levels[-1]) / 0.012))] + [PEAK]
    loops = []
    for z in levels:
        loop = []
        for th in thetas:
            zz = hem_z(th) if z is None else z
            p, _ = body_point(th, zz)
            loop.append(bm.verts.new(p))
        loops.append(loop)
    for a, b in zip(loops, loops[1:]):
        for i in range(RING):
            j = (i + 1) % RING
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(loops[-1])
    if lining:
        # Hem turned up into a lining 4 mm inside, rising into the coat and closed there; its rings follow the
        # outside's (the drape folds change with height), so the two never cross.
        stations = [(None, 0.004, 0.0015), (HEM + 0.03, 0.005, 0.0)]
        stations += [(z, 0.0055 + 0.0015 * (z - HEM) / (1.02 - HEM), 0.0) for z in levels[2:] if z < 1.02]
        stations += [(1.02, 0.007, 0.0)]
        rings = []
        for z, inset, lift in stations:
            loop = []
            for th in thetas:
                zz = hem_z(th) + lift if z is None else z
                p, _ = body_point(th, zz, inset=inset)
                loop.append(bm.verts.new(p))
            rings.append(loop)
        for a, b in zip([loops[0]] + rings[:-1], rings):
            for i in range(RING):
                j = (i + 1) % RING
                bm.faces.new((a[j], a[i], b[i], b[j]))
        bm.faces.new(list(reversed(rings[-1])))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def on_cloth(tree, x, z):
    """Where a ray from the room toward the wall meets the coat front at (x, z): point and normal."""
    loc, nrm, _, _ = tree.ray_cast(Vector((x, -0.5, z)), Vector((0, 1, 0)))
    if loc is None:
        raise RuntimeError(f"coat: nothing to place on at x={x:.3f}, z={z:.3f}")
    return loc, nrm


def layer(tree, inner, outer, thick, nu=6):
    """A cloth layer lying on the front between two edges [(x, z), ...] (same count): a grid ray-cast onto the
    cloth, lifted by `thick` (or thick(u), u from the inner edge 0 to the outer 1) along the surface normal, its
    edges closed by walls down to the cloth."""
    nv = len(inner) - 1
    bm = bmesh.new()
    top, bot = [], []
    for j in range(nv + 1):
        for i in range(nu + 1):
            u = i / nu
            x = inner[j][0] + (outer[j][0] - inner[j][0]) * u
            z = inner[j][1] + (outer[j][1] - inner[j][1]) * u
            loc, nrm = on_cloth(tree, x, z)
            top.append(bm.verts.new(loc + nrm * (thick(u) if callable(thick) else thick)))
            bot.append(bm.verts.new(loc + nrm * 0.0003))
    w = nu + 1
    for j in range(nv):
        for i in range(nu):
            q = [j * w + i, j * w + i + 1, (j + 1) * w + i + 1, (j + 1) * w + i]
            bm.faces.new([top[k] for k in q])
            bm.faces.new([bot[k] for k in reversed(q)])
    edge = [k for k in range(w)] + [j * w + nu for j in range(1, nv + 1)] + \
        [nv * w + i for i in range(nu - 1, -1, -1)] + [j * w for j in range(nv - 1, 0, -1)]
    for a, b in zip(edge, edge[1:] + edge[:1]):
        bm.faces.new((top[a], top[b], bot[b], bot[a]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def lapel(tree, side, nv=10):
    """The lapel turned back on one front: from the break point up its roll line (the opening's edge) to the
    gorge, out to the lapel point."""
    inner, outer = [], []
    for j in range(nv + 1):
        s = j / nv
        zi = V_BOTTOM + (LAPEL_TOP - V_BOTTOM) * s
        zo = V_BOTTOM + (LAPEL_POINT[1] - V_BOTTOM) * s
        inner.append((centre_x(zi) + side * (v_half(zi) + 0.0012), zi))
        reach = 0.010 + (LAPEL_POINT[0] - 0.016) * s ** 0.85
        outer.append((centre_x(zo) + side * reach, zo))
    return layer(tree, inner, outer, LAPEL_T)


def collar(tree, side, nv=9):
    """The collar's fall on one side: from the gorge (a notch above the lapel) up along the opening's edge to where
    the fronts meet under the hook; its outer edge follows the shoulder line just inside the silhouette."""
    z0, z1 = LAPEL_TOP + 0.004, V_TOP
    inner, outer = [], []
    for j in range(nv + 1):
        z = z0 + (z1 - z0) * j / nv
        inner.append((centre_x(z) + side * (v_half(z) + 0.0012), z))
        if j == 0:
            outer.append((side * (section(COLLAR_POINT)[0] - 0.010), COLLAR_POINT))
        else:
            outer.append((side * (section(z)[0] - 0.006), z))
    return layer(tree, inner, outer, COLLAR_T)


def pocket_flap(tree, side):
    """A flap pocket at the hip, following the cloth; its outer end runs under the hanging sleeve, thinning there
    (3.5 to 0.6 mm) so the sleeve's cloth lies over it."""
    x0, x1, z0, z1 = POCKET
    nu, nv = 8, 3
    inner = [(side * x0, z1 - (z1 - z0) * j / nv) for j in range(nv + 1)]
    outer = [(side * x1, z1 - (z1 - z0) * j / nv) for j in range(nv + 1)]
    return layer(tree, inner, outer, lambda u: 0.0035 - 0.0029 * smooth(0.5, 0.95, u), nu=nu)


def sleeve(side, trees):
    """A flat empty sleeve: sewn on along a seam over the shoulder point (its first ring lies on the body, the
    outer end at the shoulder point, the inner at the front armhole), then hanging close in front of the body's
    side, its section 0.4 as deep as wide and turned to follow the body; each vertex is kept 2 mm off the cloth
    under it (pushed out along that cloth's normal). Soft creases at the elbow; a turned-back cuff; the cuff
    turns in to a lining."""
    bm = bmesh.new()
    top = (SHOULDER[1] + ARMPIT[1]) / 2               # the seam ring's middle
    tilt0 = (SHOULDER[1] - ARMPIT[1]) / 2
    step = 0.0145
    zs = [top - i * step for i in range(int((top - (CUFF_Z + CUFF_H)) / step) + 1)]
    zs += [CUFF_Z + CUFF_H, CUFF_Z + CUFF_H - 0.0012]
    zs += [CUFF_Z + CUFF_H - 0.0012 - (i + 1) * (CUFF_H - 0.0012) / 4 for i in range(4)]
    rings = []
    for zc in zs:
        t = (top - zc) / (top - CUFF_Z)
        cap = smooth(0.0, 0.16, t)                 # 0 at the seam, 1 once the sleeve hangs free
        tilt = tilt0 * (1 - smooth(0.0, 0.3, t))   # the seam rises from the armhole to the shoulder point
        # Outer edge: leaves the shoulder point just inside the silhouette and runs out and down (a rounded
        # shoulder) until it hangs straight; inner edge: straight down from the armhole.
        z_out = zc + tilt
        hang = HANG_X[0] + (HANG_X[1] - HANG_X[0]) * t
        start = section(SHOULDER[1])[0] - 0.006
        x_out = start + (hang - start) * smooth(0.0, 1.0, (SHOULDER[1] - z_out) / 0.11)
        x_in = INNER_X[0] + (INNER_X[1] - INNER_X[0]) * t
        xc, rx = (x_out + x_in) / 2, (x_out - x_in) / 2
        ry = 0.004 + (0.4 * rx - 0.004) * cap
        cuff = CUFF_T if zc < CUFF_Z + CUFF_H - 0.0006 else 0.0
        w, ym, df, _ = section(zc)
        xn = min(xc / w, 0.97)
        yf = ym - df * math.sqrt(1 - xn * xn)
        phi = side * 0.5 * min(math.atan(df / w * xn / math.sqrt(1 - xn * xn)), math.radians(60))
        yc = yf - (ry + 0.004) * cap
        cos_p, sin_p = math.cos(phi), math.sin(phi)
        pts = []
        for i in range(SLEEVE_RING):
            a = 2 * math.pi * i / SLEEVE_RING
            crease = 0.003 * math.sin(2 * math.pi * (t * 4.0)) * math.cos(a - 0.7) * smooth(0.3, 0.6, t) \
                * (1 - smooth(0.75, 0.92, t))
            u, v = side * (rx + cuff + crease) * math.cos(a), -(ry + cuff + crease * 0.4) * math.sin(a)
            pts.append(Vector((side * xc + u * cos_p - v * sin_p, yc + u * sin_p + v * cos_p,
                               zc + tilt * math.cos(a))))
        rings.append((pts, 0.001 + 0.001 * cap))

    def push(p, clear):
        # The skin and the cloth layers on it are tested apart: near the concave seam between a layer's edge and
        # the skin, one nearest-face test alone can take a point inside the skin for one outside the layer.
        # Only nearby faces count: from afar, a face's plane says nothing about inside or out.
        for _ in range(3):
            for tr in trees:
                loc, nrm, _, dist = tr.find_nearest(p, 0.02)
                if loc is not None and (p - loc).dot(nrm) < clear:
                    p[:] = loc + nrm * clear

    for pts, clear in rings:
        for p in pts:
            push(p, clear)
    verts = [[bm.verts.new(p) for p in pts] for pts, _ in rings]
    for a, b in zip(verts, verts[1:]):
        for i in range(SLEEVE_RING):
            j = (i + 1) % SLEEVE_RING
            bm.faces.new((a[i], a[j], b[j], b[i]))
    # Relax the pushed cloth twice (not the seam ring), keeping it off the body.
    free = [v for ring in verts[1:] for v in ring]
    for _ in range(2):
        bmesh.ops.smooth_vert(bm, verts=free, factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=False)
        for k, ring in enumerate(verts[1:], start=1):
            for v in ring:
                p = v.co.copy()
                push(p, rings[k][1])
                v.co = p
    # Cuff: in 4 mm, up 12 mm, closed; the seam end is closed flat on the body.
    last = verts[-1]
    c = sum((v.co for v in last), Vector()) / len(last)
    lining = []
    for scale, lift in ((0.88, 0.002), (0.84, 0.014)):
        ring = []
        for v in last:
            p = c + (v.co - c) * scale + Vector((0, 0, lift))
            push(p, rings[-1][1])
            ring.append(bm.verts.new(p))
        lining.append(ring)
    inner, deep = lining
    for a, b in ((last, inner), (inner, deep)):
        for i in range(SLEEVE_RING):
            j = (i + 1) % SLEEVE_RING
            bm.faces.new((a[j], a[i], b[i], b[j]))
    bm.faces.new(deep)
    # The seam end: closed by rings drawn in toward its middle, each laid on the cloth under it (a flat cap would
    # cut through the curved body).
    seam = verts[0]
    c = sum((v.co for v in seam), Vector()) / len(seam)
    prev = seam
    for scale in (0.66, 0.33):
        ring = []
        for v in seam:
            p = c + (v.co - c) * scale
            loc, nrm, _, _ = trees[0].find_nearest(p)
            p = loc + nrm * rings[0][1]
            push(p, rings[0][1])
            ring.append(bm.verts.new(p))
        for i in range(SLEEVE_RING):
            j = (i + 1) % SLEEVE_RING
            bm.faces.new((prev[j], prev[i], ring[i], ring[j]))
        prev = ring
    loc, nrm, _, _ = trees[0].find_nearest(c)
    p = loc + nrm * rings[0][1]
    push(p, rings[0][1])
    middle = bm.verts.new(p)
    for i in range(SLEEVE_RING):
        bm.faces.new((prev[(i + 1) % SLEEVE_RING], prev[i], middle))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def bm_tree(*bms):
    verts, polys = [], []
    for bm in bms:
        base = len(verts)
        index = {v: base + i for i, v in enumerate(bm.verts)}
        verts += [v.co.copy() for v in bm.verts]
        polys += [[index[v] for v in f.verts] for f in bm.faces]
    return BVHTree.FromPolygons(verts, polys)


def objects_geometry(objs, erode=0.0):
    """World (verts, polys) of `objs`, each vertex moved `erode` in along its normal."""
    bpy.context.view_layer.update()
    verts, polys = [], []
    for o in objs:
        m = o.matrix_world
        n3 = m.to_3x3().inverted().transposed()
        base = len(verts)
        verts += [m @ v.co - erode * (n3 @ v.normal).normalized() for v in o.data.vertices]
        polys += [[base + i for i in p.vertices] for p in o.data.polygons]
    return verts, polys


def keep_apart(pairs):
    """Raise if any (name, a, b) pair of object lists cross (b eroded 0.3 mm, so resting contact passes)."""
    for name, a, b in pairs:
        verts, polys = objects_geometry(b, erode=0.0003)
        hits = BVHTree.FromPolygons(*objects_geometry(a)).overlap(BVHTree.FromPolygons(verts, polys))
        if hits:
            at = sorted({tuple(round(c, 3) for c in sum((verts[i] for i in polys[j]), Vector()) / len(polys[j]))
                         for _, j in hits})
            raise RuntimeError(f"coat: {name} cross at {len(hits)} face pairs, e.g. near {at[:6]}")


def stains(cloth):
    """The oil stains: per STAINS entry a grid of points ray-cast from the front onto `cloth` (objects), each lifted
    STAIN_OFF along the cloth's normal, joined into quads where neighbours lie on one surface (no depth step over
    STAIN_STEP_DEPTH), mapped once into the entry's atlas region."""
    tree = BVHTree.FromPolygons(*objects_geometry(cloth))
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    for region, cx, cz, size in STAINS:
        n = max(2, round(size / STAIN_STEP))
        grid = {}
        for i in range(n + 1):
            for j in range(n + 1):
                s, t = i / n, j / n
                hit, nrm, _, _ = tree.ray_cast(Vector((cx + (s - 0.5) * size, -0.5, cz + (t - 0.5) * size)),
                                               Vector((0, 1, 0)))
                if hit is not None:
                    nrm = -nrm if nrm.y > 0 else nrm
                    grid[i, j] = (hit + nrm * STAIN_OFF, (s, t))
        for i in range(n):
            for j in range(n):
                quad = [grid.get(c) for c in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]
                if None in quad or max(q[0].y for q in quad) - min(q[0].y for q in quad) > STAIN_STEP_DEPTH:
                    continue
                face = bm.faces.new([bm.verts.new(q[0]) for q in quad])      # counter-clockwise from the front
                for loop, q in zip(face.loops, quad):
                    loop[uv].uv = kit.aging_uv(region, *q[1])
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    return kit.from_bmesh("oil_stains", bm, mat="aging", smooth_angle=60, box_uv=False)


# ---------- rail and hooks ----------

def hook(x):
    pieces = [kit.box("hook_plate", (0.018, 0.003, 0.046), (x, -RAIL[1] - 0.0015, HOOK_Z), bevel=0.0005,
                      segments=2, mat="brass")]
    circle = [(ROD_R * math.cos(2 * math.pi * k / 10), ROD_R * math.sin(2 * math.pi * k / 10)) for k in range(10)]
    for name, prong in (("hook_upper", UPPER), ("hook_lower", LOWER)):
        path = [(x, y, z) for y, z in prong]
        pieces.append(kit.moulding(circle, path, name=name, mat="brass", up=(1, 0, 0)))
        y, z = prong[-1]
        pieces.append(kit.lathe("hook_ball", [(0.0, -BALL_R), (BALL_R * 0.6, -BALL_R * 0.8), (BALL_R * 0.95, -0.3 * BALL_R),
                                              (BALL_R * 0.95, 0.3 * BALL_R), (BALL_R * 0.6, 0.8 * BALL_R),
                                              (0.0, BALL_R)], (x, y, z), segments=14, mat="brass"))
    return pieces


def hanging_loop():
    """The cloth loop over the lower prong's lowest point, its legs down to the peak of the collar."""
    r = LOOP_R + LOOP_T / 2
    path = [(-r, LOOP_Y, PEAK + 0.0003), (-r, LOOP_Y, LOOP_Z)]
    path += [(-r * math.cos(math.pi * k / 10), LOOP_Y, LOOP_Z + r * math.sin(math.pi * k / 10)) for k in range(1, 10)]
    path += [(r, LOOP_Y, LOOP_Z), (r, LOOP_Y, PEAK + 0.0003)]
    profile = [(-LOOP_T / 2, -LOOP_W / 2), (LOOP_T / 2, -LOOP_W / 2), (LOOP_T / 2, LOOP_W / 2), (-LOOP_T / 2, LOOP_W / 2)]
    return kit.moulding(profile, path, name="hanging_loop", mat="coat", up=(0, -1, 0))


def build():
    kit.root(ID)
    length, t, (z0, z1) = RAIL
    rail = [kit.box("rail", (length, t, z1 - z0), (0, -t / 2, (z0 + z1) / 2), bevel=0.003, mat="dark_walnut")]
    for x in HOOK_X:
        rail += hook(x)
    hook_rail = kit.join("hook_rail", rail)

    bm = body()
    skin = body(lining=False)
    tree = BVHTree.FromBMesh(skin)                 # the outside of the coat: cloth layers and sleeves lie on it
    layers = []
    for side in (-1, 1):
        layers += [pocket_flap(tree, side), lapel(tree, side), collar(tree, side)]
    under = [bm_tree(skin), bm_tree(*layers)]      # what the sleeves hang over
    skin.free()
    sleeves = [sleeve(side, under) for side in (-1, 1)]
    buttons = []
    for z in BUTTONS_Z:
        loc, nrm = on_cloth(tree, OVERLAP_X + 0.024, z)
        b = kit.cyl("button", 0.0085, 0.0035, loc + nrm * 0.0016, axis="Z", segments=16, bevel=0.0012, mat="brass")
        b.matrix_basis = Matrix.Translation(b.location) @ nrm.to_track_quat("Z", "Y").to_matrix().to_4x4()
        buttons.append(b)
    names = ("pocket_flap", "lapel", "collar") * 2
    body_obj = kit.from_bmesh("garment", bm, mat="coat")
    layer_objs = [kit.from_bmesh(n, b, mat="coat") for n, b in zip(names, layers)]
    sleeve_objs = [kit.from_bmesh("sleeve", b, mat="coat") for b in sleeves]
    loop = hanging_loop()
    keep_apart([("sleeves and the body or a cloth layer", [body_obj] + layer_objs, sleeve_objs),
                ("the cloth layers and each other", layer_objs[:3], layer_objs[3:]),
                ("the left collar and lapel", [layer_objs[1]], [layer_objs[2]]),
                ("the right collar and lapel", [layer_objs[4]], [layer_objs[5]]),
                ("the hanging loop and the hook", [hook_rail], [loop]),
                ("the hook and the coat", [body_obj] + layer_objs + sleeve_objs, [hook_rail])])
    # On its own object: the decal casts no shadow, and in Unity that is per renderer.
    oil = stains([body_obj] + layer_objs + sleeve_objs)
    keep_apart([("the oil stains and the buttons or the hook", buttons + [hook_rail], [oil])])
    kit.join("garment", [body_obj] + layer_objs + sleeve_objs + [loop] + buttons)
    kit.col("coat", (0.54, 0.15, z1 - HEM), (0, -0.075, (z1 + HEM) / 2))


def render():
    hook_at = Vector((0.0, -0.05, 1.72))
    hem = Vector((0.0, -0.08, HEM + 0.05))
    side = Vector((0.24, -0.08, 1.2))
    # zoom_clock (RoomBuilder: north frame (1.3, 1.63, -2.0), pitch 0, fov 46) seen from the coat's origin; the coat
    # sits near the right edge of that view. Also the coordinator's pose (1.75 m out) and a crop from the same eye.
    clock_eye = Vector((-1.0, -2.0, 1.63))
    near_eye = Vector((-1.0, -1.75, 1.64))
    return kit.render(ID, shots=("front", "three_quarter", "close",
                                 ("zoom_clock", clock_eye, clock_eye + Vector((0, 1, 0)), 26.5),
                                 ("zoom_clock_near", near_eye, near_eye + Vector((0, 1, 0)), 26.5),
                                 ("zoom_clock_crop", clock_eye, Vector((0.0, -0.07, 1.28)), 50),
                                 ("hook", hook_at + Vector((0.22, -0.36, 0.06)), hook_at, 60),
                                 ("collar", Vector((0.05, -0.62, 1.66)), Vector((0.0, -0.07, 1.55)), 60),
                                 ("side", side + Vector((0.9, -0.55, 0.15)), side, 40),
                                 ("hem", hem + Vector((-0.35, -0.75, 0.12)), hem, 45),
                                 ("game", Vector((-2.3, -3.9, 1.55)), Vector((0.0, 0.0, 1.3)), 70)))
