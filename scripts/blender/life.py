"""
Zaitun Hills life library: people, cars and birds, scripted and reproducible (track 3A).

    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup \
        -P scripts/blender/life.py -- --tier high|low [--preview] [--out DIR]

Builds each asset once, at the origin, facing three.js +z (Blender -y), and places none of them
(the life paths are track 3B):

  People (one shared skeleton `person-rig`, every figure a skinned mesh on it, so any clip
  plays on any figure; adults are modelled at 1.72 m, scale the instance 0.93-1.05; children
  are modelled on the same skeleton with a child's head and proportions, scale them 0.62-0.72):
    person-man-shirt       shirt and trousers
    person-man-jacket      light jacket, chinos
    person-man-kurdish     shal u shepik: wide trousers, short jacket, sash, jamadani head wrap
    person-man-sport       polo, knee-length shorts, padel racket (right hand)
    person-woman-abaya     black abaya and hijab
    person-woman-coat      long coat over trousers, coloured hijab
    person-woman-skirt     long skirt, cardigan, hair tied back
    person-woman-sport     long-sleeved top, track trousers, sport hijab, padel racket
    person-boy             t-shirt and jeans
    person-girl            dress over leggings
    person-boy-2           t-shirt and shorts
  Clips on person-rig: walk (1.0 s loop), run (0.67 s loop, children), idle (4 s loop),
  swing (padel forehand, 1.67 s), sit (pose; hips lowered to a 0.45 m seat).

  Cars (generic, unbranded; body paint is a light neutral so the runtime tints it per car):
    car-sedan, car-suv, car-pickup, each with four wheel nodes `<car>-wheel-fl|fr|rl|rr`
    pivoted on the axle (spin about local x).

  Birds:
    bird   a small dove-like bird, 0.66 m span; wings on shape keys `wings-up` / `wings-down`
           (morph targets: flocks are one InstancedMesh with per-instance morph weights) and a
           `flap` clip (0.33 s loop) for single birds.

Materials (one 256 px palette texture, 16 x 16 swatches): life-matte (skin, cloth, tyres, birds),
life-paint (car body; tint `color` per car), life-glass, life-lights (head and tail lights; raise
`emissiveIntensity` at dusk).

Writes scripts/blender/out/life-<tier>.raw.glb, life-report-<tier>.json and, with --preview,
life-preview-*.png. Shipped as public/sawad/models/life-<tier>.glb with the same gltf-transform
step as vegetation.py (no ETC1S needed: the palette is tiny, so `--texture-compress false`).

Never hand-edit a .blend or the GLB: this file is the source.
"""

import json
import math
import os
import sys
import time

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ARGS = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []


def arg_value(name, default):
    return ARGS[ARGS.index(name) + 1] if name in ARGS else default


TIER = arg_value("--tier", "high")
assert TIER in ("high", "low"), TIER
HIGH = TIER == "high"
OUT = arg_value("--out", os.path.join(HERE, "out"))
PREVIEW = "--preview" in ARGS
FPS = 24
T0 = time.time()
SEG = 10 if HIGH else 6  # ring segments for limbs and bodies


def log(*a):
    print(f"[life {time.time() - T0:6.1f}s]", *a, flush=True)


def srgb(hexstr):
    h = hexstr.lstrip("#")
    return np.array([int(h[i : i + 2], 16) / 255 for i in (0, 2, 4)], dtype=np.float32)


# ------------------------------------------------------------------ palette

# Muted, everyday Erbil colours. Skin tones span the region's range.
SWATCHES = [
    ("skin-1", "#e2b896"), ("skin-2", "#c99a76"), ("skin-3", "#b07d5a"), ("skin-4", "#8d5f42"),
    ("hair-black", "#211a15"), ("hair-brown", "#3b2e25"), ("hair-grey", "#8c857c"), ("lips", "#9a5b50"),
    ("white", "#ece9e2"), ("navy", "#2f3a52"), ("charcoal", "#3a3a3c"), ("beige", "#c8b48f"),
    ("khaki", "#8a7d5c"), ("olive", "#6b6b4a"), ("black", "#1d1b1d"), ("burgundy", "#6e2f36"),
    ("rose", "#b98a85"), ("teal", "#3f6b6b"), ("sky", "#8fb0c8"), ("sand", "#d6c3a0"),
    ("denim", "#4a5a78"), ("red", "#b5463c"), ("yellow", "#d9a93a"), ("green", "#5f7f4a"),
    ("shoe-brown", "#3b2c22"), ("sneaker", "#e6e3dc"), ("grey", "#8a8a88"), ("sash", "#a8875a"),
    ("wrap", "#5a5550"), ("lilac", "#8c7c98"), ("mustard", "#b8913c"), ("stone", "#a39a88"),
    ("paint", "#e9e9e6"), ("tyre", "#1d1d1f"), ("rim", "#a6a8aa"), ("trim", "#222224"),
    ("headlight", "#f4f0e4"), ("taillight", "#9a1f1c"), ("glass", "#1f262b"), ("bed", "#2d2d2f"),
    ("plate", "#e8e6dc"), ("grille", "#151517"), ("indicator", "#d98a2a"), ("chrome", "#c4c6c8"),
    ("bird-dark", "#4a4846"), ("bird-pale", "#b8b2a6"), ("bird-wing", "#6a6660"), ("beak", "#c9a26a"),
    ("racket", "#2f6fa8"), ("racket-face", "#d8d4c8"), ("strap", "#4a3a2c"), ("sole", "#2a2624"),
]
SW = {name: i for i, (name, _) in enumerate(SWATCHES)}
PALETTE_SIZE = 256


