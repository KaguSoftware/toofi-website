"""
Zaitun Hills vegetation library: scripted, reproducible Blender build (track 3A).

    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup \
        -P scripts/blender/vegetation.py -- --tier high|low [--samples 64] [--preview] [--out DIR]

Builds every plant once, at the origin, and places none of them (placement is track 3B):

    olive-a_*      Olea europaea, pruned open-vase tree, 4.6 m: the terrace and street olive
    olive-b_*      older, broader, more gnarled olive, 4.3 m: hero trees and the foothills mix
    palm_*         Phoenix dactylifera, 10.5 m to the crown: allees, promenade, orchard, stream
    citrus_*       orange tree, 3.2 m: villa back gardens
    hedge-low      clipped hedge module 2.0 x 0.7 x 0.9 m (villa fronts); tiles along x
    hedge-tall     clipped hedge module 2.0 x 0.9 x 1.6 m (boundaries, courts); tiles along x
    shrub-ball     clipped ball, 0.9 m (planters, gates)
    grass-dry, grass-green   0.5 m tufts for the slopes and lawn edges

Level of detail per tree (same seed, so the silhouette holds through every switch):

    _LOD0   trunk, limbs, twigs and bent leaf cards        (high tier only)
    _LOD1   fewer, larger cards, no twigs                  (low tier's best)
    _LOD2   a dozen crown cards on the main limbs          (olives and palm)
    _card   distance card: two crossed side views and one top view of LOD0, rendered here
            in Cycles into the atlas (albedo x ambient occlusion, lit at runtime)

Writes scripts/blender/out/:

    vegetation-<tier>.raw.glb        every asset as a root node, origin on the ground at its trunk
    vegetation-atlas-<tier>.png      the shared atlas (base colour + alpha), also inside the GLB
    vegetation-report-<tier>.json    triangles, bounds, materials and atlas means per asset
    vegetation-preview-*.png         with --preview: lineup, LOD row, close-ups, a test grove

then (shipped files, run from the repo root; track 6A folds this into build.sh):

    npx -y @gltf-transform/cli@4.2.1 etc1s out/vegetation-<tier>.raw.glb tmp.glb --quality 255
    npx -y @gltf-transform/cli@4.2.1 optimize tmp.glb public/sawad/models/vegetation-<tier>.glb \
        --compress meshopt --texture-compress false --palette false --join false --flatten false \
        --instance false --simplify false --prune-attributes false

    `--prune-attributes false` keeps `_WIND`; `--join/--flatten false` keep one node per asset.
    Meshopt quantizes positions into each node's matrix: call bakeNodeTransforms() from
    lib/sawad/wind.ts on the loaded scene before instancing, so every plant's origin is its base.

Contract with the web scene (lib/sawad/wind.ts reads it)
- One atlas texture, seven materials: veg-opaque (bark, palm trunk, hedge body), veg-olive,
  veg-palm, veg-citrus, veg-hedge, veg-grass, veg-card. All but veg-opaque are alpha-tested
  (MASK 0.5) and double-sided. Olive leaves get their silver undersides from the shader
  (back faces), not from the texture.
- `_WIND` vertex attribute (three.js: `_wind`, vec4, all in 0..1):
    x  sway: 0 at the ground, rising with height; the whole plant bends with it
    y  branch: 0 on the trunk, rising along limbs and fronds toward their tips
    z  flutter: 0 at a leaf card's stem, 1 at its tip (leaflet edges on palm fronds)
    w  phase: random per limb, cluster or frond, so neighbours never move in step
- Leaf-card normals point out of the crown (spherical), so a crown shades as one volume.
- Geometry is modelled in Blender space (z up, metres). The glTF exporter's +Y up gives
  three.js (x, y up, z); every asset is rotation-symmetric enough to place at any heading.

Never hand-edit a .blend or the GLB: this file is the source.
"""

import json
import math
import os
import sys
import time

import bmesh  # noqa: F401  (kept for parity with build_compound.py helpers)
import bpy
import numpy as np
from mathutils import Vector, noise

HERE = os.path.dirname(os.path.abspath(__file__))
ARGS = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []


def arg_value(name, default):
    return ARGS[ARGS.index(name) + 1] if name in ARGS else default


TIER = arg_value("--tier", "high")
assert TIER in ("high", "low"), TIER
HIGH = TIER == "high"
OUT = arg_value("--out", os.path.join(HERE, "out"))
SAMPLES = int(arg_value("--samples", "64"))
PREVIEW = "--preview" in ARGS
T0 = time.time()

ATLAS = 2048  # drawn at 2048 for both tiers, so the low tier is the same image downsampled
ATLAS_OUT = 2048 if HIGH else 1024
UP = Vector((0, 0, 1))


def log(*a):
    print(f"[vegetation {time.time() - T0:6.1f}s]", *a, flush=True)


def srgb(hexstr):
    h = hexstr.lstrip("#")
    return np.array([int(h[i : i + 2], 16) / 255 for i in (0, 2, 4)], dtype=np.float32)


def hexof(c):
    return "#" + "".join(f"{int(round(float(v) * 255)):02x}" for v in np.clip(c, 0, 1))


# ------------------------------------------------------------------ atlas layout

# (x, y, w, h) in atlas pixels from the bottom-left. Card regions keep a transparent margin;
# tile regions are wrap-padded so mipmaps never bleed a neighbour in.
REGIONS = {
    "olive_a": (0, 0, 512, 512),
    "olive_b": (512, 0, 512, 512),
    "citrus": (1024, 0, 512, 512),
    "hedge": (1536, 0, 512, 512),  # tile
    "frond": (0, 512, 1024, 256),
    "frond_dry": (0, 768, 1024, 256),
    "bark": (1024, 512, 512, 512),  # tile
    "palm_trunk": (1536, 512, 512, 512),  # tile
    "imp_olive-a": (0, 1024, 512, 512),
    "imp_olive-b": (512, 1024, 512, 512),
    "imp_palm": (1024, 1024, 512, 512),
    "imp_citrus": (1536, 1024, 512, 512),
    "top_olive-a": (0, 1536, 256, 256),
    "top_olive-b": (256, 1536, 256, 256),
    "top_palm": (0, 1792, 256, 256),
    "top_citrus": (256, 1792, 256, 256),
    "fringe": (512, 1536, 512, 256),
    "dates": (512, 1792, 256, 256),
    "grass_dry": (1024, 1536, 512, 512),
    "grass_green": (1536, 1536, 512, 512),
}
TILES = {"hedge", "bark", "palm_trunk"}
TILE_PAD = 16

# Palette ties (components/sawad/scene/world.ts `C`): the hedge region's mean is the
# compound's hedge colour, so 3A hedges sit next to the baked villa hedges without a seam.
HEDGE_TARGET = "#56692f"


def region_uv(name):
    """Inner rect of a region in 0..1 atlas UV (u0, v0, du, dv)."""
    x, y, w, h = REGIONS[name]
    p = TILE_PAD if name in TILES else 0
    return (x + p) / ATLAS, (y + p) / ATLAS, (w - 2 * p) / ATLAS, (h - 2 * p) / ATLAS


def map_uv(name, u, v):
    u0, v0, du, dv = region_uv(name)
    return (u0 + u * du, v0 + v * dv)


# ------------------------------------------------------------------ 2D painting (numpy)

def periodic_noise(n, beta=2.0, seed=0, aniso=(1.0, 1.0), m=None):
    """Tileable fractal noise (1/f^beta spectrum), zero mean, unit variance."""
    m = m or n
    rng = np.random.default_rng(seed)
    w = rng.standard_normal((m, n))
    f = np.fft.fft2(w)
    fy = np.fft.fftfreq(m)[:, None] * aniso[1]
    fx = np.fft.fftfreq(n)[None, :] * aniso[0]
    k = np.sqrt(fx * fx + fy * fy)
    k[0, 0] = 1
    f *= k ** (-beta / 2)
    f[0, 0] = 0
    r = np.real(np.fft.ifft2(f))
    return ((r - r.mean()) / (r.std() + 1e-9)).astype(np.float32)


def stamp_leaf(img, p0, p1, w, c0, c1, shape=0.75, rib=0.18, fold=0.1, taper=0.0, alpha=1.0):
    """Lanceolate leaf from p0 (stem) to p1 (tip), max width w, anti-aliased, composited over img."""
    hh, ww = img.shape[:2]
    p0 = np.asarray(p0, np.float32)
    p1 = np.asarray(p1, np.float32)
    d = p1 - p0
    length = float(np.hypot(*d))
    if length < 1:
        return
    u = d / length
    n = np.array([-u[1], u[0]], np.float32)
    pad = w + 2
    x0 = int(max(0, math.floor(min(p0[0], p1[0]) - pad)))
    x1 = int(min(ww, math.ceil(max(p0[0], p1[0]) + pad)))
    y0 = int(max(0, math.floor(min(p0[1], p1[1]) - pad)))
    y1 = int(min(hh, math.ceil(max(p0[1], p1[1]) + pad)))
    if x1 <= x0 or y1 <= y0:
        return
    ys, xs = np.mgrid[y0:y1, x0:x1].astype(np.float32) + 0.5
    rx, ry = xs - p0[0], ys - p0[1]
    t = (rx * u[0] + ry * u[1]) / length
    s = rx * n[0] + ry * n[1]
    tc = np.clip(t, 0, 1)
    prof = 0.5 * w * np.maximum(np.sin(np.pi * tc), 0) ** shape * (1 - taper * tc) if shape > 0 else np.full_like(tc, 0.5 * w)
    a = np.clip(prof - np.abs(s) + 0.5, 0, 1) * np.clip(np.minimum(t * length, (1 - t) * length) + 0.5, 0, 1) * alpha
    col = np.asarray(c0)[None, None, :] * (1 - tc[..., None]) + np.asarray(c1)[None, None, :] * tc[..., None]
    shade = (1 - fold * np.sign(s)) * (1 + rib * np.exp(-((s / 0.9) ** 2)))
    edge = 1 - 0.12 * np.clip(1 - (prof - np.abs(s)) / 2.0, 0, 1)
    col = np.clip(col * (shade * edge)[..., None], 0, 1)
    reg = img[y0:y1, x0:x1]
    reg[..., :3] = reg[..., :3] * (1 - a[..., None]) + col * a[..., None]
    reg[..., 3] = reg[..., 3] + a * (1 - reg[..., 3])


