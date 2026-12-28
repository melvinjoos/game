"""
smash.py - the inspector's hammer, and a fake vase at the moment it bursts. Read STYLE.md and kit.py first.

FUNCTIONS
    build_hammer(coll, origin, rotation_z)        steel head, walnut handle, leather grip, brass bands, 5 studs.
        ORIGIN = the middle of the grip (put the Roblox grip attachment there). Handle runs along Z, the head is at the
        top, the big striking face looks to the front (-Y).
    build_broken_vase(coll, origin, rotation_z, plinth=True, powder=True, separate=False)
        ORIGIN = floor under the plinth. A painted clay vase, broken like a pot: the lower third still stands with a jagged
        edge; five big curved shards with a thick wall fly out like a fan from the place of the hit, and at most seven small ones.
        Every broken edge and the inside are raw WHITE plaster, so everybody sees that it was fake.
        separate=True: every flying piece is ONE mesh with ONE sheet (vase_bricks) and its own middle; object["chunk"] is its number,
        object["fly"] the direction to push it.
    build_whole_vase(coll, origin, rotation_z, plinth=True)      the same vase before the hit, same cells, no hint.
    build_dust(coll, origin, eye)                 dust for a picture: flat cards that look at the camera, as Roblox does.
    build(coll, origin, rotation_z)               hammer lying in the air beside the broken vase: only an overview.
RUN     python smash.py bake                      makes the maps smash_*.png again (2 to 6 minutes)
        python smash.py hammer|burst|rest|scene [a] [b] [close] [big]   pictures (rest = whole vase, hammer leaning on the plinth)

MAPS    smash_bricks_*   brick trim sheet of the hammer: STEEL, LEATHER (PLASTER and the last row are left over from the first vase)
        vase_bricks_*    sheet of the vase, drawn by materials.py: RING_CLAY, RING_BLACK, RING_GOLD, last row = white plaster
        smash_powder     thin plaster powder on plinth and floor, colour map with alpha (SurfaceAppearance AlphaMode Transparency)
        smash_dust       flipbook 4 x 4 for a ParticleEmitter, pale grey with alpha

DUST IN ROBLOX (a proposal, not tried): ParticleEmitter in an Attachment in the middle of the vase, Texture smash_dust,
        FlipbookLayout Grid4x4, FlipbookMode OneShot, Emit(14) once, Lifetime 0.9-1.6, Speed 5-11, Drag 5, SpreadAngle 180,180,
        Size 0.8 -> 3.2, Transparency 0.35 -> 1, Rotation 0-360, RotSpeed -25..25, LightInfluence 1, LightEmission 0,
        Color #F4EEE4, Acceleration 0,-3,0.

        Splinters (part "Crumbs") are for pictures; in the game the ParticleEmitter does them.
NOT CHECKED  Nothing was seen in Roblox Studio.
"""
import math
import os
import random
import sys

import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit                                                       # noqa: E402
import materials as mt                                           # noqa: E402
from materials import FAMILY, MATS                               # noqa: E402
import treasures                                                 # noqa: E402  (Mosaic: bricks of mixed sizes)

SHEET = "smash_bricks"
FAMILY.setdefault("STEEL",   (SHEET, 0, "steel",   ["#29323C", "#43505D", "#61707F", "#8496A6", "#BACAD6"]))
FAMILY.setdefault("LEATHER", (SHEET, 1, "leather", ["#1C0D08", "#33190E", "#4F2A18", "#6F4027", "#91593A"]))
FAMILY.setdefault("PLASTER", (SHEET, 2, "plaster", ["#827B70", "#A29B90", "#BDB7AC", "#D2CDC3", "#E5E1D9"]))
MATS.setdefault(SHEET, dict(size=None, px=1024, bricks=True))
RAW = "#CDC7BC"
VASE = "vase_bricks"
DIRS = kit._DIR


# ------------------------------------------------------------------ maps
def _steel(g):
    """Forged and used: hammer marks, scratches, small dents, brown stains."""
    ham, fine = g.tcells(17, feature="SMOOTH_F1"), g.tnoise(64, detail=4, rough=.65)
    scr = mt._scratches(g, 1.3)
    stain = g.tnoise(6, detail=8, rough=.68, warp=.5).step(.53, .70)
    dent = g.tcells(26).step(.20, .05) * g.tnoise(7, detail=2).step(.50, .60)
    c = g.mix("#A2A2A2", "#CFCFCF", (ham * .35 + fine * .65).step(.25, .7))
    c = g.mix(c, "#6A5B4C", stain * fine.step(.3, .6) * .30)
    c = g.mix(c, "#FFFFFF", scr * .6)
    c = g.mix(c, "#3C3834", dent * .6)
    r = (.27 + (fine - .5) * .25 + stain * .20 + scr * .12 + dent * .2).clamp()
    return c, r, (.86 - stain * .3 - dent * .2).clamp(), (.6 - ham) * -.05 + (fine - .5) * .010 - scr * .004 - dent * .035


def _leather(g):
    pore = g.tcells(150, feature="DISTANCE_TO_EDGE").step(.0, .20)
    fold = g.tnoise(9, 20, detail=5, rough=.6, warp=1.0)
    wear = g.tnoise(5, detail=5, rough=.6).step(.48, .68)
    c = g.mix("#A6A6A6", "#D2D2D2", (pore * .35 + fold * .65).step(.2, .8))
    c = g.mix(c, "#F2E2D0", wear * pore * .45)
    return c, (.62 - wear * .22 + (1 - pore) * .15).clamp(), 0.0, pore * .005 + (fold - .5) * .05


