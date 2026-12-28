"""
materials.py - realistic PBR materials for "Smash the Fake". Read STYLE.md first, then this text.

WHAT IT IS   Every material is a set of baked picture files, exactly what Roblox SurfaceAppearance takes:
                 textures/<name>_color.png  _normal.png (OpenGL, green = up)  _roughness.png  _metalness.png
             Never render with a procedural shader. Always use from_maps(name).

USE          import sys; sys.path.insert(0, "/home/user/game/art"); import materials
             mat = materials.from_maps("walnut")            # Blender material from the 4 files only
             mat = materials.from_maps("bricks_sign", emission=6)      # the same map, but it glows
             materials.MATS["walnut"]["size"]               # studs covered by one repeat of the picture
             The mesh needs a UV layer called "UVMap"; UV 1.0 = one repeat = MATS[name]["size"] studs.
             kit.surface(), kit.smooth_object() and the brick builder in kit.py make these UVs for you.

SURFACES (tileable, no studs; for floors, walls and the few smooth parts)
    floor_dark     polished black-green marble, 4 x 4 worn slabs, 10 studs    \\ same joints: mix the two in a
    floor_pale     polished cream marble, 4 x 4 worn slabs, 10 studs          /  checkerboard with kit.floor()
    wall_plaster   old lime plaster, deep petrol paint, cracks and flakes, 10 studs
    wall_stone     dressed grey limestone, 6 courses of different height, 8 studs
    (the next ones are SOURCES: smooth materials for test pictures and for drawing the brick sheets, no game files)
    walnut         dark waxed boards, grain runs along V, 4 studs
    brass bronze iron velvet          4 studs. bronze has green patina, iron a little rust, velvet is dark red
    ceramic        blue glaze with fine crackle, 4 studs
    raw_plaster    pink gypsum for the old test burst in kit.py, 4 studs. In the game a fake is WHITE inside: smash_bricks from smash.py
    moon           the front half of the globe, sunlight painted in, use with emission    night_sky   sky with clouds and stars
BRICKS (trim sheets, see brick_uv; normally used through kit.Bricks)
    One sheet = 16 rows. Rows 0-14 = 3 families x 5 shades (dark to light), row 15 = raw plaster: white on vase_bricks, a pink test on the others.
    curator_bricks and vase_bricks: one own sheet for one figure or prop with many colours (ROWS), so every part is ONE mesh.
    One row, 16 cells of 64 pixels:  studded strips of 4, 3, 2, 1 cells, then plain strips of 4 and 2 cells.
    bricks_hall  MARBLE SLATE WALNUT     bricks_metal GOLD BRONZE IRON     bricks_glaze LAPIS AMETHYST IVORY
    bricks_earth CLAY LEAF RED           bricks_cloth NAVY SKIN OCHRE      bricks_sign  GLOW PINK MINT
    GLOW is for lamp glass only. PINK and MINT only after the reveal.

OWN HERO PROP WITH ITS OWN MAPS (only for smooth or mixed props; brick props do not need it)
    ob = materials.bake_unique(objects, "crown", size=1024, ao=.5, low=None)
        Joins copies of the objects, unwraps them, bakes the 4 maps to textures/crown_*.png with soft ambient
        occlusion (ao 0..1) in the colour map, and returns ONE new object that uses only these files.
        low = a simple mesh object: the detail of `objects` is then baked onto that mesh.
        Objects must have a Principled BSDF (from_maps or your own procedural one). The originals stay, hidden from render.
        Closed solids with outward normals bake best. Look at the result: a bake can show black spots.

NEW TILEABLE MATERIAL
    Write a function f(g) that returns (colour, roughness, metalness, height in studs) made of node expressions
    (see class G: g.u, g.v, g.noise, g.tnoise ...), add it to MATS, then run
    <blender>/bin/python materials.py walnut brass         bakes only these (no name = everything, about 6 minutes: use the background)
    g.tnoise / g.tcells tile by themselves. g.noise / g.cells do not: use them only with slab-local positions.

LAMP GLASS IN ROBLOX   textures/bricks_sign_emissive.png is the mask of the glowing bricks. On every MeshPart whose name ends in _glow:
             SurfaceAppearance.EmissiveMaskContent = this picture, EmissiveStrength 2, EmissiveTint 255, 190, 70.
             (Blender here: colour map x mask x strength. Not tried in Studio. If it looks weak: a Neon part in the lamp.)
             All other materials have no emissive map.   A material without a metalness file has no metal: leave that field empty.
             SHARE (below) says which materials use the same normal or roughness file.

LIMITS       1024 x 1024 at most, whole textures folder under 60 MB (print(materials.total_mb())).
             Roblox: metal reflects only its surroundings, so in a dark hall pure metal turns black; metalness stays <= .9.
             How it works: Cycles bakes colour, roughness, metalness and height from nodes; the normal map and the dirt
             in the hollows come from the baked height. The brick sheets are drawn from these baked maps.
NOT CHECKED  Nothing was seen in Roblox Studio yet.
"""
import math
import os
import sys

import bpy
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.join(HERE, "textures")
# Smooth sources (wood grain, patina ...) that only serve to draw the brick sheets. They are no game files, so they do not
# lie in textures/: they are baked when they are needed and kept here. Delete the folder at any time.
SRC = os.environ.get("SMASH_SRC", "/tmp/claude-0/s/372408467934/scratchpad/real/src_maps")
SOURCES = ("walnut", "brass", "bronze", "iron", "velvet", "ceramic", "raw_plaster")
# one file for several materials: fewer pictures for a phone to load
SHARE = {("floor_pale", "normal"): "floor_dark", ("floor_pale", "roughness"): "floor_dark",
         ("bricks_earth", "normal"): "bricks_hall", ("bricks_cloth", "normal"): "bricks_hall",
         ("bricks_sign", "normal"): "bricks_glaze", ("bricks_sign", "roughness"): "bricks_glaze"}
THREADS = 2


# ------------------------------------------------------------------ small tools
def lin(h):
    if not isinstance(h, str):
        return tuple(h)
    c = np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)]) / 255
    return tuple(np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4))


def to_srgb(a):
    a = np.clip(a, 0, 1)
    return np.where(a <= .0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - .055)


def to_linear(a):
    return np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4)


def path_of(name, kind):
    """The picture file of one map, or None: a material without metal has no metalness file (Roblox then takes 0)."""
    name = SHARE.get((name, kind), name)
    f = f"{SRC if name in SOURCES else TEX}/{name}_{kind}.png"
    if name in SOURCES and not os.path.exists(f) and not os.path.exists(f"{SRC}/{name}_color.png"):
        bake_material(name)
    return f if os.path.exists(f) else None


