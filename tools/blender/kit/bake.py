"""Bakes the kit's tileable material maps into Assets/Game/Art/Textures/kit/.

    Blender -b --factory-startup --python tools/blender/kit/bake.py [-- name ... [--sheets]]

For every materials.json entry with "maps": true it writes <name>_albedo.png (sRGB colour, smoothness in alpha)
and <name>_normal.png (OpenGL: +X right, +Y up), plus leather_normal.png, the normal the book_* entries share.
Sizes: 1024 px, or 2048 px for floor and wallpaper; one tile spans the entry's uv_metres (0.5 m unless set).

Every map is drawn from the physical structure of its material (growth rings, pores, boards and nails, printed
blocks, woven yarn) at real scale. All fields are periodic on the tile: band-limited noise is filtered white
noise in the FFT domain (integer frequencies only), warps sample with wrap-around and shapes are stamped with
wrap-around, so the maps tile without seams. Each albedo is graded in linear light so its mean equals the table
colour (Unity draws it under a white _BaseColor), and its alpha's mean equals the table smoothness.

It also writes the emission maps in ONCE (kit/<name>.png, mapped once over a quad rather than tiled): the open
doorway's daylight, dawn_doorway.

--sheets also writes tools/blender/out/bake/<name>_tiled.png (2x2 tiles) and <name>_lit.png (an EEVEE render of a
2x2-tiled plane lit from behind, so gloss and normal show in the reflection) for review.
"""
import itertools
import math
import os
import struct
import sys
import zlib

import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import kit  # noqa: E402

SHEETS_DIR = os.path.join(kit.OUT_DIR, "bake")
SIZES = {"floor": 2048, "wallpaper": 2048, "aging": kit.AGING_SIZE, "jar_label": 512}
LEATHER = "leather"


# ---------- colour ----------