def stamp_disc(img, c, r, c_in, c_out, hi=0.25):
    hh, ww = img.shape[:2]
    x0, x1 = int(max(0, c[0] - r - 2)), int(min(ww, c[0] + r + 2))
    y0, y1 = int(max(0, c[1] - r - 2)), int(min(hh, c[1] + r + 2))
    if x1 <= x0 or y1 <= y0:
        return
    ys, xs = np.mgrid[y0:y1, x0:x1].astype(np.float32) + 0.5
    dx, dy = (xs - c[0]) / r, (ys - c[1]) / r
    d = np.sqrt(dx * dx + dy * dy)
    a = np.clip((1 - d) * r + 0.5, 0, 1)
    k = np.clip(d, 0, 1)[..., None]
    col = np.asarray(c_in) * (1 - k) + np.asarray(c_out) * k
    spec = np.exp(-(((dx + 0.35) ** 2 + (dy - 0.4) ** 2) / 0.05))[..., None] * hi
    col = np.clip(col + spec, 0, 1)
    reg = img[y0:y1, x0:x1]
    reg[..., :3] = reg[..., :3] * (1 - a[..., None]) + col * a[..., None]
    reg[..., 3] = reg[..., 3] + a * (1 - reg[..., 3])


def stamp_wrapped(img, fn, *args, **kw):
    """Call a stamp at every torus offset (tileable painting)."""
    n = img.shape[0]
    for oy in (-n, 0, n):
        for ox in (-n, 0, n):
            moved = [np.asarray(a, np.float32) + (ox, oy) if isinstance(a, (tuple, list, np.ndarray)) and len(a) == 2 else a for a in args]
            fn(img, *moved, **kw)


def polyline(img, pts, w0, w1, c0, c1):
    for i in range(len(pts) - 1):
        t0, t1 = i / (len(pts) - 1), (i + 1) / (len(pts) - 1)
        w = w0 + (w1 - w0) * (t0 + t1) / 2
        col = np.asarray(c0) * (1 - t0) + np.asarray(c1) * t0
        stamp_leaf(img, pts[i], pts[i + 1], w, col, col, shape=0, rib=0, fold=0)


def dilate_colour(px, iters=24):
    """Push opaque colours into transparent texels so filtering never shows a dark or white fringe."""
    rgb = px[..., :3].copy()
    filled = px[..., 3] > 0.02
    if not filled.any():
        return px
    for _ in range(iters):
        acc = np.zeros_like(rgb)
        cnt = np.zeros(filled.shape, np.float32)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            f = np.roll(filled, (dy, dx), (0, 1))
            acc += np.roll(rgb * filled[..., None], (dy, dx), (0, 1))
            cnt += f
        new = (~filled) & (cnt > 0)
        rgb[new] = acc[new] / cnt[new][:, None]
        filled |= new
        if filled.all():
            break
    mean = px[..., :3][px[..., 3] > 0.02].mean(0)
    rgb[~filled] = mean
    out = px.copy()
    out[..., :3] = rgb
    return out


def jitter(rng, c, amount):
    return np.clip(np.asarray(c) * (1 + rng.uniform(-amount, amount)) + rng.uniform(-amount, amount, 3) * 0.15, 0, 1)


# ------------------------------------------------------------------ the plant textures

def paint_olive_spray(n, seed):
    """Olive twig: narrow grey-green lanceolate leaves in opposite pairs, a few flipped silver."""
    rng = np.random.default_rng(seed)
    img = np.zeros((n, n, 4), np.float32)
    top0, top1 = srgb("#46523a"), srgb("#5d6948")
    sil0, sil1 = srgb("#8a917d"), srgb("#a3a895")
    twig = srgb("#6a604f")

    def branch(p, ang, length, depth):
        pts = [np.array(p, np.float32)]
        a = ang
        steps = 8
        for _ in range(steps):
            a += rng.uniform(-0.09, 0.09)
            pts.append(pts[-1] + length / steps * np.array([math.cos(a), math.sin(a)], np.float32))
        polyline(img, pts, 5.0 if depth == 0 else 3.2, 1.6, twig, twig * 0.9)
        k = 1
        while k < len(pts):
            q = pts[k]
            d = pts[k] - pts[k - 1]
            base = math.atan2(d[1], d[0])
            for side in (-1, 1):
                la = base + side * rng.uniform(0.45, 0.8)
                ll = rng.uniform(62, 88) * (0.75 + 0.25 * (1 - k / len(pts)))
                tip = q + ll * np.array([math.cos(la), math.sin(la)], np.float32)
                flip = rng.random() < 0.2
                c0, c1 = (sil0, sil1) if flip else (top0, top1)
                c0, c1 = jitter(rng, c0, 0.08), jitter(rng, c1, 0.08)
                stamp_leaf(img, q, tip, rng.uniform(10.5, 13.5), c0, c1, shape=0.7, rib=0.22 if not flip else 0.1, fold=0.08, taper=0.15)
            k += 1 if depth else 1
        # Terminal leaves.
        tipd = pts[-1] - pts[-2]
        ta = math.atan2(tipd[1], tipd[0])
        for off in (-0.25, 0.25):
            tip = pts[-1] + 70 * np.array([math.cos(ta + off), math.sin(ta + off)], np.float32)
            stamp_leaf(img, pts[-1], tip, 11, jitter(rng, top0, 0.06), jitter(rng, top1, 0.06), shape=0.7, taper=0.15)
        return pts

    main = branch((n * 0.5, 6), math.pi / 2 + rng.uniform(-0.12, 0.12), n * 0.78, 0)
    for k in (2, 4):
        q = main[k]
        branch(q, math.pi / 2 + (0.85 if k == 2 else -0.8) + rng.uniform(-0.1, 0.1), n * 0.42, 1)
    return dilate_colour(img)


def paint_citrus(n, seed):
    """Two orange-tree sprays: broad glossy dark leaves and three oranges."""
    rng = np.random.default_rng(seed)
    img = np.zeros((n, n, 4), np.float32)
    l0, l1 = srgb("#2c4520"), srgb("#4a6a2c")
    twig = srgb("#5d5340")
    for cx, ang in ((n * 0.36, math.pi / 2 + 0.25), (n * 0.66, math.pi / 2 - 0.3)):
        pts = [np.array((cx, 8), np.float32)]
        a = ang
        for _ in range(6):
            a += rng.uniform(-0.12, 0.12)
            pts.append(pts[-1] + n * 0.13 * np.array([math.cos(a), math.sin(a)], np.float32))
        polyline(img, pts, 4.5, 2.0, twig, twig)
        for k in range(1, len(pts)):
            q = pts[k]
            d = pts[k] - pts[k - 1]
            base = math.atan2(d[1], d[0])
            for side in (-1, 1):
                la = base + side * rng.uniform(0.5, 1.0)
                ll = rng.uniform(70, 96)
                tip = q + ll * np.array([math.cos(la), math.sin(la)], np.float32)
                stamp_leaf(img, q, tip, rng.uniform(32, 40), jitter(rng, l0, 0.1), jitter(rng, l1, 0.1), shape=0.55, rib=0.3, fold=0.14)
        tip = pts[-1] + 80 * np.array([math.cos(a), math.sin(a)], np.float32)
        stamp_leaf(img, pts[-1], tip, 36, l0, l1, shape=0.55, rib=0.3, fold=0.14)
    for c, r in (((n * 0.3, n * 0.46), 25), ((n * 0.7, n * 0.6), 23), ((n * 0.52, n * 0.3), 21)):
        stamp_disc(img, c, r, srgb("#f2a43a"), srgb("#c46a14"), hi=0.22)
    # A couple of leaves in front of the fruit.
    for _ in range(4):
        q = rng.uniform(n * 0.2, n * 0.8, 2)
        la = rng.uniform(0, 2 * math.pi)
        stamp_leaf(img, q, q + 80 * np.array([math.cos(la), math.sin(la)]), 34, l0, l1, shape=0.55, rib=0.3, fold=0.14)
    return dilate_colour(img)


def paint_hedge_tile(n, seed):
    """Clipped evergreen hedge (privet/box), tileable and opaque; mean matches the palette hedge."""
    rng = np.random.default_rng(seed)
    img = np.zeros((n, n, 4), np.float32)
    img[..., :3] = srgb("#1f2a13")
    img[..., 3] = 1
    base0, base1 = srgb("#3f5222"), srgb("#6c8038")
    for _ in range(int(n * n / 110)):
        q = rng.uniform(0, n, 2)
        la = rng.uniform(0, 2 * math.pi)
        ll = rng.uniform(17, 27) * n / 512
        tip = q + ll * np.array([math.cos(la), math.sin(la)])
        lit = rng.uniform(0.75, 1.2)
        stamp_wrapped(img, stamp_leaf, q, tip, rng.uniform(8, 12) * n / 512, base0 * lit, base1 * lit, shape=0.6, rib=0.15, fold=0.15)
    img[..., 3] = 1
    target = srgb(HEDGE_TARGET)
    for _ in range(4):
        img[..., :3] = np.clip(img[..., :3] * (target / img[..., :3].reshape(-1, 3).mean(0)), 0, 1)
    return img