def save(name, kind, a, grey=False):
    """Roughness and metalness are kept at 512, a map that is 0 everywhere and a shared map are not written."""
    if (name, kind) in SHARE:
        return
    folder = SRC if name in SOURCES else TEX
    os.makedirs(folder, exist_ok=True)
    f = f"{folder}/{name}_{kind}.png"
    game = name not in SOURCES and not name.startswith("_")
    if game and kind == "metalness" and a.max() < .01:
        if os.path.exists(f):
            os.remove(f)
        return
    a = (np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)
    im = Image.fromarray(a[..., 0] if grey and a.ndim == 3 else a)
    if game and kind in ("roughness", "metalness", "emissive") and im.width > 512:
        im = im.resize((512, max(16, im.height * 512 // im.width)), Image.BOX)
    im.save(f, optimize=True)


def load(name, kind):
    f = path_of(name, kind)
    return np.asarray(Image.open(f)).astype(np.float32) / 255 if f else np.zeros((16, 16), np.float32)


def tidy():
    """Bring maps that were baked before to the same rules as save()."""
    for f in sorted(os.listdir(TEX)):
        name, _, kind = f[:-4].rpartition("_")
        if name in SOURCES or (name, kind) in SHARE:
            os.remove(f"{TEX}/{f}")
        elif kind in ("roughness", "metalness"):
            save(name, kind, np.asarray(Image.open(f"{TEX}/{f}")) / 255.0)
    f = f"{TEX}/hall_inlay_normal.png"
    im = Image.open(f)
    if im.width > 512:
        im.resize((512, 512), Image.BOX).save(f, optimize=True)


def total_mb():
    return sum(os.path.getsize(f"{TEX}/{f}") for f in os.listdir(TEX)) / 1e6


def blur(a, r):
    """Gaussian blur that wraps around, r in pixels."""
    h, w = a.shape[:2]
    fy, fx = np.fft.fftfreq(h)[:, None], np.fft.rfftfreq(w)[None]
    k = np.exp(-2 * (math.pi * r) ** 2 * (fx * fx + fy * fy))
    return np.fft.irfft2(np.fft.rfft2(a) * k, s=(h, w))


def normal_from_height(h, size):
    """h in studs, row 0 = top of the picture, size = studs per picture width. OpenGL normal map 0..1."""
    px = size / h.shape[1]
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * px)
    dy = (np.roll(h, 1, 0) - np.roll(h, -1, 0)) / (2 * px)
    n = np.stack([-dx, -dy, np.ones_like(h)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return n * .5 + .5


# ------------------------------------------------------------------ node expressions
class E:
    """A shader socket you can calculate with."""

    def __init__(self, g, s):
        self.g, self.s = g, s

    def __add__(a, b): return a.g.math("ADD", a, b)
    __radd__ = __add__
    def __sub__(a, b): return a.g.math("SUBTRACT", a, b)
    def __rsub__(a, b): return a.g.math("SUBTRACT", b, a)
    def __mul__(a, b): return a.g.math("MULTIPLY", a, b)
    __rmul__ = __mul__
    def __truediv__(a, b): return a.g.math("DIVIDE", a, b)
    def __pow__(a, b): return a.g.math("POWER", a, b)
    def abs(a): return a.g.math("ABSOLUTE", a)
    def floor(a): return a.g.math("FLOOR", a)
    def fract(a): return a.g.math("FRACT", a)
    def sin(a): return a.g.math("SINE", a)
    def cos(a): return a.g.math("COSINE", a)
    def sqrt(a): return a.g.math("SQRT", a)
    def mod(a, b): return a.g.math("FLOORED_MODULO", a, b)
    def min(a, b): return a.g.math("MINIMUM", a, b)
    def max(a, b): return a.g.math("MAXIMUM", a, b)
    def clamp(a): return a.max(0).min(1)

    def step(a, lo, hi):
        """0 below lo, 1 above hi, soft between (lo > hi turns it around)."""
        t = ((a - lo) / (hi - lo)).clamp()
        return t * t * (3 - 2 * t)


class G:
    """Node graph of one material. u, v go 0..1 over the picture."""

    def __init__(self, nt):
        self.nt, self.seed = nt, 0
        uv = nt.nodes.new("ShaderNodeUVMap")
        uv.uv_map = "UVMap"
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(uv.outputs[0], sep.inputs[0])
        self.u, self.v = E(self, sep.outputs[0]), E(self, sep.outputs[1])

    def put(self, sock, val):
        if isinstance(val, E):
            self.nt.links.new(val.s, sock)
        elif isinstance(val, str):
            sock.default_value = (*lin(val), 1)
        else:
            sock.default_value = val

    def math(self, op, a, b=0.0):
        n = self.nt.nodes.new("ShaderNodeMath")
        n.operation = op
        self.put(n.inputs[0], a)
        self.put(n.inputs[1], b)
        return E(self, n.outputs[0])

    def vec(self, x, y, z=0.0):
        n = self.nt.nodes.new("ShaderNodeCombineXYZ")
        for i, q in enumerate((x, y, z)):
            self.put(n.inputs[i], q)
        return E(self, n.outputs[0])

    def _seed(self):
        self.seed += 1
        return self.seed * 7.31

    def noise(self, p, scale=1.0, detail=4.0, rough=.55, warp=0.0, w=None):
        n = self.nt.nodes.new("ShaderNodeTexNoise")
        n.noise_dimensions = "4D"
        self.put(n.inputs["Vector"], p)
        self.put(n.inputs["W"], self._seed() if w is None else w)
        for k, q in (("Scale", scale), ("Detail", detail), ("Roughness", rough), ("Distortion", warp)):
            self.put(n.inputs[k], q)
        return E(self, n.outputs[0])

    def cells(self, p, scale=1.0, feature="F1", w=None, out="Distance", jitter=1.0):
        n = self.nt.nodes.new("ShaderNodeTexVoronoi")
        n.voronoi_dimensions, n.feature = "4D", feature
        self.put(n.inputs["Vector"], p)
        self.put(n.inputs["W"], self._seed() if w is None else w)
        n.inputs["Scale"].default_value = scale
        n.inputs["Randomness"].default_value = jitter
        return E(self, n.outputs[out])

    def torus(self, su, sv=None, du=0.0, dv=0.0):
        """Position on a torus: any 4D texture on it repeats at the picture border. su, sv = features per picture."""
        sv = sv or su
        o = self._seed()
        a, b = (self.u + du) * math.tau, (self.v + dv) * math.tau
        ru, rv = su / math.tau, sv / math.tau
        return self.vec(a.cos() * ru + o, a.sin() * ru + o * 2.3, b.cos() * rv + o * 1.7), b.sin() * rv + o

    def tnoise(self, su, sv=None, detail=4.0, rough=.55, warp=0.0, du=0.0, dv=0.0):
        p, w = self.torus(su, sv, du, dv)
        return self.noise(p, 1, detail, rough, warp, w)

    def tcells(self, su, sv=None, feature="F1", out="Distance", du=0.0, dv=0.0):
        p, w = self.torus(su, sv, du, dv)
        return self.cells(p, 1, feature, w, out)

    def hash(self, a, b=0.0, c=0.0):
        """Three random numbers 0..1 that belong to a cell number."""
        n = self.nt.nodes.new("ShaderNodeTexWhiteNoise")
        n.noise_dimensions = "3D"
        self.put(n.inputs["Vector"], self.vec(a, b, c))
        s = self.nt.nodes.new("ShaderNodeSeparateColor")
        self.nt.links.new(n.outputs["Color"], s.inputs[0])
        return [E(self, o) for o in s.outputs[:3]]

    def mix(self, a, b, f):
        """Colour a to colour b."""
        n = self.nt.nodes.new("ShaderNodeMix")
        n.data_type = "RGBA"
        self.put(n.inputs[0], f)
        self.put(n.inputs[6], a)
        self.put(n.inputs[7], b)
        return E(self, n.outputs[2])

    def shade(self, c, k):
        """Colour times number."""
        n = self.nt.nodes.new("ShaderNodeVectorMath")
        n.operation = "SCALE"
        self.put(n.inputs[0], c if isinstance(c, E) else lin(c))
        self.put(n.inputs["Scale"], k)
        return E(self, n.outputs[0])

    def slabs(self, nx, ny, size, shift=0.0, wobble=.02, seed=0.0):
        """Blocks or slabs that repeat. Returns (d = distance to the joint in studs, local position, 3 random numbers)."""
        row = (self.v * ny).floor()
        x = self.u * nx + row.mod(2) * shift
        ix, fx, fy = x.floor().mod(nx), x.fract(), (self.v * ny).fract()
        r = self.hash(ix + .5, row + .5, seed + .5)
        sx, sy = size / nx, size / ny
        d = (fx.min(1 - fx) * sx).min(fy.min(1 - fy) * sy)
        d = d + (self.tnoise(size * 1.2, detail=3) - .5) * wobble * 2 + (self.tnoise(size * 7, detail=3) - .5) * wobble
        lx, ly = (fx - .5) * sx, (fy - .5) * sy
        a = r[2] * math.tau
        px, py = lx * a.cos() - ly * a.sin(), lx * a.sin() + ly * a.cos()
        return d, self.vec(px + r[0] * 90, py + r[1] * 90, r[2] * 50), r, (lx, ly)


# ------------------------------------------------------------------ the surfaces
def _marble(g, dark):
    size = 10
    d, p, r, (lx, ly) = g.slabs(4, 4, size, wobble=.030)
    # veins: the zero line of a warped noise, thick and thin
    big = (g.noise(p, .55, 6, .55, .45) - .5).abs()
    mid = (g.noise(p, 1.3, 5, .58, .7) - .5).abs()
    hair = (g.noise(p, 3.4, 4, .55, 1.2) - .5).abs()
    fat = g.noise(p, .9, 3)
    v1 = big.step(.017, .0) * fat.step(.36, .62)
    v2 = mid.step(.013, .0) * g.noise(p, 1.1, 3).step(.42, .62)
    v3 = hair.step(.008, .0) * g.noise(p, 1.6, 3).step(.45, .66)
    halo = big.step(.13, .0) * fat.step(.36, .62)
    cloud = g.noise(p, 1.0, 7, .62, .6)
    fine = g.noise(p, 26, 3, .6)
    if dark:
        c = g.mix("#0E1716", "#2C3F3B", cloud.step(.34, .72))
        c = g.shade(c, .72 + r[0] * .75 + (fine - .5) * .5)
        c = g.mix(c, "#5E6E68", halo * .30)
        c = g.mix(c, "#CFCBBB", (v1 * .85).max(v2 * .6).max(v3 * .30))
        c = g.mix(c, "#A8793A", v2 * g.noise(p, .7, 2).step(.52, .66) * .75)
    else:
        c = g.mix("#A99F8C", "#E3D9C4", cloud.step(.28, .62))
        c = g.shade(c, .80 + r[0] * .24 + (fine - .5) * .16)
        c = g.mix(c, "#8D8A82", halo * .55)
        c = g.mix(c, "#54534F", (v1 * .75).max(v2 * .6).max(v3 * .35))
        c = g.mix(c, "#A87B42", v2 * g.noise(p, .7, 2).step(.50, .66) * .6)
    # wear: rounded edges, chips, scratches, dull walking areas
    chip = g.tcells(38).step(.42, .16) * d.step(.20, .05) * g.tnoise(9, detail=2).step(.52, .60)
    joint = d.step(.050, .022)
    edge = d.step(.0, .16)
    pits = g.tcells(120).step(.22, .10) * g.tnoise(12, detail=2).step(.50, .64)
    walk = g.tnoise(4, detail=5, rough=.62).step(.38, .66)
    smear = g.tnoise(30, 9, detail=5, rough=.65)
    scr = (g.tnoise(5, 60, detail=3, warp=.5) - .5).abs().step(.006, 0) + (g.tnoise(70, 6, detail=3, warp=.4) - .5).abs().step(.005, 0)
    scr = scr.clamp() * g.tnoise(7, detail=2).step(.46, .62)
    dirt = g.mix("#17130E", "#4A3F30", g.tnoise(60, detail=4).step(.35, .7))
    c = g.mix(c, "#7C7868" if dark else "#D8CDB6", chip * .55)
    c = g.mix(c, dirt, joint * .95)
    c = g.mix(c, dirt, d.step(.14, .03) * .45 * g.tnoise(20, detail=4).step(.35, .65))
    rough = .13 + walk * .17 + (smear - .5) * .16 + scr * .22 + r[1] * .05 + pits * .3
    rough = rough.max(chip * .75).max(joint * .92).max(d.step(.10, .03) * .5).clamp()
    tilt = lx * (r[1] - .5) * .016 + ly * (r[0] - .5) * .016 + r[2] * .012
    h = edge * .035 + tilt + joint * -.060 - chip * .030 - pits * .006 - scr * .0012 + (g.tnoise(9, detail=3) - .5) * .010 - v1 * .002
    return c, rough, 0.0, h


def floor_dark(g): return _marble(g, True)
def floor_pale(g): return _marble(g, False)


def wall_plaster(g):
    broad = g.tnoise(4, detail=6, rough=.6)
    trowel = g.tnoise(7, 11, detail=6, rough=.6, warp=1.6)
    fade = g.tnoise(3, 2.4, detail=7, rough=.62)
    grain, sand = g.tnoise(130, detail=3, rough=.6), g.tnoise(260, detail=2, rough=.7)
    c = g.mix("#0B2844", "#1A4B6C", broad.step(.32, .68))
    c = g.mix(c, "#2F6F8A", trowel.step(.54, .74) * .12)
    c = g.mix(c, "#3C6A80", fade.step(.53, .70) * .50)                                       # paint faded by a century of daylight
    c = g.mix(c, "#061C2C", g.tnoise(5, 1.6, detail=6, rough=.65).step(.54, .70) * .55)      # long old water stains
    c = g.mix(c, "#45565B", g.tnoise(11, detail=7, rough=.68).step(.55, .72) * .40)          # rubbed, dusty places
    c = g.shade(c, .74 + grain * .34 + sand * .18)
    # cracks: the zero line of a rough noise, only here and there, thick and thin
    line = (g.tnoise(2.6, detail=9, rough=.56, warp=.3) - .5).abs()
    gate = g.tnoise(3, detail=3)
    crack = line.step(.0030, .0006) * gate.step(.50, .60)
    fine = (g.tnoise(9, detail=5, rough=.6, warp=.6) - .5).abs().step(.006, 0) * g.tnoise(4, detail=2).step(.52, .62)
    near = line.step(.045, .0) * gate.step(.50, .62)
    small, large = g.tnoise(13, detail=6, rough=.62) + near * .10, g.tnoise(4.6, detail=8, rough=.60) + near * .06
    flake = small.step(.672, .684).max(large.step(.688, .694))
    lip = small.step(.640, .672).max(large.step(.672, .688)) * (1 - flake)
    under = g.mix("#7F7768", "#B9AD96", g.tnoise(40, detail=4).step(.3, .7))
    c = g.mix(c, "#4F8494", lip * .35)
    c = g.mix(c, under, flake)
    c = g.mix(c, "#0A1416", (crack * .8 + fine * .5).clamp() * .8)
    rough = (.66 + (broad - .5) * .30 + flake * .25 + crack * .3 + (sand - .5) * .10).clamp()
    h = (broad - .5) * .07 + (trowel - .5) * .020 + (grain - .5) * .016 + (sand - .5) * .009 \
        - flake * .050 + lip * .010 - crack * .035 - fine * .020
    return c, rough, 0.0, h


COURSES = ((1.5, 4), (1.0, 5), (1.5, 3), (1.0, 6), (1.75, 4), (1.25, 5))        # height in studs and blocks in 8 studs, from the floor up


def wall_stone(g):
    """Dressed grey limestone in six courses of different height: flat faces, thin joints, chisel marks, knocked corners."""
    y, gt, low = g.v * 8, [], 0.0
    for hgt, _ in COURSES[:-1]:
        low += hgt
        gt.append(g.math("GREATER_THAN", y, low))

    def per_row(vals):
        out = g.math("ADD", vals[0], 0.0)
        for a, b, t in zip(vals, vals[1:], gt):
            out = out + (b - a) * t
        return out
    foot = [sum(q[0] for q in COURSES[:i]) for i in range(len(COURSES))]
    row, hgt = per_row(range(6)), per_row([q[0] for q in COURSES])
    nx, fy = per_row([q[1] for q in COURSES]), y - per_row(foot)
    x = g.u * nx + per_row((.0, .37, .71, .22, .55, .84))
    sx, fx = per_row([8 / q[1] for q in COURSES]), x.fract()
    r = g.hash(x.floor().mod(nx) + .5, row + .5, 3.5)
    q = g.hash(x.floor().mod(nx) + .5, row + .5, 9.5)
    lx, ly = (fx - .5) * sx, fy - hgt * .5
    ex, ey = fx.min(1 - fx) * sx, fy.min(hgt - fy)
    d = ex.min(ey) + (g.tnoise(30, detail=4) - .5) * .022
    p = g.vec(lx + r[0] * 90, ly + r[1] * 90, r[2] * 50)
    lump, rug = g.noise(p, .8, 6, .58, .3), g.noise(p, 4.0, 7, .66, .2)
    bed = g.noise(g.vec(lx * .5 + r[0] * 70, ly * 3.2 + r[1] * 40, r[2] * 9), 1.6, 6, .6, .25)      # layers of the old sea floor
    grit = g.noise(p, 38, 3, .65)
    pits = g.cells(p, 12).step(.24, .10) * g.noise(p, 2.2, 2).step(.50, .64)
    # every block was dressed by another hand: direction, width and depth of the chisel rows
    a = (r[2] - .5) * 2.2 + 1.2
    row_ = lx * a.cos() + ly * a.sin()
    tool = ((row_ * (30 + q[0] * 26) + (rug - .5) * 5).sin() * .5 + .5) * g.noise(p, 1.7, 4).step(.36, .60) * q[1].step(.15, .8)
    chip = g.cells(p, 4.4).step(.40, .20) * (ex + ey * .8).step(.34, .05) * q[2].step(.35, .45)          # corners
    nick = g.tcells(64).step(.36, .16) * d.step(.10, .02) * g.tnoise(12, detail=2).step(.50, .60)        # edges
    chip = chip.max(nick)
    c = g.mix("#4A5058", "#868888", (lump * .40 + bed * .35 + rug * .25).step(.34, .66))
    c = g.mix(c, "#8C7C62", r[1].step(.55, 1) * .22 + g.noise(p, .7, 3).step(.52, .72) * .14)
    c = g.shade(c, .72 + r[0] * .34 + (grit - .5) * .34 + (tool - .5) * .10)
    c = g.mix(c, "#2B3036", pits * .6)
    c = g.mix(c, "#A09C92", chip * .45)
    joint = d.step(.045, .015)
    c = g.mix(c, g.mix("#34332F", "#777063", g.tnoise(70, detail=4, rough=.7).step(.3, .7)), joint)
    c = g.mix(c, "#15181A", d.step(.16, .03) * .15 * g.tnoise(14, detail=4).step(.3, .65))
    c = g.mix(c, "#20262B", g.tnoise(6, 2.2, detail=7, rough=.64).step(.54, .72) * .32)                 # grey water runs over all blocks
    rough = (.62 + (rug - .5) * .35 + joint * .25 + chip * .15 - q[0] * .06).clamp()
    face = d.step(.012, .060)
    h = face * .060 + (lump - .5) * .075 * face + (rug - .5) * .085 * face + tool * .015 - pits * .028 - chip * .065 \
        + (grit - .5) * .010 + (lx * (q[0] - .5) + ly * (q[1] - .5)) * .030 + r[2] * .035 * face + (g.tnoise(50, detail=4) - .5) * .02 * joint
    return c, rough, 0.0, h


def walnut(g):
    n, size = 4, 4.0
    x = g.u * n
    i, f = x.floor(), x.fract()
    r = g.hash(i + .5, 3.5, 1.5)
    a = g.v * math.tau
    # position: across the board x, along it a slow circle so the grain meets itself
    def pos(sx, sv):
        k = sv / math.tau
        return g.vec((f - .5) * sx + r[0] * 40, a.cos() * k + r[1] * 30, a.sin() * k + r[2] * 30)
    bend = g.noise(pos(1.1, 1.3), 1, 3, .45)
    ring = ((f - .5) * 4.5 + bend * 7.0 + r[0] * 5) * 3.6
    ring = ring.fract()
    ring = ring.step(0, .75) * ring.step(1, .88)
    fibre = g.noise(pos(60, 5), 1, 4, .65)
    pore = g.noise(pos(120, 12), 1, 2, .5).step(.60, .70)
    fig = g.noise(pos(2, 7), 1, 3, .5)
    c = g.mix("#2A140B", "#6E3E20", (ring * .26 + fibre * .74).step(.22, .74))
    c = g.mix(c, "#8A5229", fig.step(.5, .75) * .35)
    c = g.shade(c, .68 + r[1] * .55)
    c = g.mix(c, "#160A06", pore * .75)
    d = f.min(1 - f) * (size / n)
    gap = d.step(.018, .007)
    c = g.mix(c, "#0A0503", gap)
    wear = d.step(.05, .015) * g.tnoise(18, detail=4).step(.45, .65)
    c = g.mix(c, "#A9713F", wear * .45)
    wax = g.tnoise(6, detail=5, rough=.65)
    rough = (.30 + (wax - .5) * .40 + pore * .25 + gap * .5 + (fibre - .5) * .15).clamp()
    dent = g.tcells(17).step(.30, .0) * g.tnoise(6, detail=2).step(.54, .64)
    h = d.step(0, .045) * .022 - gap * .03 - pore * .0035 + (fibre - .5) * .006 + (ring - .5) * .003 - dent * .010 \
        + (f - .5) * (r[2] - .5) * .02
    return c, rough, 0.0, h


def _scratches(g, n=1.0):
    s = (g.tnoise(4, 70 * n, detail=3, warp=.6) - .5).abs().step(.008, 0) * g.tnoise(6, detail=2).step(.46, .60)
    t = (g.tnoise(80 * n, 5, detail=3, warp=.6) - .5).abs().step(.007, 0) * g.tnoise(7, detail=2).step(.48, .62)
    return (s + t).clamp()


def _fingers(g):
    """Fingerprints: fine loops inside a few soft spots."""
    q = g.tnoise(9, detail=1.5, warp=.5)
    spot = g.tcells(6).step(.36, .26)
    return ((q * 260).sin() * .5 + .5) * spot


def brass(g):
    tar = g.tnoise(5, detail=7, rough=.66, warp=.5)
    scr, fin = _scratches(g), _fingers(g)
    c = g.mix("#C98F2E", "#F0C565", g.tnoise(3, detail=4).step(.35, .65))
    c = g.mix(c, "#6B4416", tar.step(.50, .74) * .75)
    c = g.mix(c, "#3A2A14", g.tcells(46).step(.24, .10) * tar.step(.48, .62) * .8)
    c = g.mix(c, "#FFE09A", scr * .35)
    rough = (.21 + tar.step(.44, .74) * .30 + scr * .14 + fin * .10 + (g.tnoise(40, detail=3) - .5) * .12).clamp()
    metal = .9 - tar.step(.58, .78) * .25
    h = (g.tnoise(7, detail=3) - .5) * .018 - scr * .0016 - g.tcells(30).step(.22, .06) * .006 * g.tnoise(8).step(.5, .6)
    return c, rough, metal, h


def bronze(g):
    pat = g.tnoise(4.5, detail=8, rough=.68, warp=.7)
    run = g.tnoise(16, 3, detail=6, rough=.62)
    m = (pat * .65 + run * .35).step(.515, .575)
    crust = g.tnoise(60, detail=4, rough=.7)
    c = g.mix("#2E1D11", "#7A5128", g.tnoise(6, detail=5).step(.3, .7))
    c = g.mix(c, "#B07C3E", _scratches(g, .8) * .5)
    v = g.mix("#1E5A4E", "#66AE97", crust.step(.32, .70))
    c = g.mix(c, "#15120E", (pat * .65 + run * .35).step(.475, .515) * (1 - m) * .6)
    c = g.mix(c, v, m * .88)
    rough = (.34 + (crust - .5) * .2 + m * .42).clamp()
    metal = .88 - m * .80
    h = (g.tnoise(8, detail=4) - .5) * .040 + m * .008 + (crust - .5) * .014 * (m + .25) - g.tcells(34).step(.26, .05) * .012 * g.tnoise(9).step(.48, .6)
    return c, rough, metal, h


def iron(g):
    ham = g.tcells(13, feature="SMOOTH_F1")
    rust = g.tnoise(7, detail=8, rough=.68).step(.57, .66)
    fine = g.tnoise(70, detail=4, rough=.65)
    c = g.mix("#15181C", "#3C4249", (ham * .22 + fine * .78).step(.25, .66))
    c = g.mix(c, "#7D4A28", rust * fine.step(.30, .60) * .85)
    c = g.mix(c, "#7E868C", _scratches(g) * .35)
    rough = (.42 + (fine - .5) * .3 + rust * .38).clamp()
    h = (.6 - ham) * -.055 + (fine - .5) * .008 + rust * fine * .012
    return c, rough, .82 - rust * .7, h


def velvet(g):
    pile = g.tnoise(170, 120, detail=2, rough=.7)
    crush = g.tnoise(5, 3, detail=5, rough=.55, warp=1.6)
    lay = g.tnoise(22, 9, detail=4, rough=.6, warp=.6)
    k = (crush * .7 + lay * .3).step(.28, .70)
    c = g.mix("#4A070E", "#86101B", k)
    c = g.shade(c, .62 + pile * .80)
    c = g.mix(c, "#C9474A", k * pile.step(.5, .8) * .30)
    h = (pile - .5) * .020 + (crush - .5) * .07 + (lay - .5) * .02
    return c, (.94 - k * .16).clamp(), 0.0, h


def ceramic(g):
    def net(s, w):
        return (g.tcells(s, feature="DISTANCE_TO_EDGE") + (g.tnoise(s * 3, detail=3) - .5) * .05).abs().step(w, .0)
    c1, c2 = net(15, .015), net(40, .024) * g.tnoise(5, detail=2).step(.42, .60)
    pool = g.tnoise(5, detail=5, rough=.55)
    c = g.mix("#0B2C6E", "#2F6FC0", pool.step(.30, .70))
    c = g.mix(c, "#7FB7DE", g.tnoise(9, 3, detail=5, warp=.8).step(.56, .76) * .55)
    c = g.shade(c, .9 + (g.tnoise(90, detail=2) - .5) * .35)
    c = g.mix(c, "#0A1430", (c1 * .85).max(c2 * .55))
    spots = g.tcells(24).step(.13, .08)
    c = g.mix(c, "#2B1C12", spots * .8)
    rough = (.09 + (g.tnoise(12, detail=5) - .5) * .12 + c1 * .30 + c2 * .15 + spots * .3).clamp()
    h = (pool - .5) * .045 + (g.tnoise(18, detail=2) - .5) * .008 - c1 * .004 - c2 * .002 - spots * .008
    return c, rough, 0.0, h


def raw_plaster(g):
    lump = g.tnoise(6, detail=8, rough=.62)
    drag = g.tnoise(7, 22, detail=6, rough=.62, warp=1.6)
    b1 = (g.tcells(26) + (g.tnoise(40, detail=3) - .5) * .35).step(.17, .05) * g.tnoise(6, detail=2).step(.42, .58)
    b2 = (g.tcells(70) + (g.tnoise(120, detail=2) - .5) * .2).step(.24, .08) * g.tnoise(9, detail=2).step(.40, .55)
    grain = g.tnoise(150, detail=2, rough=.7)
    c = g.mix("#D98C82", "#F2B9AC", (lump * .75 + drag * .25).step(.26, .74))
    c = g.mix(c, "#F8DDD3", grain.step(.52, .75) * .55)
    c = g.mix(c, "#A85A55", b1.max(b2) * .7)
    h = (lump - .5) * .12 + (drag - .5) * .05 - b1 * .040 - b2 * .014 + (grain - .5) * .010
    return c, (.90 + (grain - .5) * .15).clamp(), 0.0, h


def _globe(g):
    lon, lat = g.u * math.tau, (g.v - .5) * math.pi
    return g.vec(lat.cos() * lon.cos(), lat.cos() * lon.sin(), lat.sin())


def moon(g):
    """Only the half that looks to the hall (-Y), so the whole picture is used for what you can see."""
    lon, lat = (g.u + 1) * math.pi, (g.v - .5) * math.pi
    p = g.vec(lat.cos() * lon.cos(), lat.cos() * lon.sin(), lat.sin())
    h, ray, w = 0.0, 0.0, g.noise(p, 9, 5, .6)
    for scale, deep, keep in ((2.3, .060, .55), (4.5, .040, .5), (9, .024, .42), (18, .013, .36), (36, .007, .3), (72, .0035, .3)):
        s = g._seed()
        dist = g.cells(p, scale, w=s) + (w - .5) * .10
        n = g.nt.nodes.new("ShaderNodeSeparateColor")
        g.nt.links.new(g.cells(p, scale, w=s, out="Color").s, n.inputs[0])
        have = E(g, n.outputs[0]).step(1 - keep - .02, 1 - keep)
        rad = .22 + E(g, n.outputs[1]) * .20
        q = dist / rad
        bowl = (q * q - 1).min(0) * 1.0
        rim = ((q - 1.03).abs() * -5.5 + 1).max(0) ** 2 * .55
        peak = q.step(.20, .0) * .35
        h = h + (bowl + rim + peak) * have * deep
        ray = ray + q.step(3.4, .9) * have * E(g, n.outputs[2]).step(.72, .80) * (.35 if scale < 10 else .12)
    sea = g.noise(p, 1.25, 6, .55, .4).step(.47, .58)
    streak = g.noise(p, 14, 6, .7)
    h = h * (1 - sea * .45) + (g.noise(p, 5, 8, .65) - .5) * .05 * (1 - sea * .7) + (streak - .5) * .012
    c = g.mix("#A7ABA8", "#E9E6DA", streak.step(.3, .7))
    c = g.mix(c, "#4E5A62", sea * .80)
    c = g.mix(c, "#FFFDF2", (ray * streak.step(.35, .65)).clamp() * .55)
    return c, .95, 0.0, h


def night_sky(g):
    """One quarter of the way round (u) and 10 degrees under to 80 degrees over the horizon (v). kit.sky repeats it 4 times.
    The soft light in the middle (u .5, 11 degrees up) is where the moon stands."""
    a, up = g.u * math.tau, g.v * 90 - 10
    c = g.mix("#0D2744", "#020812", up.step(-6, 48))
    x, y = (g.u - .5) * 90, up - 11
    r = (x * x + y * y).sqrt()
    glow = r.step(30, 6)
    c = g.mix(c, "#1D4468", glow * .55)
    around = lambda s, k: g.vec(a.cos() * s, a.sin() * s, up * k + a.sin() * .35)
    big = g.noise(around(.42, .085), 1.0, 9, .56, .35)                   # long bands of cloud
    band = big.step(.46, .66)
    edge = big.step(.47, .55) * (1 - big.step(.55, .68))               # thin, pale edge in the moonlight
    c = g.mix(c, "#050F1E", band * .65)
    c = g.mix(c, "#6E93B4", edge * (glow * .50 + .06))
    return c, 1.0, 0.0, up * 0                                          # the stars are drawn in bake_material


MOON_SUN = (-.86, -.30, .34)
MATS = {   # size = studs per repeat, px = pixels, dirt = how much the hollows get darker
    "floor_dark":   dict(f=floor_dark, size=10, px=1024, dirt=.25),
    "floor_pale":   dict(f=floor_pale, size=10, px=1024, dirt=.35),
    "wall_plaster": dict(f=wall_plaster, size=10, px=1024, dirt=.40),
    "wall_stone":   dict(f=wall_stone, size=8, px=1024, dirt=.45),
    "walnut":       dict(f=walnut, size=4, px=1024, dirt=.3),
    "brass":        dict(f=brass, size=4, px=512, dirt=.3),
    "bronze":       dict(f=bronze, size=4, px=512, dirt=.5),
    "iron":         dict(f=iron, size=4, px=512, dirt=.4),
    "velvet":       dict(f=velvet, size=4, px=512, dirt=.4),
    "ceramic":      dict(f=ceramic, size=4, px=1024, dirt=.1),
    "raw_plaster":  dict(f=raw_plaster, size=4, px=512, dirt=.5),
    "moon":         dict(f=moon, size=3.1416, px=1024, dirt=.5, only_color=True),
    "night_sky":    dict(f=night_sky, size=6.283, px=1024, dirt=0, only_color=True),
}


# ------------------------------------------------------------------ baking
def _cycles(samples):
    try:
        import cycles
        cycles.register()
    except Exception:
        pass  # already there
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.device, s.cycles.samples = "CPU", samples
    s.cycles.use_denoising = False
    s.cycles.use_adaptive_sampling = False
    s.render.threads_mode, s.render.threads = "FIXED", THREADS
    s.render.bake.margin = 8
    return s


def _pixels(img):
    w, h = img.size
    a = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(a)
    return a.reshape(h, w, 4)[::-1, :, :3].astype(np.float64)     # row 0 = top


def _principled(m):
    return next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")


def bake_material(name):
    """Bake one entry of MATS to its picture files."""
    spec = MATS[name]
    w, h = spec["px"], spec.get("py", spec["px"])
    old = bpy.context.scene
    me = bpy.data.meshes.new("_bake")
    me.from_pydata([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new(name="UVMap")
    for i, q in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
        uv.data[i].uv = q
    ob = bpy.data.objects.new("_bake", me)
    old.collection.objects.link(ob)
    m = bpy.data.materials.new("_bake")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    c, r, k, z = spec["f"](G(nt))
    out, em = nt.nodes.new("ShaderNodeOutputMaterial"), nt.nodes.new("ShaderNodeEmission")
    nt.links.new(em.outputs[0], out.inputs[0])
    pack = nt.nodes.new("ShaderNodeCombineXYZ")
    for i, q in enumerate((r, k, z * 5 + .5)):
        if isinstance(q, E):
            nt.links.new(q.s, pack.inputs[i])
        else:
            pack.inputs[i].default_value = q
    me.materials.append(m)
    img = bpy.data.images.new("_bake", w, h, float_buffer=True, alpha=False, is_data=True)
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = img
    nt.nodes.active = t
    _cycles(4)
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    res = []
    for s in (c.s, pack.outputs[0]):
        nt.links.new(s, em.inputs[0])
        bpy.ops.object.bake(type="EMIT")
        res.append(_pixels(img))
    col, rkh = res
    z = (rkh[..., 2] - .5) / 5
    px = w / spec["size"]
    if spec["dirt"]:
        # hollows get darker, high edges a touch lighter: small and middle size
        for rad in (.04, .16):
            hi = z - blur(z, rad * px)
            hi = np.clip(hi / (hi.std() * 2.5 + 1e-9), -1, 1)
            col = col * np.where(hi < 0, 1 + hi * spec["dirt"] * .6, 1 + hi * spec["dirt"] * .22)[..., None]
    if name == "moon":                              # sunlight is part of the picture: the moon needs no lamp
        n = normal_from_height(z * 2.6, spec["size"]) * 2 - 1
        lat = (.5 - (np.arange(h) + .5) / h)[:, None] * math.pi
        lon = ((np.arange(w) + .5) / w + 1)[None] * math.pi
        n[..., 0] /= np.maximum(np.cos(lat), .15)
        n /= np.linalg.norm(n, axis=-1, keepdims=True)
        east = np.stack([-np.sin(lon) + 0 * lat, np.cos(lon) + 0 * lat, 0 * lon * lat], -1)
        north = np.stack([-np.sin(lat) * np.cos(lon), -np.sin(lat) * np.sin(lon), np.cos(lat) + 0 * lon], -1)
        out_ = np.stack([np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat) + 0 * lon], -1)
        nn = east * n[..., :1] + north * n[..., 1:2] + out_ * n[..., 2:]
        sun = np.array(MOON_SUN) / np.linalg.norm(MOON_SUN)          # a fat half moon: about a third lies in blue-black shadow
        day = np.clip(nn @ sun, 0, 1) ** .8 * np.clip((out_ @ sun) * 5 + .6, 0, 1)
        col = col * (day[..., None] * 1.15 * np.array([1, .97, .90]) + np.array([.010, .020, .040]))
        limb = np.clip(1 + out_ @ np.array([.12, .99, 0]), 0, 1) ** 5                         # thin veil of light at the edge, seen from the hall
        col = col + limb[..., None] * np.array([.16, .30, .46]) * (.25 + .75 * np.clip(out_ @ sun + .45, 0, 1))[..., None]
    if name == "night_sky":                         # stars: many small, few large, weaker behind a cloud
        rng, lum = np.random.default_rng(8), blur(col.sum(-1), 3)
        for _ in range(520):
            x, y, k = rng.integers(0, w), rng.integers(6, h - 6), rng.random() ** 3
            yy, xx = np.mgrid[-5:6, -5:6]
            dot = np.exp(-(xx ** 2 + yy ** 2) / (2 * (.55 + .75 * k) ** 2)) * (.30 + .9 * k) * np.clip(1.4 - lum[y, x] * 2.2, .1, 1)
            tint = np.array([1, .93, .80] if rng.random() < .25 else [.86, .95, 1])
            col[np.ix_((y + yy[:, 0]) % h, (x + xx[0]) % w)] += dot[..., None] * tint
    save(name, "color", to_srgb(col))
    if not spec.get("only_color"):
        save(name, "normal", normal_from_height(z, spec["size"]))
        save(name, "roughness", rkh[..., :1], True)
        kk = rkh[..., 1:2]
        save(name, "metalness", kk if kk.std() > .003 else kk[:16, :16], True)
    bpy.data.objects.remove(ob)
    bpy.data.materials.remove(m)
    bpy.data.images.remove(img)
    print("BAKED", name, f"relief {np.ptp(z):.3f} studs", flush=True)


# ------------------------------------------------------------------ brick trim sheets
CELL = 64
FAMILY = {   # five shades, dark to light, and the kind of surface
    "MARBLE": ("bricks_hall", 0, "stone", ["#766E5E", "#A09682", "#C5BBA6", "#E1D9C7", "#F8F4E9"]),
    "SLATE":  ("bricks_hall", 1, "stone", ["#0B2733", "#123F4F", "#1C5A6C", "#2E7B8C", "#58A3AE"]),
    "WALNUT": ("bricks_hall", 2, "wood",  ["#220C07", "#38160D", "#552415", "#763720", "#98522F"]),
    "GOLD":   ("bricks_metal", 0, "gold", ["#7A4708", "#B47212", "#E09C20", "#F6BE40", "#FFE28E"]),
    "BRONZE": ("bricks_metal", 1, "bronze", ["#3A2212", "#5E3A1C", "#84562A", "#A87238", "#CB9650"]),
    "IRON":   ("bricks_metal", 2, "iron", ["#14181E", "#232A32", "#37414B", "#525E69", "#7B8892"]),
    "LAPIS":  ("bricks_glaze", 0, "glaze", ["#0A1F6B", "#12379E", "#1D55CC", "#3A7FE8", "#7DB4F7"]),
    "AMETHYST": ("bricks_glaze", 1, "glaze", ["#1C0A3E", "#321163", "#4C1D8E", "#6B34B8", "#9A68DC"]),
    "IVORY":  ("bricks_glaze", 2, "glaze", ["#A5937A", "#CDBDA0", "#E8DCC2", "#F7F0DE", "#FFFDF4"]),
    "CLAY":   ("bricks_earth", 0, "clay", ["#6E2A12", "#96401B", "#BC5626", "#D66D34", "#F09A5E"]),
    "LEAF":   ("bricks_earth", 1, "satin", ["#0C3A1C", "#155B27", "#268235", "#4BA83F", "#8ACB52"]),
    "RED":    ("bricks_earth", 2, "satin", ["#560A10", "#860F17", "#B81A1E", "#DD352B", "#F56A4C"]),
    "NAVY":   ("bricks_cloth", 0, "cloth", ["#121C40", "#1C2C5E", "#2A4180", "#3D5AA2", "#6480C2"]),
    "SKIN":   ("bricks_cloth", 1, "satin", ["#7C452B", "#A5643F", "#C98559", "#E3A578", "#F5C69C"]),
    "OCHRE":  ("bricks_cloth", 2, "stone", ["#7A4E12", "#A8721C", "#D1982E", "#EBBB4F", "#FADB86"]),
    "GLOW":   ("bricks_sign", 0, "satin", ["#D4590A", "#EE8410", "#FDAE22", "#FFD056", "#FFF0B8"]),
    "PINK":   ("bricks_sign", 1, "satin", ["#A32452", "#CC3568", "#EC5585", "#FF82A6", "#FFB6CB"]),
    "MINT":   ("bricks_sign", 2, "satin", ["#086A50", "#0E9570", "#1FBF90", "#56DEB2", "#A8F5D8"]),
    # one own sheet for a figure and one for the ring vase: every part and every shard is then ONE mesh with ONE sheet (few draw calls)
    "CUR_FEATHER": ("curator_bricks", 0, "feather", ["#4A2812", "#7E4A1F", "#7E4A1F", "#B57A34", "#E6B764"]),
    "CUR_COAT": ("curator_bricks", 1, "coat", ["#160D0A", "#160D0A", "#2C1A12", "#2C1A12", "#2C1A12"]),
    "CUR_GREEN": ("curator_bricks", 2, "patina", ["#0A2E28", "#13493E", "#13493E", "#1F6855", "#3C8F76"]),
    "CUR_VEST": ("curator_bricks", 2, "feather", ["#B89A5C", "#B89A5C", "#DCC48A", "#DCC48A", "#DCC48A"]),
    "CUR_GOLD": ("curator_bricks", 2, "gold", ["#F2B62E"] * 5),
    "CUR_IVORY": ("curator_bricks", 2, "satin", ["#FFFBEA"] * 5),
    "CUR_IRON": ("curator_bricks", 2, "iron", ["#0C0D10"] * 5),
    "CUR_TONGUE": ("curator_bricks", 2, "satin", ["#A2352A"] * 5),
    "RING_CLAY": ("vase_bricks", 0, "clay", ["#6E2209", "#A03A10", "#CC5318", "#E86E2A", "#FA9A58"]),
    "RING_BLACK": ("vase_bricks", 1, "glaze", ["#08090C", "#111419", "#1C2027", "#2B313A", "#454D58"]),
    "RING_GOLD": ("vase_bricks", 2, "gold", ["#7A4708", "#B47212", "#E09C20", "#F6BE40", "#FFE28E"]),
}
# families that share the 16 rows of a small sheet: shade 0..4 -> row
ROWS = {"CUR_FEATHER": (0, 1, 1, 2, 3), "CUR_COAT": (4, 4, 5, 5, 5), "CUR_GREEN": (6, 7, 7, 8, 9), "CUR_VEST": (10, 10, 11, 11, 11),
        "CUR_GOLD": (12,) * 5, "CUR_IVORY": (13,) * 5, "CUR_IRON": (14,) * 5, "CUR_TONGUE": (15,) * 5}
RAW = {"vase_bricks": "#E0DACD"}                    # a fake is white plaster inside
SHEETS = list(dict.fromkeys(f[0] for f in FAMILY.values()))
RAW_ROW = 15
STUDDED = {4: 0, 3: 4, 2: 7, 1: 9}     # strip length -> first cell in the row
PLAIN = {4: 10, 3: 10, 2: 14, 1: 14}
for _s in SHEETS:
    MATS[_s] = dict(size=None, px=1024, bricks=True)


def row_of(family, shade, raw=False):
    s = min(max(int(shade), 0), 4)
    return RAW_ROW if raw else ROWS[family][s] if family in ROWS else FAMILY[family][1] * 5 + s


def brick_uv(family, shade, length, studs=True, raw=False):
    """(u0, v0, u1, v1) of one brick side: length 1..4 cells, shade 0..4. raw = broken plaster of a fake."""
    row = row_of(family, shade, raw)
    x0 = (STUDDED if studs else PLAIN)[length]
    n = length if studs else {4: 4, 3: 4, 2: 2, 1: 2}[length]
    e = .75 / 1024
    return x0 / 16 + e, 1 - (row + 1) / 16 + e, (x0 + n) / 16 - e, 1 - row / 16 - e


def side_uv(family, shade, length, w, h, studs=True, raw=False):
    """UVs of the 4 corners (-1,-1) (1,-1) (1,1) (-1,1) of a brick side of w x h studs. Studs only where a cell is nearly square; every other
    side gets a plain strip, cut to its true proportions, so nothing is squeezed (tested in kit.check: at most 1.5)."""
    if studs and .7 <= w / h / length <= 1.4:
        a, b, c, d = brick_uv(family, shade, length, True, raw)
        return [(a, b), (c, b), (c, d), (a, d)]
    q = max(w, h) / min(w, h)
    k = 4 if q > 2.85 else 2
    a, b, c, d = brick_uv(family, shade, k, False, raw)
    f = q / k
    if f > 1.4:
        b = d - (d - b) / f
    elif f < .7:
        c = a + (c - a) * f
    return [(a, b), (c, b), (c, d), (a, d)] if w >= h else [(a, d), (a, b), (c, b), (c, d)]


def bake_bricks(sheet):
    """Draw one trim sheet. Grain, scratches, patina and crackle are taken from the baked surfaces."""
    n = 1024
    yy, xx = np.mgrid[0:n, 0:n] + .5
    cy = yy % CELL
    x0, ln, stud = np.zeros(n), np.ones(n), np.zeros(n)
    for table, st, lens in ((STUDDED, 1, (4, 3, 2, 1)), (PLAIN, 0, (4, 2))):
        for k in lens:
            a = slice(table[k] * CELL, (table[k] + k) * CELL)
            x0[a], ln[a], stud[a] = table[k] * CELL, k * CELL, st
    lx = xx - x0
    de = np.minimum(np.minimum(lx, ln - lx), np.minimum(cy, CELL - cy))              # to the brick edge
    sq = np.maximum(np.abs(lx % CELL - CELL / 2), np.abs(cy - CELL / 2))              # square rings round the stud
    ss = lambda a, lo, hi: (lambda t: t * t * (3 - 2 * t))(np.clip((a - lo) / (hi - lo), 0, 1))
    S = 15.5                                                                          # half width of the stud
    plate = ss(sq, S + .8, S - 1.6) * stud                                           # raised low square
    groove = np.exp(-((sq - S - 1.6) / 1.35) ** 2) * stud                             # thin line around it
    edge = ss(de, 0, 3.2)
    rim = np.exp(-((de - 3.0) / 1.5) ** 2)
    seam = ss(de, 1.7, .2)
    # no two studs alike: depth of the line, some studs rubbed flat, some corners knocked off (same places on all sheets, they share normals)
    r2 = np.random.default_rng(77)
    big = lambda a: np.repeat(np.repeat(a, CELL, 0), CELL, 1)
    deep = big(r2.uniform(.55, 1.05, (16, 16)))
    rub = big(np.where(r2.random((16, 16)) < .16, r2.uniform(.25, .55, (16, 16)), 1))
    plate, groove = plate * (.45 + .55 * rub), groove * deep * rub
    wob = blur(r2.standard_normal((n, n)), 2.2)
    wob /= wob.std()
    chip = np.zeros((n, n))
    ends = [(t[k] * CELL, (t[k] + k) * CELL) for t, ls in ((STUDDED, (4, 3, 2, 1)), (PLAIN, (4, 2))) for k in ls]
    for row in range(16):
        for xa, xb in ends:
            for cx in (xa, xb):
                for q in (0, 1):
                    if r2.random() < .22:
                        size, lean = r2.uniform(5, 11), r2.uniform(.6, 1.6)
                        d = np.abs(xx - cx) * lean + np.abs(yy - (row + q) * CELL) / lean + wob * 1.3
                        inside = (xx > xa) & (xx < xb) & (yy > row * CELL) & (yy < (row + 1) * CELL)
                        chip = np.maximum(chip, ss(d, size + 1.2, size - 1.2) * inside)
    height = edge * 2.6 + plate * 2.6 - groove * 1.1 - chip * 2.4                     # in pixels
    col, rough, metal = np.zeros((n, n, 3)), np.zeros((n, n)), np.zeros((n, n))
    grain = np.zeros((n, n))
    rng = np.random.default_rng(5)

    def tex(name, kind="color", turn=False, step=1):
        a = load(name, kind)
        a = a if a.ndim == 2 else a @ np.array([.3, .59, .11], np.float32)
        a = a.T if turn else a
        a = np.tile(a, (1024 // a.shape[0] * step, 1024 // a.shape[1] * step))[::step, ::step][:n, :n]
        return a - blur(a, 40), a
    fine = blur(rng.standard_normal((n, n)), .8)
    fine /= fine.std()
    soft = blur(rng.standard_normal((n, n)), 9)
    soft /= soft.std()
    fbm = sum(q / q.std() * k for q, k in ((blur(rng.standard_normal((n, n)), b_), k_) for b_, k_ in ((22, .6), (9, .6), (3.5, .5), (1.4, .4))))
    rows = {row_of(k, q): (f[2], f[3][q]) for k, f in FAMILY.items() if f[0] == sheet for q in range(5)}
    look = {"stone": (.36, 0), "wood": (.38, 0), "gold": (.25, .52), "bronze": (.34, .82), "iron": (.40, .8), "feather": (.40, .22), "coat": (.50, .10),
            "patina": (.52, .06), "glaze": (.10, 0), "clay": (.50, 0), "satin": (.36, 0), "cloth": (.72, 0), "raw": (.92, 0)}
    for row in range(16):
        y = slice(row * CELL, (row + 1) * CELL)
        raw = row not in rows
        kind, base = ("raw", RAW.get(sheet, "#EDA79B")) if raw else rows[row]
        c = np.array(lin(base))[None, None] * np.ones((CELL, n, 1))
        r, m = look[kind]
        r, m = np.full((CELL, n), r), np.full((CELL, n), m)
        f, s = fine[y], soft[y]
        var, bump = 1 + f * .018 + s * .035, f * .03
        if kind == "stone":
            var += fbm[y] * .075
            bump += fbm[y] * .35
            r += fbm[y] * .035
        elif kind == "wood":
            t, _ = tex("walnut", turn=True)
            var += t[y] * 2.8
            bump += t[y] * 3
            r += -t[y] * .5
        elif kind in ("gold", "iron", "bronze"):
            src = {"gold": "brass", "iron": "iron", "bronze": "iron"}[kind]
            t, _ = tex(src)
            q, _ = tex("brass", "roughness")
            var += t[y] * (.55 if kind == "gold" else 1.1)
            r += q[y] * .7 + s * .03
            bump += t[y] * .8
        elif kind in ("feather", "coat", "patina"):                # the curator: old bronze, calm, one colour per brick
            t, _ = tex("iron")
            var += t[y] * .5 + fbm[y] * (.055 if kind == "patina" else .03)
            r += fbm[y] * .03
            bump += t[y] * .6 + fbm[y] * .12
        elif kind == "glaze":
            t, _ = tex("ceramic")
            var += np.minimum(t[y], .02) * 1.6
            r += np.maximum(-t[y], 0) * 1.2 + s * .012
            bump += s * .10
        elif kind in ("clay", "raw"):
            t, _ = tex("raw_plaster")
            var += t[y] * (.7 if kind == "clay" else 1.0)
            bump += t[y] * 4
            r += t[y] * .2
        elif kind == "cloth":
            w = np.sin(xx[y] * math.pi / 2) * np.sin(yy[y] * math.pi / 2)
            var += w * .10
            bump += w * .25
        else:
            r += s * .03 + f * .012
        c = c * np.clip(var, .3, 1.7)[..., None]
        # thin darker line round the stud, dark seam, light worn edge, stud a bit lighter
        g = groove[y] * (.34 if raw else .62)
        c = c * (1 - g)[..., None] * (1 - seam[y] * .55)[..., None]
        c = c * (1 + rim[y] * .20 + plate[y] * .09)[..., None]
        k = chip[y] * (.22 if kind in ("stone", "clay", "patina") else -.30)
        c = c * (1 + k)[..., None]
        r = r + chip[y] * .15
        if kind in ("feather", "patina"):                          # green only in the deepest line
            p = np.clip(groove[y] * .28 + seam[y] * .22, 0, .4)
            c = c * (1 - p)[..., None] + np.array(lin("#1F5F50"))[None, None] * p[..., None]
        if kind == "bronze":                                       # patina sits in the hollows
            q, _ = tex("bronze", "roughness", step=2)
            p = np.clip(groove[y] * .22 + seam[y] * .30 + np.clip(q[y] * 2.2 - .32, 0, .55), 0, .7)
            c = c * (1 - p)[..., None] + np.array(lin("#3E8E78"))[None, None] * p[..., None]
            m, r = m * (1 - p), r + p * .35
        if kind in ("stone", "clay", "wood", "gold"):              # old dust in the hollows
            p = np.clip(groove[y] * .25 + seam[y] * .2, 0, 1)
            r = r + p * .5
        col[y], rough[y], metal[y], grain[y] = c, r, m, bump
    save(sheet, "color", to_srgb(col))
    save(sheet, "normal", normal_from_height(height + grain * edge, n))
    save(sheet, "roughness", np.clip(rough, .04, 1)[..., None], True)
    save(sheet, "metalness", metal[..., None], True)
    if sheet == "bricks_sign":                                      # where the lamp glass glows: a little less at seams and lines
        m = np.zeros((n, n))
        for q in range(5):
            m[q * CELL:(q + 1) * CELL] = .34 + .15 * q
        m *= (1 - .75 * np.clip(groove, 0, 1) - .85 * seam) * (.80 + .20 * plate)
        save(sheet, "emissive", np.where(yy < 5 * CELL, np.clip(m, 0, 1), 0)[..., None], True)
    print("BAKED", sheet, flush=True)


# ------------------------------------------------------------------ small pictures with alpha, and the sky of the game
def bake_extras():
    """light_beam: soft gradient for the Beam objects (moonlight in dusty air). moon_glow: thin halo on a flat card behind the moon."""
    im = lambda a, f: Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8), "RGBA").save(f"{TEX}/{f}.png", optimize=True)
    h, w = 64, 256
    v, u = (np.mgrid[0:h, 0:w] + .5) / np.array([h, w])[:, None, None]
    rng = np.random.default_rng(6)
    dust = blur(np.tile(rng.standard_normal((h, w)), (1, 1)), 7)
    a = 4 * v * (1 - v) * (1 - u) * np.minimum(u * 5, 1) * (1 + dust / dust.std() * .12)
    im(np.dstack([np.ones((h, w, 3)) * [.66, .83, .93], a]), "light_beam")
    n = 512
    y, x = (np.mgrid[0:n, 0:n] + .5) / n * 2 - 1
    r = np.hypot(x, y) * 1.5                                      # 1 = edge of the moon; the card is 1.5 moon radii wide
    side = np.clip(.55 - .60 * (x * .85 + y * .35) / np.maximum(np.hypot(x, y), .01), .10, 1)          # stronger on the lit side
    a = (np.exp(-np.clip(r - 1, 0, 9) / .035) * .55 + np.exp(-np.clip(r - 1, 0, 9) / .16) * .32) * side * np.clip((1.5 - r) * 4, 0, 1)
    im(np.dstack([np.ones((n, n, 3)) * [.62, .80, 1.0], a]), "moon_glow")


def bake_sky_faces(turn, px=1024):
    """The six pictures of a Roblox Sky object, taken from night_sky with the same mapping as kit.sky. turn = where the moon stands (0..1 round
    the hall, 0 = +X of Blender). Names say where the picture hangs: Ft = Blender +Y (behind the window), Bk -Y, Rt +X, Lf -X, Up, Dn.
    NOT CHECKED: Roblox may want Lf and Rt changed, or Up and Dn turned by 90 degrees."""
    src = to_linear(load("night_sky", "color").astype(np.float64))
    H, W = src.shape[:2]
    t, s = np.meshgrid((np.arange(px) + .5) / px * 2 - 1, 1 - (np.arange(px) + .5) / px * 2)          # right, up
    one = np.ones_like(t)
    for name, (x, y, z) in dict(Ft=(t, one, s), Bk=(-t, -one, s), Rt=(one, -t, s), Lf=(-one, t, s), Up=(t, -s, one), Dn=(t, s, -one)).items():
        e = np.degrees(np.arctan2(z, np.hypot(x, y)))
        u = (.5 - (np.arctan2(y, x) / math.tau - turn) * 4) % 1 * W - .5
        v = np.clip(1 - (e + 10) / 90, .002, .998) * H - .5
        i, j = np.floor(v).astype(int), np.floor(u).astype(int)
        fy, fx = (v - i)[..., None], (u - j)[..., None]
        g = lambda a, b: src[np.clip(a, 0, H - 1), b % W]
        c = (g(i, j) * (1 - fx) + g(i, j + 1) * fx) * (1 - fy) + (g(i + 1, j) * (1 - fx) + g(i + 1, j + 1) * fx) * fy
        top = np.clip((e[..., None] - 62) / 16, 0, 1)                # calm zenith: no streaks where all lines meet
        c = c * (1 - top) + np.array(lin("#020812")) * top
        c = np.where(e[..., None] < -9, np.array(lin("#0B2038")), c)
        save("sky_" + name, "color", to_srgb(c))
    print("BAKED sky_Ft Bk Lf Rt Up Dn", flush=True)


def alpha_map(file, emission=0.0, opacity=1.0):
    """Material of a flat card with an alpha picture (SurfaceAppearance AlphaMode Transparency, Beam or ParticleEmitter in the game)."""
    key = f"{file}|{emission:g}|{opacity:g}"
    m = bpy.data.materials.get(key)
    if m:
        return m
    m = bpy.data.materials.new(key)
    m.use_nodes = True
    nt, b = m.node_tree, _principled(m)
    t, uv = nt.nodes.new("ShaderNodeTexImage"), nt.nodes.new("ShaderNodeUVMap")
    t.image = bpy.data.images.load(f"{TEX}/{file}.png", check_existing=True)
    uv.uv_map = "UVMap"
    nt.links.new(uv.outputs[0], t.inputs[0])
    k = nt.nodes.new("ShaderNodeMath")                            # opacity = 1 - Transparency of the Beam
    k.operation, k.inputs[1].default_value = "MULTIPLY", opacity
    nt.links.new(t.outputs[1], k.inputs[0])
    nt.links.new(k.outputs[0], b.inputs["Alpha"])
    b.inputs["Roughness"].default_value, b.inputs["Specular IOR Level"].default_value = 1, 0
    if emission:
        b.inputs["Base Color"].default_value = (0, 0, 0, 1)
        nt.links.new(t.outputs[0], b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = emission
    else:
        nt.links.new(t.outputs[0], b.inputs["Base Color"])
    return m


# ------------------------------------------------------------------ the only material for pictures
def from_maps(name, emission=0.0, transparency=0.0):
    """Principled material from the four baked files, nothing else. emission > 0: the colour map also glows."""
    key = f"{name}|{emission:g}|{transparency:g}"
    m = bpy.data.materials.get(key)
    if m:
        return m
    if not path_of(name, "color"):
        raise FileNotFoundError(f"{name}: no baked maps in {TEX}. Known: {', '.join(MATS)}")
    m = bpy.data.materials.new(key)
    m.use_nodes = True
    m["maps"] = name
    nt = m.node_tree
    b = _principled(m)
    uv = nt.nodes.new("ShaderNodeUVMap")
    uv.uv_map = "UVMap"

    def pic(kind):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(path_of(name, kind), check_existing=True)
        t.image.colorspace_settings.name = "sRGB" if kind == "color" else "Non-Color"
        nt.links.new(uv.outputs[0], t.inputs[0])
        return t.outputs[0]
    col = pic("color")
    nt.links.new(col, b.inputs["Base Color"])
    if path_of(name, "metalness"):
        nt.links.new(pic("metalness"), b.inputs["Metallic"])
    if path_of(name, "normal"):
        nt.links.new(pic("roughness"), b.inputs["Roughness"])
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.uv_map = "UVMap"
        nt.links.new(pic("normal"), nm.inputs["Color"])
        nt.links.new(nm.outputs[0], b.inputs["Normal"])
    if emission:
        if path_of(name, "emissive"):                              # colour x mask x strength
            x = nt.nodes.new("ShaderNodeVectorMath")
            x.operation = "MULTIPLY"
            nt.links.new(col, x.inputs[0])
            nt.links.new(pic("emissive"), x.inputs[1])
            col = x.outputs[0]
        nt.links.new(col, b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = emission
    b.inputs["Alpha"].default_value = 1 - transparency
    return m


# ------------------------------------------------------------------ own maps for one hero prop
def _feed(m, what):
    """Send one input of the Principled shader straight to the output. Returns an undo function."""
    nt = m.node_tree
    b = _principled(m)
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output)
    was = out.inputs[0].links[0].from_socket
    em = nt.nodes.new("ShaderNodeEmission")
    s = b.inputs[what]
    if s.is_linked:
        nt.links.new(s.links[0].from_socket, em.inputs[0])
    else:
        q = s.default_value
        em.inputs[0].default_value = tuple(q) if hasattr(q, "__len__") else (q, q, q, 1)
    nt.links.new(em.outputs[0], out.inputs[0])

    def undo():
        nt.links.new(was, out.inputs[0])
        nt.nodes.remove(em)
    return undo


def bake_unique(objects, name, size=1024, ao=.5, low=None, samples=24):
    """See the text at the top. Returns the new object."""
    assert size <= 1024, "Roblox shows at most 1024 x 1024"
    coll = objects[0].users_collection[0]
    dep = bpy.context.evaluated_depsgraph_get()
    copies = []
    for o in objects:
        q = bpy.data.objects.new("_hi", bpy.data.meshes.new_from_object(o.evaluated_get(dep)))
        q.matrix_world = o.matrix_world.copy()
        coll.objects.link(q)
        copies.append(q)
    hidden = [(o, o.hide_render) for o in bpy.context.scene.objects if o not in copies and o is not low]
    for o, _ in hidden:
        o.hide_render = True
    bpy.ops.object.select_all(action="DESELECT")
    for q in copies:
        q.select_set(True)
    bpy.context.view_layer.objects.active = copies[0]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if len(copies) > 1:
        bpy.ops.object.join()
    hi = bpy.context.view_layer.objects.active
    ob = low or hi
    me = ob.data
    lay = me.uv_layers.new(name="_bake")
    me.uv_layers.active = lay
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=.006, rotate_method="AXIS_ALIGNED")
    bpy.ops.object.mode_set(mode="OBJECT")
    if low:
        me.materials.clear()
        me.materials.append(bpy.data.materials.new("_low"))
        me.materials[0].use_nodes = True
        hi.select_set(True)
    sc = _cycles(samples)
    bk = sc.render.bake
    bk.use_selected_to_active, bk.cage_extrusion, bk.max_ray_distance = bool(low), .08, .25
    img = bpy.data.images.new("_bake", size, size, float_buffer=True, alpha=False, is_data=True)
    nodes = []
    for m in {m for m in me.materials if m}:
        t = m.node_tree.nodes.new("ShaderNodeTexImage")
        t.image = img
        m.node_tree.nodes.active = t
        nodes.append((m, t))
    mats = {m for m in hi.data.materials if m}
    res = {}
    for key, what in (("color", "Base Color"), ("roughness", "Roughness"), ("metalness", "Metallic")):
        undo = [_feed(m, what) for m in mats]
        sc.cycles.samples = 4
        bpy.ops.object.bake(type="EMIT")
        res[key] = _pixels(img)
        for u in undo:
            u()
    bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT")
    res["normal"] = _pixels(img)
    if ao:
        sc.cycles.samples = samples
        bpy.ops.object.bake(type="AO")
        a = np.clip(_pixels(img)[..., :1], 0, 1)
        res["color"] = res["color"] * (1 - ao + ao * a ** .8)
    save(name, "color", to_srgb(res["color"]))
    save(name, "normal", res["normal"])
    save(name, "roughness", res["roughness"], True)
    k = res["metalness"]
    save(name, "metalness", k if k.std() > .003 else k[:16, :16], True)
    for m, t in nodes:
        m.node_tree.nodes.remove(t)
    bk.use_selected_to_active = False
    for q in [q.name for q in me.uv_layers if q.name != "_bake"]:
        me.uv_layers.remove(me.uv_layers[q])
    me.uv_layers[0].name = "UVMap"
    me.materials.clear()
    for img_ in list(bpy.data.images):        # a second bake with the same name must not show the old files
        if os.path.basename(img_.filepath).startswith(name + "_") and img_.name != img.name:
            img_.reload()
    me.materials.append(from_maps(name))
    me.polygons.foreach_set("material_index", [0] * len(me.polygons))
    if low:
        bpy.data.objects.remove(hi)
    bpy.data.images.remove(img)
    for o, h in hidden:
        o.hide_render = h or o in objects
    ob.name = me.name = name
    ob["maps"], ob["kind"] = name, "unique"
    MATS.setdefault(name, dict(size=None, px=size))
    print("BAKED", name, "from", len(objects), "objects", flush=True)
    return ob


if __name__ == "__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if sys.argv[1:] == ["extras"]:
        bake_extras()
        sys.exit()
    if sys.argv[1:] == ["tidy"]:
        tidy()
        print(f"textures folder: {total_mb():.1f} MB")
        sys.exit()
    want = sys.argv[1:] or [m for m in MATS if not MATS[m].get("bricks") and m not in SOURCES] + SHEETS
    for q in want:
        (bake_bricks if MATS[q].get("bricks") else bake_material)(q)
    print(f"textures folder: {total_mb():.1f} MB")