def to_lin(c):
    c = np.asarray(c, dtype=np.float64)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def to_srgb(c):
    c = np.clip(np.asarray(c, dtype=np.float64), 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def mix(a, b, t):
    t = np.asarray(t)[..., None] if np.ndim(t) else t
    return a + (b - a) * t


def ramp(t, stops):
    """Piecewise-linear colour ramp in linear light: stops = [(position, sRGB colour), ...]."""
    t = np.clip(t, stops[0][0], stops[-1][0])
    out = np.zeros(t.shape + (3,))
    for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
        sel = (t >= p0) & (t <= p1)
        k = ((t[sel] - p0) / (p1 - p0))[:, None]
        out[sel] = to_lin(c0) + (to_lin(c1) - to_lin(c0)) * k
    return out


def grade(lin, target_srgb):
    """Scale each channel so the linear mean equals the target colour (a few passes absorb clipping)."""
    want = to_lin(target_srgb)
    for _ in range(6):
        lin = np.clip(lin * (want / lin.reshape(-1, 3).mean(axis=0)), 0, 1)
    return lin


def smoothness(var, target, lo=0.0, hi=1.0):
    """Alpha map: `var` (any scale, zero mean) around the table smoothness, mean held at `target`."""
    a = np.clip(target + var - var.mean(), lo, hi)
    for _ in range(4):
        a = np.clip(a + (target - a.mean()), lo, hi)
    return a


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


# ---------- periodic fields ----------

class Tile:
    """Periodic fields on an n x n tile spanning `metres`; arrays are [v, u] with row 0 at V = 0."""

    def __init__(self, n, metres, seed):
        self.n, self.metres = n, metres
        self.px = metres / n
        self.rng = np.random.default_rng(seed)
        f = np.fft.fftfreq(n) * n
        self.fx, self.fy = f[None, :], f[:, None]        # cycles per tile
        self.v, self.u = np.mgrid[0:n, 0:n].astype(np.float64)

    def mm(self, value):
        """Millimetres to pixels."""
        return value / 1000 / self.px

    def noise(self, fmin, fmax, slope=1.0, stretch=1.0, angle=0.0):
        """Band-limited noise (unit std) with energy between fmin and fmax cycles per tile, falling as 1/f^slope.
        stretch > 1 elongates features along `angle` (0 = along U)."""
        c, s = math.cos(angle), math.sin(angle)
        a = self.fx * c + self.fy * s
        b = -self.fx * s + self.fy * c
        f = np.sqrt((a * stretch) ** 2 + b ** 2)
        win = smoothstep(fmin * 0.6, fmin, f) * (1 - smoothstep(fmax, fmax * 1.5, f))
        amp = win / np.maximum(f, 1.0) ** slope
        out = np.fft.ifft2(np.fft.fft2(self.rng.standard_normal((self.n, self.n))) * amp).real
        out -= out.mean()
        sd = out.std()
        return out / sd if sd > 0 else out

    def blur(self, img, sigma_px):
        g = np.exp(-2 * (math.pi * sigma_px / self.n) ** 2 * (self.fx ** 2 + self.fy ** 2))
        return np.fft.ifft2(np.fft.fft2(img) * g).real

    def convolve(self, img, kernel):
        """Periodic convolution with a small kernel centred on its middle."""
        k = np.zeros((self.n, self.n))
        kh, kw = kernel.shape
        k[:kh, :kw] = kernel
        k = np.roll(k, (-(kh // 2), -(kw // 2)), axis=(0, 1))
        return np.fft.ifft2(np.fft.fft2(img) * np.fft.fft2(k)).real

    def impulses(self, density):
        """Random unit impulses; `density` = probability per pixel (array or scalar)."""
        return (self.rng.random((self.n, self.n)) < density).astype(np.float64)

    def worley(self, cells, jitter=1.0, warp=None):
        """F1 and F2 distances (pixels) to jittered feature points on a cells x cells grid, periodic."""
        n = self.n
        pts = (np.mgrid[0:cells, 0:cells].transpose(1, 2, 0) + 0.5
               + (self.rng.random((cells, cells, 2)) - 0.5) * jitter) * (n / cells)   # [cy, cx, (y, x)]
        y, x = self.v, self.u
        if warp is not None:
            y, x = y + warp[0], x + warp[1]
        cy = np.floor(y / n * cells).astype(int)
        cx = np.floor(x / n * cells).astype(int)
        f1 = np.full((n, n), np.inf)
        f2 = np.full((n, n), np.inf)
        for oy in (-1, 0, 1):
            for ox in (-1, 0, 1):
                gy, gx = cy + oy, cx + ox
                p = pts[gy % cells, gx % cells]
                py = p[..., 0] + np.floor_divide(gy, cells) * n
                px = p[..., 1] + np.floor_divide(gx, cells) * n
                d = np.hypot(y - py, x - px)
                f2 = np.where(d < f1, f1, np.minimum(f2, d))
                f1 = np.minimum(f1, d)
        return f1, f2


def normal_map(height, px, strength=1.0):
    """Tangent-space normals (OpenGL, +Y = +V) from a height field in metres on pixels of `px` metres."""
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) / (2 * px) * strength
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) / (2 * px) * strength
    inv = 1 / np.sqrt(dx * dx + dy * dy + 1)
    return np.stack([-dx * inv, -dy * inv, inv], axis=-1)


# ---------- shapes ----------

def capsule(canvas, p0, p1, r0, r1, value=1.0):
    """Max-composite a tapered segment (pixels, x/y) into `canvas` with a 1 px anti-aliased edge, wrapping."""
    h, w = canvas.shape
    r = max(r0, r1) + 1.5
    x_lo, x_hi = int(math.floor(min(p0[0], p1[0]) - r)), int(math.ceil(max(p0[0], p1[0]) + r))
    y_lo, y_hi = int(math.floor(min(p0[1], p1[1]) - r)), int(math.ceil(max(p0[1], p1[1]) + r))
    ys, xs = np.mgrid[y_lo:y_hi + 1, x_lo:x_hi + 1].astype(np.float64)
    d = np.array(p1, dtype=np.float64) - np.array(p0, dtype=np.float64)
    ll = max(d @ d, 1e-12)
    t = np.clip(((xs - p0[0]) * d[0] + (ys - p0[1]) * d[1]) / ll, 0, 1)
    dist = np.hypot(xs - (p0[0] + t * d[0]), ys - (p0[1] + t * d[1]))
    cov = np.clip(r0 + (r1 - r0) * t - dist + 0.5, 0, 1) * value
    iy, ix = np.mod(np.arange(y_lo, y_hi + 1), h), np.mod(np.arange(x_lo, x_hi + 1), w)
    sub = canvas[np.ix_(iy, ix)]
    canvas[np.ix_(iy, ix)] = np.maximum(sub, cov)


def stroke(canvas, pts, radii, value=1.0):
    for i in range(len(pts) - 1):
        capsule(canvas, pts[i], pts[i + 1], radii[i], radii[i + 1], value)


def bezier(p0, p1, p2, p3=None, steps=24):
    t = np.linspace(0, 1, steps)[:, None]
    p0, p1, p2 = np.array(p0, float), np.array(p1, float), np.array(p2, float)
    if p3 is None:
        return (1 - t) ** 2 * p0 + 2 * (1 - t) * t * p1 + t ** 2 * p2
    p3 = np.array(p3, float)
    return (1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t ** 2 * p2 + t ** 3 * p3


# ---------- wood ----------

def ring_wave(t, period_rings, rng, lo, hi, count=6):
    """A smooth function of the ring coordinate t (so colour bands follow the rings), periodic in `period_rings`."""
    out = np.zeros_like(t)
    for _ in range(count):
        k = rng.integers(max(1, int(period_rings / hi)), max(2, int(period_rings / lo)) + 1)
        out += rng.uniform(0.5, 1.0) / math.sqrt(k) * np.sin(2 * math.pi * k * t / period_rings
                                                             + rng.uniform(0, 2 * math.pi))
    return out / (np.abs(out).max() + 1e-9)


def ring_spacing(T, spread):
    """Monotonic remap of V whose slope swells and tightens like good and lean growth years: ring width is a
    function of the year alone, so of V only. The slope averages 1, so the ring count over the tile, and with
    it the tiling, is unchanged."""
    n = T.n
    f = np.abs(np.fft.fftfreq(n) * n)
    spectrum = np.fft.fft(T.rng.standard_normal(n)) * smoothstep(1, 3, f) * (1 - smoothstep(14, 22, f)) \
        / np.maximum(f, 1) ** 0.6
    w = np.fft.ifft(spectrum).real
    w = (w - w.mean()) / (w.std() + 1e-12)
    dens = np.exp(spread * w)
    dens /= dens.mean()
    return np.cumsum(dens) - dens[0] * 0.5


def wood_fields(T, rings, figure, wiggle, pore_density, pore_len_mm, spread=0.0, late_var=0.0):
    """Grain along U. Returns ring coordinate t, latewood profile (0 earlywood .. 1 latewood), pores (0..1) and
    a slow ring-following band field (-1..1). `rings` = growth rings across the tile (integer, keeps it
    periodic); `figure` = irregular ring warp in rings; `wiggle` = small waviness; `spread` = how much ring
    width varies from year to year; `late_var` = how much each year's latewood band varies in width and
    darkness."""
    n = T.n
    # The figure displaces the rings across the grain (pixels); `figure` and `wiggle` are in ring pitches.
    pitch = n / rings
    shift = pitch * (figure * T.noise(1, 6, slope=0.6, stretch=2.5)
                     + 0.35 * figure * T.noise(4, 16, slope=0.5, stretch=5)
                     + wiggle * T.noise(6, 30, slope=0.3, stretch=8))
    # Rings must not fold back (zig-zags) nor run steeply across the grain (combs).
    sy, sx = np.gradient(shift)
    worst = max(-sy.min() / 0.6, np.abs(sx).max() / 0.3, 1.0)
    shift /= worst
    g = ring_spacing(T, spread) if spread else np.arange(n) + 0.0
    y = T.v + shift
    wraps = np.floor(y / n)
    g_wrap = np.append(g, g[0] + n)                          # one more sample so the remap wraps smoothly
    t = rings * (np.interp(y - wraps * n, np.arange(n + 1), g_wrap) + wraps * n) / n
    p = t - np.floor(t)
    # Earlywood rises gradually into latewood; the next ring starts at a sharp boundary.
    if late_var:
        year = np.floor(t).astype(int) % rings                 # periodic: t grows by `rings` over the tile
        shift_y = late_var * T.rng.uniform(-0.25, 0.3, rings)[year]
        depth = 1 + late_var * T.rng.uniform(-0.45, 0.25, rings)[year]
        late = depth * smoothstep(0.35 + shift_y, 0.9 + 0.15 * shift_y, p) * (1 - smoothstep(0.965, 1.0, p))
    else:
        late = smoothstep(0.35, 0.9, p) * (1 - smoothstep(0.965, 1.0, p))
    # Fade ring contrast where rings crowd below ~3 px so the sharp boundary never aliases.
    gy, gx = np.gradient(t)
    density = np.hypot(gx, gy)                                   # rings per pixel
    late = 0.5 + (late - 0.5) * np.clip(1.6 - 4.0 * density, 0, 1)
    bands = ring_wave(t, rings, T.rng, lo=3, hi=40)
    # Pores: short dashes along the grain, denser in earlywood.
    length = max(3, int(round(T.mm(pore_len_mm))))
    kernel = np.zeros((3, length + 2))
    kernel[1, 1:-1] = np.hanning(length + 2)[1:-1]
    kernel[0, 1:-1] = kernel[2, 1:-1] = 0.15 * kernel[1, 1:-1]
    seeds = T.impulses(pore_density * (1.3 - late))
    pores = np.clip(T.convolve(seeds * T.rng.uniform(0.5, 1.0, (n, n)), kernel), 0, 1)
    return t, late, pores, bands


def walnut_like(T, palette, rings, figure, wiggle, streak_amt, band_amt, ring_amt, pore_amt, pore_density,
                pore_len_mm, rough_var, spread=0.0):
    t, late, pores, bands = wood_fields(T, rings, figure, wiggle, pore_density, pore_len_mm, spread=spread)
    streaks = T.noise(3, 40, slope=0.7, stretch=26)
    streaks2 = T.noise(6, 120, slope=0.5, stretch=30)
    fibre = T.noise(80, T.n / 3, slope=0.2, stretch=14)
    dark = (0.5 + ring_amt * (late - 0.5) + band_amt * bands + streak_amt * (0.75 * streaks + 0.35 * streaks2)
            + 0.04 * fibre)
    dark = np.clip(dark, 0, 1)
    lin = ramp(dark, palette)
    lin *= (1 - pore_amt * pores)[..., None]
    lin = np.stack([T.blur(lin[..., i], 0.45) for i in range(3)], axis=-1)
    # Gloss follows the grain only: even a 0.01 swell in smoothness reads as a cloud inside a highlight.
    gloss = rough_var * (0.6 * (late - 0.5) - 1.6 * pores)
    height = (0.00002 * (late - 0.5) - 0.00012 * pores + 0.000006 * fibre)
    return lin, gloss, height


def walnut(T, e):
    pal = [(0.0, (0.47, 0.32, 0.20)), (0.35, (0.36, 0.23, 0.14)), (0.62, (0.25, 0.155, 0.095)),
           (0.85, (0.16, 0.095, 0.065)), (1.0, (0.10, 0.06, 0.045))]
    return walnut_like(T, pal, rings=140, figure=3.0, wiggle=0.3, streak_amt=0.15, band_amt=0.14,
                       ring_amt=0.24, pore_amt=0.35, pore_density=0.010, pore_len_mm=2.2, rough_var=0.06,
                       spread=0.9)


def dark_walnut(T, e):
    pal = [(0.0, (0.30, 0.19, 0.12)), (0.35, (0.22, 0.135, 0.085)), (0.62, (0.16, 0.095, 0.06)),
           (0.85, (0.10, 0.06, 0.04)), (1.0, (0.065, 0.04, 0.03))]
    return walnut_like(T, pal, rings=150, figure=2.0, wiggle=0.3, streak_amt=0.14, band_amt=0.12,
                       ring_amt=0.22, pore_amt=0.30, pore_density=0.010, pore_len_mm=2.0, rough_var=0.05,
                       spread=0.8)


def ebony(T, e):
    pal = [(0.0, (0.12, 0.09, 0.07)), (0.4, (0.075, 0.06, 0.05)), (0.7, (0.05, 0.04, 0.035)),
           (1.0, (0.03, 0.025, 0.022))]
    return walnut_like(T, pal, rings=420, figure=1.2, wiggle=0.25, streak_amt=0.22, band_amt=0.08,
                       ring_amt=0.10, pore_amt=0.25, pore_density=0.004, pore_len_mm=1.2, rough_var=0.05)


# ---------- floor ----------

def floor_layout(rng, rows, joists):
    """For each row of boards, the joists (0 .. joists-1) where its boards butt end to end: 2 or 3 per row, so
    no board spans the whole tile (it would repeat end to end down the room), boards at least two joist bays
    long, never a joist the row above or below also uses (rows 0 and rows-1 meet across the tile edge), and
    preferably not the same joints as two rows before (that would read as a brick bond)."""
    def sets(k):
        return [list(c) for c in itertools.combinations(range(joists), k)
                if min(np.diff(list(c) + [c[0] + joists])) >= 2]
    two, three = sets(2), sets(3)
    for _ in range(1000):
        out = []
        for r in range(rows):
            banned = set(out[-1]) if out else set()
            if r == rows - 1:
                banned |= set(out[0])
            pool = three if rng.random() < 0.3 else two
            ok = [c for c in pool if not set(c) & banned] or [c for c in two + three if not set(c) & banned]
            fresh = [c for c in ok if r < 2 or c != out[-2]]
            if not ok:
                break
            choice = fresh or ok
            out.append(choice[rng.integers(len(choice))])
        if len(out) == rows:
            return out
    raise RuntimeError("floor_layout: no layout found")


def floor(T, e):
    """Aged, waxed pine boards, 15 across the 2 m tile (13.3 cm). Every row is two or three boards butting on
    joists 33 cm apart, staggered against the rows beside it; two cut nails per board at every joist. Each board
    is cut from its own stock (tone, figure, latewood of irregular width), with the odd knot the grain flows
    around. Traffic has worn some boards lighter and duller in long streaks, furniture has scratched the wax,
    and dirt is packed into the gaps."""
    n = T.n
    rows, joists = 15, 6
    board_h = n / rows
    joist_x = (np.arange(joists) + 0.5) * n / joists
    rng = T.rng
    mm = T.mm
    stock = []
    for k in range(6):
        figure = [2.5, 1.2, 2.0, 3.5, 1.0, 3.0][k]
        t, late, pores, bands = wood_fields(T, rings=230, figure=figure, wiggle=0.3, pore_density=0.002,
                                            pore_len_mm=1.5, spread=1.0, late_var=1.0)
        streak = T.noise(3, 30, slope=0.6, stretch=24)
        # Where the figure stretches a ring wide its latewood turns into a broad dark band, a board you would
        # spot again every 2 m: soften latewood there.
        gy, gx = np.gradient(t)
        wide = smoothstep(16, 40, 1 / np.maximum(np.hypot(gx, gy), 1e-6))
        stock.append((late, bands, streak, wide))
    layout = floor_layout(rng, rows, joists)

    # Board segments: (row, x0, x1) with x1 > x0, wrapping past the tile edge.
    segments = []
    for r, joints in enumerate(layout):
        cuts = [joist_x[j] for j in sorted(joints)]
        for a, b in zip(cuts, cuts[1:] + [cuts[0] + n]):
            segments.append((r, a, b))

    # Knots: a few per tile, clear of joints, nails and board edges. The rings of its own board flow round
    # each knot like a stream round a post (stream function of potential flow past a cylinder, stretched
    # along the grain), so they hug its sides; the knot is drawn on top.
    knots = []
    for _ in range(200):
        if len(knots) == 6:
            break
        r, x0, x1 = segments[rng.integers(len(segments))]
        rad = mm(rng.uniform(6, 13))
        cx = rng.uniform(x0 + mm(60), x1 - mm(60))
        cy = r * board_h + rng.uniform(rad + mm(14), board_h - rad - mm(14))
        near_nail = np.min(np.abs((cx % n) - joist_x)) < rad + mm(20)
        crowded = any(abs(cx - k[1]) < mm(250) and k[0] == r for k in knots)
        if not near_nail and not crowded:
            knots.append((r, cx % n, cy, rad, rng.uniform(0.75, 1.0), rng.uniform(0, math.pi)))
    v, u = T.v, T.u
    disp = np.zeros((n, n))
    for r, cx, cy, rad, _, _ in knots:
        du = (u - cx + n / 2) % n - n / 2
        dv = v - cy
        band = (v >= r * board_h) & (v < (r + 1) * board_h)
        R2 = (0.9 * rad) ** 2                      # the flow's dead zone stays inside the knot drawn below
        r2 = (du / 1.4) ** 2 + dv ** 2
        disp += np.where(band, dv * R2 / np.maximum(r2, R2), 0)

    tone = np.zeros((n, n))
    hue = np.zeros((n, n))
    wax = np.zeros((n, n))
    wear = np.zeros((n, n))
    # Traffic wear follows each board on its own (not a cloud across the floor): long streaks along the grain,
    # a slice of this field per board, stronger on some boards than others.
    wear_src = smoothstep(-0.2, 1.4, T.noise(6, 90, slope=0.7, stretch=10))
    late_all = np.zeros((n, n))
    band_all = np.zeros((n, n))
    streak_all = np.zeros((n, n))
    wide_all = np.zeros((n, n))
    seam = np.zeros((n, n))       # 1 in a gap between boards
    edge = np.zeros((n, n))       # 0..1 rounding near board edges (for the normal and dirt)
    near = np.zeros((n, n))       # distance to the board's edge, pixels
    for r, x0, x1 in segments:
        y0 = r * board_h
        uu = np.where(u < x0, u + n, u)
        sel = (v >= y0) & (v < y0 + board_h) & (uu >= x0) & (uu < x1)
        late, bands, streak, wide = stock[rng.integers(len(stock))]
        dy, dx = rng.integers(n), rng.integers(n)
        ys, xs = np.nonzero(sel)
        sy = ys + dy - disp[ys, xs]
        s0 = np.floor(sy).astype(int)
        f = sy - s0
        s0 %= n
        s1 = (s0 + 1) % n
        sx = (xs + dx) % n
        for src, dst in ((late, late_all), (bands, band_all), (streak, streak_all), (wide, wide_all)):
            dst[ys, xs] = src[s0, sx] * (1 - f) + src[s1, sx] * f
        tone[ys, xs] = np.clip(rng.normal(0, 0.04), -0.07, 0.07)
        hue[ys, xs] = np.clip(rng.normal(0, 0.025), -0.05, 0.05)
        wax[ys, xs] = rng.normal(0, 0.012)
        wy, wx = rng.integers(n), rng.integers(n)
        wear[ys, xs] = rng.uniform(0.2, 1.0) * wear_src[(ys + wy) % n, (xs + wx) % n]
        de = np.minimum.reduce([v[ys, xs] - y0, y0 + board_h - v[ys, xs], uu[ys, xs] - x0, x1 - uu[ys, xs]])
        near[ys, xs] = de
        edge[ys, xs] = np.clip(1 - de / mm(4.0), 0, 1)
        seam[ys, xs] = np.clip(1.2 - de / mm(0.9), 0, 1)

    # Cut nails: two per board at each joist (either side of a joint), a dark rust ring soaked into the wood.
    nails = np.zeros((n, n))
    halo = np.zeros((n, n))
    for r, joints in enumerate(layout):
        y0 = r * board_h
        for j in range(joists):
            xs_ = [joist_x[j] - mm(24), joist_x[j] + mm(24)] if j in joints else [joist_x[j]]
            for x in xs_:
                for yy in (y0 + mm(28), y0 + board_h - mm(28)):
                    cx = x + rng.normal(0, mm(3))
                    cy = yy + rng.normal(0, mm(3))
                    w, h = mm(3.2), mm(5.5)
                    capsule(nails, (cx, cy - h / 2 + w / 2), (cx, cy + h / 2 - w / 2), w / 2, w / 2)
                    capsule(halo, (cx, cy), (cx, cy), mm(5.5), mm(5.5), value=rng.uniform(0.5, 1.0))
    halo = T.blur(halo, mm(2.0))

    # Knots drawn over the boards: a dark core, faint rings, a darker rim, sometimes a single fine check,
    # resin bleeding along the grain either side.
    knot = np.zeros((n, n))       # coverage
    knot_dark = np.zeros((n, n))
    resin = np.zeros((n, n))
    for r, cx, cy, rad, strength, ang in knots:
        du = (u - cx + n / 2) % n - n / 2
        dv = v - cy
        ell = np.sqrt((du / (1.3 * rad)) ** 2 + (dv / (0.92 * rad)) ** 2)
        cover = np.clip((1 - ell) * rad + 0.5, 0, 1)
        rings_k = 0.5 + 0.5 * np.cos(2 * math.pi * ell * rad / mm(2.6))
        dark_k = (0.66 + 0.07 * rings_k + 0.12 * (1 - smoothstep(0.0, 0.3, ell))
                  + 0.2 * smoothstep(0.8, 0.98, ell))
        if rng.random() < 0.5:
            theta = np.arctan2(dv, du)
            off = np.abs(np.angle(np.exp(1j * (theta - ang)))) * ell * rad
            dark_k = np.maximum(dark_k, 0.9 * np.clip(1 - off / 0.7, 0, 1) * (ell < 0.85) * (ell > 0.15))
        knot = np.maximum(knot, cover * strength)
        knot_dark = np.where(cover > 0, dark_k, knot_dark)
        resin += np.exp(-(du / (3.0 * rad)) ** 2 - (dv / (0.75 * rad)) ** 2) * (1 - cover)

    # Worn boards are lighter, greyer and duller, less so at their rounded edges. Light scratches in the
    # wax, mostly along the boards (furniture dragged), some across.
    wear *= 1 - edge
    scuffs = scratches(T, 420, 120, 1.0, angle_spread=0.5) + scratches(T, 220, 40, 0.8)
    scuffs = np.clip(scuffs, 0, 1) * (1 - seam)
    dirt = np.exp(-near / mm(1.6)) * (0.75 + 0.25 * T.noise(30, 300, slope=0.4))
    fibre = T.noise(80, n / 3, slope=0.2, stretch=14)

    # Pine latewood: a narrow, distinctly darker band ending sharply where the next year's earlywood starts.
    late_c = (smoothstep(0.2, 0.8, late_all) - 0.5) * (1 - 0.3 * wear) * (1 - 0.5 * wide_all)
    dark = (0.47 + tone + 0.46 * late_c + 0.04 * band_all + 0.03 * streak_all + 0.035 * fibre
            + 0.16 * edge ** 2 + 0.10 * dirt + 0.10 * np.clip(resin, 0, 1) - 0.16 * wear - 0.16 * scuffs)
    dark = dark * (1 - knot) + knot_dark * knot
    pal = [(0.0, (0.42, 0.30, 0.18)), (0.4, (0.31, 0.21, 0.125)), (0.7, (0.20, 0.13, 0.08)),
           (1.0, (0.09, 0.06, 0.042))]
    lin = ramp(np.clip(dark, 0, 1), pal)
    lin *= np.stack([1 + hue, 1 + 0.3 * hue, 1 - hue], axis=-1)
    grey = (lin @ np.array([0.2126, 0.7152, 0.0722]))[..., None]
    lin = mix(lin, grey * np.array([1.0, 0.97, 0.92]), 0.25 * wear)   # bare worn wood greys
    lin = mix(lin, to_lin((0.045, 0.032, 0.024)), np.clip(seam, 0, 1))
    lin = mix(lin, to_lin((0.11, 0.065, 0.04)), 0.45 * np.clip(halo, 0, 1))
    lin = mix(lin, to_lin((0.085, 0.08, 0.075)), nails)
    lin = np.stack([T.blur(lin[..., i], 0.5) for i in range(3)], axis=-1)
    gloss = (wax + 0.05 * (late_all - 0.5) - 0.05 * wear - 0.06 * scuffs - 0.25 * seam - 0.1 * edge
             - 0.08 * dirt + 0.05 * knot + 0.08 * nails)
    height = (0.00015 * late_c - 0.0012 * edge ** 2 - 0.0008 * seam - 0.00012 * nails - 0.00004 * scuffs
              + 0.0001 * knot - 0.0002 * np.clip(knot_dark - 0.9, 0, 1) * knot + 0.00003 * T.noise(40, 300, 0.5))
    return lin, gloss, height


# ---------- wallpaper ----------

def sprig(scale_px):
    """Coverage of the printed sprig: a tulip bud on a gently curving stem with alternate pointed leaves, the
    leaf midribs left unprinted as a cutter would leave them. Drawn on its own canvas, origin at the centre;
    1 unit = 1 cm."""
    size = int(math.ceil(7.4 * scale_px)) | 1
    c = np.zeros((size, size))
    veins = np.zeros((size, size))
    o = size / 2

    def P(pts):
        return [(o + x * scale_px, o + y * scale_px) for x, y in pts]

    def leaf(spine, width, vein=True):
        pts = P(spine)
        k = len(pts)
        radii = [max(0.6, width * scale_px * 0.5 * math.sin(math.pi * (i + 0.5) / k) ** 0.75) for i in range(k)]
        stroke(c, pts, radii)
        if vein:
            cut = pts[1:int(k * 0.8)]
            stroke(veins, cut, [0.055 * scale_px] * len(cut))

    def curve(*ctrl, steps=24):
        return bezier(*ctrl, steps=steps).tolist()

    stem = curve((0.15, -3.1), (-0.25, -1.8), (0.3, -0.4), (0.0, 1.0), steps=30)
    stroke(c, P(stem), [0.17 * scale_px] * 10 + [0.15 * scale_px] * 10 + [0.13 * scale_px] * 10)
    leaf(curve((0.0, -2.05), (1.0, -2.35), (2.0, -1.5), (2.3, -0.75)), 0.95)        # low, right
    leaf(curve((0.02, -0.95), (-0.9, -1.05), (-1.85, -0.3), (-2.0, 0.35)), 0.85)    # middle, left
    leaf(curve((0.1, -0.05), (0.7, -0.15), (1.2, 0.35), (1.3, 0.85)), 0.5)          # high, right
    leaf(curve((0.05, -2.75), (-0.5, -2.95), (-1.0, -3.1), (-1.35, -2.9), steps=14), 0.42)   # base, left
    # The bud: two outer petals cupping a taller central one.
    for side in (-1, 1):
        leaf([(side * x, y) for x, y in curve((0.0, 0.85), (0.85, 1.2), (0.85, 2.3), (0.3, 2.9), steps=18)],
             0.6, vein=False)
    leaf([(0.0, 0.75), (0.0, 1.6), (0.0, 2.6), (0.0, 3.35)], 0.85, vein=False)
    return c * (1 - 0.9 * veins)


def wallpaper(T, e):
    """Block-printed stripe paper: a sage ground band carrying a half-drop sprig, an old-gold pinstripe either
    side of a lighter dragged (strie) band. One printing block repeat is 25 cm wide by 20 cm tall."""
    n = T.n
    rng = T.rng
    mm = T.mm
    period = n / 8                                   # 12.5 cm
    uu = T.u % period
    wob = mm(0.25) * T.noise(10, 200, slope=0.5, stretch=6, angle=math.pi / 2)   # hand-cut block edges
    x = uu + wob

    def band(a, b):
        return smoothstep(mm(a) - 0.7, mm(a) + 0.7, x) * (1 - smoothstep(mm(b) - 0.7, mm(b) + 0.7, x))

    gold = band(73.0, 75.0) + band(117.0, 119.0)
    light = band(78.0, 114.0)
    strie = T.noise(3, 500, slope=0.55, stretch=40, angle=math.pi / 2)
    # The sprig, stamped per block with its own ink load and a little misregistration.
    shape = sprig(mm(10.0))
    motif = np.zeros((n, n))
    sh = shape.shape[0]
    step_v = n / 5                                   # 20 cm
    for col in range(8):
        cx = col * period + mm(36.5)
        for row in range(5):
            cy = row * step_v + (step_v / 2 if col % 2 else 0) + mm(8)
            ox = int(round(cx - sh / 2 + rng.normal(0, 0.6)))
            oy = int(round(cy - sh / 2 + rng.normal(0, 0.6)))
            load = rng.uniform(0.82, 1.0)
            iy, ix = np.mod(np.arange(oy, oy + sh), n), np.mod(np.arange(ox, ox + sh), n)
            motif[np.ix_(iy, ix)] = np.maximum(motif[np.ix_(iy, ix)], shape * load)
    ink = 0.88 + 0.12 * T.noise(8, 120, slope=0.6)  # patchy ink transfer
    motif_ink = np.clip(motif * ink, 0, 1)
    edge = np.clip(motif - T.blur(motif, 1.6), 0, 1)  # ink pools at a printed edge
    fibre = T.noise(60, n / 2.5, slope=0.3)
    cloud = T.noise(2, 16, slope=1.0)
    ground = np.array([0.215, 0.275, 0.205])
    lin = np.broadcast_to(to_lin(ground), (n, n, 3)).copy()
    lin = mix(lin, to_lin((0.305, 0.355, 0.27)) * (1 + 0.10 * strie)[..., None], light)
    lin = mix(lin, to_lin((0.48, 0.40, 0.21)), np.clip(gold * (0.9 + 0.1 * ink), 0, 1))
    lin = mix(lin, to_lin((0.43, 0.42, 0.29)), motif_ink)
    lin *= (1 - 0.10 * edge)[..., None]
    lin *= (1 + 0.035 * fibre + 0.03 * cloud)[..., None]
    gloss = 0.07 * motif_ink + 0.06 * gold - 0.01 * light + 0.01 * fibre
    height = 0.000012 * motif_ink + 0.000010 * gold + 0.000004 * fibre + 0.000003 * strie * light
    return lin, gloss, height


# ---------- plaster, metal, paper, paint, cloth ----------

def ceiling(T, e):
    """Distempered lime plaster darkened by lamp soot: brush strokes laid in patches of two directions, trowel
    swells, sand grain. Frequencies are per metre; nothing is broader than ~25 cm, so the 2 m tile does not
    print a grid across the ceiling."""
    m = T.metres
    top = T.n / 2
    brush = T.noise(50 * m, min(440 * m, top), slope=0.6, stretch=5, angle=0.35)
    brush2 = T.noise(50 * m, min(440 * m, top), slope=0.6, stretch=5, angle=-1.1)
    strokes = np.where(T.noise(4 * m, 12 * m, slope=1.0) > 0, brush, brush2)
    swell = T.noise(4 * m, 16 * m, slope=1.2)
    soot = T.noise(4 * m, 20 * m, slope=1.0)
    grain = T.noise(0.6 * top, top, slope=0.1)
    val = 1 + 0.05 * soot + 0.035 * strokes + 0.03 * grain
    lin = to_lin(e["color"])[None, None, :] * val[..., None]
    lin *= np.stack([1 + 0.015 * soot, np.ones_like(soot), 1 - 0.02 * soot], axis=-1)
    gloss = 0.02 * strokes - 0.01 * grain
    height = 0.0004 * swell + 0.000035 * strokes + 0.000012 * grain
    return lin, gloss, height


def scratches(T, count, length_mm, depth, angle_spread=math.pi, base_angle=0.0):
    out = np.zeros((T.n, T.n))
    rng = T.rng
    for _ in range(count):
        a = base_angle + rng.uniform(-angle_spread / 2, angle_spread / 2)
        L = T.mm(rng.uniform(0.3, 1.0) * length_mm)
        cx, cy = rng.uniform(0, T.n), rng.uniform(0, T.n)
        bend = rng.normal(0, 0.08)
        pts = [(cx + math.cos(a + bend * s) * L * s, cy + math.sin(a + bend * s) * L * s) for s in
               np.linspace(-0.5, 0.5, 6)]
        stroke(out, pts, [0.55] * 6, value=rng.uniform(0.3, 1.0) * depth)
    return out


def brass(T, e):
    """Old brass, polished by hand for decades and dulled between polishings. A fine directional polish; hairline
    scratches and small rubbing marks scaled for small parts (a watch cover, a hinge, a dial drum): 1-4 mm long,
    faint; and tarnish, where the cloth reaches less often: an olive-brown dulling, darker and greyer than the bright
    metal, in patches of a few millimetres to two centimetres, so even a small part shows bright and dull metal.
    A fine speckle of patina and the odd pit. Nothing is broader than a couple of centimetres, so the tile never
    shows as a repeat; tarnish in recesses belongs to the model."""
    n = T.n
    rng = T.rng
    polish = T.noise(60, n / 2, slope=0.3, stretch=40, angle=0.15)
    hair = np.clip(scratches(T, 3000, 3.5, 1.0), 0, 1)
    stray = np.clip(scratches(T, 160, 10, 1.0), 0, 1)
    rub_light, rub_dark = np.zeros((n, n)), np.zeros((n, n))
    for _ in range(1500):
        cx, cy = rng.uniform(0, n), rng.uniform(0, n)
        radius = T.mm(rng.uniform(1.5, 5))
        a0 = rng.uniform(0, 2 * math.pi)
        sweep = rng.uniform(0.6, 1.6)
        pts = [(cx + radius * math.cos(a0 + sweep * k / 7), cy + radius * math.sin(a0 + sweep * k / 7))
               for k in range(8)]
        width = T.mm(rng.uniform(0.25, 0.5))
        stroke(rub_light if rng.random() < 0.5 else rub_dark, pts, [width] * 8, value=rng.uniform(0.3, 1.0))
    rub = T.blur(rub_light - rub_dark, 0.8)
    # Tarnish: soft clouds 5-20 mm across (25-100 cycles on the 0.5 m tile), a little broken up at their edges.
    tarnish = 0.5 + 0.5 * np.tanh(0.65 * (T.noise(20, 90, slope=1.7) + 0.15 * T.noise(80, 260, slope=0.5) - 0.25))
    patina = T.noise(40, 250, slope=0.6)
    pits = np.clip(T.convolve(T.impulses(0.00002), np.outer(np.hanning(4), np.hanning(4))), 0, 1)
    lin = to_lin(e["color"])[None, None, :] * np.ones((n, n, 1))
    lin *= (1 + 0.025 * polish + 0.05 * hair + 0.07 * stray + 0.02 * rub - 0.45 * pits)[..., None]
    grey = (lin @ np.array([0.2126, 0.7152, 0.0722]))[..., None]
    dull = mix(lin, grey * np.array([1.0, 0.93, 0.74]), 0.4) * 0.74          # olive-brown, darker, greyer
    lin = mix(lin, dull, tarnish)
    lin *= np.stack([1 - 0.012 * patina, 1 - 0.018 * patina, 1 - 0.03 * patina], axis=-1)
    gloss = (0.03 * polish - 0.10 * hair - 0.14 * stray + 0.02 * rub - 0.015 * patina - 0.25 * pits
             - 0.16 * tarnish)
    height = (0.000001 * polish - 0.000006 * hair - 0.00001 * stray - 0.00002 * pits)
    return lin, gloss, height


def steel(T, e):
    """Hand-tool steel (hammer head, pliers, saw frame, screwdriver and file blades): forged, then ground and
    filed bright, and polished further where the hand holds it. Fine grinding lines along the part dominate, with
    cross-file marks in patches. Oxide is the exception, not a cover: a few soft grey-blue clouds a centimetre or
    two across, where the steel stood damp and the hand seldom reaches, and sparse specks of rust, a little denser
    in them. Nothing broader than a couple of centimetres."""
    n = T.n
    grind = T.noise(120, n / 2, slope=0.2, stretch=30, angle=0.0)
    filed = T.noise(80, n / 3, slope=0.3, stretch=12, angle=0.9) * smoothstep(0.3, 1.2, T.noise(25, 80, slope=0.8))
    # Only the noise's rare peaks (a few % of the tile), with a wide soft rim: clouds, not blotches.
    oxide = smoothstep(1.5, 2.9, T.noise(20, 70, slope=1.2) + 0.15 * T.noise(80, 260, slope=0.5))
    specks = np.clip(T.blur(T.impulses(0.0001 * (0.25 + 5 * oxide)), 0.8) * 4.0, 0, 1)
    lin = to_lin(e["color"])[None, None, :] * np.ones((n, n, 1))
    lin *= (1 + 0.07 * grind + 0.04 * filed)[..., None]
    lin = mix(lin, lin * np.array([0.70, 0.72, 0.78]), 0.7 * oxide)
    lin = mix(lin, to_lin((0.32, 0.17, 0.09)), 0.7 * specks)
    gloss = 0.04 * grind + 0.03 * filed - 0.10 * oxide - 0.3 * specks
    height = 0.000004 * grind + 0.000003 * filed - 0.00002 * specks
    return lin, gloss, height


def felt(T, e):
    """Pressed wool felt (the baize lining of the safe): a dense mat of short fibres with no weave, a fuzz of loose
    fibre ends, and a faint mottle where the mat pressed thicker or wore thin, a few millimetres across."""
    n = T.n
    rng = T.rng
    fibres = np.zeros((n, n))
    for _ in range(int(n * n / 90)):
        a = rng.uniform(0, math.pi)
        L = T.mm(rng.uniform(1.0, 3.0))
        cx, cy = rng.uniform(0, n), rng.uniform(0, n)
        bend = rng.normal(0, 0.4)
        pts = [(cx + math.cos(a + bend * t) * L * t, cy + math.sin(a + bend * t) * L * t) for t in (-0.5, 0, 0.5)]
        stroke(fibres, pts, [0.4] * 3, value=rng.uniform(0.2, 1.0))
    fibres = fibres - T.blur(fibres, 3)
    mottle = T.noise(30, 150, slope=0.9)
    lin = to_lin(e["color"])[None, None, :] * np.ones((n, n, 1))
    lin *= (1 + 0.12 * fibres + 0.05 * mottle)[..., None]
    gloss = 0.01 * fibres
    height = 0.00003 * fibres + 0.00002 * mottle
    return lin, gloss, height


def iron(T, e):
    """Blackened cast iron: black japanning over the sand-cast skin (fine grain, shallow orange peel), gas pits
    gathered in patches a few centimetres across, and rust in the low spots: brown in the pits, a faint stain in
    the deepest dips of the skin. Nothing is broader than a few centimetres, so the tile never shows as a
    repeat."""
    sand = T.noise(120, T.n / 2, slope=0.2)
    peel = T.noise(20, 90, slope=0.8)
    cluster = smoothstep(0.5, 1.8, T.noise(8, 24, slope=0.8))     # gas pits gather in patches of a few cm
    small = T.convolve(T.impulses(0.002 * cluster + 0.00005), np.outer(np.hanning(4), np.hanning(4)))
    large = T.convolve(T.impulses(0.0003 * cluster), np.outer(np.hanning(8), np.hanning(8)))
    pits = np.clip(small + large, 0, 1)
    height = 0.00002 * sand + 0.00003 * peel - 0.00012 * pits
    # Rust: in the pits, and faintly in the deepest dips of the casting skin (not the sand grain, whose
    # deepest grains would sprinkle rust evenly everywhere).
    hollow = smoothstep(np.percentile(-peel, 93), np.percentile(-peel, 99.5), -peel)
    pit_rust = np.clip(T.blur(pits, 1.2) * 1.3, 0, 1)
    dip_rust = T.blur(hollow, 1.0)
    rust = np.clip(pit_rust + 0.6 * dip_rust, 0, 1)
    lin = to_lin(e["color"])[None, None, :] * np.ones((T.n, T.n, 1))
    lin *= (1 + 0.06 * sand + 0.02 * peel)[..., None]
    lin = mix(lin, to_lin((0.30, 0.15, 0.08)), 0.55 * rust)
    gloss = -0.05 * sand - 0.25 * pit_rust - 0.04 * dip_rust    # a faint stain in the dips, not rough spots
    return lin, gloss, height


def paper(T, e):
    """Laid writing paper, yellowed: fibres, cloudy formation, faint chain lines, sparse foxing."""
    n = T.n
    fibres = np.zeros((n, n))
    rng = T.rng
    for _ in range(int(n * n / 260)):
        a = rng.uniform(0, math.pi)
        L = T.mm(rng.uniform(0.8, 2.6))
        cx, cy = rng.uniform(0, n), rng.uniform(0, n)
        dx, dy = math.cos(a) * L / 2, math.sin(a) * L / 2
        capsule(fibres, (cx - dx, cy - dy), (cx + dx, cy + dy), 0.35, 0.35, value=rng.uniform(-1, 1) * 0.5 + 0.5)
    fibres = fibres - T.blur(fibres, 3)
    cloud = T.noise(6, 60, slope=1.0)
    chain = 0.5 + 0.5 * np.cos(2 * math.pi * T.u / T.mm(25))       # chain lines 25 mm apart
    chain = smoothstep(0.92, 1.0, chain)
    laid = 0.5 + 0.5 * np.cos(2 * math.pi * T.v / T.mm(1.25))      # laid lines ~1.25 mm
    fox_seed = T.impulses(0.0000035)
    fox = np.clip(T.convolve(fox_seed, np.outer(np.hanning(9), np.hanning(9))) * 1.6, 0, 1)
    fox = T.blur(fox, 1.0) * (0.7 + 0.3 * T.noise(30, 200, slope=0.5))
    lin = to_lin(e["color"])[None, None, :] * np.ones((n, n, 1))
    lin *= (1 + 0.012 * cloud + 0.06 * fibres + 0.012 * chain + 0.008 * laid)[..., None]
    lin = mix(lin, to_lin((0.62, 0.45, 0.27)), np.clip(fox, 0, 0.85))
    gloss = 0.02 * fibres
    height = 0.000006 * fibres + 0.00012 * T.noise(2, 10, 1.4) + 0.000003 * laid
    return lin, gloss, height


def cream(T, e):
    """Old cream enamel paint: brushed orange-peel, faint hairline crazing over most of it, gentle yellowing."""
    peel = T.noise(40, 200, slope=0.8)
    brush = T.noise(10, 160, slope=0.6, stretch=12, angle=0.0)
    warp = (T.mm(1.2) * T.noise(10, 40), T.mm(1.2) * T.noise(10, 40))
    f1, f2 = T.worley(90, warp=warp)
    crack = np.clip(1 - (f2 - f1) / 1.1, 0, 1) * (0.35 + 0.65 * smoothstep(-1.2, 1.2, T.noise(2, 12, slope=0.8)))
    yellow = T.noise(1, 8, slope=1.0)
    lin = to_lin(e["color"])[None, None, :] * np.ones((T.n, T.n, 1))
    lin *= np.stack([1 + 0.01 * yellow, 1 + 0.0 * yellow, 1 - 0.035 * yellow], axis=-1)
    lin *= (1 + 0.012 * peel + 0.01 * brush - 0.10 * crack)[..., None]
    gloss = 0.03 * peel - 0.1 * crack
    height = 0.000006 * peel + 0.000006 * brush - 0.00002 * crack
    return lin, gloss, height


def coat(T, e):
    """Heathered wool herringbone overcoat cloth: 2/2 twill at ~1 mm yarn pitch reversing every 10 mm."""
    n = T.n
    rng = T.rng
    pitch = T.mm(1.0)
    cols = int(round(n / pitch))
    pitch = n / cols                       # whole yarns across the tile
    stripe = 10                            # yarns per herringbone stripe (direction flips)
    cols -= cols % (2 * stripe)
    pitch = n / cols
    i = np.floor(T.u / pitch).astype(int) % cols          # warp yarn index (vertical yarns)
    j = np.floor(T.v / pitch).astype(int) % cols          # weft yarn index
    fu = (T.u / pitch) % 1.0
    fv = (T.v / pitch) % 1.0
    s = np.where((i // stripe) % 2 == 0, 1, -1)
    warp_up = ((i + s * j) % 4) < 2
    # Each yarn has its own heather colour, drifting along its length.
    warp_tone = rng.normal(0, 1, cols)[i] + 0.5 * T.noise(2, 30, slope=0.8, stretch=20, angle=math.pi / 2)
    weft_tone = rng.normal(0, 1, cols)[j] + 0.5 * T.noise(2, 30, slope=0.8, stretch=20)
    tone = np.where(warp_up, warp_tone, weft_tone)
    across = np.where(warp_up, fu, fv)
    bump = np.sin(math.pi * across) ** 0.7
    fuzz = T.noise(120, n / 2, slope=0.1)
    fleck = smoothstep(2.6, 3.4, T.noise(40, 300, slope=0.3))
    base = to_lin(e["color"])
    warp_col = to_lin((0.22, 0.21, 0.17)) / base
    weft_col = to_lin((0.18, 0.17, 0.14)) / base
    lin = base[None, None, :] * np.where(warp_up[..., None], warp_col, weft_col)
    lin *= (1 + 0.05 * tone + 0.12 * (bump - 0.7) + 0.06 * fuzz)[..., None]
    lin = mix(lin, to_lin((0.42, 0.40, 0.34)), 0.5 * fleck)
    lin = np.stack([T.blur(lin[..., c], 0.4) for c in range(3)], axis=-1)
    gloss = 0.02 * (bump - 0.7) + 0.01 * fuzz
    height = 0.00012 * bump + 0.00002 * fuzz
    return lin, gloss, height


# ---------- ink: the clockmaker's hand ----------

def catmull(pts, steps=6):
    """Points along a Catmull-Rom spline through `pts` (its ends included)."""
    pts = np.asarray(pts, dtype=np.float64)
    if len(pts) < 3:
        t = np.linspace(0, 1, steps + 1)[:, None]
        return pts[0] + (pts[-1] - pts[0]) * t
    P = np.vstack([pts[0], pts, pts[-1]])
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for t in np.linspace(0, 1, steps, endpoint=False):
            out.append(0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                              + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3))
    out.append(P[-2])
    return np.array(out)


def pen(canvas, pts, width, value=1.0, steps=6):
    """A steel-nib stroke through `pts` (pixels, (x, y)): smoothed, full width through its middle, thinner where the
    nib lands and lifts. Max-composited into `canvas` (ink coverage)."""
    path = catmull(pts, steps)
    t = np.linspace(0, 1, len(path))
    radii = 0.5 * width * (0.5 + 0.5 * np.sin(math.pi * t) ** 0.5)
    stroke(canvas, [tuple(p) for p in path], list(radii), value)


def _consonant(rng, box):
    """A quick consonant inside `box` (x0, y0, x1, y1), cell units, y up: one to four strokes."""
    x0, y0, x1, y1 = box
    jit = 0.05

    def P(u, v):
        return (x0 + u * (x1 - x0) + rng.normal(0, jit), y0 + v * (y1 - y0) + rng.normal(0, jit))

    def ring(cx, cy, rx, ry):
        a0 = rng.uniform(0, 2 * math.pi)
        return [P(cx + rx * math.cos(a0 + a), cy + ry * math.sin(a0 + a)) for a in np.linspace(0, 2.1 * math.pi, 9)]

    kind = rng.integers(10)
    return [
        [[P(0.05, 0.9), P(0.9, 0.93), P(0.78, 0.45), P(0.45, 0.05)]],
        [[P(0.1, 0.95), P(0.08, 0.12), P(0.95, 0.1)]],
        [[P(0.1, 0.9), P(0.9, 0.93)], [P(0.12, 0.88), P(0.1, 0.12), P(0.92, 0.1)]],
        [[P(0.08, 0.92), P(0.88, 0.94), P(0.85, 0.58), P(0.12, 0.52), P(0.1, 0.1), P(0.92, 0.08)]],
        [[P(0.1, 0.9), P(0.12, 0.1)], [P(0.1, 0.9), P(0.9, 0.9), P(0.88, 0.12), P(0.12, 0.1)]],
        [[P(0.55, 0.95), P(0.35, 0.5), P(0.05, 0.08)], [P(0.45, 0.6), P(0.95, 0.1)]],
        [ring(0.5, 0.5, 0.42, 0.42)],
        [[P(0.1, 0.9), P(0.9, 0.92)], [P(0.55, 0.9), P(0.3, 0.4), P(0.05, 0.08)], [P(0.45, 0.55), P(0.95, 0.1)]],
        [[P(0.35, 1.0), P(0.65, 0.98)], [P(0.08, 0.78), P(0.92, 0.8)], ring(0.5, 0.32, 0.3, 0.26)],
        [[P(0.1, 0.95), P(0.12, 0.1)], [P(0.9, 0.95), P(0.88, 0.1)], [P(0.1, 0.55), P(0.9, 0.55)],
         [P(0.12, 0.1), P(0.9, 0.12)]],
    ][kind]


def pseudo_syllable(rng):
    """Strokes of one syllable block in a fast hand, cell units (x 0..1, y 0..1 up): a consonant beside an upright
    vowel or over a flat one, sometimes with a final consonant underneath. Random parts, not words; the notes'
    real text is in the UI."""
    strokes = []
    final = rng.random() < 0.35
    j = lambda: rng.normal(0, 0.04)
    if rng.random() < 0.6:                                   # upright vowel at the right
        top = 0.45 if final else 0.05
        strokes += _consonant(rng, (0.0, top + 0.1, 0.56, 0.95))
        x = rng.uniform(0.68, 0.8)
        strokes.append([(x + j(), 1.0 + j()), (x + j(), top + j())])
        tick = rng.integers(4)
        ym = (1.0 + top) / 2
        if tick == 1:
            strokes.append([(x, ym + j()), (x + 0.22 + j(), ym + 0.02 + j())])
        elif tick == 2:
            strokes.append([(x - 0.2 + j(), ym + j()), (x, ym + 0.02 + j())])
        elif tick == 3:
            strokes.append([(x + 0.16 + j(), 1.02 + j()), (x + 0.16 + j(), top + 0.05 + j())])
    else:                                                    # flat vowel underneath
        top = 0.45 if final else 0.0
        strokes += _consonant(rng, (0.18, top + 0.48 * (1 - top), 0.82, 1.0))
        y = top + 0.4 * (1 - top)
        strokes.append([(0.0 + j(), y + j()), (1.0 + j(), y + 0.03 + j())])
        tick = rng.integers(3)
        if tick == 1:
            strokes.append([(0.5 + j(), y), (0.5 + j(), max(top, y - 0.25) + j())])
        elif tick == 2:
            strokes.append([(0.5 + j(), y + 0.2 + j()), (0.5 + j(), y)])
    if final:
        strokes += _consonant(rng, (0.12, 0.0, 0.88, 0.36))
    return strokes


# Hand-drawn '수리 대기' (obj.gear_jar: the lid reads '수리 대기'), cell units, y up: the strokes in writing order.
LABEL_TEXT = "수리 대기"
LABEL_GLYPHS = {
    "수": [[(0.52, 0.95), (0.44, 0.78), (0.2, 0.55)], [(0.47, 0.74), (0.66, 0.62), (0.84, 0.54)],
          [(0.06, 0.4), (0.5, 0.41), (0.94, 0.44)], [(0.5, 0.41), (0.5, 0.2), (0.48, 0.02)]],
    "리": [[(0.08, 0.88), (0.5, 0.9), (0.54, 0.86), (0.52, 0.6), (0.16, 0.56), (0.13, 0.52), (0.12, 0.2),
           (0.16, 0.16), (0.6, 0.16)], [(0.8, 0.97), (0.8, 0.5), (0.79, 0.02)]],
    "대": [[(0.08, 0.82), (0.5, 0.84)], [(0.11, 0.8), (0.1, 0.24), (0.14, 0.2), (0.56, 0.2)],
          [(0.68, 0.93), (0.68, 0.5), (0.67, 0.07)], [(0.68, 0.54), (0.82, 0.55)], [(0.86, 0.98), (0.86, 0.5),
                                                                                 (0.85, 0.02)]],
    "기": [[(0.08, 0.82), (0.5, 0.84), (0.56, 0.8), (0.5, 0.52), (0.28, 0.16)], [(0.8, 0.97), (0.8, 0.5),
                                                                                 (0.79, 0.02)]],
}


def write(canvas, T, strokes, x_mm, y_mm, size_mm, width_mm, rng, slant=0.12, value=1.0, links=0.35):
    """Ink `strokes` (cell units) into `canvas`: a cell of size_mm with its lower left at (x_mm, y_mm) on the
    sheet, leaning by `slant`, with a little tremor; a few strokes run into the next with a hairline, as a
    quick hand does."""
    prev = None
    for k, s_ in enumerate(strokes):
        pts = [(T.mm(x_mm + (u + slant * v) * size_mm + rng.normal(0, 0.03)),
                T.mm(y_mm + v * size_mm + rng.normal(0, 0.03))) for u, v in s_]
        pen(canvas, pts, T.mm(width_mm), value * rng.uniform(0.85, 1.0))
        if prev is not None and rng.random() < links:
            pen(canvas, [prev, pts[0]], T.mm(width_mm * 0.35), value * 0.6, steps=2)
        prev = pts[-1]


def note(T, e):
    """A sheet of the clockmaker's notes (one texture for note1..note4; the tile spans the 160 mm sheet's width,
    the 120 mm depth runs to V 0.75). The yellowed laid paper of paper() under lines of a quick steel-nib hand in
    faded iron-gall ink: block-shaped syllables, a ragged right edge, a short last line after a gap. Up close it is
    a hand, not text: the parts are random, so nothing on the sheet can contradict what the UI shows; at game
    distance it reads as faint lines of writing."""
    rng = T.rng
    lin, gloss, height = paper(T, e)
    ink = np.zeros((T.n, T.n))
    left, right, top, pitch, cell = 15.0, 146.0, 120.0 - 17.0, 8.2, 4.3
    lines = [1.0, 0.97, 0.92, 0.99, 0.94, 0.62, None, 0.45]
    y = top
    for frac in lines:
        if frac is None:
            y -= pitch
            continue
        x = left + rng.uniform(0, 1.5)
        stop = left + (right - left) * frac - rng.uniform(0, 4)
        load = rng.uniform(0.85, 1.0)
        while x < stop - cell:
            for _ in range(rng.integers(2, 6)):
                if x > stop - cell:
                    break
                size = cell * rng.uniform(0.85, 1.05)
                write(ink, T, pseudo_syllable(rng), x, y + rng.normal(0, 0.15), size, 0.32, rng, value=load)
                x += size * rng.uniform(0.95, 1.1)
                load = max(0.55, load - rng.uniform(0.0, 0.04))      # the nib runs dry, then is dipped again
            x += rng.uniform(1.8, 2.8)
            if rng.random() < 0.3:
                load = rng.uniform(0.85, 1.0)
        y -= pitch
    ink = np.clip(T.blur(ink, 0.45) * 1.1, 0, 1)
    lin = mix(lin, to_lin((0.27, 0.2, 0.14)), 0.8 * ink)                  # iron-gall ink faded to brown
    return lin, gloss + 0.03 * ink, height + 0.000002 * ink


LABEL_SIZE = (52.0, 13.0)          # mm: the gear jar lid's plain band (gear_jar.py LABEL); the tile spans its length


def jar_label(T, e):
    """The paper label on the gear jar's lid (LABEL_SIZE; the tile spans its length, V runs to 0.25): a gummed
    stationer's label with a printed rule, '수리 대기' written across it in the clockmaker's hand, its edges
    darkened by handling."""
    rng = T.rng
    lin, gloss, height = paper(T, e)
    w, h = LABEL_SIZE
    xm, ym = T.u * T.px * 1000, T.v * T.px * 1000           # mm
    edge = np.minimum.reduce([xm, w - xm, ym, h - ym])
    rule = np.clip(1 - np.abs(edge - 1.2) / 0.18, 0, 1) * (ym <= h)
    ink = np.zeros((T.n, T.n))
    size, gap, space = 8.4, 0.9, 2.6
    x = (w - (4 * size + 2 * gap + space)) / 2
    for ch in LABEL_TEXT:
        if ch == " ":
            x += space - gap
            continue
        write(ink, T, LABEL_GLYPHS[ch], x, (h - size) / 2 + rng.normal(0, 0.15), size, 0.5, rng, slant=0.08,
              links=0.0)
        x += size + gap
    ink = np.clip(T.blur(ink, 0.5) * 1.1, 0, 1)
    on_label = ym <= h                                      # the tile is square; the label uses its lower 16 mm
    handled = np.exp(-np.maximum(edge, 0) / 2.5) * (0.6 + 0.4 * T.noise(8, 60, slope=0.6)) * on_label
    lin = mix(lin, to_lin((0.42, 0.33, 0.22)), np.clip(0.35 * handled, 0, 1))
    lin = mix(lin, to_lin((0.30, 0.36, 0.46)), 0.8 * rule)
    lin = mix(lin, to_lin((0.17, 0.12, 0.085)), 0.9 * ink)
    return lin, gloss + 0.03 * ink, height + 0.000002 * ink


# ---------- aging decals ----------

class Sheet:
    """Fields on an h x w pixel rectangle spanning w_m x h_m metres: a decal region, which does not tile. Arrays
    are [row, col], row 0 at the region's V = 0; x, y are each pixel's position in metres."""

    def __init__(self, h, w, w_m, h_m, rng):
        self.h, self.w, self.w_m, self.h_m, self.rng = h, w, w_m, h_m, rng
        rows, cols = np.mgrid[0:h, 0:w].astype(np.float64) + 0.5
        self.y, self.x = rows / h * h_m, cols / w * w_m
        self.fy = np.fft.fftfreq(h, d=h_m / h)[:, None]            # cycles per metre
        self.fx = np.fft.fftfreq(w, d=w_m / w)[None, :]

    def noise(self, longest, shortest, slope=1.0, stretch=1.0, angle=0.0):
        """Unit-std noise with features from `shortest` to `longest` metres; stretch > 1 elongates them along
        `angle` (0 = along x)."""
        c, s = math.cos(angle), math.sin(angle)
        a = self.fx * c + self.fy * s
        b = -self.fx * s + self.fy * c
        f = np.sqrt((a * stretch) ** 2 + b ** 2)
        fmin, fmax = 1 / longest, 1 / shortest
        win = smoothstep(fmin * 0.6, fmin, f) * (1 - smoothstep(fmax, fmax * 1.5, f))
        amp = win / np.maximum(f, fmin * 0.5) ** slope
        out = np.fft.ifft2(np.fft.fft2(self.rng.standard_normal((self.h, self.w))) * amp).real
        out -= out.mean()
        sd = out.std()
        return out / sd if sd > 0 else out

    def mm_px(self, value):
        """Millimetres to pixels along x and along y."""
        return value / 1000 * self.w / self.w_m, value / 1000 * self.h / self.h_m


def over(rgb, alpha, colour, cover):
    """Composite a layer of `colour` (sRGB, or a per-pixel linear array) with coverage `cover` over (rgb, alpha)."""
    c = to_lin(colour) if np.ndim(colour) == 1 else colour
    a = np.clip(cover, 0, 1)
    out_a = alpha + a * (1 - alpha)
    w = np.where(out_a > 1e-6, a / np.maximum(out_a, 1e-6), 1.0)[..., None]     # bare pixels take the colour too,
    # so filtering at a decal's fading margin blends toward its own colour, not black
    return rgb * (1 - w) + c * w, out_a


def _top(S):
    """Under the cornice: lamp smoke and dust settle on the upper wall, a smoky yellow-brown browning, full under the
    cornice and fading down the upper wall to a wandering lower limit; mottled where the air ran."""
    t = S.y / S.h_m
    limit = 0.03 + 0.2 * (0.5 + 0.5 * np.tanh(S.noise(3.0, 0.4, slope=1.0)))
    fade = np.clip((t - limit) / np.maximum(0.75 * (1 - limit), 0.05), 0, 1) ** 0.85
    mottle = 0.82 + 0.18 * np.tanh(S.noise(0.6, 0.04, slope=0.9))
    cover = 0.64 * fade * mottle
    tone = 0.5 + 0.5 * np.tanh(S.noise(4.0, 0.5, slope=1.0))
    colour = to_lin((0.17, 0.13, 0.08)) + (to_lin((0.27, 0.20, 0.10)) - to_lin((0.17, 0.13, 0.08))) * tone[..., None]
    return over(np.zeros((S.h, S.w, 3)), np.zeros((S.h, S.w)), colour, cover)


def _low(S):
    """Above the dado rail: the line where hands, chair backs and shoulders have rubbed for years, darkest just
    above the rail, with wider smudges here and there."""
    rng = S.rng
    band = 0.62 * np.exp(-S.y / (0.09 * (1 + 0.35 * np.tanh(S.noise(2.0, 0.3)))))
    smudge = np.zeros((S.h, S.w))
    for _ in range(int(S.w_m * 1.2)):
        cx, cy = rng.uniform(0, S.w_m), rng.uniform(0.02, 0.16)
        rx, ry = rng.uniform(0.08, 0.3), rng.uniform(0.03, 0.12)
        smudge = np.maximum(smudge, rng.uniform(0.14, 0.28) * np.exp(-((S.x - cx) / rx) ** 2 - ((S.y - cy) / ry) ** 2))
    cover = np.minimum(band + smudge, 0.64) * (0.82 + 0.18 * np.tanh(S.noise(0.4, 0.03, slope=0.8)))
    return over(np.zeros((S.h, S.w, 3)), np.zeros((S.h, S.w)), (0.13, 0.10, 0.075), cover)


def _corner(S):
    """A room corner (x = 0 at the corner): dust and smoke gather where two walls meet, darkest in the corner and
    fading softly over a hand's width, heaviest just above the dado rail and under the cornice."""
    width = 0.11 + 0.07 * (0.5 + 0.5 * np.tanh(S.noise(1.0, 0.15, slope=1.0, stretch=4, angle=math.pi / 2)))
    weight = 0.9 + 0.1 * smoothstep(S.h_m - 0.45, S.h_m, S.y) + 0.25 * (1 - smoothstep(0, 0.3, S.y))
    cover = 0.64 * np.exp(-S.x / width) * weight * (0.82 + 0.18 * np.tanh(S.noise(0.3, 0.02, slope=0.8)))
    cover = np.minimum(cover, 0.64) * (1 - smoothstep(0.75 * S.w_m, S.w_m, S.x))
    return over(np.zeros((S.h, S.w, 3)), np.zeros((S.h, S.w)), (0.12, 0.10, 0.08), cover)


def _plume(S):
    """Above a lamp (x centred, y = 0 just above it): the dust and smoke that its heat carries up the wall, a narrow
    smudge widening upward in streaks, thickest a hand above the lamp, spreading under the cornice."""
    t = S.y / S.h_m
    wander = 0.025 * S.noise(1.0, 0.2, slope=1.0)
    sigma = 0.05 + 0.2 * t ** 0.85 + 0.12 * smoothstep(0.82, 1.0, t)
    across = (S.x - S.w_m / 2 - wander) / sigma
    strength = 0.62 * smoothstep(0.0, 0.08, t) * (1 - 0.35 * t) + 0.12 * smoothstep(0.85, 1.0, t)
    streaks = 0.82 + 0.18 * np.tanh(S.noise(0.4, 0.03, slope=1.0, stretch=3, angle=math.pi / 2))
    cover = strength * np.exp(-across ** 2) * streaks
    return over(np.zeros((S.h, S.w, 3)), np.zeros((S.h, S.w)), (0.075, 0.065, 0.058), cover)


def _ceiling_soot(S):
    """On the ceiling above a lamp (y = 1 at the cornice): the plume spreads out from the wall, fading."""
    d = np.hypot((S.x - S.w_m / 2) / (0.42 * S.w_m), (S.h_m - S.y) / (0.75 * S.h_m))
    edge = d * (1 + 0.15 * S.noise(0.5, 0.05, slope=1.0))
    cover = 0.4 * np.clip(1 - edge, 0, 1) ** 1.2 * (0.9 + 0.1 * np.tanh(S.noise(0.3, 0.04, slope=1.2)))
    return over(np.zeros((S.h, S.w, 3)), np.zeros((S.h, S.w)), (0.08, 0.07, 0.062), cover)


def _skirting(S):
    """The skirting's face (y = 0 on the floor): grime darker than the dark walnut, a dull film over the whole board,
    thickest at the floor; black heel and furniture scuffs, mostly low and along it; dull scrapes where the finish
    is rubbed through. (Pale scrapes to the wood lightened the board: the aged skirting read brighter than a clean
    one.)"""
    rng = S.rng
    sx, sy = S.mm_px(1.0)
    rgb, alpha = over(np.zeros((S.h, S.w, 3)), np.zeros((S.h, S.w)), (0.06, 0.05, 0.045),
                      (0.18 + 0.6 * np.exp(-S.y / 0.08)) * (0.8 + 0.2 * np.tanh(S.noise(0.5, 0.03))))
    for colour, count, length, thick, opacity in (((0.05, 0.045, 0.04), 70, (20, 90), (1.5, 5), (0.35, 0.6)),
                                                  ((0.16, 0.13, 0.10), 30, (8, 45), (0.6, 1.4), (0.25, 0.4))):
        layer = np.zeros((S.h, S.w))
        for _ in range(int(count * S.w_m / 6)):
            L, th = rng.uniform(*length), rng.uniform(*thick)
            a = rng.normal(0, 0.18)
            cx, cy = rng.uniform(0, S.w_m * 1000), min(abs(rng.normal(0, 45)) + 3, 140)
            pts = [((cx + math.cos(a) * L * k) * sx, (cy + math.sin(a) * L * k + rng.normal(0, th * 0.2)) * sy)
                   for k in np.linspace(-0.5, 0.5, 5)]
            radii = [th / 2 * sy * f for f in (0.3, 0.9, 1.0, 0.8, 0.2)]
            stroke(layer, pts, radii, value=rng.uniform(*opacity))
        rgb, alpha = over(rgb, alpha, colour, layer)
    return rgb, np.minimum(alpha, 0.62)       # where scuffs cross, they stay a scuff, not a patch of paint


def _floor_edge(S):
    """The floor along the skirting (y = 0 at the skirting): dirt and dust packed against it, darker than the boards,
    a few centimetres wide, gathering in fluff here and there."""
    rng = S.rng
    reach = 0.045 * (1 + 0.5 * np.tanh(S.noise(1.0, 0.1)))
    cover = 0.55 * np.exp(-S.y / reach)
    fluff = np.zeros((S.h, S.w))
    for _ in range(int(S.w_m * 3)):
        cx, cy = rng.uniform(0, S.w_m), rng.uniform(0.0, 0.025)
        r = rng.uniform(0.006, 0.02)
        fluff = np.maximum(fluff, rng.uniform(0.15, 0.35) * np.exp(-((S.x - cx) ** 2 + (S.y - cy) ** 2) / r ** 2))
    cover = np.minimum(cover + fluff, 0.62) * (0.8 + 0.2 * np.tanh(S.noise(0.2, 0.01, slope=0.8)))
    return over(np.zeros((S.h, S.w, 3)), np.zeros((S.h, S.w)), (0.16, 0.14, 0.12), cover)


def _wear(S):
    """A worn path on the floor: where feet pass and stand, the wax and finish are worn off and the boards are
    paler, greyer and duller, in streaks along the boards (x); the patch fades out over its last third."""
    d = np.hypot((S.x - S.w_m / 2) / (S.w_m / 2), (S.y - S.h_m / 2) / (S.h_m / 2))
    d = d * (1 + 0.12 * S.noise(0.8, 0.1, slope=1.0))
    streaks = 0.7 + 0.3 * np.tanh(S.noise(1.0, 0.01, slope=0.5, stretch=10))
    cover = 0.6 * smoothstep(1.0, 0.3, d) * streaks
    return over(np.zeros((S.h, S.w, 3)), np.zeros((S.h, S.w)), (0.36, 0.295, 0.22), cover)


def _oil(S):
    """An oil stain on cloth: soaked darker in an irregular blot with a darker tide line at its rim, a few drops
    beside it."""
    rng = S.rng
    cx, cy = S.w_m / 2, S.h_m / 2
    ang = np.arctan2(S.y - cy, S.x - cx)
    rim = 0.3 * S.w_m * (1 + sum(rng.uniform(0.04, 0.12) * np.cos(k * ang + rng.uniform(0, 6.3)) for k in (2, 3, 5)))
    d = np.hypot(S.x - cx, S.y - cy) / rim
    body = smoothstep(1.0, 0.85, d)
    tide = np.exp(-((d - 0.93) / 0.06) ** 2)
    drops = np.zeros((S.h, S.w))
    for _ in range(rng.integers(2, 5)):
        a, r = rng.uniform(0, 2 * math.pi), rng.uniform(1.1, 1.45)
        px, py = cx + math.cos(a) * r * 0.3 * S.w_m, cy + math.sin(a) * r * 0.3 * S.w_m
        s = rng.uniform(0.004, 0.009)
        drops = np.maximum(drops, smoothstep(1.0, 0.7, np.hypot(S.x - px, S.y - py) / s))
    cover = np.minimum(0.6 * body + 0.2 * tide + 0.55 * drops, 0.78) * (0.88 + 0.12 * np.tanh(S.noise(0.05, 0.004)))
    cover *= 1 - smoothstep(0.42 * S.w_m, 0.5 * S.w_m, np.maximum(np.abs(S.x - cx), np.abs(S.y - cy)))
    return over(np.zeros((S.h, S.w, 3)), np.zeros((S.h, S.w)), (0.05, 0.045, 0.035), cover)


AGING_DRAW = {"top": _top, "low": _low, "corner": _corner, "plume": _plume, "ceiling_soot": _ceiling_soot,
              "skirting": _skirting, "floor_edge": _floor_edge, "wear": _wear, "oil": _oil}


def aging(T, e):
    """The aging decal atlas: every region of kit.AGING drawn at its real size (props map into them with kit.aging_uv). RGB is the
    decal's colour, alpha its coverage; outside the regions alpha is 0. Returns (linear rgb, coverage, None)."""
    n = T.n
    rgb, alpha = np.zeros((n, n, 3)), np.zeros((n, n))
    for name, (x0, y0, x1, y1, w_m, h_m) in kit.AGING.items():
        S = Sheet(y1 - y0, x1 - x0, w_m, h_m, T.rng)
        draw = AGING_DRAW[name.rstrip("0123456789")]
        r, a = draw(S)
        rgb[y0:y1, x0:x1], alpha[y0:y1, x0:x1] = r, a
    return rgb, alpha, None


def leather_height(T):
    """Bookbinding goatskin: irregular pebble grain with creases between, and a few long flex wrinkles."""
    warp = (T.mm(0.6) * T.noise(8, 40), T.mm(0.6) * T.noise(8, 40))
    f1, f2 = T.worley(260, jitter=0.95, warp=warp)
    crease = np.clip(1 - (f2 - f1) / 1.6, 0, 1)
    pebble = np.clip(1 - f1 / (T.n / 260 * 0.85), 0, 1)
    wrinkles = smoothstep(1.5, 2.6, np.abs(T.noise(3, 40, slope=0.6, stretch=6, angle=0.4)))
    return 0.00006 * pebble - 0.00007 * crease - 0.00004 * wrinkles + 0.000004 * T.noise(100, T.n / 2, 0.2)


# The doorway's daylight in linear light, from the threshold (0) up to the head (1): warm where the dawn lies on the
# ground outside, paling through the horizon, a cooler and dimmer sky above.
DAWN_DOORWAY = [(0.0, (0.96, 0.91, 0.82)), (0.15, (0.93, 0.91, 0.88)), (0.45, (0.74, 0.78, 0.87)),
                (1.0, (0.42, 0.49, 0.66))]
DAWN_DOORWAY_SIZE = (128, 256)       # w, h px over the 0.98 x 2.07 m opening


def dawn_doorway(rng):
    """The open doorway's daylight (materials.json dawn_doorway, mapped once over door.py's doorway_glow, V = 0 at
    the threshold): the DAWN_DOORWAY ramp, 12 % darker toward each jamb, whose reveal the light passes. 8-bit sRGB
    rows bottom to top, dithered against banding; the material's emission colour scales it, so nothing clips."""
    w, h = DAWN_DOORWAY_SIZE
    v = (np.arange(h) + 0.5) / h
    u = (np.arange(w) + 0.5) / w
    edge = 0.88 + 0.12 * smoothstep(0.0, 0.2, np.minimum(u, 1 - u))
    lin = ramp(v, DAWN_DOORWAY)[:, None, :] * edge[None, :, None]
    return quantize(to_srgb(lin), rng)


GENERATORS = {"walnut": walnut, "dark_walnut": dark_walnut, "ebony": ebony, "floor": floor,
              "wallpaper": wallpaper, "ceiling": ceiling, "brass": brass, "iron": iron, "paper": paper,
              "cream": cream, "coat": coat}
# Added after the first bake: seeded after it, so the earlier maps keep their seeds (and pixels).
LATER = {"steel": steel, "felt": felt, "note": note, "jar_label": jar_label, "aging": aging}
SEEDS = {name: 1879 + i for i, name in enumerate(sorted(GENERATORS) + [LEATHER] + list(LATER))}
GENERATORS.update(LATER)
# Emission maps written whole to kit/<name>.png (materials.json "texture": "kit/<name>"), not tiles.
ONCE = {"dawn_doorway": dawn_doorway}


# ---------- files ----------

def _paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = np.abs(p - a), np.abs(p - b), np.abs(p - c)
    return np.where((pa <= pb) & (pa <= pc), a, np.where(pb <= pc, b, c))


def write_png(path, img):
    """8-bit RGB or RGBA PNG; `img` rows bottom (V = 0) to top. Per-row adaptive filters keep files small."""
    img = np.ascontiguousarray(np.flipud(img)).astype(np.uint8)
    h, w, ch = img.shape
    cur = img.reshape(h, w * ch).astype(np.int16)
    up = np.vstack([np.zeros((1, w * ch), np.int16), cur[:-1]])
    left = np.hstack([np.zeros((h, ch), np.int16), cur[:, :-ch]])
    upleft = np.hstack([np.zeros((h, ch), np.int16), up[:, :-ch]])
    cands = [cur, cur - left, cur - up, cur - ((left + up) >> 1), cur - _paeth(left, up, upleft)]
    cands = [(c % 256).astype(np.uint8) for c in cands]
    cost = np.stack([np.abs(c.astype(np.int8).astype(np.int16)).sum(axis=1) for c in cands])
    best = cost.argmin(axis=0)
    raw = b"".join(bytes([best[r]]) + cands[best[r]][r].tobytes() for r in range(h))

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    head = struct.pack(">IIBBBBB", w, h, 8, 6 if ch == 4 else 2, 0, 0, 0)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head) + chunk(b"IDAT", zlib.compress(raw, 9))
                + chunk(b"IEND", b""))


def encode_normal(height, px):
    """8-bit RGB of the tangent-space normal of `height`, rounded without dither: a flat stretch stays one
    colour, so near-flat maps compress (and Unity re-encodes normals as BC5 anyway)."""
    return np.clip(np.round((normal_map(height, px) * 0.5 + 0.5) * 255), 0, 255).astype(np.uint8)


def quantize(x, rng):
    return np.clip(np.round(x * 255 + rng.uniform(-0.5, 0.5, x.shape)), 0, 255)


def bake(name, sheets=False):
    if name in ONCE:
        img = ONCE[name](np.random.default_rng(1879))
        os.makedirs(kit.KIT_TEXTURES_DIR, exist_ok=True)
        write_png(os.path.join(kit.KIT_TEXTURES_DIR, name + ".png"), img)
        report = {"name": name, "size": list(img.shape[1::-1]), "max": int(img.max())}
        print("baked", report)
        return report
    entry = kit.table()[name] if name != LEATHER else None
    n = SIZES.get(name, 1024)
    metres = kit.DEFAULT_UV_METRES if entry is None else entry.get("uv_metres", kit.DEFAULT_UV_METRES)
    T = Tile(n, metres, SEEDS[name])
    os.makedirs(kit.KIT_TEXTURES_DIR, exist_ok=True)
    report = {"name": name, "size": n}
    if name == LEATHER:
        height = leather_height(T)
        lin = None
    elif kit.is_decal(entry):
        # A decal: its own colours (not graded to the table's), coverage in alpha, no normal map of its own.
        lin, cover, _ = GENERATORS[name](T, entry)
        rgba = np.concatenate([quantize(to_srgb(lin), T.rng), quantize(cover, T.rng)[..., None]], axis=-1)
        write_png(os.path.join(kit.KIT_TEXTURES_DIR, name + "_albedo.png"), rgba)
        report["max_alpha"] = round(float(rgba[..., 3].max() / 255), 4)
        print("baked", report)
        return report
    else:
        lin, gloss, height = GENERATORS[name](T, entry)
        lin = grade(lin, entry["color"])
        alpha = smoothness(gloss, entry["smoothness"])
        rgba = np.concatenate([quantize(to_srgb(lin), T.rng), quantize(alpha, T.rng)[..., None]], axis=-1)
        write_png(os.path.join(kit.KIT_TEXTURES_DIR, name + "_albedo.png"), rgba)
        q = rgba[..., :3] / 255.0
        report["mean_srgb_of_linear"] = to_srgb(to_lin(q).reshape(-1, 3).mean(axis=0)).round(4).tolist()
        report["mean_srgb"] = q.reshape(-1, 3).mean(axis=0).round(4).tolist()
        report["table"] = entry["color"]
        report["mean_alpha"] = round(float(rgba[..., 3].mean() / 255), 4)
        report["table_smoothness"] = entry["smoothness"]
    write_png(os.path.join(kit.KIT_TEXTURES_DIR, name + "_normal.png"), encode_normal(height, T.px))
    if sheets:
        write_sheets(name)
    print("baked", report)
    return report


# ---------- review sheets ----------

def read_png(path):
    import bpy
    img = bpy.data.images.load(path, check_existing=False)
    w, h = img.size
    px = np.empty(w * h * img.channels, dtype=np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    return px.reshape(h, w, -1)


def write_sheets(name):
    """2x2 tiles of the albedo (or normal) as an image, and a lit render of a 2x2-tiled plane."""
    import bpy
    os.makedirs(SHEETS_DIR, exist_ok=True)
    src = os.path.join(kit.KIT_TEXTURES_DIR, name + ("_albedo.png" if name != LEATHER else "_normal.png"))
    tiles = np.tile(read_png(src)[..., :3], (2, 2, 1))
    write_png(os.path.join(SHEETS_DIR, name + "_tiled.png"), np.round(tiles * 255))

    kit.reset("bake_" + name)
    metres = kit.table()[name].get("uv_metres", 0.5) if name in kit.table() else 0.5
    size = 2 * metres
    m = kit.mat(name) if name in kit.table() else kit.mat("book_red")
    plane = kit.decal("sheet", (size, size), (0, 0, 0), (0, 0, 1), m, up=(0, 1, 0))
    uv = plane.data.uv_layers.active.data
    for loop in uv:
        loop.uv = (loop.uv[0] * 2, loop.uv[1] * 2)
    scene = bpy.context.scene
    kit._set_engine(scene)
    scene.render.resolution_x = scene.render.resolution_y = 1200
    scene.eevee.taa_render_samples = 32
    scene.view_settings.view_transform = "AgX"
    world = scene.world or bpy.data.worlds.new("World")
    scene.world = world
    bg = next(nd for nd in world.node_tree.nodes if nd.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (0.05, 0.05, 0.05, 1)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.lens = 50
    eye = Vector((0, -1.35 * size, 1.35 * size))
    cam.location = eye
    cam.rotation_euler = (-eye).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(cam)
    scene.camera = cam
    # Light from behind the sheet at 40 degrees: its reflection runs down the middle, so gloss (alpha) and
    # the normal map both read; the near half shows the diffuse colour.
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3.5
    sun.data.color = (1.0, 0.88, 0.75)
    sun.data.angle = math.radians(6)
    sun.rotation_euler = (math.radians(-48), 0, 0)
    scene.collection.objects.link(sun)
    scene.render.filepath = os.path.join(SHEETS_DIR, name + "_lit.png")
    bpy.ops.render.render(write_still=True)


def main(argv):
    sheets = "--sheets" in argv
    names = [a for a in argv if not a.startswith("--")]
    every = [e["name"] for e in kit.table().values() if e["maps"]] + [LEATHER] + list(ONCE)
    for name in names or every:
        if name not in every:
            raise SystemExit(f"bake.py: '{name}' is not a maps entry (choose from {', '.join(every)})")
        bake(name, sheets)


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