def paint_fringe(w, h, seed):
    """Sprigs that break the clipped hedge's top edge."""
    rng = np.random.default_rng(seed)
    img = np.zeros((h, w, 4), np.float32)
    base0, base1 = srgb("#3f5222"), srgb("#6c8038")
    twig = srgb("#4d4a33")
    for i in range(14):
        x = (i + 0.5) / 14 * w + rng.uniform(-10, 10)
        a = math.pi / 2 + rng.uniform(-0.45, 0.45)
        length = rng.uniform(0.55, 0.9) * h
        p0 = np.array((x, 0), np.float32)
        p1 = p0 + length * np.array([math.cos(a), math.sin(a)], np.float32)
        polyline(img, [p0, p1], 2.4, 1.2, twig, twig)
        for k in range(7):
            t = 0.25 + k / 7 * 0.75
            q = p0 + (p1 - p0) * t
            for side in (-1, 1):
                la = a + side * rng.uniform(0.5, 1.0)
                tip = q + rng.uniform(16, 24) * np.array([math.cos(la), math.sin(la)])
                lit = rng.uniform(0.8, 1.2)
                stamp_leaf(img, q, tip, rng.uniform(8, 11), base0 * lit, base1 * lit, shape=0.6)
    target = srgb(HEDGE_TARGET)
    m = img[..., 3] > 0.5
    img[..., :3] = np.clip(img[..., :3] * (target / img[..., :3][m].mean(0)), 0, 1)
    return dilate_colour(img)


PETIOLE = 0.08  # share of a frond's length that is bare stalk (spines only)


def paint_frond(w, h, seed, dry=False):
    """Date-palm frond seen from above: rachis along x (base left), stiff leaflets in pairs, spines at the base.

    Built to survive distance: the rachis is thick at the base and tapers to the tip, the stalk
    carries sturdy spines and the tip ends in a leaflet pair, so when mipmaps thin the alpha the
    frond still reads as one piece attached to the crown."""
    rng = np.random.default_rng(seed)
    img = np.zeros((h, w, 4), np.float32)
    if dry:
        l0, l1, rach = srgb("#9a7a4c"), srgb("#b89a68"), srgb("#c4ab7d")
    else:
        l0, l1, rach = srgb("#566a40"), srgb("#71845a"), srgb("#a99c6c")
    cy = h / 2
    x_start, x_end = 4, w - 6
    petiole = x_start + PETIOLE * (x_end - x_start)
    # Spines on the stalk, growing into leaflets.
    x = x_start + 14
    while x < petiole + 10:
        k = (x - x_start) / max(petiole - x_start, 1)
        for side in (-1, 1):
            a = side * rng.uniform(0.55, 0.8)
            ln = 24 + 26 * k
            stamp_leaf(img, (x, cy), (x + ln * math.cos(a), cy + ln * math.sin(a)), 5.0, rach * 0.85, rach * 0.72, shape=0.25)
        x += rng.uniform(9, 12)
    # Leaflets, from the end of the stalk to the tip; length follows the frond envelope.
    x = petiole
    i = 0
    while x < x_end - 4:
        t = (x - x_start) / (x_end - x_start)
        env = frond_envelope(t)
        ll = env * (h / 2 - 5) / max(math.cos(0.62), 0.5)
        for side in (-1, 1):
            if dry and rng.random() < 0.2:
                continue
            a = side * (0.62 + rng.uniform(-0.08, 0.08))
            dx, dy = math.cos(a) * ll * 0.85, math.sin(a) * ll
            c0, c1 = jitter(rng, l0, 0.07), jitter(rng, l1, 0.07)
            stamp_leaf(img, (x, cy), (x + dx, cy + dy * min(1.0, (h / 2 - 4) / max(abs(dy), 1))), rng.uniform(8.5, 11.0), c0, c1, shape=0.4, rib=0.25, fold=0.12, taper=0.25)
        x += 11.0 - 3 * t
        i += 1
    # Terminal pair: the frond ends in leaflets, not a hairline.
    for side in (-1, 1):
        a = side * 0.32
        stamp_leaf(img, (x_end - 60, cy), (x_end, cy + 22 * side * math.sin(a) / 0.31), 10.0, l0, l1, shape=0.4, rib=0.25, fold=0.12, taper=0.2)
    # Rachis: thick at the base, tapering to the tip.
    n = 24
    pts = [(x_start + (x_end - x_start) * k / n, cy) for k in range(n + 1)]
    polyline(img, pts, 24, 7, rach, rach * 0.92)
    return dilate_colour(img)


def frond_envelope(t):
    """Half-width of a frond (0..1) along its length t (0 = base, 1 = tip). Never narrower than
    0.22 past the stalk, so the tip keeps enough leaf to hold up at distance."""
    if t < PETIOLE:
        return 0.24
    k = (t - PETIOLE) / (1 - PETIOLE)
    return max(0.22, 0.2 + 0.8 * math.sin(math.pi * min(1.0, k * 1.05 + 0.08)) ** 0.8 * (1 - 0.45 * k))


def paint_dates(n, seed):
    rng = np.random.default_rng(seed)
    img = np.zeros((n, n, 4), np.float32)
    stalk = srgb("#d1a248")
    for i in range(16):
        x0 = n * 0.5 + rng.uniform(-14, 14)
        a = -math.pi / 2 + rng.uniform(-0.55, 0.55)
        p0 = np.array((x0, n - 10), np.float32)
        p1 = p0 + n * rng.uniform(0.6, 0.85) * np.array([math.cos(a), math.sin(a)], np.float32)
        polyline(img, [p0, p1], 3.0, 2.0, stalk, stalk * 0.9)
        for k in range(10):
            t = 0.3 + k / 10 * 0.7
            q = p0 + (p1 - p0) * t + rng.uniform(-6, 6, 2)
            ripe = rng.random()
            c = srgb("#d18a2e") if ripe < 0.45 else srgb("#a8501d") if ripe < 0.85 else srgb("#5e2614")
            stamp_disc(img, q, rng.uniform(6.5, 8.5), c * 1.1, c * 0.7, hi=0.12)
    return dilate_colour(img)


def paint_grass(n, seed, dry):
    rng = np.random.default_rng(seed)
    img = np.zeros((n, n, 4), np.float32)
    c0, c1 = (srgb("#8c7448"), srgb("#d4bf8c")) if dry else (srgb("#3f5a24"), srgb("#86a04c"))
    for _ in range(70):
        x = rng.normal(n / 2, n * 0.16)
        h = rng.uniform(0.45, 0.95) * n
        lean = rng.uniform(-0.5, 0.5) + (x - n / 2) / n
        pts = []
        for k in range(7):
            t = k / 6
            pts.append(np.array((x + lean * h * 0.45 * t * t, 4 + h * t), np.float32))
        lit = rng.uniform(0.8, 1.15)
        for k in range(6):
            t = k / 6
            w = 7.5 * (1 - t) + 1.2
            col0 = (c0 * (1 - t) + c1 * t) * lit
            col1 = (c0 * (1 - t - 1 / 6) + c1 * (t + 1 / 6)) * lit
            stamp_leaf(img, pts[k], pts[k + 1], w, col0, col1, shape=0, rib=0, fold=0)
        if dry and rng.random() < 0.3:  # seed heads
            stamp_leaf(img, pts[-1], pts[-1] + (rng.uniform(-8, 8), 30), 7, c1 * 1.05, c1, shape=0.6)
    return dilate_colour(img)


def paint_bark(n, seed):
    """Olive bark: grey, vertically fissured, with warm brown in the cracks; tileable."""
    fis = periodic_noise(n, beta=2.2, seed=seed, aniso=(1.0, 5.0))
    fine = periodic_noise(n, beta=1.3, seed=seed + 1)
    big = periodic_noise(n, beta=3.0, seed=seed + 2)
    crack = np.clip((-fis - 0.35) * 1.6, 0, 1)
    base = srgb("#736c5e")[None, None, :] * (1 + 0.1 * big[..., None] + 0.06 * fine[..., None])
    warm = srgb("#5d4c3a")[None, None, :]
    col = base * (1 - crack[..., None]) + warm * crack[..., None] * 0.75
    col *= (1 - 0.35 * np.clip(-fis, 0, 1) ** 2)[..., None]
    out = np.ones((n, n, 4), np.float32)
    out[..., :3] = np.clip(col, 0, 1)
    return out


def paint_palm_trunk(n, seed):
    """Date-palm trunk: staggered rows of cut leaf bases with fibre between; tileable (6 across, 4 rows)."""
    rng = np.random.default_rng(seed)
    out = np.ones((n, n, 4), np.float32)
    fibre = periodic_noise(n, beta=1.2, seed=seed, aniso=(0.3, 1.0))
    out[..., :3] = np.clip(srgb("#4a3a2a")[None, None, :] * (1 + 0.18 * fibre[..., None]), 0, 1)
    cols, rows = 6, 4
    cw, rh = n / cols, n / rows
    ys, xs = np.mgrid[0:n, 0:n].astype(np.float32) + 0.5
    for r in range(rows):
        for c in range(cols):
            cx = (c + 0.5 + (0.5 if r % 2 else 0)) * cw + rng.uniform(-4, 4)
            cy = (r + 0.5) * rh + rng.uniform(-3, 3)
            for oy in (-n, 0, n):
                for ox in (-n, 0, n):
                    dx = (xs - cx - ox) / (cw * 0.56)
                    dy = (ys - cy - oy) / (rh * 0.5)
                    # Diamond-ish boot: |x|^1.4 + |y|^1.4 < 1, cut flat on top.
                    d = np.abs(dx) ** 1.4 + np.abs(dy) ** 1.4
                    m = np.clip((1 - d) * 12, 0, 1) * (dy < 0.55)
                    if not m.any():
                        continue
                    shade = 0.82 + 0.3 * (dy * 0.5 + 0.5) - 0.12 * np.abs(dx)
                    tint = srgb("#9a8360") * rng.uniform(0.9, 1.08)
                    col = tint[None, None, :] * shade[..., None] * (1 + 0.08 * fibre[..., None])
                    top_edge = np.clip(1 - np.abs(dy - 0.5) * 9, 0, 1) * m
                    col = col * (1 - 0.45 * top_edge[..., None])
                    out[..., :3] = out[..., :3] * (1 - m[..., None]) + np.clip(col, 0, 1) * m[..., None]
    return out