def _gypsum(g):
    """Broken white plaster: lumps, sharp little ridges, air bubbles, grit."""
    lump, ridge = g.tnoise(6, detail=8, rough=.66), (g.tnoise(11, detail=6, rough=.6, warp=.9) - .5).abs()
    bub = (g.tcells(24) + (g.tnoise(50, detail=3) - .5) * .3).step(.20, .07) * g.tnoise(6, detail=2).step(.40, .56)
    pin = g.tcells(66).step(.22, .08) * g.tnoise(9, detail=2).step(.38, .55)
    grain = g.tnoise(150, detail=2, rough=.7)
    c = g.mix("#CFC8BC", "#FBF9F4", (lump * .8 + grain * .2).step(.25, .70))
    c = g.mix(c, "#8D8478", bub.max(pin * .7) * .7)
    c = g.mix(c, "#B9A98F", g.tnoise(4, detail=4).step(.58, .8) * .4)
    return c, (.92 + (grain - .5) * .12).clamp(), 0.0, (lump - .5) * .16 - ridge * .10 - bub * .045 - pin * .015 + (grain - .5) * .012


def bake(fresh=True):
    """Bake steel, leather and gypsum with Cycles into the scratch folder, then draw the brick sheet from them.
    fresh=False: use the Cycles pictures of the last time, only draw again (python smash.py redraw)."""
    final, tmp = mt.TEX, f"{kit.SCRATCH}/smash_src"
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mt.TEX = tmp
    try:
        src = {}
        for n, f, dirt in (("steel", _steel, .5), ("leather", _leather, .6), ("gypsum", _gypsum, .6)):
            MATS["_" + n] = dict(f=f, size=4, px=1024, dirt=dirt)
            if fresh or not os.path.exists(f"{tmp}/_{n}_metalness.png"):
                mt.bake_material("_" + n)
            src[n] = [mt.load("_" + n, k) for k in ("color", "normal", "roughness", "metalness")]
            del MATS["_" + n]
    finally:
        mt.TEX = final
    N, C = 1024, 64
    yy, xx = np.mgrid[0:N, 0:N] + .5
    cy = yy % C
    x0, ln, stud = np.zeros(N), np.ones(N), np.zeros(N)
    for table, st, lens in ((mt.STUDDED, 1, (4, 3, 2, 1)), (mt.PLAIN, 0, (4, 2))):
        for k in lens:
            a = slice(table[k] * C, (table[k] + k) * C)
            x0[a], ln[a], stud[a] = table[k] * C, k * C, st
    lx = xx - x0
    # edges and studs are a little uneven: chipped, not drawn with a ruler
    rng = np.random.default_rng(11)
    nz = lambda b: (lambda q: q / q.std())(mt.blur(rng.standard_normal((N, N)), b))
    wob = nz(5) * .35 + nz(2) * .25
    de = np.minimum(np.minimum(lx, ln - lx), np.minimum(cy, C - cy))
    sq = np.maximum(np.abs(lx % C - C / 2), np.abs(cy - C / 2))
    ss = lambda a, lo, hi: (lambda t: t * t * (3 - 2 * t))(np.clip((a - lo) / (hi - lo), 0, 1))
    brush = np.repeat(rng.standard_normal((N, N // 32)), 32, 1)
    brush = mt.blur(brush, 1.0) * .6 + np.fft.irfft(np.fft.rfft(rng.standard_normal((N, N)), axis=1) * np.exp(-(np.arange(N // 2 + 1) / 9) ** 2), N, 1) * 5
    brush = np.clip(brush / brush.std(), -2.5, 2.5)
    chip = np.clip(nz(4) - 1.15, 0, 1.2) * np.exp(-(de / 6) ** 2)         # small pieces off the edges
    col, H, R, M = np.zeros((N, N, 3)), np.zeros((N, N)), np.zeros((N, N)), np.zeros((N, N))
    #        source   wobble  groove depth/dark  stud height  picture strength  normal strength
    look = {"steel": ("steel", .4, .70, 2.4, .42, .30), "leather": ("leather", .8, .60, 2.0, .9, .9),
            "plaster": ("gypsum", 1.5, .34, 2.0, .55, .45), "raw": ("gypsum", 0, 0, 0, 1.0, 1.0)}
    nrm = np.zeros((N, N, 3))
    fams = {f[1]: f for f in FAMILY.values() if f[0] == SHEET}
    for row in range(16):
        y = slice(row * C, (row + 1) * C)
        raw = row == mt.RAW_ROW
        kind, base = ("raw", RAW) if raw else (fams[row // 5][2], fams[row // 5][3][row % 5])
        name, w, gd, sh, ks, kn = look[kind]
        c, n, r, m = src[name]
        ys = np.arange(row * C, (row + 1) * C) * (1 if raw else 1) % N    # every row shows another strip of the source
        g = mt.to_linear(c[ys])
        mean = mt.to_linear(c).mean((0, 1))
        tint = np.array(mt.lin(base))
        rel = g / mean
        c_ = tint * (1 + (rel - 1) * ks)
        s_, d_ = sq[y] + wob[y] * w * .8, de[y] + wob[y] * w * .7
        S = 15.5
        plate = ss(s_, S + .8, S - 1.6) * stud if not raw else 0 * s_
        groove = np.exp(-((s_ - S - 1.6) / 1.35) ** 2) * stud if not raw else 0 * s_
        edge = ss(d_, 0, 3.4) if not raw else np.ones_like(d_)
        seam = ss(d_, 1.8, .2) if not raw else 0 * d_
        rim = np.exp(-((d_ - 3.2) / 1.6) ** 2) if not raw else 0 * d_
        ch = chip[y] * (0 if raw else 1.3 if kind == "plaster" else .55 if kind == "steel" else 0)
        worn = {"steel": .85, "leather": .45, "plaster": .06, "raw": 0}[kind]
        c_ = c_ * (1 - groove * gd)[..., None] * (1 - seam * (.35 if kind == "plaster" else .55))[..., None]
        c_ = c_ * (1 + rim * worn + plate * .07)[..., None]
        if kind == "steel":                                   # ground and polished along the brick; chips show dark, open iron
            c_ = c_ * (1 + brush[y] * .10)[..., None]
            c_ = c_ * (1 - np.clip(ch, 0, 1) * .5)[..., None]
        col[y] = c_
        rg = r[ys] if r.ndim == 2 else r[ys][..., 0]
        if kind == "steel":
            rg = rg * .75 + brush[y] * .045
        R[y] = np.clip(rg + groove * .18 + seam * .15 - rim * (.08 if kind == "steel" else 0), .04, 1)
        if kind == "steel":
            mm = np.broadcast_to(m if m.ndim == 2 else m[..., 0], (N, N)) if m.shape[0] == N else np.full((N, N), .84)
            M[y] = np.clip(mm[ys] * .84 - groove * .3 - seam * .3, 0, 1)
        H[y] = edge * 2.6 + plate * sh - groove * 1.1 - ch * 2.6
        q = n[ys] * 2 - 1
        nrm[y] = np.stack([q[..., 0] / q[..., 2] * kn, q[..., 1] / q[..., 2] * kn, np.ones(q.shape[:2])], -1)
    shape = mt.normal_from_height(H, N) * 2 - 1
    slope = shape[..., :2] / shape[..., 2:] + nrm[..., :2]
    out = np.concatenate([slope, np.ones((N, N, 1))], -1)
    out /= np.linalg.norm(out, axis=-1, keepdims=True)
    mt.save(SHEET, "color", mt.to_srgb(col))
    mt.save(SHEET, "normal", out * .5 + .5)
    mt.save(SHEET, "roughness", R[..., None], True)
    mt.save(SHEET, "metalness", M[..., None], True)
    _bake_sprites()
    print("BAKED", SHEET, "smash_powder smash_dust,", f"folder {mt.total_mb():.1f} MB")


def _bake_sprites():
    """Dust flipbook (4 x 4 frames, a puff that opens and thins) and the powder decal."""
    rng = np.random.default_rng(3)

    def fbm(n, big, k=6, seed=None):
        r = np.random.default_rng(seed) if seed is not None else rng
        a = 0
        for i in range(k):
            q = mt.blur(r.standard_normal((n, n)), big / 2 ** i)
            a = a + q / q.std() * .62 ** i
        return a / a.std()
    F = 256
    y, x = (np.mgrid[0:F, 0:F] + .5) / F * 2 - 1
    n1, n2, wx, wy = fbm(F, 30, 6, 1), fbm(F, 30, 6, 2), fbm(F, 40, 3, 4), fbm(F, 40, 3, 5)
    book = np.zeros((4 * F, 4 * F, 4))
    for i in range(16):
        t = i / 15
        a = t * math.pi / 2
        q = n1 * math.cos(a) + n2 * math.sin(a)                       # the shape turns slowly into another one
        px, py = x + wx * .10, y + wy * .10
        d = np.hypot(px, py) / (.44 + .34 * t ** .5)
        den = np.clip(1.05 - d + q * (.20 + .10 * t), 0, 1) ** 1.35
        den *= np.clip((1 - np.hypot(x, y)) * 5, 0, 1)                # never touches the frame border
        alpha = 1 - np.exp(-den * (3.2 * (1 - t) ** 1.1 + .25))
        gx = mt.blur(den, 5)
        lit = np.clip(.80 + ((np.roll(gx, -6, 0) - np.roll(gx, 6, 0)) + (np.roll(gx, -6, 1) - np.roll(gx, 6, 1))) * 1.1, .5, 1)
        f = book[i // 4 * F:(i // 4 + 1) * F, i % 4 * F:(i % 4 + 1) * F]
        f[..., :3], f[..., 3] = lit[..., None] * np.array([.74, .725, .70]), alpha
    os.makedirs(mt.TEX, exist_ok=True)
    im = lambda a: mt.Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8), "RGBA")
    im(book).save(f"{mt.TEX}/smash_dust.png", optimize=True)
    n = 512
    y, x = (np.mgrid[0:n, 0:n] + .5) / n * 2 - 1
    ang = np.arctan2(y, x)
    ray = sum(np.cos(ang * k + p) * w for k, p, w in ((5, 1, .5), (9, 2.4, .5), (17, .3, .4), (31, 4, .3)))      # thrown outward
    d = np.hypot(x, y) * (1 - .10 * ray) + fbm(n, 30) * .07
    grit = np.clip(fbm(n, 1.6, 2) - 1.2 - d * .5, 0, 1)
    a = np.clip(np.clip(.95 - d, 0, 1) ** 1.6 * (.75 + fbm(n, 12) * .22) + grit * np.clip(1.1 - d, 0, 1), 0, .92)
    a *= np.clip((1 - np.maximum(abs(x), abs(y))) * 8, 0, 1)
    c = np.ones((n, n, 3)) * np.array([.93, .91, .87]) * (1 + fbm(n, 3, 3) * .03)[..., None]
    im(np.dstack([c, a])).save(f"{mt.TEX}/smash_powder_color.png", optimize=True)


# ------------------------------------------------------------------ bricks that can break
def _meshes(name, recs, coll, place, seed=1, at=None, part="Body"):
    """Brick records -> one mesh per map sheet. A brick may show paint on one side and raw plaster on another."""
    rng, g = random.Random(seed), {}
    for r in recs:
        ax = Vector([(1, 0, 0), (0, 1, 0), (0, 0, 1)][r["ax"]])
        half = Vector(r["dims"]) / 2
        for i, d in enumerate(DIRS):
            if not r["show"][i]:
                continue
            n = Vector(d)
            end = abs(n.dot(ax)) > .5
            u = n.cross(Vector((0, 0, 1))) if end and r["ax"] != 2 else Vector((1, 0, 0)) if end else ax
            if rng.random() < .5:
                u = -u
            w = n.cross(u)
            hu, hw = (abs(sum(a * b for a, b in zip(q, half))) for q in (u, w))
            c = n * abs(n.dot(half))
            raw = r.get("raw", (0,) * 6)[i]                       # 1 = broken side (no stud), 2 = a whole plaster brick
            v, f, uv = g.setdefault(VASE if raw else FAMILY[r["family"]][0], ([], [], []))
            b = len(v)
            v += [tuple(r["rot"] @ (c + u * (hu * p) + w * (hw * q)) + r["at"] - (at or Vector())) for p, q in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            f.append((b, b + 1, b + 2, b + 3))
            uv += mt.side_uv(r["family"], r["shade"] - r["dark"][i], 1 if end else r["n"], 2 * hu, 2 * hw,
                             raw != 1 and not (r["plate"] and abs(d[2]) < .5), bool(raw))
    out = []
    for sheet, (v, f, uv) in g.items():
        o = kit._object(f"{name}_{sheet.replace('_bricks', '').replace('bricks_', '')}", v, f, uv, mt.from_maps(sheet), coll, "bricks", sheet)
        o["prop"], o["part"] = name, part
        o.matrix_world = place @ Matrix.Translation(at) if at else place
        out.append(o)
    return out


def _place(origin, rotation_z):
    return Matrix.Translation(origin) @ Matrix.Rotation(math.radians(rotation_z), 4, "Z")


# ------------------------------------------------------------------ the hammer
def build_hammer(coll=None, origin=(0, 0, 0), rotation_z=0):
    F, E = .125, .25
    Z0, Z1 = 2.25, 3.75                                          # under and over the head
    zc = (Z0 + Z1) / 2

    def outline(x, z, h):
        """Square with the corners cut in steps."""
        a, b = abs(x), abs(z - zc)
        return max(a, b) < h and a + b < 2 * h - .30

    # head: striking face, neck, body round the eye, neck, stepped wedge at the back
    head = kit.Bricks("Hammer", coll, E, origin, rotation_z, seed=21)

    def steel(x, y, z):
        a, b = abs(x), abs(z - zc)
        if y < -1 or abs(y) < .75:
            return ("STEEL", .5 if y < -1 else -.2) if outline(x, z, .75) else None
        if y < 1:
            return ("STEEL", -1.3) if max(a, b) < .5 else None
        return ("STEEL", .3) if a < .75 and b < (.5 if y < 1.25 else .25) else None
    head.fill(steel, (-.75, -1.5, Z0), (.75, 1.5, Z1))
    out = head.finish(rough=0)

    # fine parts, half the brick size
    b = kit.Bricks("HammerFine", coll, F, origin, rotation_z, seed=8)
    body = lambda x, z: outline(math.floor(x / E) * E + E / 2, math.floor((z - Z0) / E) * E + E / 2 + Z0, .75)

    def strap(x, y, z):
        if body(x, z):
            return None
        near = any(body(x + i * F, z + j * F) for i in (-1, 0, 1) for j in (-1, 0, 1))
        return "GOLD" if near else None
    for y0 in (-.625, .5):                                       # two brass straps round the body
        b.fill(strap, (-1, y0, Z0 - F), (1, y0 + F, Z1 + F))
    # round badge on both cheeks: brass ring, blue glass eye = the inspector's lens
    for s in (-1, 1):
        for i in range(-3, 3):
            for k in range(-3, 3):
                y, z = (i + .5) * F, (k + .5) * F
                d = math.hypot(y, z)
                if d < .40:
                    x = s * (.75 + F / 2)
                    fam = "LAPIS" if d < .20 else "GOLD"
                    b.fill(lambda *_: (fam, 1 if (d < .1 and k >= 0) else 0), (x - .01, y - .01, z + zc - .01), (x + .01, y + .01, z + zc + .01))

    # handle: oval, thin above the grip, thicker where the hand ends
    def handle(x, y, z):
        q = np.interp(z, [-1.1, -.9, .8, 1.2, 1.9, 2.3], [.225, .225, .225, .225, .24, .27])
        if (abs(x) / (q * .92)) ** 2.6 + (abs(y) / (q * 1.12)) ** 2.6 > 1:
            return None
        if z < .80 and z > -.80:
            return ("LEATHER", -.6)
        return ("WALNUT", .7)
    b.fill(handle, (-.5, -.5, -1), (.5, .5, Z0))

    # leather: a wound strap, its edge stands out as a spiral
    def wrap(x, y, z):
        if not -.75 < z < .75 or handle(x, y, z):
            return None
        near = any(handle(x + i * F, y + j * F, z) for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1)))
        turn = (z / .5 - math.atan2(y, x) / math.tau) % 1
        return ("LEATHER", -1.5 if turn < .25 else .5 if turn > .75 else -.2) if near else None
    b.fill(wrap, (-.5, -.5, -.75), (.5, .5, .75))

    def ring(z0, z1, grow, fam):
        def f(x, y, z):
            h = lambda p, q: bool(handle(p, q, max(min(z, Z0 - .1), -.95)))
            if h(x, y):
                return None if z > -1 else fam
            k = int(round(grow / F))
            return fam if any(h(x + i * F, y + j * F) for i in range(-k, k + 1) for j in range(-k, k + 1) if abs(i) + abs(j) <= k) else None
        b.fill(f, (-.75, -.75, z0), (.75, .75, z1))
    ring(.75, 1.0, F, "GOLD")
    ring(-1.0, -.75, F, "GOLD")
    ring(-1.125, -1.0, F, ("GOLD", -1))
    ring(Z0 - .375, Z0 - .125, F, "GOLD")                        # stepped ferrule under the head
    ring(Z0 - .125, Z0, 2 * F, ("GOLD", .5))
    # the handle comes out on top, with a steel wedge in it
    b.fill(lambda x, y, z: ("STEEL", 1) if abs(x) < F else ("WALNUT", 1), (-.25, -.25, Z1), (.25, .25, Z1 + F))
    out += b.finish(rough=0, upright=.75)
    for o in out:
        o["prop"] = "Hammer"
    return out


# ------------------------------------------------------------------ the vase, whole and broken
CELL = .125
TOP = 2.875                                                      # top of the plinth
PROFILE = [(.80, 0), (.80, .25), (.50, .30), (.46, .5), (.74, .74), (1.08, 1.0), (1.32, 1.4), (1.38, 1.8), (1.26, 2.2), (.96, 2.5),
           (.60, 2.72), (.52, 3.1), (.60, 3.3), (.86, 3.45), (.90, 3.52), (.90, 3.75)]
BAND = (1.375, 2.25)                                             # black band with square rings


def _vase():
    """Cells of the whole vase: one warm clay glaze, black foot, lip and handles, one band of square rings. Behind the skin plaster.
    Handle cells carry the part name HandleL or HandleR."""
    v = treasures.Mosaic("Vase", None, CELL, seed=5, calm=.55, levels=(2, 1), tone=2.3, loose=0)
    zs, rs = [p[1] for p in PROFILE], [p[0] for p in PROFILE]

    def f(x, y, z):
        r, d = float(np.interp(z, zs, rs)), math.hypot(x, y)
        if d > r or (d < r - .40 and z > .5):
            return None
        if d < r - .22 and z > .5 and z < 3.5:
            return "PLASTER"
        if z < .25 or z > 3.5:
            return ("RING_BLACK", -.6)
        if z < .5:
            return ("RING_BLACK", -1)
        if BAND[0] < z < BAND[1]:
            u = (x if abs(y) >= abs(x) else y) + .0625                  # two square rings on each of the four sides, on the grid
            p = max(abs(abs(u - .0625) - .4375), abs(z - (BAND[0] + BAND[1]) / 2 - .0))
            return ("RING_CLAY", 1.3) if p < .07 or .19 < p < .32 else ("RING_BLACK", -.9)
        if BAND[0] - .125 < z < BAND[1] + .125 or 2.625 < z < 2.75:
            return ("RING_GOLD", -.2)
        return ("RING_CLAY", .1)
    v.fill(f, (-1.5, -1.5, 0), (1.5, 1.5, 3.75))
    body = dict(v.cells)
    for s, n in ((-1, "HandleL"), (1, "HandleR")):
        v.tube([(s * .50, 0, 3.15), (s * .95, 0, 3.38), (s * 1.45, 0, 3.22), (s * 1.58, 0, 2.80), (s * 1.42, 0, 2.42), (s * 1.12, 0, 2.25)], .165,
               ("RING_BLACK", -.2), part=n)
    v.cells.update(body)
    return v


def _plinth(coll, origin, rotation_z):
    s = kit.Bricks("Plinth", coll, .25, origin, rotation_z, seed=12)
    s.box((-1.75, -1.75, 0), (1.75, 1.75, .25), "SLATE", bias=-1).box((-1.5, -1.5, .25), (1.5, 1.5, .5), "SLATE")
    s.fill(lambda x, y, z: ("GOLD", -.2), (-1.5, -1.5, .5), (1.5, 1.5, .75), plate=True)
    # shaft with sunk panels between corner posts
    s.fill(lambda x, y, z: ("MARBLE", -1.5 if max(abs(x), abs(y)) < 1 else 0) if max(abs(x), abs(y)) < 1 or min(abs(x), abs(y)) > .75 or z < .75 or z > 2 else None,
           (-1.25, -1.25, .5), (1.25, 1.25, 2.25), bias=-.4)
    s.box((-1.5, -1.5, 2.25), (1.5, 1.5, 2.5), "MARBLE", bias=-.7).box((-1.75, -1.75, 2.5), (1.75, 1.75, 2.75), "SLATE", bias=-.8)
    s.box((-1.75, -1.75, 2.75), (1.75, 1.75, 3), "SLATE", plate=True, bias=-.6)
    return s.finish(rough=.02)


def build_whole_vase(coll=None, origin=(0, 0, 0), rotation_z=0, plinth=True):
    v = _vase()
    for p, q in v.cells.items():                                 # the plaster would show in the neck: clay colour until the reveal
        v.cells[p] = ("RING_CLAY", -1.4, "Body", q[3]) if q[0] == "PLASTER" else (q[0], q[1], "Body", q[3])
    v.coll, v.origin, v.rotation_z = coll, Vector(origin) + Vector((0, 0, TOP if plinth else 0)), rotation_z
    return (_plinth(coll, origin, rotation_z) if plinth else []) + v.finish(rough=0)


# the five big shards: way they have flown from their place (right, back, up) and turn in degrees. They open like a fan round the hit
SHARDS = {
    "lip": ((.80, .10, 2.45), (30, 34, 22)),                   # half of the lip and neck, its opening looks to the player
    "crest": ((-.45, 1.30, 2.55), (-20, -26, 8)),              # the other half with the left handle root, high behind the hammer
    "handle": ((1.45, .35, 1.45), (4, 38, -14)),                # one whole handle with a big piece of the shoulder
    "belly": ((.90, -1.45, .45), (-16, 22, 30)),             # front of the belly with the square rings
    "back": ((1.10, 1.15, .05), (10, 34, -24)),               # back of the belly: shows its thick white wall
}
HIT = Vector((-.55, -.2, 2.9))                                   # where the hammer struck
REACH = 2.5                                                      # no piece flies further to the right: the curator stays free
SMALL = 7                                                        # with the five big shards 12 flying pieces: that many moving parts a phone can do


def _records(cells, sub, seed):
    """Bricks of one piece. A side that hung on another piece before is broken plaster."""
    b = treasures.Mosaic("x", None, CELL, seed=seed, calm=.55, levels=(2, 1), tone=2.3, loose=0)
    b.cells = {p: (*q[:2], "Body", q[3]) for p, q in sub.items()}
    recs = b._bricks(0, .15)
    for r in recs:
        lo = [round((r["at"][i] - r["dims"][i] / 2) / CELL) for i in range(3)]
        n = [max(1, round(r["dims"][i] / CELL)) for i in range(3)]
        mine = [(lo[0] + a, lo[1] + b_, lo[2] + c) for a in range(n[0]) for b_ in range(n[1]) for c in range(n[2])]
        r["raw"] = [False] * 6
        for i, d in enumerate(DIRS):
            out = [q for q in ((p[0] + d[0], p[1] + d[1], p[2] + d[2]) for p in mine) if q not in sub]
            r["raw"][i] = 2 if r["family"] == "PLASTER" else 1 if any(q in cells for q in out) else 0
    return recs


def _joined(cells):
    """Largest group of cells that hang together."""
    left, best = set(cells), set()
    while left:
        todo, seen = [left.pop()], set()
        while todo:
            p = todo.pop()
            seen.add(p)
            for d in DIRS:
                q = (p[0] + d[0], p[1] + d[1], p[2] + d[2])
                if q in left:
                    left.discard(q)
                    todo.append(q)
        best = max(best, seen, key=len)
    return best


def build_broken_vase(coll=None, origin=(0, 0, 0), rotation_z=0, plinth=True, powder=True, separate=False, seed=7):
    rng = random.Random(seed)
    v = _vase()
    cells, mid = v.cells, v.middle
    wave = lambda a, k: .30 * math.sin(math.radians(a + 50 + k)) + .20 * math.sin(math.radians(3 * a + 40 + k)) + .10 * math.sin(math.radians(8 * a + k))

    def owner(p):
        x, y, z = mid(*p)
        a = math.degrees(math.atan2(y, x)) % 360                 # 270 = front
        part = cells[p][2]
        if part == "HandleR":
            return "handle"
        if part == "HandleL":
            return "rest"                                        # swept away by the hammer
        if z < 1.42 + wave(a, 0):
            return "stay"
        far = lambda b: abs((a - b + 180) % 360 - 180) + 11 * math.sin(z * 9) + 5 * math.sin(z * 23)
        if z > 2.60 + .10 * math.sin(math.radians(5 * a)):
            return "lip" if far(300) < 96 else "crest"
        if far(2) < 34 and z > 1.70 + .12 * math.sin(a * .3):
            return "handle"
        return "belly" if far(278) < 52 else "back" if far(72) < 42 else "rest"
    group = {}
    for p in sorted(cells):
        group.setdefault(owner(p), {})[p] = cells[p]
    rest = group.pop("rest")
    pieces = []
    for n, (name, (way, turn)) in enumerate(SHARDS.items()):
        best = _joined(group[name])
        rest.update({p: cells[p] for p in group[name] if p not in best})
        pieces.append((name, {p: cells[p] for p in best}, Vector(way), turn))
    stay = _joined(group["stay"])
    # all other cells break into a few small curved shards; the rest is dust already
    seeds = rng.sample(sorted(rest), 26)
    small = {}
    for p in sorted(rest):
        small.setdefault(min(seeds, key=lambda q: sum((a - b) ** 2 for a, b in zip(p, q))), {})[p] = rest[p]
    fly = []
    for name, sub, way, turn in pieces:
        recs = _records(cells, sub, rng.randint(0, 999))
        c = sum((r["at"] for r in recs), Vector()) / len(recs)
        fly.append(dict(name=name, recs=recs, at=c, to=c + way, rot=Euler([math.radians(a) for a in turn]).to_matrix(),
                        r=max((r["at"] - c).length for r in recs) * .85, heavy=True))
    for q in seeds:
        if q not in small or sum(not p["heavy"] for p in fly) >= SMALL or mid(*q)[0] < -.6:
            continue
        ids = _joined(small[q])
        if len(ids) > 26:                                        # no lumps: only a corner of it is left
            ids = _joined(sorted(ids, key=lambda p: sum((a - b) ** 2 for a, b in zip(p, q)))[:rng.randint(6, 22)])
        recs = _records(cells, {p: cells[p] for p in ids}, rng.randint(0, 999))
        c = sum((r["at"] for r in recs), Vector()) / len(recs)
        d = (c - HIT).normalized() + Vector((.75, -.1, .35))     # a cone away from the hammer
        far = 1.0 + 1.9 * rng.random()
        to = c + d.normalized() * far + Vector((0, 0, .25 * rng.random()))
        to.x = min(to.x, REACH - .5 * rng.random())
        spin = [rng.uniform(-1, 1) * (30 + 70 * far) for _ in range(3)]
        fly.append(dict(name="small", recs=recs, at=c, to=to, rot=Euler([math.radians(a) for a in spin]).to_matrix(),
                        r=max((r["at"] - c).length + max(r["dims"]) / 2 for r in recs) * .9, heavy=False))
    stay = _records(cells, {p: cells[p] for p in stay}, 3)
    ground = -TOP if plinth else 0
    for _ in range(60):                                           # nothing may stick in anything else
        for i, a in enumerate(fly):
            for b in fly[i + 1:]:
                d = a["to"] - b["to"]
                gap = a["r"] + b["r"] - d.length
                if gap > 0 and not (a["heavy"] and b["heavy"]):
                    d = d.normalized() if d.length > 1e-4 else Vector((0, 0, 1))
                    ka = 0 if a["heavy"] else 1 if b["heavy"] else .5
                    a["to"] += d * gap * ka
                    b["to"] -= d * gap * (1 - ka)
            if a["heavy"]:
                continue
            for r in stay:
                d = a["to"] - r["at"]
                gap = a["r"] + .16 - d.length
                if gap > 0:
                    a["to"] += d.normalized() * gap * .6 + Vector((0, 0, .02))
            if abs(a["to"].x) < 1.75 + a["r"] and abs(a["to"].y) < 1.75 + a["r"]:
                a["to"].z = max(a["to"].z, a["r"])
            a["to"].z = max(a["to"].z, ground + a["r"])
    fly = [p for p in fly if p["heavy"] or p["to"].x < REACH + .2]
    place = _place(Vector(origin) + Vector((0, 0, TOP if plinth else 0)), rotation_z)
    moved = []
    for p in fly:
        for r in p["recs"]:
            r["at"], r["rot"] = p["to"] + p["rot"] @ (r["at"] - p["at"]), p["rot"] @ r["rot"]
        moved += p["recs"]
    out = _plinth(coll, origin, rotation_z) if plinth else []
    out += _meshes("VaseFoot", stay, coll, place, 2, part="Foot")
    for n, p in enumerate(fly, 1):
        if separate or p["heavy"]:
            name = {"lip": "ShardLip", "handle": "ShardHandle", "belly": "ShardBelly", "crest": "ShardCrest", "back": "ShardBack"}.get(p["name"], f"Piece{n:02d}")
            for o in _meshes(name, p["recs"], coll, place, n, p["to"], "Shard" if p["heavy"] else "Piece"):
                o["chunk"], o["fly"] = n, tuple((p["to"] - p["at"]).normalized())
                out.append(o)
    if not separate:
        out += _meshes("VasePieces", [r for p in fly if not p["heavy"] for r in p["recs"]], coll, place, 4, part="Loose")
    out += _crumbs(coll, place, HIT + Vector((.4, 0, -.7)), [r["at"] for r in moved], ground, rng)
    if powder:
        out += _powder(coll, place, ground, plinth)
    return out


def _crumbs(coll, place, boom, sources, ground, rng, count=190):
    """Splinters of plaster: small boxes with crooked corners. They fly away from the hit, some lie on plinth and floor."""
    v, f, uv = [], [], []
    for n in range(count):
        s = .022 + .075 * rng.random() ** 2.6
        kind = rng.random()
        if kind < .35:                                            # trail behind a flying brick
            a = rng.choice(sources)
            at, s = boom + (a - boom) * rng.uniform(.30, .95) + Vector([rng.gauss(0, .12) for _ in range(3)]), s * .85
        elif kind < .80:                                          # fine spray close to the hit, straight away from it
            d = Vector([rng.gauss(0, 1) for _ in range(3)]).normalized()
            d.z = abs(d.z) * .9 - .1
            at, s = boom + d * (.35 + 1.5 * rng.random() ** 1.6) + Vector((.45, 0, .2)), s * .7
        elif kind < .90:
            at = Vector((rng.uniform(-1.6, 1.6), rng.uniform(-1.6, 1.6), s * .6))
        else:
            a, d = rng.uniform(0, math.tau), 1.9 + 1.5 * rng.random()
            at = Vector((math.cos(a) * d, math.sin(a) * d, ground + s * .6))
        inside = abs(at.x) < 1.75 and abs(at.y) < 1.75
        at.z = max(at.z, s if inside else ground + s)
        if at.x > REACH + .4:                                      # no lost dots in front of the window
            continue
        rot = Euler([rng.uniform(0, 6.28) for _ in range(3)]).to_matrix()
        size = Vector((1, rng.uniform(.6, 1), rng.uniform(.45, .85))) * s         # chunky: a flat splinter looks like a mistake
        base = len(v)
        for x in (-1, 1):
            for y in (-1, 1):
                for z in (-1, 1):
                    q = Vector((x * size.x, y * size.y, z * size.z)) * rng.uniform(.72, 1.1)
                    v.append(tuple(at + rot @ q))
        for q in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
            f.append(tuple(base + i for i in q))
            w = max(.012, s / 4)
            u0, v0 = rng.uniform(.01, .98 - w), rng.uniform(.002, .058 - min(w, .05))
            h = min(w, .05)
            uv += [(u0, v0), (u0 + w, v0), (u0 + w, v0 + h), (u0, v0 + h)]
    o = kit._object("VaseCrumbs", v, f, uv, mt.from_maps(VASE), coll, "bricks", VASE)
    o["prop"], o["part"] = "VaseCrumbs", "Crumbs"
    o.matrix_world = place
    return [o]


def _powder(coll, place, ground, plinth):
    """Two flat cards with alpha just above the stone."""
    v, f, uv = [], [], []
    for size, z, (cx, cy), full in ([(3.1, ground + .012, (.35, -.35), 1)] if plinth else []) + [(1.72, .012, (0, 0), .8)]:
        b = len(v)
        v += [(cx + size * x, cy + size * y, z) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        f.append((b, b + 1, b + 2, b + 3))
        uv += [(.5 + full * x / 2, .5 + full * y / 2) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    o = kit._object("VasePowder", v, f, uv, mt.alpha_map("smash_powder_color"), coll, "decal", "")
    o["prop"], o["part"] = "VasePowder", "Powder"
    o.matrix_world = place
    o.visible_shadow = False
    return [o]


def build_dust(coll=None, origin=(0, 0, 0), eye=(0, -14, 5), count=20, seed=4, plinth=True):
    """Dust cards for a picture. Each card looks at `eye` and shows one frame of the flipbook, like a Roblox particle."""
    rng, v, f, uv = random.Random(seed), [], [], []
    mid = Vector(origin) + Vector((0, 0, (TOP if plinth else 0) + 1.4))
    for n in range(count):                                       # one soft fan behind the shards, thin at its edge
        t = (n + .5) / count
        a, d = math.radians(-28 + 150 * ((n * .618) % 1)), .35 + 2.3 * t
        at = mid + Vector((math.cos(a) * d, 1.7 + .5 * t, math.sin(a) * d + .1))
        size, frame = .95 + d * .42, min(15, int(6 + 3.2 * d + rng.uniform(-1, 1)))
        look = (Vector(eye) - at).normalized()
        x = look.cross(Vector((0, 0, 1))).normalized()
        y = look.cross(x)
        r = rng.uniform(0, math.tau)
        x, y = x * math.cos(r) + y * math.sin(r), y * math.cos(r) - x * math.sin(r)
        b = len(v)
        v += [tuple(at + x * (size * p) + y * (size * q)) for p, q in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        f.append((b, b + 1, b + 2, b + 3))
        u0, v0, e = frame % 4 / 4, 1 - (frame // 4 + 1) / 4, .003
        uv += [(u0 + e, v0 + e), (u0 + .25 - e, v0 + e), (u0 + .25 - e, v0 + .25 - e), (u0 + e, v0 + .25 - e)]
    o = kit._object("DustCards", v, f, uv, mt.alpha_map("smash_dust"), coll, "particles", "")
    o.visible_shadow = o.visible_glossy = False
    return [o]


def build(collection=None, origin=(0, 0, 0), rotation_z=0):
    """Overview: the broken vase and, left of it, the hammer swinging back after the hit."""
    out = build_broken_vase(collection, origin, rotation_z)
    h = build_hammer(collection)
    place = _place(origin, rotation_z) @ Matrix.Translation((-6.7, .5, 4.4)) @ Euler((0, math.radians(38), 0)).to_matrix().to_4x4() \
        @ Matrix.Rotation(math.radians(90), 4, "Z")
    for o in h:
        o.matrix_world = place @ o.matrix_world
    return out + h


# ------------------------------------------------------------------ pictures
def shoot(path, target, eye, lens=50, radius=2.6, big=False, moon=(5.6, 8, 9.5), exposure=0.0, moon_r=3.0, lamp=0.0):
    """Museum hall and its lights, own camera. moon = the place in the wall where the moon must be seen."""
    c = kit.collection("_Museum")
    _, win = kit.museum_set(c)
    kit.museum_lights(target, radius, win)
    for o in bpy.context.scene.objects:                          # the wall lamp hangs higher, not behind the burst
        if o.name.startswith("Lamp"):
            o.location.z += lamp
    e, m = Vector(eye), Vector(moon)
    k = 105 / (m - e).y
    o = bpy.data.objects["Moon"]
    o.location, o.scale = e + (m - e) * k, (moon_r / 14.5 * k,) * 3
    kit.camera(eye, target, lens)
    return kit.render(path, (1280, 720) if big else (640, 360), 96 if big else 40, exposure)


VIEWS = {   # what, view: target, eye, lens
    ("hammer", "a"): ((.4, 0, 2.7), (-4.6, -13.6, 4.4), 50), ("hammer", "b"): ((.3, 0, 2.7), (6.0, -12.6, 6.0), 50),
    ("hammer", "close"): ((.1, -.1, 4.35), (-2.6, -6.0, 5.8), 50),
    ("burst", "a"): ((.4, 0, 4.7), (3.2, -20.5, 6.0), 50), ("burst", "b"): ((.2, 0, 4.6), (-9.5, -17, 8.2), 50),
    ("burst", "close"): ((.1, -.2, 4.6), (-1.8, -9.6, 7.0), 50),
    ("rest", "a"): ((-.6, -.4, 3.4), (-3.0, -17.5, 4.6), 50), ("rest", "close"): ((-2.7, -.6, 1.9), (-5.4, -9.2, 4.2), 50),
    ("scene", "a"): ((-2.2, 0, 4.9), (.6, -24, 6.0), 50),
}

if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "scene"
    if what in ("bake", "redraw"):
        bake(what == "bake")
        sys.exit()
    big = "big" in sys.argv
    for view in [q for q in sys.argv[2:] if q != "big"] or ["a"]:
        kit.reset()
        c = kit.collection("Smash")
        target, eye, lens = VIEWS[what, view]
        if what == "hammer":
            objs = build_hammer(c, (0, 0, 1.25), -62)
        elif what == "rest":                                     # head on the floor, handle leaning on the plinth
            objs, h = build_whole_vase(c), build_hammer(c)
            m = Matrix.Translation((-1.78, -.6, 3.6)) @ Matrix.Rotation(math.radians(26), 4, "Y") @ Matrix.Rotation(math.pi, 4, "X") \
                @ Matrix.Rotation(math.radians(212), 4, "Z")
            for o in h:
                o.matrix_world = m @ o.matrix_world
            bpy.context.view_layer.update()
            low = min((o.matrix_world @ q.co).z for o in h for q in o.data.vertices)
            for o in h:
                o.matrix_world = Matrix.Translation((0, 0, -low)) @ o.matrix_world
            objs += h
        elif what == "burst":
            objs = build_broken_vase(c)
        else:
            objs = build(c)
        kit.check(objs, limit=kit.NORMAL if what == "hammer" else kit.HERO, quiet=view != "a")
        if what in ("burst", "scene"):
            build_dust(c, eye=eye)
        shoot(f"{kit.SCRATCH}/smash_{what}_{view}.png", target, eye, lens, 2.6, big, lamp=2.6 if what in ("burst", "scene") else 0)