def swatch_uv(name):
    i = SW[name]
    return ((i % 16 + 0.5) / 16, (i // 16 + 0.5) / 16)


def palette_image():
    px = np.ones((PALETTE_SIZE, PALETTE_SIZE, 4), np.float32)
    px[..., :3] = srgb("#808080")
    cell = PALETTE_SIZE // 16
    for i, (_, hexc) in enumerate(SWATCHES):
        x, y = (i % 16) * cell, (i // 16) * cell
        px[y : y + cell, x : x + cell, :3] = srgb(hexc)
    path = os.path.join(OUT, "life-palette.png")
    img = bpy.data.images.new("life-palette", PALETTE_SIZE, PALETTE_SIZE, alpha=False)
    img.pixels.foreach_set(px.ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    img = bpy.data.images.load(path)
    img.name = "life-palette"
    return img


MATERIALS = {}


def make_materials(img):
    for name, rough, metal, emissive, alpha in (
        ("life-matte", 0.85, 0.0, False, None),
        ("life-paint", 0.32, 0.35, False, None),
        ("life-glass", 0.06, 0.0, False, None),
        ("life-lights", 0.3, 0.0, True, None),
    ):
        m = bpy.data.materials.new(name)
        nt = m.node_tree
        bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        tex.interpolation = "Closest"
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = metal
        if emissive:
            nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
            bsdf.inputs["Emission Strength"].default_value = 1.0
        m.use_backface_culling = False  # double-sided: thin parts (wings, racket, tail) stay solid
        MATERIALS[name] = m


# ------------------------------------------------------------------ mesh building

class Builder:
    """Vertices with optional bone weights; faces with one palette swatch and a material each."""

    def __init__(self):
        self.co, self.weights, self.faces, self.uvs, self.mats = [], [], [], [], []

    def v(self, co, weights=None):
        self.co.append(tuple(co))
        self.weights.append(weights or {})
        return len(self.co) - 1

    def f(self, idx, swatch, mat="life-matte"):
        self.faces.append(tuple(idx))
        self.uvs.append(swatch_uv(swatch))
        self.mats.append(mat)

    def tris(self):
        return sum(len(f) - 2 for f in self.faces)

    def to_object(self, name, smooth=True):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.co, [], self.faces)
        me.update()
        uv = me.uv_layers.new(name="UVMap")
        flat = np.array([c for f, u in zip(self.faces, self.uvs) for _ in f for c in u], np.float32)
        uv.data.foreach_set("uv", flat)
        names = [m for m in MATERIALS if m in set(self.mats)]
        for m in names:
            me.materials.append(MATERIALS[m])
        me.polygons.foreach_set("material_index", np.array([names.index(m) for m in self.mats], np.int32))
        me.polygons.foreach_set("use_smooth", np.full(len(self.faces), smooth, bool))
        me.update()
        if smooth:
            me.set_sharp_from_angle(angle=math.radians(50))
        obj = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(obj)
        groups = {}
        for i, w in enumerate(self.weights):
            for bone, val in w.items():
                if bone not in groups:
                    groups[bone] = obj.vertex_groups.new(name=bone)
                groups[bone].add([i], val, "REPLACE")
        obj["life"] = True
        return obj


def frame_from(t):
    a = Vector((1, 0, 0)) if abs(t.x) < 0.9 else Vector((0, 1, 0))
    n = t.cross(a).normalized()
    return n, t.cross(n).normalized()


def ring_loft(b, rings, swatch, weight_fn, mat="life-matte", cap0=None, cap1=None):
    """Closed rings (lists of Vectors, same count) joined into a tube; caps are pole points."""
    seg = len(rings[0])
    idx = [[b.v(p, weight_fn(p)) for p in ring] for ring in rings]
    for i in range(len(idx) - 1):
        for j in range(seg):
            j2 = (j + 1) % seg
            b.f((idx[i][j], idx[i][j2], idx[i + 1][j2], idx[i + 1][j]), swatch, mat)
    if cap0 is not None:
        c = b.v(cap0, weight_fn(cap0))
        for j in range(seg):
            b.f((idx[0][(j + 1) % seg], idx[0][j], c), swatch, mat)
    if cap1 is not None:
        c = b.v(cap1, weight_fn(cap1))
        for j in range(seg):
            b.f((idx[-1][j], idx[-1][(j + 1) % seg], c), swatch, mat)


def capsule(b, a, c, r0, r1, swatch, bone, seg=None, squash=1.0):
    """Rounded limb from a to c (radii r0 -> r1), rigidly skinned to `bone`."""
    seg = seg or SEG
    a, c = Vector(a), Vector(c)
    d = (c - a).normalized()
    n, m = frame_from(d)
    prof = [(-0.4 * r0, 0.72 * r0), (0.0, r0), ((c - a).length, r1), ((c - a).length + 0.4 * r1, 0.72 * r1)]
    rings = []
    for s, r in prof:
        centre = a + d * s
        rings.append([centre + (n * math.cos(2 * math.pi * j / seg) * squash + m * math.sin(2 * math.pi * j / seg)) * r for j in range(seg)])
    ring_loft(b, rings, swatch, lambda p: {bone: 1.0}, cap0=a - d * 0.72 * r0, cap1=c + d * 0.72 * r1)


def ellipsoid(b, centre, radii, swatch, weight_fn, seg=None, rings=None, keep=None, mat="life-matte"):
    """UV ellipsoid; `keep(polar, azimuth)` trims it to a cap (hair, hijab)."""
    seg = seg or SEG
    rings = rings or max(4, seg // 2 + 1)
    centre = Vector(centre)
    grid = []
    for i in range(rings + 1):
        th = math.pi * i / rings
        row = []
        for j in range(seg):
            ph = 2 * math.pi * j / seg
            p = centre + Vector((radii[0] * math.sin(th) * math.cos(ph), radii[1] * math.sin(th) * math.sin(ph), radii[2] * math.cos(th)))
            row.append((p, th, ph))
        grid.append(row)
    vid = {}

    def vi(i, j):
        if (i, j) not in vid:
            p = grid[i][j][0]
            vid[(i, j)] = b.v(p, weight_fn(p))
        return vid[(i, j)]

    for i in range(rings):
        for j in range(seg):
            j2 = (j + 1) % seg
            th = math.pi * (i + 0.5) / rings
            ph = 2 * math.pi * (j + 0.5) / seg
            if keep and not keep(th, ph):
                continue
            if i == 0:
                b.f((vi(0, j), vi(1, j), vi(1, j2)), swatch, mat)
            elif i == rings - 1:
                b.f((vi(i, j), vi(i + 1, j), vi(i, j2)), swatch, mat)
            else:
                b.f((vi(i, j), vi(i + 1, j), vi(i + 1, j2), vi(i, j2)), swatch, mat)


def elliptic_ring(cz, rx, ry, seg=None, cy=0.0, cx=0.0):
    seg = seg or SEG
    return [Vector((cx + rx * math.cos(2 * math.pi * j / seg), cy + ry * math.sin(2 * math.pi * j / seg), cz)) for j in range(seg)]


# ------------------------------------------------------------------ the person rig

# Bone heads/tails in Blender space (z up, the figure faces -y, its left is +x), 1.72 m adult.
BONES = {
    "hips": ((0, 0, 0.95), (0, 0, 1.05), None),
    "spine": ((0, 0, 1.05), (0, 0, 1.45), "hips"),
    "neck": ((0, 0, 1.45), (0, 0, 1.55), "spine"),
    "head": ((0, 0, 1.55), (0, 0, 1.75), "neck"),
    "upper_arm.L": ((0.19, 0, 1.42), (0.215, 0.01, 1.14), "spine"),
    "forearm.L": ((0.215, 0.01, 1.14), (0.225, -0.01, 0.88), "upper_arm.L"),
    "hand.L": ((0.225, -0.01, 0.88), (0.228, -0.015, 0.79), "forearm.L"),
    "upper_arm.R": ((-0.19, 0, 1.42), (-0.215, 0.01, 1.14), "spine"),
    "forearm.R": ((-0.215, 0.01, 1.14), (-0.225, -0.01, 0.88), "upper_arm.R"),
    "hand.R": ((-0.225, -0.01, 0.88), (-0.228, -0.015, 0.79), "forearm.R"),
    "thigh.L": ((0.09, 0, 0.95), (0.09, 0, 0.51), "hips"),
    "shin.L": ((0.09, 0, 0.51), (0.09, 0.01, 0.09), "thigh.L"),
    "foot.L": ((0.09, 0.01, 0.09), (0.09, -0.13, 0.03), "shin.L"),
    "thigh.R": ((-0.09, 0, 0.95), (-0.09, 0, 0.51), "hips"),
    "shin.R": ((-0.09, 0, 0.51), (-0.09, 0.01, 0.09), "thigh.R"),
    "foot.R": ((-0.09, 0.01, 0.09), (-0.09, -0.13, 0.03), "shin.R"),
}


def build_rig():
    arm = bpy.data.armatures.new("person-rig")
    obj = bpy.data.objects.new("person-rig", arm)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    eb = {}
    for name, (h, t, parent) in BONES.items():
        b = arm.edit_bones.new(name)
        b.head, b.tail = h, t
        b.roll = 0.0
        if parent:
            b.parent = eb[parent]
            b.use_connect = Vector(BONES[parent][1]) == Vector(h)
        eb[name] = b
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in obj.pose.bones:
        pb.rotation_mode = "QUATERNION"
    return obj


def skin_to(mesh_obj, rig):
    mesh_obj.parent = rig
    mod = mesh_obj.modifiers.new("rig", "ARMATURE")
    mod.object = rig


def joint(b, p, r, swatch, bone):
    ellipsoid(b, p, (r, r, r), swatch, lambda q: {bone: 1.0}, seg=max(6, SEG - 2), rings=4)


def person(spec):
    """One figure on the shared skeleton. spec keys: skin, hair, hair_style, top, top_kind,
    bottom, bottom_kind, shoes, cover, child, racket, sash, jacket."""
    b = Builder()
    skin, child = spec["skin"], spec.get("child", False)
    s = spec  # shorthand
    top = s["top"]
    sleeve_long = s["top_kind"] in ("long", "jacket", "abaya", "coat")
    # Head and neck. Children: a larger head on the same skeleton (the instance is scaled down).
    hk = 1.2 if child else 1.0
    head_c = Vector((0, -0.005, 1.645 + (0.02 if child else 0)))
    head_r = (0.083 * hk, 0.094 * hk, 0.108 * hk)
    ellipsoid(b, head_c, head_r, skin, lambda p: {"head": 1.0})
    ellipsoid(b, head_c + Vector((0, -0.088 * hk, -0.01)), (0.016, 0.02, 0.026), skin, lambda p: {"head": 1.0}, seg=6, rings=3)  # nose
    capsule(b, (0, 0, 1.47), (0, -0.005, 1.56), 0.048, 0.044, skin, "neck", seg=max(6, SEG - 2))
    cover = s.get("cover")
    if cover in ("hijab", "sport-hijab", "abaya"):
        col = s.get("cover_col", "black")
        # Face opening toward -y (azimuth 270 deg): keep everything except a forward oval.
        def keep(th, ph):
            front = math.cos(ph - 1.5 * math.pi)
            return not (front > 0.55 and 0.75 < th < 2.1)

        ellipsoid(b, head_c + Vector((0, 0.004, 0.006)), (head_r[0] * 1.12, head_r[1] * 1.1, head_r[2] * 1.1), col, lambda p: {"head": 1.0}, keep=keep)
        # Drape over the neck and shoulders.
        rings = [elliptic_ring(1.6, 0.085 * hk, 0.09 * hk, cy=0.012), elliptic_ring(1.5, 0.1, 0.1, cy=0.01), elliptic_ring(1.4, 0.2 if cover != "sport-hijab" else 0.13, 0.13 if cover != "sport-hijab" else 0.11, cy=0.005)]
        ring_loft(b, rings, col, lambda p: {"spine": 0.6, "neck": 0.4} if p.z < 1.52 else {"neck": 0.5, "head": 0.5})
    else:
        style = s.get("hair_style", "short")
        hair = s["hair"]
        if style in ("short", "bun", "kid"):
            lim_front = 0.95 if style != "kid" else 1.0
            lim_back = 1.95 if style != "short" else 1.7

            def keep(th, ph):
                front = math.cos(ph - 1.5 * math.pi)  # 1 at the face, -1 at the back
                return th < lim_front + (lim_back - lim_front) * (0.5 - 0.5 * front)

            ellipsoid(b, head_c + Vector((0, 0.008, 0.012)), (head_r[0] * 1.07, head_r[1] * 1.06, head_r[2] * 1.03), hair, lambda p: {"head": 1.0}, keep=keep)
        if style == "bun":
            ellipsoid(b, head_c + Vector((0, 0.1 * hk, 0.03)), (0.045, 0.04, 0.045), hair, lambda p: {"head": 1.0}, seg=8, rings=4)
        if cover == "jamadani":
            band = [elliptic_ring(z, head_r[0] * 1.12, head_r[1] * 1.12, cy=0.005) for z in (1.66, 1.70, 1.735)]
            ring_loft(b, band, "wrap", lambda p: {"head": 1.0}, cap1=Vector((0, 0.005, 1.745)))
        if s.get("moustache"):
            ellipsoid(b, head_c + Vector((0, -0.084, -0.035)), (0.03, 0.012, 0.009), hair, lambda p: {"head": 1.0}, seg=6, rings=3)
    # Torso: elliptic rings from the waist to the shoulders, closed at the neck.
    if s["top_kind"] == "abaya":
        torso_col = s["top"]
    else:
        torso_col = top
    w = 0.92 if s.get("slim") else 1.0
    torso_rings = [
        elliptic_ring(1.0, 0.145 * w, 0.098),
        elliptic_ring(1.17, 0.15 * w, 0.1),
        elliptic_ring(1.32, 0.172 * w, 0.112),
        elliptic_ring(1.42, 0.19 * w, 0.1),
        elliptic_ring(1.47, 0.12, 0.075),
    ]
    ring_loft(b, torso_rings, torso_col, lambda p: {"spine": 1.0} if p.z > 1.08 else {"spine": 0.6, "hips": 0.4}, cap1=Vector((0, 0, 1.5)))
    if s.get("jacket") or s["top_kind"] in ("jacket", "coat"):
        jc = s.get("jacket_col", top)
        low = 0.62 if s["top_kind"] == "coat" else 0.86
        jr = [elliptic_ring(low, 0.175 * w if low < 0.8 else 0.16 * w, 0.12), elliptic_ring(1.0, 0.158 * w, 0.108), elliptic_ring(1.32, 0.18 * w, 0.12), elliptic_ring(1.43, 0.197 * w, 0.108)]
        ring_loft(b, jr, jc, lambda p: {"spine": 1.0} if p.z > 1.08 else ({"hips": 0.6, "spine": 0.4} if p.z > 0.9 else {"hips": 0.5, "thigh.L": 0.25, "thigh.R": 0.25}))
    if s.get("sash"):
        sr = [elliptic_ring(z, 0.158 * w, 0.108) for z in (0.97, 1.05)]
        ring_loft(b, sr, "sash", lambda p: {"hips": 0.5, "spine": 0.5})
    # Pelvis.
    pelvis_col = s["bottom"]
    ring_loft(b, [elliptic_ring(0.84, 0.15, 0.105), elliptic_ring(0.92, 0.155, 0.105), elliptic_ring(1.01, 0.146, 0.099)], pelvis_col, lambda p: {"hips": 1.0}, cap0=Vector((0, 0, 0.82)))
    # Arms.
    for side, sx in (("L", 1), ("R", -1)):
        sh, el, wr, hd = (Vector(BONES[f"upper_arm.{side}"][0]), Vector(BONES[f"forearm.{side}"][0]), Vector(BONES[f"hand.{side}"][0]), Vector(BONES[f"hand.{side}"][1]))
        sleeve = s.get("jacket_col", top) if (s.get("jacket") or s["top_kind"] in ("jacket", "coat")) else top
        ar = 1.08 if s["top_kind"] in ("jacket", "coat", "abaya") else 1.0
        joint(b, sh - Vector((sx * 0.01, 0, 0)), 0.058 * ar, sleeve, f"upper_arm.{side}")
        capsule(b, sh, el, 0.05 * ar, 0.042 * ar, sleeve, f"upper_arm.{side}")
        fore = sleeve if sleeve_long else skin
        capsule(b, el, wr, 0.04 * ar, 0.032 * ar, fore, f"forearm.{side}")
        if s["top_kind"] == "abaya":  # wide sleeve cuff
            capsule(b, el + (wr - el) * 0.55, wr, 0.05, 0.055, fore, f"forearm.{side}")
        capsule(b, wr, hd, 0.03, 0.026, skin, f"hand.{side}", seg=max(6, SEG - 2), squash=0.6)
    # Legs.
    kind = s["bottom_kind"]
    for side, sx in (("L", 1), ("R", -1)):
        hip, knee, ankle, toe = (Vector(BONES[f"thigh.{side}"][0]), Vector(BONES[f"shin.{side}"][0]), Vector(BONES[f"foot.{side}"][0]), Vector(BONES[f"foot.{side}"][1]))
        baggy = 1.35 if kind == "wide" else 1.0
        if kind in ("shorts",):
            mid = hip + (knee - hip) * 0.78
            capsule(b, hip, mid, 0.08, 0.066, s["bottom"], f"thigh.{side}")
            capsule(b, mid, knee, 0.06, 0.05, skin, f"thigh.{side}")
            capsule(b, knee, ankle, 0.05, 0.036, skin if not s.get("socks") else s["socks"], f"shin.{side}")
        else:
            leg_col = s.get("leg_col", s["bottom"])
            capsule(b, hip, knee, 0.078 * baggy, 0.056 * baggy, leg_col, f"thigh.{side}")
            capsule(b, knee, ankle, 0.054 * baggy, 0.042 * (1.25 if kind == "wide" else 1.0), leg_col, f"shin.{side}")
        foot_c = (ankle + toe) / 2 + Vector((0, 0.01, -0.005))
        ellipsoid(b, foot_c, (0.045, 0.11, 0.042), s["shoes"], lambda p, sd=side: {f"foot.{sd}": 1.0}, seg=8, rings=4)
    # Skirts, abayas, dresses: a flared cone from the waist, following the thighs a little.
    if kind in ("abaya", "skirt", "dress"):
        hem = {"abaya": 0.06, "skirt": 0.14, "dress": 0.42}[kind]
        flare = {"abaya": 0.3, "skirt": 0.27, "dress": 0.24}[kind]
        col = s["top"] if kind == "abaya" else s["bottom"]
        zs = [1.0, 0.86, 0.6, 0.35, hem] if hem < 0.35 else [1.0, 0.86, 0.62, hem]
        rings = []
        for z in zs:
            t = (1.0 - z) / (1.0 - hem)
            rings.append(elliptic_ring(z, 0.15 + (flare - 0.15) * t ** 0.9, 0.105 + (flare * 0.8 - 0.105) * t ** 0.9, cy=0.005))

        def wf(p):
            t = min(1.0, max(0.0, (0.95 - p.z) / 0.95))
            side_l = min(1.0, max(0.0, 0.5 + p.x / 0.3))
            return {"hips": 1 - 0.7 * t, "thigh.L": 0.7 * t * side_l, "thigh.R": 0.7 * t * (1 - side_l)}

        ring_loft(b, rings, col, wf)
    if s.get("racket"):
        hand = Vector(BONES["hand.R"][1])
        capsule(b, hand + Vector((0, 0, 0.04)), hand + Vector((0, -0.03, -0.12)), 0.016, 0.016, "strap", "hand.R", seg=6)
        face_c = hand + Vector((0, -0.06, -0.25))
        ellipsoid(b, face_c, (0.018, 0.13, 0.15), "racket", lambda p: {"hand.R": 1.0}, seg=10, rings=5)
    obj = b.to_object(spec["name"])
    return obj, b.tris()


PEOPLE = [
    dict(name="person-man-shirt", skin="skin-2", hair="hair-black", hair_style="short", top="white", top_kind="long", bottom="navy", bottom_kind="trousers", shoes="shoe-brown"),
    dict(name="person-man-jacket", skin="skin-3", hair="hair-brown", hair_style="short", top="white", top_kind="jacket", jacket_col="charcoal", bottom="beige", bottom_kind="trousers", shoes="charcoal", moustache=True),
    dict(name="person-man-kurdish", skin="skin-3", hair="hair-grey", hair_style="short", top="khaki", top_kind="jacket", jacket_col="khaki", bottom="khaki", bottom_kind="wide", shoes="shoe-brown", cover="jamadani", sash=True, moustache=True),
    dict(name="person-man-sport", skin="skin-1", hair="hair-black", hair_style="short", top="sky", top_kind="short", bottom="navy", bottom_kind="shorts", shoes="sneaker", racket=True),
    dict(name="person-woman-abaya", skin="skin-2", hair="hair-black", top="black", top_kind="abaya", bottom="black", bottom_kind="abaya", shoes="black", cover="abaya", cover_col="black", slim=True),
    dict(name="person-woman-coat", skin="skin-1", hair="hair-brown", top="rose", top_kind="coat", jacket_col="rose", bottom="charcoal", bottom_kind="trousers", shoes="black", cover="hijab", cover_col="teal", slim=True),
    dict(name="person-woman-skirt", skin="skin-2", hair="hair-brown", hair_style="bun", top="sand", top_kind="long", bottom="olive", bottom_kind="skirt", shoes="shoe-brown", slim=True),
    dict(name="person-woman-sport", skin="skin-3", hair="hair-black", top="lilac", top_kind="long", bottom="charcoal", bottom_kind="trousers", shoes="sneaker", cover="sport-hijab", cover_col="navy", racket=True, slim=True),
    dict(name="person-boy", skin="skin-2", hair="hair-black", hair_style="kid", top="red", top_kind="short", bottom="denim", bottom_kind="trousers", shoes="sneaker", child=True),
    dict(name="person-girl", skin="skin-1", hair="hair-brown", hair_style="bun", top="yellow", top_kind="short", bottom="yellow", bottom_kind="dress", leg_col="rose", shoes="rose", child=True, slim=True),
    dict(name="person-boy-2", skin="skin-4", hair="hair-black", hair_style="kid", top="green", top_kind="short", bottom="charcoal", bottom_kind="shorts", shoes="sneaker", socks="white", child=True),
]


# ------------------------------------------------------------------ animation

def rest_rot(rig, bone):
    return rig.data.bones[bone].matrix_local.to_quaternion()


def local_q(rig, bone, rots):
    """Delta rotations given in armature axes [(axis, degrees), ...] -> the bone's local pose quaternion."""
    d = Quaternion()
    for axis, deg in rots:
        d = Quaternion(Vector(axis), math.radians(deg)) @ d
    r = rest_rot(rig, bone)
    return r.inverted() @ d @ r


X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)


def make_action(rig, name, frames, keys, loc_keys=None, loop=True):
    """keys: {bone: {frame: [(axis, deg), ...]}}; loc_keys: {frame: (dx, dy, dz)} for the hips (armature axes)."""
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    rig.animation_data_create()
    rig.animation_data.action = act
    for pb in rig.pose.bones:
        pb.rotation_quaternion = (1, 0, 0, 0)
        pb.location = (0, 0, 0)
    for bone, table in keys.items():
        pb = rig.pose.bones[bone]
        for f, rots in sorted(table.items()):
            pb.rotation_quaternion = local_q(rig, bone, rots)
            pb.keyframe_insert("rotation_quaternion", frame=f)
    if loc_keys:
        pb = rig.pose.bones["hips"]
        r = rest_rot(rig, "hips")
        for f, d in sorted(loc_keys.items()):
            pb.location = r.inverted() @ Vector(d)
            pb.keyframe_insert("location", frame=f)
    act["frames"] = frames
    return act


def shifted(table, shift, period):
    return {((f + shift) % period if f != period else (shift % period)): v for f, v in table.items()} | ({period: table[(period - shift) % period]} if (period - shift) % period in table else {})


def cycle(table, period):
    """Make sure the last frame repeats the first (seamless loop)."""
    out = dict(table)
    out[period] = out[0]
    return out


def mirror_cycle(table, period):
    """The opposite limb: the same curve half a cycle later."""
    half = period // 2
    out = {}
    for f, v in table.items():
        if f == period:
            continue
        out[(f + half) % period] = v
    return cycle(out, period)


def build_actions(rig):
    acts = []
    # Walk: 1.0 s, contact (R forward) at 0, passing at 6, contact (L forward) at 12.
    P = 24
    thigh_r = {0: [(X, -24)], 6: [(X, -2)], 12: [(X, 18)], 18: [(X, -14)]}
    shin_r = {0: [(X, 4)], 6: [(X, 10)], 12: [(X, 18)], 18: [(X, 52)]}
    foot_r = {0: [(X, -14)], 6: [(X, 0)], 12: [(X, 18)], 18: [(X, 4)]}
    arm_r = {0: [(X, 16), (Y, 4)], 6: [(X, 0), (Y, 4)], 12: [(X, -16), (Y, 4)], 18: [(X, 0), (Y, 4)]}
    fore_r = {0: [(X, -8)], 6: [(X, -14)], 12: [(X, -26)], 18: [(X, -14)]}
    arm_l = {k: [(a, -d if a == Y else d) for a, d in v] for k, v in arm_r.items()}
    walk = {
        "thigh.R": cycle(thigh_r, P), "thigh.L": mirror_cycle(thigh_r, P),
        "shin.R": cycle(shin_r, P), "shin.L": mirror_cycle(shin_r, P),
        "foot.R": cycle(foot_r, P), "foot.L": mirror_cycle(foot_r, P),
        "upper_arm.R": cycle(arm_r, P), "upper_arm.L": mirror_cycle(arm_l, P),
        "forearm.R": cycle(fore_r, P), "forearm.L": mirror_cycle(fore_r, P),
        "hips": cycle({0: [(Z, 5)], 12: [(Z, -5)]}, P),
        "spine": cycle({0: [(Z, -6), (X, 2)], 12: [(Z, 6), (X, 2)]}, P),
        "head": cycle({0: [(Z, 2)], 12: [(Z, -2)]}, P),
    }
    acts.append(make_action(rig, "walk", P, walk, cycle({0: (0, 0, -0.018), 6: (0, 0, 0.012), 12: (0, 0, -0.018), 18: (0, 0, 0.012)}, P)))
    # Run (children at play): 0.67 s.
    P = 16
    thigh_r = {0: [(X, -40)], 4: [(X, -5)], 8: [(X, 28)], 12: [(X, -22)]}
    shin_r = {0: [(X, 14)], 4: [(X, 28)], 8: [(X, 40)], 12: [(X, 95)]}
    foot_r = {0: [(X, -10)], 4: [(X, 5)], 8: [(X, 25)], 12: [(X, 10)]}
    arm_r = {0: [(X, 38), (Y, 8)], 8: [(X, -40), (Y, 8)]}
    arm_l = {k: [(a, -d if a == Y else d) for a, d in v] for k, v in arm_r.items()}
    fore = {0: [(X, -75)], 8: [(X, -75)]}
    run = {
        "thigh.R": cycle(thigh_r, P), "thigh.L": mirror_cycle(thigh_r, P),
        "shin.R": cycle(shin_r, P), "shin.L": mirror_cycle(shin_r, P),
        "foot.R": cycle(foot_r, P), "foot.L": mirror_cycle(foot_r, P),
        "upper_arm.R": cycle(arm_r, P), "upper_arm.L": mirror_cycle(arm_l, P),
        "forearm.R": cycle(fore, P), "forearm.L": cycle(fore, P),
        "spine": cycle({0: [(X, 10), (Z, -8)], 8: [(X, 10), (Z, 8)]}, P),
        "hips": cycle({0: [(Z, 7)], 8: [(Z, -7)]}, P),
    }
    acts.append(make_action(rig, "run", P, run, cycle({0: (0, 0, -0.03), 4: (0, 0, 0.03), 8: (0, 0, -0.03), 12: (0, 0, 0.03)}, P)))
    # Idle: 4 s of breathing, a glance and a small weight shift.
    P = 96
    idle = {
        "spine": cycle({0: [(X, 0)], 48: [(X, 1.6)]}, P),
        "head": cycle({0: [(Z, 0)], 30: [(Z, 9), (X, -2)], 62: [(Z, -6)], 80: [(Z, 0)]}, P),
        "upper_arm.R": cycle({0: [(Y, 3)], 48: [(Y, 3), (X, -2)]}, P),
        "upper_arm.L": cycle({0: [(Y, -3)], 48: [(Y, -3), (X, -2)]}, P),
        "forearm.R": cycle({0: [(X, -6)], 48: [(X, -9)]}, P),
        "forearm.L": cycle({0: [(X, -6)], 48: [(X, -9)]}, P),
        "thigh.L": cycle({0: [(Y, 0)], 48: [(Y, -2)]}, P),
        "thigh.R": cycle({0: [(Y, 0)], 48: [(Y, -2)]}, P),
        "shin.L": cycle({0: [(X, 0)], 48: [(X, 6)]}, P),
    }
    acts.append(make_action(rig, "idle", P, idle, cycle({0: (0, 0, 0), 48: (0.012, 0, -0.004)}, P)))
    # Padel forehand (right-handed): ready, backswing, contact, follow-through, ready.
    P = 40
    ready = {"spine": [(X, 12)], "thigh.L": [(X, -14)], "thigh.R": [(X, -14)], "shin.L": [(X, 24)], "shin.R": [(X, 24)], "upper_arm.R": [(X, -32), (Y, 10)], "forearm.R": [(X, -62)], "upper_arm.L": [(X, -25), (Y, -10)], "forearm.L": [(X, -55)]}
    back = {"spine": [(X, 10), (Z, -38)], "thigh.L": [(X, -10)], "thigh.R": [(X, -18)], "shin.L": [(X, 18)], "shin.R": [(X, 28)], "upper_arm.R": [(X, 30), (Y, 42)], "forearm.R": [(X, -55)], "upper_arm.L": [(X, -45), (Y, -15)], "forearm.L": [(X, -30)]}
    hit = {"spine": [(X, 12), (Z, 22)], "thigh.L": [(X, -20)], "thigh.R": [(X, -8)], "shin.L": [(X, 26)], "shin.R": [(X, 16)], "upper_arm.R": [(X, -62), (Y, 30)], "forearm.R": [(X, -22)], "upper_arm.L": [(X, -10), (Y, -20)], "forearm.L": [(X, -40)]}
    follow = {"spine": [(X, 10), (Z, 42)], "thigh.L": [(X, -16)], "thigh.R": [(X, -6)], "shin.L": [(X, 22)], "shin.R": [(X, 14)], "upper_arm.R": [(X, -100), (Y, -10)], "forearm.R": [(X, -70)], "upper_arm.L": [(X, 0), (Y, -20)], "forearm.L": [(X, -30)]}
    poses = {0: ready, 12: back, 20: hit, 28: follow, 40: ready}
    swing = {}
    for f, pose in poses.items():
        for bone, rots in pose.items():
            swing.setdefault(bone, {})[f] = rots
    acts.append(make_action(rig, "swing", P, swing, {0: (0, 0, -0.05), 12: (0, 0.02, -0.05), 20: (0, -0.04, -0.06), 28: (0, -0.05, -0.05), 40: (0, 0, -0.05)}))
    # Sit: a held pose on a 0.45 m seat (benches on the promenade, the gym terrace).
    P = 24
    sit_pose = {"thigh.L": [(X, -88), (Y, -4)], "thigh.R": [(X, -88), (Y, 4)], "shin.L": [(X, 86)], "shin.R": [(X, 86)], "foot.L": [(X, -4)], "foot.R": [(X, -4)], "upper_arm.L": [(X, -16)], "upper_arm.R": [(X, -16)], "forearm.L": [(X, -50)], "forearm.R": [(X, -50)], "spine": [(X, -4)]}
    sit = {bone: {0: rots, P: rots} for bone, rots in sit_pose.items()}
    acts.append(make_action(rig, "sit", P, sit, {0: (0, 0.06, -0.46), P: (0, 0.06, -0.46)}))
    rig.animation_data.action = None
    for pb in rig.pose.bones:
        pb.rotation_quaternion = (1, 0, 0, 0)
        pb.location = (0, 0, 0)
    return acts


# ------------------------------------------------------------------ cars

CARS = {
    # length, width, height, wheel radius, wheelbase, track, beltline, cabin (y from the front, as fractions)
    "car-sedan": dict(L=4.7, W=1.82, H=1.45, wr=0.32, wb=2.75, tr=1.56, belt=0.88, hood=0.82, cab=(0.3, 0.42, 0.74, 0.86), roof_w=0.8, kind="sedan"),
    "car-suv": dict(L=4.85, W=1.93, H=1.78, wr=0.37, wb=2.85, tr=1.64, belt=1.02, hood=0.98, cab=(0.27, 0.36, 0.9, 0.98), roof_w=0.86, kind="suv"),
    "car-pickup": dict(L=5.3, W=1.86, H=1.8, wr=0.36, wb=3.08, tr=1.56, belt=1.0, hood=0.98, cab=(0.27, 0.36, 0.55, 0.58), roof_w=0.86, kind="pickup"),
}


def rounded_section(y, hw, zb, zt, r):
    """Rounded-rectangle cross-section at station y (8 points, counter-clockwise seen from the front)."""
    r = min(r, (zt - zb) / 2.2, hw / 2.2)
    return [
        Vector((-hw, y, zb + r)), Vector((-hw + r * 0.5, y, zb)), Vector((hw - r * 0.5, y, zb)), Vector((hw, y, zb + r)),
        Vector((hw, y, zt - r)), Vector((hw - r * 0.6, y, zt)), Vector((-hw + r * 0.6, y, zt)), Vector((-hw, y, zt - r)),
    ]


def build_car(name, c):
    b = Builder()
    L, W, wr = c["L"], c["W"], c["wr"]
    hw = W / 2
    y0 = -L / 2  # front (three.js +z)
    zb = wr * 0.62
    belt, hood = c["belt"], c["hood"]
    # Lower body stations: (fraction of length from the front, half-width factor, bottom, top)
    if c["kind"] == "pickup":
        stations = [(0.0, 0.86, zb + 0.1, hood - 0.25), (0.04, 0.95, zb, hood - 0.08), (0.14, 1.0, zb, hood), (0.27, 1.0, zb, belt), (0.58, 1.0, zb, belt), (0.6, 1.0, zb, belt), (0.97, 1.0, zb, belt), (1.0, 0.97, zb + 0.08, belt - 0.05)]
    else:
        stations = [(0.0, 0.86, zb + 0.1, hood - 0.22), (0.035, 0.95, zb, hood - 0.08), (0.12, 1.0, zb, hood), (c["cab"][0], 1.0, zb, belt), (c["cab"][3], 1.0, zb, belt), (0.95, 0.98, zb, belt - (0.06 if c["kind"] == "sedan" else 0.0)), (1.0, 0.92, zb + 0.1, belt - (0.14 if c["kind"] == "sedan" else 0.05))]
    # Wheel arches: the sill rises over each axle, so the wheels show from the side.
    axles = [((L - c["wb"]) / 2) / L, ((L - c["wb"]) / 2 + c["wb"]) / L]
    fs = sorted(set([st[0] for st in stations] + [a + d * wr / L for a in axles for d in (-1.15, -0.75, -0.35, 0.0, 0.35, 0.75, 1.15)]))
    fs = [f for f in fs if 0.0 <= f <= 1.0]
    sf = [st[0] for st in stations]

    def interp(f, k):
        return float(np.interp(f, sf, [st[k] for st in stations]))

    def sill(f):
        z = interp(f, 2)
        for a in axles:
            d = abs(f - a) * L / wr
            if d < 1.15:
                z = max(z, wr * (0.62 + 1.33 * math.sqrt(max(0.0, 1 - (d / 1.15) ** 2))))
        return z

    rings = [rounded_section(y0 + f * L, hw * interp(f, 1), sill(f), interp(f, 3), 0.14) for f in fs]
    idx = [[b.v(p) for p in ring] for ring in rings]
    n = len(rings[0])
    for i in range(len(idx) - 1):
        for j in range(n):
            j2 = (j + 1) % n
            # The underside and the two lower corners are dark trim (sills, bumper lips).
            sw, mat = ("trim", "life-matte") if j in (0, 1, 2) else ("paint", "life-paint")
            b.f((idx[i][j], idx[i + 1][j], idx[i + 1][j2], idx[i][j2]), sw, mat)
    # End caps: the front cap is the grille, the rear cap paint.
    b.f(tuple(reversed(idx[0])), "paint", "life-paint")
    b.f(tuple(idx[-1]), "paint", "life-paint")
    # Pickup bed: a dark floor inset on the rear deck, between low walls.
    if c["kind"] == "pickup":
        f0, f1 = 0.61, 0.96
        z = belt + 0.004
        q = [b.v((x, y0 + f * L, z)) for x, f in ((-hw * 0.9, f0), (hw * 0.9, f0), (hw * 0.9, f1), (-hw * 0.9, f1))]
        b.f((q[0], q[3], q[2], q[1]), "bed", "life-matte")
    # Cabin (greenhouse): windshield, side windows and rear glass, painted roof, with tumblehome.
    f_ws, f_rf, f_rr, f_rw = c["cab"]
    roof = c["H"]
    wb_, wt_ = hw * 0.96, hw * c["roof_w"]

    def cabin_section(y, wt, zt):
        zb_ = belt - 0.02
        return [
            Vector((-wb_, y, zb_ + 0.02)), Vector((-wb_ * 0.9, y, zb_)), Vector((wb_ * 0.9, y, zb_)), Vector((wb_, y, zb_ + 0.02)),
            Vector((wt, y, zt - 0.06)), Vector((wt - 0.08, y, zt)), Vector((-wt + 0.08, y, zt)), Vector((-wt, y, zt - 0.06)),
        ]

    cab = [cabin_section(y0 + f_ws * L, wb_ * 0.98, belt + 0.06), cabin_section(y0 + f_rf * L, wt_, roof), cabin_section(y0 + f_rr * L, wt_, roof), cabin_section(y0 + f_rw * L, wb_ * 0.98, belt + 0.06)]
    cidx = [[b.v(p) for p in ring] for ring in cab]
    for i in range(3):
        for j in range(3, n):  # faces 0-2 are inside the body
            j2 = (j + 1) % n
            roof_face = i == 1 and j in (4, 5, 6)
            sw, mat = ("paint", "life-paint") if roof_face else ("glass", "life-glass")
            b.f((cidx[i][j], cidx[i + 1][j], cidx[i + 1][j2], cidx[i][j2]), sw, mat)
    # B-pillars: a paint strip on each side so the glass reads as two windows.
    yb = y0 + (f_rf + (f_rr - f_rf) * 0.42) * L
    for sx in (-1, 1):
        x0_, x1_ = sx * (wb_ + 0.004), sx * (wt_ + 0.004)
        q = [b.v((x0_, yb - 0.05, belt)), b.v((x0_, yb + 0.05, belt)), b.v((x1_, yb + 0.05, roof - 0.06)), b.v((x1_, yb - 0.05, roof - 0.06))]
        b.f(q if sx > 0 else list(reversed(q)), "paint", "life-paint")
    # Lights and plates: small quads just proud of the body.
    def quad(cx, y, cz, w, h, sw, mat, facing=-1):
        dy = facing * 0.005
        pts = [b.v((cx - w / 2, y + dy, cz - h / 2)), b.v((cx + w / 2, y + dy, cz - h / 2)), b.v((cx + w / 2, y + dy, cz + h / 2)), b.v((cx - w / 2, y + dy, cz + h / 2))]
        b.f(pts if facing > 0 else list(reversed(pts)), sw, mat)

    nose_top, tail_top = stations[0][3], stations[-1][3]
    for sx in (-1, 1):
        quad(sx * hw * 0.66, y0, nose_top - 0.07, 0.3, 0.09, "headlight", "life-lights")
        quad(sx * hw * 0.74, y0 + L, tail_top - 0.08, 0.26, 0.09 if c["kind"] == "sedan" else 0.24, "taillight", "life-lights", facing=1)
    quad(0, y0, nose_top - 0.08, hw * 0.75, 0.13, "grille", "life-matte")
    quad(0, y0 - 0.002, zb + 0.22, 0.48, 0.12, "plate", "life-matte")
    quad(0, y0 + L - 0.002, zb + 0.28, 0.48, 0.12, "plate", "life-matte", facing=1)
    body = b.to_object(name, smooth=True)
    tris = b.tris()
    # Wheels: separate nodes pivoted on the axle, so the runtime can spin them.
    wheels = []
    for tag, fy, sx in (("fl", 0, -1), ("fr", 0, 1), ("rl", 1, -1), ("rr", 1, 1)):
        wb = Builder()
        seg = 14 if HIGH else 8
        tw = 0.24
        rings = []
        for x, r in ((-tw / 2, wr * 0.82), (-tw / 2 + 0.02, wr), (tw / 2 - 0.02, wr), (tw / 2, wr * 0.82)):
            rings.append([Vector((x, wr * math.cos(2 * math.pi * j / seg) * r / wr, wr * math.sin(2 * math.pi * j / seg) * r / wr)) for j in range(seg)])
        ring_loft(wb, rings, "tyre", lambda p: None)
        outer = tw / 2 * sx
        hub = [wb.v((outer + 0.002 * sx, wr * 0.62 * math.cos(2 * math.pi * j / seg), wr * 0.62 * math.sin(2 * math.pi * j / seg))) for j in range(seg)]
        cen = wb.v((outer + 0.02 * sx, 0, 0))
        for j in range(seg):
            j2 = (j + 1) % seg
            wb.f((hub[j], hub[j2], cen) if sx > 0 else (hub[j2], hub[j], cen), "rim", "life-paint")
        inner = [wb.v((-outer, wr * 0.82 * math.cos(2 * math.pi * j / seg), wr * 0.82 * math.sin(2 * math.pi * j / seg))) for j in range(seg)]
        wb.f(inner if sx > 0 else list(reversed(inner)), "tyre", "life-matte")
        ring_outer = [wb.v((outer, wr * 0.82 * math.cos(2 * math.pi * j / seg), wr * 0.82 * math.sin(2 * math.pi * j / seg))) for j in range(seg)]
        for j in range(seg):
            j2 = (j + 1) % seg
            wb.f((ring_outer[j], ring_outer[j2], hub[j2], hub[j]) if sx > 0 else (ring_outer[j2], ring_outer[j], hub[j], hub[j2]), "tyre", "life-matte")
        wo = wb.to_object(f"{name}-wheel-{tag}", smooth=True)
        y = y0 + (L - c["wb"]) / 2 + (c["wb"] if fy else 0) - 0.05 * (1 if c["kind"] == "pickup" else 0)
        wo.location = (sx * (c["tr"] / 2), y, wr)
        wo.parent = body
        wheels.append(wo)
        tris += wb.tris()
    return body, wheels, tris


# ------------------------------------------------------------------ birds

def build_bird():
    """Dove-like bird, 0.66 m span, head toward -y. Wings are separate top and bottom panels
    (inner and outer) so the shape keys can fold them about the shoulder and the wrist."""
    b = Builder()
    ellipsoid(b, (0, 0, 0), (0.045, 0.13, 0.045), "bird-dark", lambda p: None, seg=8, rings=5)
    ellipsoid(b, (0, -0.13, 0.025), (0.032, 0.035, 0.032), "bird-dark", lambda p: None, seg=8, rings=4)
    beak = [b.v((-0.008, -0.158, 0.025)), b.v((0.008, -0.158, 0.025)), b.v((0, -0.19, 0.02)), b.v((0, -0.158, 0.012))]
    for f in ((beak[0], beak[2], beak[1]), (beak[0], beak[3], beak[2]), (beak[1], beak[2], beak[3])):
        b.f(f, "beak")
    tail = [b.v((-0.012, 0.11, 0.01)), b.v((0.012, 0.11, 0.01)), b.v((0.05, 0.22, 0.0)), b.v((-0.05, 0.22, 0.0))]
    b.f((tail[3], tail[2], tail[1], tail[0]), "bird-wing")
    b.f((tail[0], tail[1], tail[2], tail[3]), "bird-pale")
    wings = []  # (vertex id, side, part) for the shape keys
    for sx in (-1, 1):
        pts = [Vector((sx * 0.03, -0.05, 0.015)), Vector((sx * 0.03, 0.05, 0.015)), Vector((sx * 0.17, -0.045, 0.015)), Vector((sx * 0.17, 0.065, 0.015)), Vector((sx * 0.33, 0.08, 0.015))]
        part = ["root", "root", "wrist", "wrist", "tip"]
        for sw, up in (("bird-wing", True), ("bird-pale", False)):
            ids = [b.v(q) for q in pts]
            wings += [(i, sx, pp) for i, pp in zip(ids, part)]
            a_, bb, c_, d, t = ids
            for f in ((a_, c_, d, bb), (c_, t, d)):
                # Order each face so its normal points up for the top panel, down for the bottom.
                n = (Vector(b.co[f[1]]) - Vector(b.co[f[0]])).cross(Vector(b.co[f[2]]) - Vector(b.co[f[0]]))
                if (n.z > 0) != up:
                    f = tuple(reversed(f))
                b.f(f, sw)
    obj = b.to_object("bird", smooth=False)
    me = obj.data
    obj.shape_key_add(name="Basis")
    for key_name, inner, outer in (("wings-up", 38, 62), ("wings-down", -38, -20)):
        key = obj.shape_key_add(name=key_name)
        for vid, sx, part in wings:
            if part == "root":
                continue
            p = Vector(me.vertices[vid].co)
            shoulder = Vector((sx * 0.03, p.y, 0.015))
            ri = Matrix.Rotation(-math.radians(inner) * sx, 3, "Y")
            q = shoulder + ri @ (p - shoulder)
            if part == "tip":
                wrist = shoulder + ri @ (Vector((sx * 0.17, p.y, 0.015)) - shoulder)
                ro = Matrix.Rotation(-math.radians(outer - inner) * sx, 3, "Y")
                q = wrist + ro @ (q - wrist)
            key.data[vid].co = q
    keys = me.shape_keys
    keys.animation_data_create()
    act = bpy.data.actions.new("flap")
    act.use_fake_user = True
    keys.animation_data.action = act
    for f, wu, wd in ((0, 0.0, 0.0), (2, 1.0, 0.0), (4, 0.0, 0.0), (6, 0.0, 1.0), (8, 0.0, 0.0)):
        keys.key_blocks["wings-up"].value = wu
        keys.key_blocks["wings-down"].value = wd
        keys.key_blocks["wings-up"].keyframe_insert("value", frame=f)
        keys.key_blocks["wings-down"].keyframe_insert("value", frame=f)
    keys.key_blocks["wings-up"].value = 0
    keys.key_blocks["wings-down"].value = 0
    return obj, b.tris()


# ------------------------------------------------------------------ main

def main():
    os.makedirs(OUT, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = FPS
    make_materials(palette_image())
    rig = build_rig()
    tris = {}
    people = []
    for spec in PEOPLE:
        obj, t = person(spec)
        skin_to(obj, rig)
        people.append(obj)
        tris[obj.name] = t
    actions = build_actions(rig)
    cars = {}
    for name, c in CARS.items():
        body, wheels, t = build_car(name, c)
        cars[name] = (body, wheels)
        tris[name] = t
    bird, bt = build_bird()
    tris["bird"] = bt
    log("built", tris)

    report = {
        "tier": TIER,
        "triangles": tris,
        "people": [p.name for p in people],
        "clips": {a.name: round(a["frames"] / FPS, 3) for a in actions} | {"flap": round(8 / FPS, 3)},
        "cars": {n: [w.name for w in ws] for n, (_, ws) in cars.items()},
        "palette": {n: h for n, h in SWATCHES},
        "blender": bpy.app.version_string,
    }
    path = os.path.join(OUT, f"life-{TIER}.raw.glb")
    bpy.ops.object.select_all(action="DESELECT")
    for o in [rig, *people, bird] + [o for body, ws in cars.values() for o in (body, *ws)]:
        o.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=path,
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=False,
        export_texcoords=True,
        export_normals=True,
        export_vertex_color="NONE",
        export_materials="EXPORT",
        export_image_format="AUTO",
        export_extras=False,
        export_animations=True,
        export_animation_mode="ACTIONS",
        export_skins=True,
        export_morph=True,
        export_morph_normal=False,
        export_morph_animation=True,
        export_def_bones=False,
        export_leaf_bone=False,
        export_optimize_animation_size=True,
        export_anim_slide_to_zero=True,
    )
    report["rawBytes"] = os.path.getsize(path)
    json.dump(report, open(os.path.join(OUT, f"life-report-{TIER}.json"), "w"), indent=2)
    log(f"exported {path} ({report['rawBytes'] / 1e6:.2f} MB)")
    if PREVIEW:
        render_previews(rig, people, actions, cars, bird)
    log("done")


def render_previews(rig, people, actions, cars, bird):
    scene = bpy.context.scene
    try:
        scene.render.engine = "BLENDER_EEVEE"
    except TypeError:
        scene.render.engine = "CYCLES"
    scene.view_settings.view_transform = "AgX"
    scene.render.resolution_x, scene.render.resolution_y = 1600, 900
    world = bpy.data.worlds.new("world")
    scene.world = world
    if world.node_tree is None:
        world.use_nodes = True
    bg = next((n for n in world.node_tree.nodes if n.type == "BACKGROUND"), None)
    if bg is None:
        bg = world.node_tree.nodes.new("ShaderNodeBackground")
        out = next((n for n in world.node_tree.nodes if n.type == "OUTPUT_WORLD"), None) or world.node_tree.nodes.new("ShaderNodeOutputWorld")
        world.node_tree.links.new(bg.outputs[0], out.inputs["Surface"])
    bg.inputs["Color"].default_value = (*(srgb("#e9c7a0") ** 2.2), 1)
    bg.inputs["Strength"].default_value = 0.8
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3.5
    sun.data.color = tuple(srgb("#ffd0a0") ** 2.2)
    sun.rotation_euler = (math.radians(55), 0, math.radians(30))
    scene.collection.objects.link(sun)
    gme = bpy.data.meshes.new("ground")
    gme.from_pydata([(-60, -60, 0), (60, -60, 0), (60, 60, 0), (-60, 60, 0)], [], [(0, 1, 2, 3)])
    gm = bpy.data.materials.new("ground")
    gb = next(n for n in gm.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    gb.inputs["Base Color"].default_value = (*(srgb("#cdbb9a") ** 2.2), 1)
    gme.materials.append(gm)
    scene.collection.objects.link(bpy.data.objects.new("ground", gme))
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    scene.collection.objects.link(cam)
    scene.camera = cam

    def shot(name, loc, target, lens):
        cam.location = loc
        cam.data.lens = lens
        cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = os.path.join(OUT, f"life-preview-{name}-{TIER}.png")
        bpy.ops.render.render(write_still=True)

    # People line-up: every figure on its own copy of the rig, each in a different clip frame.
    for o in [rig, *people, bird] + [o for body, ws in cars.values() for o in (body, *ws)]:
        o.hide_render = True
    clips = ["idle", "walk", "walk", "swing", "walk", "idle", "walk", "swing", "run", "idle", "run"]
    copies = []
    for i, (p, clip) in enumerate(zip(people, clips)):
        r2 = rig.copy()
        r2.data = rig.data
        r2.animation_data_create()
        r2.animation_data.action = bpy.data.actions[clip]
        child = "boy" in p.name or "girl" in p.name
        r2.scale = (0.68,) * 3 if child else (1.0,) * 3
        r2.location = ((i - 5) * 0.68, 0, 0)
        r2.hide_render = False
        scene.collection.objects.link(r2)
        p2 = p.copy()
        p2.parent = r2
        p2.modifiers["rig"].object = r2
        p2.hide_render = False
        scene.collection.objects.link(p2)
        copies.append((r2, p2))
    scene.frame_set(5)
    shot("people", (0, -10.5, 1.3), (0, 0, 0.9), 42)
    shot("people-close", (-2.4, -3.2, 1.5), (-2.6, 0, 1.0), 60)
    for r2, p2 in copies:
        bpy.data.objects.remove(p2)
        bpy.data.objects.remove(r2)
    # Cars.
    xs = {"car-sedan": -4.2, "car-suv": 0.0, "car-pickup": 4.4}
    for name, (body, ws) in cars.items():
        b2 = body.copy()
        b2.location = (xs[name], 0, 0)
        b2.hide_render = False
        scene.collection.objects.link(b2)
        for w in ws:
            w2 = w.copy()
            w2.parent = b2
            w2.hide_render = False
            scene.collection.objects.link(w2)
    shot("cars", (7.5, -11, 3.2), (0, 0, 0.8), 40)
    shot("cars-rear", (-6.5, 9.5, 2.6), (0, 0, 0.8), 40)


if __name__ == "__main__":
    main()