def place_region(atlas, name, px):
    """Write pixels into a region; tiles get wrap padding, cards are written as they are."""
    x, y, w, h = REGIONS[name]
    if name in TILES:
        p = TILE_PAD
        inner = resize_to(px, w - 2 * p, h - 2 * p)
        atlas[y : y + h, x : x + w] = np.pad(inner, ((p, p), (p, p), (0, 0)), mode="wrap")
    else:
        atlas[y : y + h, x : x + w] = resize_to(px, w, h)


def resize_to(px, w, h):
    if px.shape[0] == h and px.shape[1] == w:
        return px
    ys = np.clip(((np.arange(h) + 0.5) * px.shape[0] / h).astype(int), 0, px.shape[0] - 1)
    xs = np.clip(((np.arange(w) + 0.5) * px.shape[1] / w).astype(int), 0, px.shape[1] - 1)
    return px[ys][:, xs]


def paint_atlas():
    atlas = np.zeros((ATLAS, ATLAS, 4), np.float32)
    atlas[..., :3] = srgb("#5e6a45")  # neutral foliage green under every transparent texel
    place_region(atlas, "olive_a", paint_olive_spray(512, 11))
    place_region(atlas, "olive_b", paint_olive_spray(512, 12))
    place_region(atlas, "citrus", paint_citrus(512, 13))
    place_region(atlas, "hedge", paint_hedge_tile(512 - 2 * TILE_PAD, 14))
    place_region(atlas, "frond", paint_frond(1024, 256, 15))
    place_region(atlas, "frond_dry", paint_frond(1024, 256, 16, dry=True))
    place_region(atlas, "bark", paint_bark(512 - 2 * TILE_PAD, 17))
    place_region(atlas, "palm_trunk", paint_palm_trunk(512 - 2 * TILE_PAD, 18))
    place_region(atlas, "fringe", paint_fringe(512, 256, 19))
    place_region(atlas, "dates", paint_dates(256, 20))
    place_region(atlas, "grass_dry", paint_grass(512, 21, True))
    place_region(atlas, "grass_green", paint_grass(512, 22, False))
    return atlas


def region_mean(atlas, name):
    x, y, w, h = REGIONS[name]
    px = atlas[y : y + h, x : x + w].reshape(-1, 4)
    m = px[:, 3] > 0.5
    return hexof(px[m, :3].mean(0)) if m.any() else None


# ------------------------------------------------------------------ mesh building

class MeshBuilder:
    """Vertices with a wind vector (and optional custom normal); faces with per-corner UVs and a material."""

    def __init__(self):
        self.co, self.wind, self.nrm = [], [], []
        self.faces, self.uvs, self.mats = [], [], []

    def v(self, co, wind=(0, 0, 0, 0), nrm=None):
        self.co.append(tuple(co))
        self.wind.append(tuple(float(min(1.0, max(0.0, w))) for w in wind))
        self.nrm.append(None if nrm is None else tuple(Vector(nrm).normalized()))
        return len(self.co) - 1

    def f(self, idx, uvs, mat):
        self.faces.append(tuple(idx))
        self.uvs.append(tuple(uvs))
        self.mats.append(mat)

    def tris(self):
        return sum(len(f) - 2 for f in self.faces)

    def to_object(self, name, materials):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.co, [], self.faces)
        me.update()
        uv = me.uv_layers.new(name="UVMap")
        flat = np.array([c for face in self.uvs for uvc in face for c in uvc], np.float32)
        uv.data.foreach_set("uv", flat)
        attr = me.attributes.new("_WIND", "FLOAT_COLOR", "POINT")
        attr.data.foreach_set("color", np.array(self.wind, np.float32).ravel())
        names = sorted(set(self.mats), key=lambda m: list(materials).index(m))
        for m in names:
            me.materials.append(materials[m])
        me.polygons.foreach_set("material_index", np.array([names.index(m) for m in self.mats], np.int32))
        me.polygons.foreach_set("use_smooth", np.ones(len(self.faces), bool))
        me.update()
        if any(n is not None for n in self.nrm):
            auto = [tuple(v.vector) for v in me.vertex_normals]
            me.normals_split_custom_set_from_vertices([n if n is not None else auto[i] for i, n in enumerate(self.nrm)])
        obj = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(obj)
        obj["vegetation"] = True
        return obj


def frame_from(t):
    """Any unit vector perpendicular to t."""
    a = Vector((1, 0, 0)) if abs(t.x) < 0.9 else Vector((0, 1, 0))
    n = t.cross(a).normalized()
    return n, t.cross(n).normalized()


def tube(mb, pts, radii, seg, region, mat, wind_fn, tile_len, u_rep=1, gnarl=0.0, twist=0.0, seed=0.0, tip=True):
    """Bark tube along a polyline with parallel-transport rings; rings are added at every
    texture-tile boundary so each face maps inside one atlas tile (seamless trim sheet)."""
    assert seg % u_rep == 0
    s = [0.0]
    for i in range(1, len(pts)):
        s.append(s[-1] + (pts[i] - pts[i - 1]).length)
    total = s[-1]
    stations = sorted(set([round(x, 5) for x in s] + [round(k * tile_len, 5) for k in range(1, int(total / tile_len) + 1)]))
    stations = [x for x in stations if x <= total + 1e-6]
    P, R = [], []
    for st in stations:
        i = min(max(np.searchsorted(s, st) - 1, 0), len(pts) - 2)
        f = 0 if s[i + 1] == s[i] else (st - s[i]) / (s[i + 1] - s[i])
        P.append(pts[i].lerp(pts[i + 1], f))
        R.append(radii[i] + (radii[i + 1] - radii[i]) * f)
    T = []
    for i in range(len(P)):
        a = P[max(i - 1, 0)]
        b = P[min(i + 1, len(P) - 1)]
        T.append((b - a).normalized())
    n, _ = frame_from(T[0])
    rings = []
    per = seg // u_rep
    for i, (p, r, t) in enumerate(zip(P, R, T)):
        if i:
            n = (n - t * n.dot(t)).normalized()
        b = t.cross(n).normalized()
        ring = []
        for j in range(seg):
            th = 2 * math.pi * j / seg + twist * stations[i]
            d = n * math.cos(th) + b * math.sin(th)
            k = 1.0
            if gnarl:
                k += gnarl * noise.noise(Vector((math.cos(th) * 1.4, math.sin(th) * 1.4, stations[i] * 1.6 + seed)))
            ring.append(mb.v(p + d * r * k, wind_fn(stations[i] / max(total, 1e-6), p)))
        rings.append(ring)
    for i in range(len(rings) - 1):
        va, vb = stations[i] / tile_len, stations[i + 1] / tile_len
        base = math.floor(va + 1e-6)
        va, vb = va - base, min(vb - base, 1.0)
        for j in range(seg):
            j2 = (j + 1) % seg
            ua = (j % per) / per
            ub = ua + 1 / per
            mb.f(
                (rings[i][j], rings[i][j2], rings[i + 1][j2], rings[i + 1][j]),
                (map_uv(region, ua, va), map_uv(region, ub, va), map_uv(region, ub, vb), map_uv(region, ua, vb)),
                mat,
            )
    if tip:
        end = P[-1] + T[-1] * R[-1] * 1.5
        e = mb.v(end, wind_fn(1.0, end))
        vv = (stations[-1] / tile_len) % 1.0
        for j in range(seg):
            j2 = (j + 1) % seg
            ua = (j % per) / per
            mb.f((rings[-1][j], rings[-1][j2], e), (map_uv(region, ua, vv * 0.9), map_uv(region, ua + 1 / per, vv * 0.9), map_uv(region, ua + 0.5 / per, min(vv * 0.9 + 0.05, 1))), mat)


def leaf_card(mb, base, direction, side, width, length, region, mat, wind_xy, phase, normal_fn, bend=0.12, segs=2, flip=False, height=1.0):
    """A bent card: stem at `base`, running along `direction`, `side` across. UV v runs stem->tip."""
    direction = direction.normalized()
    side = (side - direction * side.dot(direction)).normalized()
    nrm = side.cross(direction)
    rows = []
    for k in range(segs + 1):
        t = k / segs
        c = base + direction * length * t + nrm * (bend * length * t * t)
        row = []
        for sgn in (-1, 1):
            p = c + side * (width / 2) * sgn
            w = (wind_xy[0](p) if callable(wind_xy[0]) else wind_xy[0], wind_xy[1], t, phase)
            row.append(mb.v(p, w, normal_fn(p)))
        rows.append(row)
    for k in range(segs):
        t0, t1 = k / segs, (k + 1) / segs
        u0, u1 = (1.0, 0.0) if flip else (0.0, 1.0)
        mb.f(
            (rows[k][0], rows[k][1], rows[k + 1][1], rows[k + 1][0]),
            (map_uv(region, u0, t0), map_uv(region, u1, t0), map_uv(region, u1, t1), map_uv(region, u0, t1)),
            mat,
        )


def random_unit(rng):
    v = Vector(rng.normal(size=3))
    return v.normalized() if v.length > 1e-6 else Vector((0, 0, 1))


def bent_path(p0, d0, length, n, pull, rng, wobble):
    pts = [p0.copy()]
    d = d0.normalized()
    for _ in range(n):
        d = (d + pull * (1.0 / n) + random_unit(rng) * wobble).normalized()
        pts.append(pts[-1] + d * (length / n))
    return pts


# ------------------------------------------------------------------ trees

