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

--sheets also writes tools/blender/out/bake/<name>_tiled.png (2x2 tiles) and <name>_lit.png (an EEVEE render of a
2x2-tiled plane lit from behind, so gloss and normal show in the reflection) for review.
"""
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
SIZES = {"floor": 2048, "wallpaper": 2048}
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


def wood_fields(T, rings, figure, wiggle, pore_density, pore_len_mm, spread=0.0):
    """Grain along U. Returns ring coordinate t, latewood profile (0 earlywood .. 1 latewood), pores (0..1) and
    a slow ring-following band field (-1..1). `rings` = growth rings across the tile (integer, keeps it
    periodic); `figure` = irregular ring warp in rings; `wiggle` = small waviness; `spread` = how much ring
    width varies from year to year."""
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
    t, late, pores, bands = wood_fields(T, rings, figure, wiggle, pore_density, pore_len_mm, spread)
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

def floor(T, e):
    """Aged, waxed pine boards, 15 across the 2 m tile (13.3 cm), butt joints on joists every 40 cm (so
    staggered between rows), two cut nails per board at every joist, dirt packed into the gaps. Each board is cut
    from its own stock: its own tone, figure and wax sheen."""
    n = T.n
    rows = 15
    joists = 5
    board_h = n / rows
    joist_x = (np.arange(joists) + 0.5) * n / joists
    rng = T.rng
    # Wood stock: a few periodic fields; every board segment takes its own field and offset.
    stock = []
    for k in range(6):
        figure = [4.0, 1.5, 3.0, 6.0, 1.0, 5.0][k]
        t, late, pores, bands = wood_fields(T, rings=260, figure=figure, wiggle=0.3, pore_density=0.002,
                                            pore_len_mm=1.5, spread=0.7)
        streak = T.noise(1.5, 30, slope=0.6, stretch=24)
        stock.append((late, bands, streak))
    # Joint positions per row: 1 or 2 joists, never the same joist as the row below or above.
    joints = []
    prev = None
    for r in range(rows):
        choices = [j for j in range(joists) if prev is None or j not in prev]
        k = 2 if rng.random() < 0.45 else 1
        pick = sorted(rng.choice(choices, size=min(k, len(choices)), replace=False).tolist())
        if k == 2 and len(pick) == 2 and (pick[1] - pick[0]) in (1, joists - 1):
            pick = pick[:1]                       # keep boards at least 80 cm long
        joints.append(pick)
        prev = pick
    if set(joints[0]) & set(joints[-1]):          # rows 0 and 14 meet across the tile edge
        joints[-1] = [j for j in range(joists) if j not in joints[0] and j not in joints[-2]][:1]

    tone = np.zeros((n, n))
    hue = np.zeros((n, n))
    late_all = np.zeros((n, n))
    band_all = np.zeros((n, n))
    streak_all = np.zeros((n, n))
    seam = np.zeros((n, n))       # 1 in a gap between boards
    edge = np.zeros((n, n))       # 0..1 rounding near board edges (for the normal and grime)
    wax = np.zeros((n, n))        # per-board sheen offset
    v, u = T.v, T.u
    for r in range(rows):
        y0 = r * board_h
        rows_px = (v >= y0) & (v < y0 + board_h)
        cuts = [joist_x[j] for j in joints[r]]
        bounds = cuts + [cuts[0] + n]
        for s in range(len(cuts)):
            x0, x1 = bounds[s], bounds[s + 1]
            uu = np.where(u < x0, u + n, u)
            sel = rows_px & (uu >= x0) & (uu < x1)
            late, bands, streak = stock[rng.integers(len(stock))]
            dy, dx = rng.integers(n), rng.integers(n)
            ys, xs = np.nonzero(sel)
            sy, sx = (ys + dy) % n, (xs + dx) % n
            late_all[ys, xs] = late[sy, sx]
            band_all[ys, xs] = bands[sy, sx]
            streak_all[ys, xs] = streak[sy, sx]
            tone[ys, xs] = rng.normal(0, 0.11)
            hue[ys, xs] = rng.normal(0, 0.035)
            wax[ys, xs] = rng.normal(0, 0.015)
            # distance to this board's edges (pixels)
            de = np.minimum.reduce([v[ys, xs] - y0, y0 + board_h - v[ys, xs], uu[ys, xs] - x0, x1 - uu[ys, xs]])
            edge[ys, xs] = np.clip(1 - de / T.mm(4.0), 0, 1)
            seam[ys, xs] = np.clip(1.2 - de / T.mm(0.9), 0, 1)
    # Cut nails: two per board at each joist, a rust halo around each head.
    nails = np.zeros((n, n))
    halo = np.zeros((n, n))
    for r in range(rows):
        y0 = r * board_h
        for j in range(joists):
            xs = [joist_x[j]]
            if j in joints[r]:
                xs = [joist_x[j] - T.mm(22), joist_x[j] + T.mm(22)]
            for x in xs:
                for yy in (y0 + T.mm(25), y0 + board_h - T.mm(25)):
                    cx = x + rng.normal(0, T.mm(4))
                    cy = yy + rng.normal(0, T.mm(3))
                    w, h = T.mm(2.4), T.mm(4.2)
                    capsule(nails, (cx, cy - h / 2 + w / 2), (cx, cy + h / 2 - w / 2), w / 2, w / 2)
                    capsule(halo, (cx, cy), (cx, cy), T.mm(6), T.mm(6), value=rng.uniform(0.4, 1.0))
    halo = T.blur(halo, T.mm(2.5))
    # Pine: resinous latewood lines darker than the soft earlywood; dirt darkens the rounded board edges.
    dark = (0.46 + tone + 0.30 * (late_all - 0.5) + 0.08 * band_all + 0.05 * streak_all + 0.22 * edge ** 2)
    pal = [(0.0, (0.40, 0.28, 0.17)), (0.4, (0.30, 0.20, 0.12)), (0.7, (0.20, 0.13, 0.08)),
           (1.0, (0.10, 0.065, 0.045))]
    lin = ramp(np.clip(dark, 0, 1), pal)
    lin *= np.stack([1 + hue, 1 + 0.3 * hue, 1 - hue], axis=-1)
    lin = mix(lin, to_lin((0.05, 0.035, 0.025)), np.clip(seam, 0, 1))
    lin = mix(lin, to_lin((0.12, 0.07, 0.04)), 0.35 * np.clip(halo, 0, 1))
    lin = mix(lin, to_lin((0.06, 0.055, 0.05)), nails)
    lin = np.stack([T.blur(lin[..., i], 0.5) for i in range(3)], axis=-1)
    gloss = wax + 0.06 * (late_all - 0.5) - 0.25 * seam - 0.1 * edge - 0.05 * nails
    height = (0.00015 * (late_all - 0.5) - 0.0012 * edge ** 2 - 0.0008 * seam - 0.0002 * nails
              + 0.00003 * T.noise(40, 300, slope=0.5))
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
    """Distempered lime plaster, darkened by lamp soot: trowel swells, brush strokes, sand grain."""
    brush = T.noise(25, 220, slope=0.6, stretch=5, angle=0.35)
    brush2 = T.noise(25, 220, slope=0.6, stretch=5, angle=-1.1)
    sel = T.noise(1, 6, slope=1.0) > 0
    strokes = np.where(sel, brush, brush2)
    swell = T.noise(1, 8, slope=1.2)
    soot = T.noise(1, 10, slope=1.0)
    grain = T.noise(150, T.n / 2, slope=0.1)
    val = 1 + 0.06 * soot + 0.035 * strokes + 0.03 * grain
    lin = to_lin(e["color"])[None, None, :] * val[..., None]
    lin *= np.stack([1 + 0.015 * soot, 1.0 + 0.0 * soot, 1 - 0.02 * soot], axis=-1)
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
    """Hand-rubbed brass: an even metal colour carrying the hairlines of years of polishing (short arcs in
    every direction, a few longer stray scratches) and broad, faint rubbed zones a little brighter than the
    rest. No tarnish blotches and no baked recesses: those belong to the model."""
    rubbed = T.noise(1, 3, slope=1.0)                    # 15+ cm swells: a gentle gradient across any one part
    hair = scratches(T, 6000, 5, 1.0)
    stray = scratches(T, 60, 30, 1.0)
    sheen = T.noise(200, T.n / 2, slope=0.1, stretch=8, angle=0.4)
    pits = np.clip(T.convolve(T.impulses(0.00002), np.outer(np.hanning(4), np.hanning(4))), 0, 1)
    lin = to_lin(e["color"])[None, None, :] * np.ones((T.n, T.n, 1))
    lin *= (1 + 0.025 * rubbed + 0.05 * hair + 0.07 * stray + 0.012 * sheen - 0.45 * pits)[..., None]
    gloss = -0.05 * hair - 0.08 * stray - 0.2 * pits
    height = -0.000003 * hair - 0.000006 * stray + 0.000001 * sheen - 0.00002 * pits + 0.00001 * T.noise(2, 8, 1.2)
    return lin, gloss, height


def iron(T, e):
    """Blackened (japanned) cast iron: an even black film over sand-cast grain, a faint unevenness of the
    casting felt in the normal, and a sprinkling of tiny rust-brown pits."""
    sand = T.noise(120, T.n / 2, slope=0.2)
    film = T.noise(1, 4, slope=1.0)                       # the blacking a touch thinner here and there
    pits = np.clip(T.convolve(T.impulses(0.00004), np.outer(np.hanning(5), np.hanning(5))) * 1.5, 0, 1)
    lin = to_lin(e["color"])[None, None, :] * np.ones((T.n, T.n, 1))
    lin *= (1 + 0.07 * sand + 0.04 * film)[..., None]
    lin = mix(lin, to_lin((0.16, 0.10, 0.07)), 0.7 * pits)
    gloss = -0.05 * sand - 0.2 * pits                   # broad gloss swings read as clouds in a highlight
    height = 0.00002 * sand + 0.00001 * T.noise(4, 30, slope=1.0) - 0.00003 * pits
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
    chain = 0.5 + 0.5 * np.cos(2 * math.pi * T.u / (n / 20))      # chain lines 25 mm apart
    chain = smoothstep(0.92, 1.0, chain)
    laid = 0.5 + 0.5 * np.cos(2 * math.pi * T.v / (n / 400))     # laid lines ~1.25 mm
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


def leather_height(T):
    """Bookbinding goatskin: irregular pebble grain with creases between, and a few long flex wrinkles."""
    warp = (T.mm(0.6) * T.noise(8, 40), T.mm(0.6) * T.noise(8, 40))
    f1, f2 = T.worley(260, jitter=0.95, warp=warp)
    crease = np.clip(1 - (f2 - f1) / 1.6, 0, 1)
    pebble = np.clip(1 - f1 / (T.n / 260 * 0.85), 0, 1)
    wrinkles = smoothstep(1.5, 2.6, np.abs(T.noise(3, 40, slope=0.6, stretch=6, angle=0.4)))
    return 0.00006 * pebble - 0.00007 * crease - 0.00004 * wrinkles + 0.000004 * T.noise(100, T.n / 2, 0.2)


GENERATORS = {"walnut": walnut, "dark_walnut": dark_walnut, "ebony": ebony, "floor": floor,
              "wallpaper": wallpaper, "ceiling": ceiling, "brass": brass, "iron": iron, "paper": paper,
              "cream": cream, "coat": coat}
SEEDS = {name: 1879 + i for i, name in enumerate(sorted(GENERATORS) + [LEATHER])}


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


def quantize(x, rng):
    return np.clip(np.round(x * 255 + rng.uniform(-0.5, 0.5, x.shape)), 0, 255)


def bake(name, sheets=False):
    entry = kit.table()[name] if name != LEATHER else None
    n = SIZES.get(name, 1024)
    metres = kit.DEFAULT_UV_METRES if entry is None else entry.get("uv_metres", kit.DEFAULT_UV_METRES)
    T = Tile(n, metres, SEEDS[name])
    os.makedirs(kit.KIT_TEXTURES_DIR, exist_ok=True)
    report = {"name": name, "size": n}
    if name == LEATHER:
        height = leather_height(T)
        lin = None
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
    nrm = normal_map(height, T.px)
    write_png(os.path.join(kit.KIT_TEXTURES_DIR, name + "_normal.png"), quantize(nrm * 0.5 + 0.5, T.rng))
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
    every = [e["name"] for e in kit.table().values() if e["maps"]] + [LEATHER]
    for name in names or every:
        if name not in every:
            raise SystemExit(f"bake.py: '{name}' is not a maps entry (choose from {', '.join(every)})")
        bake(name, sheets)


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