OLIVE = {
    "olive-a": dict(seed=101, height=4.6, crown_r=2.35, crown_z=3.05, crown_h=1.45, trunk_h=1.15, trunk_r=0.2, limbs=4, limb_len=(2.0, 2.5), limb_elev=(0.75, 0.95), gnarl=0.2, region="olive_a"),
    "olive-b": dict(seed=202, height=4.3, crown_r=2.85, crown_z=2.75, crown_h=1.35, trunk_h=0.95, trunk_r=0.3, limbs=5, limb_len=(2.1, 2.8), limb_elev=(0.5, 0.75), gnarl=0.32, region="olive_b"),
}


def olive_skeleton(cfg):
    """Branches as (points, radii, phase, depth) plus leaf cluster anchors, from one seed."""
    rng = np.random.default_rng(cfg["seed"])
    branches = []
    lean = Vector((rng.uniform(-0.12, 0.12), rng.uniform(-0.12, 0.12), 1)).normalized()
    trunk = bent_path(Vector((0, 0, -0.35)), lean, cfg["trunk_h"] + 0.35, 6, Vector((0, 0, 0)), rng, 0.12)
    tr = cfg["trunk_r"]
    trunk_r = [tr * (1.0 + 0.9 * max(0, 1 - (p.z + 0.35) / 0.55) ** 2) for p in trunk]
    branches.append((trunk, trunk_r, 0.0, 0))
    top = trunk[-1]
    clusters = []
    n = cfg["limbs"]
    az0 = rng.uniform(0, 2 * math.pi)
    for i in range(n):
        az = az0 + 2 * math.pi * i / n + rng.uniform(-0.35, 0.35)
        elev = rng.uniform(*cfg["limb_elev"])
        d = Vector((math.cos(az) * math.cos(elev), math.sin(az) * math.cos(elev), math.sin(elev)))
        length = rng.uniform(*cfg["limb_len"])
        start = top + Vector((math.cos(az), math.sin(az), 0)) * tr * 0.4 - Vector((0, 0, 0.12))
        limb = bent_path(start, d, length, 7, Vector((0, 0, 0.9)), rng, 0.1)
        r0 = tr * rng.uniform(0.5, 0.62)
        limb_r = [r0 * (1 - 0.72 * k / (len(limb) - 1)) for k in range(len(limb))]
        phase = rng.random()
        branches.append((limb, limb_r, phase, 1))
        clusters.append((limb[-1] + d * 0.25, phase, 0.75))
        clusters.append((limb[-1] + Vector((0, 0, 0.3)), phase, 0.8))
        for _k in range(rng.integers(3, 5)):
            t = rng.uniform(0.35, 0.9)
            kk = int(t * (len(limb) - 1))
            p = limb[kk]
            dd = (d + random_unit(rng) * 0.75 + Vector((0, 0, 0.35))).normalized()
            sub = bent_path(p, dd, rng.uniform(0.8, 1.35), 4, Vector((0, 0, 0.5)), rng, 0.15)
            sr = limb_r[kk] * 0.45
            sp = rng.random()
            branches.append((sub, [sr * (1 - 0.75 * q / (len(sub) - 1)) for q in range(len(sub))], sp, 2))
            for q in (2, 4):
                clusters.append((sub[q], sp, 0.6 + 0.4 * q / 4))
    # Fill the crown shell so it reads full from every side.
    c = Vector((0, 0, cfg["crown_z"]))
    for _ in range(84):
        d = random_unit(rng)
        d.z = abs(d.z) * 0.9 - 0.15
        d.normalize()
        rr = rng.uniform(0.5, 1.0)
        p = c + Vector((d.x * cfg["crown_r"], d.y * cfg["crown_r"], d.z * cfg["crown_h"])) * rr
        clusters.append((p, rng.random(), 0.85))
    return branches, clusters


def crown_normal(center, radii):
    def fn(p):
        q = p - center
        v = Vector((q.x / radii[0], q.y / radii[1], q.z / radii[2] + 0.35))
        return v.normalized() if v.length > 1e-6 else UP

    return fn


def build_olive(name, cfg, lod):
    rng = np.random.default_rng(cfg["seed"] + 7 * lod + 1)
    branches, clusters = olive_skeleton(cfg)
    mb = MeshBuilder()
    H = cfg["height"]

    def sway(z):
        return min(1.0, max(0.0, z / H)) ** 1.5

    seg = {0: (12, 8, 5), 1: (7, 5, 0), 2: (5, 4, 0)}[lod]
    for pts, radii, phase, depth in branches:
        s = seg[depth]
        if s == 0:
            continue
        if lod == 2 and depth == 1:
            keep_i = list(range(0, len(pts), 2)) + ([len(pts) - 1] if (len(pts) - 1) % 2 else [])
            pts, radii = [pts[k] for k in keep_i], [radii[k] for k in keep_i]
        u_rep = 2 if depth == 0 and s % 2 == 0 else 1
        branch_w = {0: 0.0, 1: 0.35, 2: 0.65}[depth]
        tube(
            mb, pts, radii, s, "bark", "veg-opaque",
            lambda t, p, bw=branch_w, ph=phase, d=depth: (sway(p.z), bw + (0.3 * t if d else 0.0), 0.0, ph),
            tile_len=0.9 if depth == 0 else 0.6, u_rep=u_rep, gnarl=cfg["gnarl"] if depth == 0 else cfg["gnarl"] * 0.4,
            twist=0.5 if depth == 0 else 0.0, seed=cfg["seed"] * 0.37 + depth, tip=depth > 0,
        )
    center = Vector((0, 0, cfg["crown_z"]))
    nfn = crown_normal(center, (cfg["crown_r"], cfg["crown_r"], cfg["crown_h"] * 1.2))
    if lod == 0:
        cards_per, size, keep = 3, (1.0, 1.3), clusters
    elif lod == 1:
        cards_per, size, keep = 2, (1.45, 1.75), clusters[::2]
    else:
        cards_per, size, keep = 1, (2.2, 2.6), clusters[::2]
    for p, phase, bw in keep:
        out = (p - center)
        out = Vector((out.x, out.y, out.z * 0.6 + 0.4)).normalized()
        for _k in range(cards_per):
            d = (out + random_unit(rng) * 0.55).normalized()
            side = random_unit(rng)
            s = rng.uniform(*size)
            region = cfg["region"] if rng.random() < 0.6 else ("olive_b" if cfg["region"] == "olive_a" else "olive_a")
            leaf_card(mb, p - d * s * 0.25, d, side, s, s, region, "veg-olive", (lambda q: sway(q.z), bw), phase, nfn, bend=0.1, segs=2 if lod == 0 else 1, flip=rng.random() < 0.5)
    return mb.to_object(f"{name}_LOD{lod}", MATERIALS), mb.tris()


PALM = dict(seed=303, height=10.5, fronds=38, dry=10, frond_len=4.6, frond_w=1.15)


def palm_trunk_path(cfg):
    rng = np.random.default_rng(cfg["seed"])
    H = cfg["height"]
    bend = Vector((rng.uniform(0.35, 0.6), 0, 0))
    pts = []
    for k in range(22):
        t = k / 21
        pts.append(Vector((0, 0, -0.3 + (H + 0.3) * t)) + bend * t * t + Vector((0.04 * math.sin(t * 7.0), 0.03 * math.cos(t * 5.0), 0)))
    return pts


def build_palm(cfg, lod):
    rng = np.random.default_rng(cfg["seed"] + 11 * lod + 3)
    mb = MeshBuilder()
    H = cfg["height"]
    pts = palm_trunk_path(cfg)
    radii = []
    for p in pts:
        t = max(0.0, p.z) / H
        r = 0.23 + 0.03 * math.sin(t * 9.0) + 0.17 * max(0.0, 1 - p.z / 0.7) ** 2 - 0.02 * t
        radii.append(r)
    trunk_sway = lambda t, p: ((max(0.0, p.z) / H) ** 2 * 0.45, 0.0, 0.0, 0.0)  # noqa: E731
    seg = {0: 10, 1: 6, 2: 5}[lod]
    use = pts if lod == 0 else pts[::3] + [pts[-1]]
    use_r = radii if lod == 0 else radii[::3] + [radii[-1]]
    tube(mb, use, use_r, seg, "palm_trunk", "veg-opaque", trunk_sway, tile_len=1.15, u_rep=2 if seg % 2 == 0 else 1, gnarl=0.05 if lod == 0 else 0.0, seed=3.3, tip=False)
    top = pts[-1]
    # Crown shaft: the bulb of leaf bases where the fronds start.
    shaft = [top + Vector((0, 0, z)) for z in (-0.5, -0.1, 0.35, 0.7)]
    tube(mb, shaft, [0.27, 0.42, 0.38, 0.12], seg, "palm_trunk", "veg-opaque", lambda t, p: (0.45, 0.0, 0.0, 0.0), tile_len=1.15, u_rep=2 if seg % 2 == 0 else 1, seed=1.7, tip=True)
    crown_c = top + Vector((0, 0, 0.6))
    n_green = {0: cfg["fronds"], 1: 18, 2: 14}[lod]
    n_dry = {0: cfg["dry"], 1: 5, 2: 0}[lod]
    stations = {0: 8, 1: 5, 2: 3}[lod]
    across = {0: 5, 1: 3, 2: 2}[lod]
    golden = math.radians(137.508)
    total = n_green + n_dry
    order = list(range(total))
    for i in order:
        dry = i >= n_green
        k = i / max(n_green - 1, 1) if not dry else 1.15 + (i - n_green) * 0.05
        az = i * golden + rng.uniform(-0.08, 0.08)
        elev = math.radians(72 - 95 * min(k, 1.0)) if not dry else math.radians(-62 + rng.uniform(-10, 10))
        length = cfg["frond_len"] * (0.78 + 0.22 * min(k * 1.6, 1.0)) * rng.uniform(0.94, 1.06)
        if lod == 1:
            length *= 1.04
        droop = (0.12 + 0.55 * min(k, 1.0)) if not dry else 0.05
        d0 = Vector((math.cos(az) * math.cos(elev), math.sin(az) * math.cos(elev), math.sin(elev)))
        p0 = crown_c + Vector((math.cos(az), math.sin(az), 0)) * 0.22 - Vector((0, 0, 0.25 * min(k, 1.2)))
        phase = rng.random()
        region = "frond_dry" if dry else "frond"
        width = cfg["frond_w"] * (0.85 if dry else 1.0) * (1.12 if lod == 1 else 1.0) * (1.3 if lod == 2 else 1.0)
        rows = []
        for st in range(stations + 1):
            t = st / stations
            c = p0 + d0 * (length * t) - Vector((0, 0, droop * length * t * t))
            # tangent from the analytic derivative
            tan = (d0 * length - Vector((0, 0, 2 * droop * length * t))).normalized()
            side = tan.cross(UP)
            side = side.normalized() if side.length > 1e-4 else Vector((1, 0, 0))
            up = side.cross(tan).normalized()
            env = frond_envelope(t)
            half = 0.5 * width * env
            row = []
            for a in range(across):
                f = -1 + 2 * a / (across - 1)  # -1 .. 1 across the frond
                vfold = abs(f) * half * (0.38 if not dry else 0.1)  # leaflets rise in a V
                p = c + side * (half * f) + up * vfold
                wv = (0.45 + 0.1 * t, 0.15 + 0.85 * t, abs(f) * min(1.0, t * 2.5), phase)
                row.append((mb.v(p, wv, (up + side * f * 0.35).normalized()), 0.5 + 0.5 * f * env, t))
            rows.append(row)
        for st in range(stations):
            for a in range(across - 1):
                q = (rows[st][a], rows[st][a + 1], rows[st + 1][a + 1], rows[st + 1][a])
                mb.f(tuple(x[0] for x in q), tuple(map_uv(region, x[2], x[1]) for x in q), "veg-palm")
    if lod == 0:
        # Date bunches under the crown (late-summer fruit).
        for b in range(4):
            az = b * math.pi / 2 + 0.4
            base = crown_c + Vector((math.cos(az) * 0.45, math.sin(az) * 0.45, -0.35))
            out = Vector((math.cos(az), math.sin(az), 0))
            for side_ang in (0.0, math.pi / 2):
                side = Vector((math.cos(az + side_ang), math.sin(az + side_ang), 0))
                leaf_card(mb, base, Vector((out.x * 0.35, out.y * 0.35, -1)), side, 0.55, 0.85, "dates", "veg-palm", (0.45, 0.2), rng.random(), lambda p: (p - crown_c).normalized(), bend=0.0, segs=1)
    return mb.to_object(f"palm_LOD{lod}", MATERIALS), mb.tris()


CITRUS = dict(seed=404, height=3.2, crown_r=1.35, crown_z=2.0, crown_h=1.15)


def build_citrus(cfg, lod):
    rng = np.random.default_rng(cfg["seed"])
    mb = MeshBuilder()
    H = cfg["height"]
    sway = lambda z: min(1.0, max(0.0, z / H)) ** 1.5  # noqa: E731
    trunk = bent_path(Vector((0, 0, -0.2)), Vector((0.05, 0.02, 1)), 0.95, 3, Vector((0, 0, 0)), rng, 0.05)
    tube(mb, trunk, [0.085, 0.075, 0.07, 0.065], 8 if lod == 0 else 5, "bark", "veg-opaque", lambda t, p: (sway(p.z), 0.0, 0.0, 0.0), tile_len=0.6, tip=False)
    center = Vector((0, 0, cfg["crown_z"]))
    for i in range(3 if lod == 0 else 2):
        az = i * 2 * math.pi / 3 + 0.3
        d = Vector((math.cos(az) * 0.6, math.sin(az) * 0.6, 1)).normalized()
        limb = bent_path(trunk[-1], d, 1.0, 3, Vector((0, 0, 0.3)), rng, 0.08)
        tube(mb, limb, [0.05, 0.04, 0.03, 0.015], 6 if lod == 0 else 4, "bark", "veg-opaque", lambda t, p, ph=i / 3: (sway(p.z), 0.4 * t, 0.0, ph), tile_len=0.6, tip=True)
    nfn = crown_normal(center, (cfg["crown_r"], cfg["crown_r"], cfg["crown_h"]))
    n_cl, per, size = (92, 3, (0.7, 0.9)) if lod == 0 else (40, 2, (1.1, 1.3))
    crng = np.random.default_rng(cfg["seed"] + 1)
    for _ in range(n_cl):
        d = random_unit(crng)
        d.z = d.z * 0.85 + 0.05
        d.normalize()
        rr = crng.uniform(0.45, 1.0)
        p = center + Vector((d.x * cfg["crown_r"], d.y * cfg["crown_r"], d.z * cfg["crown_h"])) * rr
        phase = crng.random()
        for _k in range(per):
            dd = (d + random_unit(crng) * 0.6).normalized()
            s = crng.uniform(*size)
            leaf_card(mb, p - dd * s * 0.3, dd, random_unit(crng), s, s, "citrus", "veg-citrus", (lambda q: sway(q.z), 0.7), phase, nfn, bend=0.08, segs=2 if lod == 0 else 1, flip=crng.random() < 0.5)
    return mb.to_object(f"citrus_LOD{lod}", MATERIALS), mb.tris()


# ------------------------------------------------------------------ hedges, shrubs, grass

def rounded_box_point(p, half, r):
    q = Vector((max(-half.x + r, min(half.x - r, p.x)), max(-half.y + r, min(half.y - r, p.y)), max(-half.z + r, min(half.z - r, p.z))))
    d = p - q
    return q + d.normalized() * r if d.length > 1e-6 else p


def build_hedge(name, length, depth, height, fringe):
    """Clipped hedge module: a softly rounded, slightly lumpy box (no bottom) tiled with the hedge
    texture in 1 m cells, plus sprig cards along the top edges on the high tier."""
    mb = MeshBuilder()
    step = 0.25 if HIGH else 0.5
    half = Vector((length / 2, depth / 2, height / 2))
    centre = Vector((0, 0, height / 2))
    r = 0.12 if HIGH else 0.08

    def grid(origin, ax_u, ax_v, len_u, len_v):
        nu = max(1, round(len_u / step))
        nv = max(1, round(len_v / step))
        idx = []
        for j in range(nv + 1):
            row = []
            for i in range(nu + 1):
                lu, lv = len_u * i / nu, len_v * j / nv
                p = origin + ax_u * lu + ax_v * lv
                q = rounded_box_point(p - centre, half, r) + centre
                n = (q - centre)
                n = Vector((n.x / half.x, n.y / half.y, n.z / half.z)).normalized()
                lump = 0.03 * noise.noise(q * 2.3 + Vector((3.1, 1.7, 0.4))) if HIGH else 0.0
                q = q + n * lump
                # Leave the module's two ends exactly on x = +-length/2 so modules tile.
                if abs(p.x) >= length / 2 - 1e-6:
                    q.x = p.x
                row.append((mb.v(q, (0.12 * min(1.0, q.z / height), 0.0, 0.0, 0.0)), lu, lv))
            idx.append(row)
        for j in range(nv):
            for i in range(nu):
                corners = (idx[j][i], idx[j][i + 1], idx[j + 1][i + 1], idx[j + 1][i])
                base_u = math.floor(min(c[1] for c in corners) + 1e-6)
                base_v = math.floor(min(c[2] for c in corners) + 1e-6)
                mb.f(tuple(c[0] for c in corners), tuple(map_uv("hedge", min(c[1] - base_u, 1), min(c[2] - base_v, 1)) for c in corners), "veg-opaque")

    L, D, Hh = length, depth, height
    X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
    grid(Vector((-L / 2, -D / 2, 0)), X, Z, L, Hh)  # front (-y)
    grid(Vector((L / 2, D / 2, 0)), -X, Z, L, Hh)  # back
    grid(Vector((-L / 2, -D / 2, Hh)), X, Y, L, D)  # top (u x v = +z: faces up, so it survives back-face culling)
    grid(Vector((-L / 2, D / 2, 0)), -Y, Z, D, Hh)  # end -x
    grid(Vector((L / 2, -D / 2, 0)), Y, Z, D, Hh)  # end +x
    if fringe:
        rng = np.random.default_rng(int(length * 100 + height * 10))
        # Short sprigs that grow out of the rounded top edge (their stems start inside the hedge),
        # breaking the clipped line without standing above it like a fence.
        n = int(length / 0.18)
        for sgn in (-1, 1):
            for i in range(n):
                x = -L / 2 + (i + 0.5) * L / n + rng.uniform(-0.05, 0.05)
                base = Vector((x, sgn * (D / 2 - 0.12), Hh - 0.13))
                d = Vector((0, sgn * rng.uniform(0.45, 0.9), 1)).normalized()
                leaf_card(mb, base, d, Vector((1, 0, 0)), 0.34, rng.uniform(0.16, 0.22), "fringe", "veg-hedge", (0.12, 0.0), rng.random(), lambda p, s=sgn: Vector((0, s * 0.6, 1)), bend=0.0, segs=1, flip=rng.random() < 0.5)
    return mb.to_object(name, MATERIALS), mb.tris()


def build_shrub_ball(name, radius):
    mb = MeshBuilder()
    me = bpy.data.meshes.new("tmp-ico")
    import bmesh as _bm

    bm = _bm.new()
    _bm.ops.create_icosphere(bm, subdivisions=2 if HIGH else 1, radius=radius)
    bm.verts.ensure_lookup_table()
    idx = []
    c = Vector((0, 0, radius * 0.92))
    for v in bm.verts:
        n = v.co.normalized()
        p = c + v.co * (1 + (0.06 * noise.noise(v.co * 3.0) if HIGH else 0))
        idx.append(mb.v(p, (0.1 * min(1.0, p.z / (2 * radius)), 0.0, 0.0, 0.0), n))
    for f in bm.faces:
        n = f.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        a, b = [i for i in range(3) if i != ax]
        uvs = tuple(map_uv("hedge", min(1, max(0, v.co[a] / (2.1 * radius) + 0.5)), min(1, max(0, v.co[b] / (2.1 * radius) + 0.5))) for v in f.verts)
        mb.f(tuple(idx[v.index] for v in f.verts), uvs, "veg-opaque")
    bm.free()
    bpy.data.meshes.remove(me)
    return mb.to_object(name, MATERIALS), mb.tris()


def build_grass(name, region, size):
    mb = MeshBuilder()
    for k in range(3):
        a = k * math.pi / 3 + 0.2
        side = Vector((math.cos(a), math.sin(a), 0))
        leaf_card(mb, Vector((0, 0, -0.02)), Vector((0, 0, 1)), side, size, size, region, "veg-grass", (0.0, 0.0), k / 3, lambda p: Vector((p.x, p.y, 1.5)), bend=0.0, segs=1)
    return mb.to_object(name, MATERIALS), mb.tris()


# ------------------------------------------------------------------ distance cards (impostors)

def impostor_frame(obj):
    """Square side frame (from the ground up) and top frame that hold the whole plant."""
    co = np.array([v.co[:] for v in obj.data.vertices])
    half_w = max(np.abs(co[:, 0]).max(), np.abs(co[:, 1]).max())
    zmax = co[:, 2].max()
    side = max(2 * half_w, zmax) * 1.03
    top = 2 * half_w * 1.03
    return side, top, zmax


def build_card(name, side, top, crown_z, species):
    """Distance card: one vertical quad facing -y (the side render) that the runtime turns to the
    camera about the plant's up axis (marked by _WIND.y = 1), and one horizontal quad (the top render)."""
    mb = MeshBuilder()
    imp, topr = f"imp_{species}", f"top_{species}"
    quad = []
    for (u, v) in ((0, 0), (1, 0), (1, 1), (0, 1)):
        p = Vector(((u - 0.5) * side, 0, v * side - 0.02))
        n = Vector(((u - 0.5) * 0.8, -0.6, 0.5 + 0.5 * v))
        quad.append((mb.v(p, (v ** 1.5 * 0.6, 1.0, 0.0, 0.0), n), (u, v)))
    mb.f(tuple(q[0] for q in quad), tuple(map_uv(imp, *q[1]) for q in quad), "veg-card")
    quad = []
    for (u, v) in ((0, 0), (1, 0), (1, 1), (0, 1)):
        p = Vector(((u - 0.5) * top, (v - 0.5) * top, crown_z))
        quad.append((mb.v(p, (0.6, 0.0, 0.0, 0.0), UP), (u, v)))
    mb.f(tuple(q[0] for q in quad), tuple(map_uv(topr, *q[1]) for q in quad), "veg-card")
    return mb.to_object(name, MATERIALS), mb.tris()


CARD_REF = {"olive-a": "olive_a", "olive-b": "olive_b", "palm": "frond", "citrus": "citrus"}


def render_impostors(atlas, atlas_img, jobs):
    """Render each LOD0 from the side and from above (albedo x AO, transparent film) into the atlas."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = SAMPLES
    scene.cycles.use_denoising = False
    scene.render.film_transparent = True
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    world = scene.world or bpy.data.worlds.new("world")
    scene.world = world
    cam = bpy.data.objects.new("imp-cam", bpy.data.cameras.new("imp-cam"))
    cam.data.type = "ORTHO"
    cam.data.clip_end = 400
    scene.collection.objects.link(cam)
    scene.camera = cam
    swaps = {}
    for m in list(MATERIALS.values()):
        swaps[m.name] = impostor_material(m)
    for species, obj, side, top in jobs:
        for o in scene.objects:
            o.hide_render = o is not obj and o.type == "MESH"
        orig = [s.material for s in obj.material_slots]
        for s in obj.material_slots:
            s.material = swaps[s.material.name]
        for view, size, region in (("side", side, f"imp_{species}"), ("top", top, f"top_{species}")):
            res = REGIONS[region][2]
            scene.render.resolution_x = scene.render.resolution_y = res * 2
            cam.data.ortho_scale = size
            if view == "side":
                cam.location = (0, -100, size / 2 - 0.02)
                cam.rotation_euler = (math.pi / 2, 0, 0)
            else:
                cam.location = (0, 0, 100)
                cam.rotation_euler = (0, 0, 0)
            path = os.path.join(OUT, f"_imp-{species}-{view}.png")
            scene.render.filepath = path
            bpy.ops.render.render(write_still=True)
            img = bpy.data.images.load(path, check_existing=False)
            px = np.empty(img.size[0] * img.size[1] * 4, np.float32)
            img.pixels.foreach_get(px)
            bpy.data.images.remove(img)
            px = px.reshape(res * 2, res * 2, 4)
            px[..., :3] *= px[..., 3:4]  # PNG is straight alpha: premultiply before filtering
            px = (px[0::2, 0::2] + px[1::2, 0::2] + px[0::2, 1::2] + px[1::2, 1::2]) / 4
            a = px[..., 3:4]
            px[..., :3] = np.where(a > 1e-4, px[..., :3] / np.maximum(a, 1e-4), 0)
            # Harden the alpha a little (MASK at 0.5) and drop the colour of the soft edge, so the
            # dilation fills it from solid texels only (no light halo when filtered).
            px[..., 3] = np.clip((px[..., 3] - 0.5) * 1.4 + 0.5, 0, 1)
            soft = px[..., 3] < 0.5
            seed = px.copy()
            seed[soft, 3] = 0
            px = np.concatenate([dilate_colour(seed)[..., :3], px[..., 3:4]], -1)
            # Cycles AO ignores the leaf alpha, so dense crowns come out too dark: keep the AO's
            # shape but bring the card's mean to 90 % of the species' leaf texture, so the switch
            # from the last mesh LOD to the card holds its brightness.
            solid = px[..., 3] >= 0.5
            if solid.any():
                lum = np.array([0.2126, 0.7152, 0.0722], np.float32)
                ref = srgb(region_mean(atlas, CARD_REF[species])) @ lum
                cur = px[..., :3][solid].mean(0) @ lum
                px[..., :3] = np.clip(px[..., :3] * (0.9 * ref / max(cur, 1e-4)), 0, 1)
            x, y, w, h = REGIONS[region]
            atlas[y : y + h, x : x + w] = px
            os.remove(path)
        for s, m in zip(obj.material_slots, orig):
            s.material = m
    for o in scene.objects:
        o.hide_render = False
    bpy.data.objects.remove(cam)
    for m in swaps.values():
        bpy.data.materials.remove(m)
    atlas_img.pixels.foreach_set(atlas.astype(np.float32).ravel())


def impostor_material(src):
    """Emission = albedo x (0.5 + 0.5 AO), alpha from the atlas: flat colour the runtime can light."""
    m = bpy.data.materials.new(src.name + "-imp")
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = ATLAS_IMG
    tex.interpolation = "Closest"
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.inputs["Distance"].default_value = 0.9
    mapr = nt.nodes.new("ShaderNodeMapRange")
    mapr.inputs["To Min"].default_value = 0.62
    nt.links.new(ao.outputs["AO"], mapr.inputs["Value"])
    mul = nt.nodes.new("ShaderNodeMix")
    mul.data_type = "RGBA"
    mul.blend_type = "MULTIPLY"
    mul.inputs["Factor"].default_value = 1.0
    nt.links.new(tex.outputs["Color"], mul.inputs[6])
    nt.links.new(mapr.outputs["Result"], mul.inputs[7])
    emit = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(mul.outputs[2], emit.inputs["Color"])
    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    rnd = nt.nodes.new("ShaderNodeMath")
    rnd.operation = "ROUND"
    nt.links.new(tex.outputs["Alpha"], rnd.inputs[0])
    nt.links.new(rnd.outputs[0] if src.name != "veg-opaque" else tex.outputs["Alpha"], mix.inputs[0])
    nt.links.new(transp.outputs[0], mix.inputs[1])
    nt.links.new(emit.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return m


# ------------------------------------------------------------------ materials

MATERIALS = {}
ATLAS_IMG = None


def veg_material(name, rough, mask):
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = ATLAS_IMG
    uv = nt.nodes.new("ShaderNodeUVMap")
    uv.uv_map = "UVMap"
    nt.links.new(uv.outputs["UV"], tex.inputs["Vector"])
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = 0.0
    m.use_backface_culling = not mask
    if mask:
        rnd = nt.nodes.new("ShaderNodeMath")
        rnd.operation = "ROUND"
        nt.links.new(tex.outputs["Alpha"], rnd.inputs[0])
        nt.links.new(rnd.outputs[0], bsdf.inputs["Alpha"])
        m.surface_render_method = "DITHERED"
    return m


def make_materials():
    global ATLAS_IMG
    atlas = paint_atlas()
    ATLAS_IMG = bpy.data.images.new("vegetation-atlas", ATLAS, ATLAS, alpha=True)
    ATLAS_IMG.pixels.foreach_set(atlas.astype(np.float32).ravel())
    for name, rough, mask in (
        ("veg-opaque", 0.92, False),
        ("veg-olive", 0.7, True),
        ("veg-palm", 0.62, True),
        ("veg-citrus", 0.45, True),
        ("veg-hedge", 0.8, True),
        ("veg-grass", 0.88, True),
        ("veg-card", 0.84, True),
    ):  # every material differs, so gltf-transform's dedup keeps the names the runtime keys on
        MATERIALS[name] = veg_material(name, rough, mask)
    return atlas


def save_atlas(atlas):
    """Final atlas at the tier's size, written to disk and re-pointed so the exporter embeds it."""
    data = atlas
    if ATLAS_OUT != ATLAS:
        f = ATLAS // ATLAS_OUT
        data = atlas.reshape(ATLAS_OUT, f, ATLAS_OUT, f, 4).mean((1, 3))
    path = os.path.join(OUT, f"vegetation-atlas-{TIER}.png")
    img = bpy.data.images.new(f"vegetation-atlas-{TIER}", ATLAS_OUT, ATLAS_OUT, alpha=True)
    img.pixels.foreach_set(data.astype(np.float32).ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    final = bpy.data.images.load(path)
    final.name = "vegetation-atlas"
    for m in MATERIALS.values():
        for n in m.node_tree.nodes:
            if n.type == "TEX_IMAGE":
                n.image = final
    return path


# ------------------------------------------------------------------ main

def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    noise.seed_set(7)


def bounds(obj):
    co = np.array([v.co[:] for v in obj.data.vertices])
    return {"width": round(float(max(np.ptp(co[:, 0]), np.ptp(co[:, 1]))), 2), "height": round(float(co[:, 2].max()), 2)}


def main():
    os.makedirs(OUT, exist_ok=True)
    reset_scene()
    atlas = make_materials()
    assets = {}
    tris = {}

    def keep(obj_tris):
        obj, t = obj_tris
        assets[obj.name] = obj
        tris[obj.name] = t
        return obj

    lods = (0, 1, 2) if HIGH else (1, 2)
    jobs = []
    for name, cfg in OLIVE.items():
        lod0 = keep(build_olive(name, cfg, 0))
        for lod in lods:
            if lod:
                keep(build_olive(name, cfg, lod))
        side, top, _ = impostor_frame(lod0)
        keep(build_card(f"{name}_card", side, top, cfg["crown_z"], name))
        jobs.append((name, lod0, side, top))
    palm0 = keep(build_palm(PALM, 0))
    for lod in lods:
        if lod:
            keep(build_palm(PALM, lod))
    side, top, zmax = impostor_frame(palm0)
    keep(build_card("palm_card", side, top, PALM["height"] + 0.4, "palm"))
    jobs.append(("palm", palm0, side, top))
    cit0 = keep(build_citrus(CITRUS, 0))
    keep(build_citrus(CITRUS, 1))
    side, top, _ = impostor_frame(cit0)
    keep(build_card("citrus_card", side, top, CITRUS["crown_z"], "citrus"))
    jobs.append(("citrus", cit0, side, top))
    keep(build_hedge("hedge-low", 2.0, 0.7, 0.9, HIGH))
    keep(build_hedge("hedge-tall", 2.0, 0.9, 1.6, HIGH))
    keep(build_shrub_ball("shrub-ball", 0.45))
    keep(build_grass("grass-dry", "grass_dry", 0.55))
    keep(build_grass("grass-green", "grass_green", 0.45))
    log("modelled", {k: v for k, v in tris.items()})

    render_impostors(atlas, ATLAS_IMG, jobs)
    log("distance cards rendered")
    atlas_path = save_atlas(atlas)

    if not HIGH:
        for name in [n for n in assets if n.endswith("_LOD0")]:
            bpy.data.objects.remove(assets.pop(name))
            tris.pop(name)

    report = {
        "tier": TIER,
        "atlas": {"size": ATLAS_OUT, "file": os.path.basename(atlas_path)},
        "assets": {
            n: {"triangles": tris[n], **bounds(o), "materials": [m.name for m in o.data.materials]} for n, o in sorted(assets.items())
        },
        "atlasMeans": {r: region_mean(atlas, r) for r in REGIONS},
        "hedgeTarget": HEDGE_TARGET,
        "blender": bpy.app.version_string,
    }

    path = os.path.join(OUT, f"vegetation-{TIER}.raw.glb")
    bpy.ops.object.select_all(action="DESELECT")
    for o in assets.values():
        o.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=path,
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=False,
        export_texcoords=True,
        export_normals=True,
        export_attributes=True,
        export_vertex_color="NONE",
        export_materials="EXPORT",
        export_image_format="AUTO",
        export_extras=False,
        export_animations=False,
    )
    report["rawBytes"] = os.path.getsize(path)
    json.dump(report, open(os.path.join(OUT, f"vegetation-report-{TIER}.json"), "w"), indent=2)
    log(f"exported {path} ({report['rawBytes'] / 1e6:.2f} MB)")
    if PREVIEW:
        render_previews(assets)
    log("done")


# ------------------------------------------------------------------ previews (not shipped)

def render_previews(assets):
    """EEVEE stills at golden hour: the lineup, the LOD row, two close-ups and a small test grove."""
    scene = bpy.context.scene
    try:
        scene.render.engine = "BLENDER_EEVEE"
    except TypeError:
        scene.render.engine = "CYCLES"
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "AgX"
    scene.render.resolution_x, scene.render.resolution_y = 1600, 900
    scene.render.image_settings.color_mode = "RGB"
    world = scene.world
    if world.node_tree is None:
        world.use_nodes = True
    nt = world.node_tree
    bg = next((n for n in nt.nodes if n.type == "BACKGROUND"), None)
    if bg is None:
        bg = nt.nodes.new("ShaderNodeBackground")
        wout = next((n for n in nt.nodes if n.type == "OUTPUT_WORLD"), None) or nt.nodes.new("ShaderNodeOutputWorld")
        nt.links.new(bg.outputs[0], wout.inputs["Surface"])
    coord = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    nt.links.new(coord.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (*(srgb("#ffbd70") ** 2.2), 1)
    ramp.color_ramp.elements[1].position = 0.45
    ramp.color_ramp.elements[1].color = (*(srgb("#56618a") ** 2.2), 1)
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.9
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 4.2
    sun.data.color = tuple(srgb("#ffc890") ** 2.2)
    sun.data.angle = math.radians(1.5)
    sun.rotation_euler = (math.radians(74), 0, math.radians(32))  # from behind the camera, to its right
    scene.collection.objects.link(sun)
    ground_me = bpy.data.meshes.new("ground")
    ground_me.from_pydata([(-400, -400, 0), (400, -400, 0), (400, 400, 0), (-400, 400, 0)], [], [(0, 1, 2, 3)])
    gm = bpy.data.materials.new("ground")
    gb = next(n for n in gm.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    gb.inputs["Base Color"].default_value = (*(srgb("#b49a72") ** 2.2), 1)
    gb.inputs["Roughness"].default_value = 1
    ground_me.materials.append(gm)
    ground = bpy.data.objects.new("ground", ground_me)
    scene.collection.objects.link(ground)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    for o in assets.values():
        o.hide_render = True

    def show(name, loc, rot=0.0, scale=1.0):
        o = bpy.data.objects.new(f"pv-{name}-{len(scene.objects)}", assets[name].data)
        o.location = loc
        o.rotation_euler = (0, 0, rot)
        o.scale = (scale,) * 3
        scene.collection.objects.link(o)
        return o

    def shot(name, loc, target, lens=35):
        # Distance cards face the camera about their up axis (the runtime does this in the shader).
        for o in scene.objects:
            if o.name.startswith("pv-") and o.data.name.endswith("_card"):
                d = Vector(loc) - o.location
                o.rotation_euler = (0, 0, math.atan2(d.x, -d.y))
        cam.location = loc
        cam.data.lens = lens
        cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = os.path.join(OUT, f"vegetation-preview-{name}-{TIER}.png")
        bpy.ops.render.render(write_still=True)

    def clear():
        for o in [o for o in scene.objects if o.name.startswith("pv-")]:
            bpy.data.objects.remove(o)

    best = "LOD0" if HIGH else "LOD1"
    lineup = [f"olive-a_{best}", f"olive-b_{best}", f"palm_{best}", f"citrus_{best}", "hedge-low", "hedge-tall", "shrub-ball", "grass-dry", "grass-green"]
    x = 0
    for n in lineup:
        w = {"palm": 9, "olive": 6.5, "citrus": 3.5}.get(n.split("_")[0].split("-")[0], 2.6)
        x += w / 2
        show(n, (x, 0, 0))
        x += w / 2
    shot("lineup", (x / 2, -34, 6), (x / 2, 0, 3.6), 32)
    clear()
    names = ["olive-a", "palm", "citrus"]
    for row, sp in enumerate(names):
        variants = [v for v in ("LOD0", "LOD1", "LOD2", "card") if f"{sp}_{v}" in assets]
        for i, v in enumerate(variants):
            show(f"{sp}_{v}", (i * 9.0, row * 14.0, 0))
    shot("lods", (13.5, -30, 16), (13.5, 12, 3), 30)
    clear()
    show(f"olive-b_{best}", (0, 0, 0))
    shot("olive-closeup", (5.5, -6.5, 2.2), (0, 0, 2.6), 35)
    show(f"palm_{best}", (0, 6, 0))
    shot("palm-crown", (5, -2, 9.5), (0, 6, 11.0), 35)
    clear()
    rng = np.random.default_rng(5)
    # A terrace of olives on a 9 m grid with palms along a path, all at their most distant LOD
    # beyond 40 m, to judge how the switch and the cards read together.
    for i in range(-6, 7):
        for j in range(0, 9):
            px, py = i * 9 + rng.uniform(-0.8, 0.8), j * 9 + 10 + rng.uniform(-0.8, 0.8)
            dist = math.hypot(px, py + 30)
            lod = best if dist < 45 else ("LOD2" if dist < 75 else "card")
            sp = "olive-a" if rng.random() < 0.7 else "olive-b"
            if f"{sp}_{lod}" not in assets:
                lod = "card"
            show(f"{sp}_{lod}", (px, py, 0), rng.uniform(0, 6.28), rng.uniform(0.85, 1.1))
    for i in range(-7, 8):
        dist = math.hypot(i * 8, 30)
        show(f"palm_{best if dist < 50 else 'card'}", (i * 8 + 4, 2, 0), rng.uniform(0, 6.28), rng.uniform(0.9, 1.15))
        show("hedge-low", (i * 8 + 4, -1.5, 0))
        show("hedge-low", (i * 8 + 6, -1.5, 0))
        show("hedge-low", (i * 8 + 2, -1.5, 0))
    shot("grove", (0, -32, 7.5), (0, 30, 4), 28)
    clear()


if __name__ == "__main__":
    main()
