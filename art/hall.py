"""
hall.py - the museum hall of "Smash the Fake": a closed room of 34 x 34 studs, ceiling 18, four walls. The four walls are own meshes.

RUN     <blender>/bin/python hall.py bake [inlay border painting]    makes the maps textures/hall_*.png (about 2 minutes)
        <blender>/bin/python hall.py wide|door|window|floor|picture|wall|column|lamp [big]     one picture in scratchpad/real/
        <blender>/bin/python hall.py check                           triangle table only
USE     import hall; objs = hall.build(kit.collection("Hall"))        geometry only, standing at origin, rotation_z in degrees
        hall.lights(); hall.sky()                                    the light plan and the giant moon of the pictures
PLACES  x -17..17, y -22..12, z 0..18.  Back wall y = 12, front wall y = -22, left wall x = -17, right wall x = 17.
        GUESSER = place of the guesser, middle of the round floor inlay. The stands stand on a half circle round it (corner.py).
        Doorway in the left wall: 10 wide, 12 high, middle y = -13. From there a way of 8 studs leads to the guesser.
        Plain stone up to 8 studs, plaster over it. The rope posts, bench and plants stand at the walls only.
MAPS    own: hall_inlay (10 x 10 studs), hall_border (8 x 2), hall_painting (10 x 6.25). All others are shared (materials.py).
NOT CHECKED   Nothing was seen in Roblox Studio.
"""
import math
import os
import random
import sys

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit                                   # noqa: E402
import materials as M                        # noqa: E402
import treasures                             # noqa: E402  (Mosaic: bricks of mixed sizes)

W, D, H, F0 = 17.0, 12.0, 18.0, -22.0             # half width, back wall, ceiling, open front
GUESSER = (0.0, -10.0)
STONE = 8.0                                   # height of the bare stone
CX, WR, Z0, ZS = 7.5, 4.0, 3.5, 11.0          # window: middle, half width, sill, start of the arch
DY, DW, DH = -13.0, 5.0, 12.0                 # door: middle, half width, height
PIC = (-9.75, 12.0, 8.0, 5.0)                   # painting: middle x, z, width, height
LAMP = GUESSER
MOON = ((34.5, 102.0, 27.5), 17.0)            # ONE place and radius for every picture and for the game: seen from the guesser it is
                                              # 17 degrees wide, stands in the window and leaves some night sky round its edge
MOONWAY = Vector((-10.0, -34.0, -25.0)).normalized()      # way of the moonlight: the one directional light of the scene (Roblox: Lighting)


def weathered(b, flat=.35, push=.2, chip=0.0, seed=1):
    """Old masonry: some bricks are plain plates without a stud, some stand out by .06 to .12 stud, a few edge bricks are gone."""
    make, rng = b._bricks, random.Random(seed)
    if chip:
        for p in [p for p in sorted(b.cells) if sum((p[0] + d[0], p[1] + d[1], p[2] + d[2]) not in b.cells for d in kit._DIR) >= 2]:
            if rng.random() < chip:
                del b.cells[p]

    def bricks(rough, upright):
        recs = make(rough, upright)
        for r in recs:
            r["flat"] = rng.random() < flat
            q = [i for i in range(4) if r["show"][i] and not r["show"][i ^ 1]]       # only bricks that hang on something behind them
            if q and rng.random() < push:
                i = rng.choice(q)
                off = rng.uniform(.06, .12)                        # it grows outward, so no gap opens behind it
                r["at"], r["dims"] = r["at"] + Vector(kit._DIR[i]) * off / 2, list(r["dims"])
                r["dims"][i // 2] += off
                r["show"] = [True] * 6
                r["show"][i ^ 1] = False
        return recs
    b._bricks = bricks
    return b


# ------------------------------------------------------------------ own maps
def _stone(g, p, a, b, vein, r, amount=.7):
    """One sort of polished marble: cloud from a to b, veins."""
    cloud, fine = g.noise(p, .9, 7, .62, .6), g.noise(p, 26, 3, .6)
    c = g.shade(g.mix(a, b, cloud.step(.30, .68)), .80 + r * .38 + (fine - .5) * .28)
    big = (g.noise(p, .7, 6, .55, .5) - .5).abs().step(.016, 0) * g.noise(p, .9, 3).step(.38, .62)
    hair = (g.noise(p, 2.6, 5, .56, 1.1) - .5).abs().step(.010, 0) * g.noise(p, 1.3, 3).step(.42, .64)
    return g.mix(c, vein, (big * .9).max(hair * .55) * amount)


def _worn(g, c, d, brass, r, wear):
    """Joints (d = distance to the joint in studs), brass strips, dull walking places, scratches."""
    joint = d.step(.034, .014)
    chip = g.cells(wear, 5.2).step(.30, .12) * d.step(.13, .03) * g.noise(wear, 1.1, 2).step(.52, .6)
    dirt = g.mix("#17130E", "#4A3F30", g.noise(wear, 8, 4).step(.35, .7))
    c = g.mix(c, "#B9AD96", chip * .5)
    c = g.mix(c, dirt, (joint * .92).max(d.step(.10, .02) * .35 * g.noise(wear, 2.6, 4).step(.35, .65)))
    walk = g.noise(wear, .45, 5, .62).step(.38, .66)
    scr = (g.noise(g.vec(g.u * 3, g.v * 40), 1, 3, .5, .5) - .5).abs().step(.006, 0) * g.noise(wear, .8, 2).step(.46, .62)
    metal = g.mix("#6E4B18", "#C79A45", g.noise(wear, 5, 5, .65).step(.3, .7))
    c = g.mix(c, metal, brass)
    rough = .14 + walk * .17 + scr * .2 + (g.noise(wear, 3.5, 5, .65) - .5) * .16 + r * .05 + brass * .16
    rough = rough.max(chip * .7).max(joint * (1 - brass) * .9).clamp()
    h = d.step(0, .10) * .022 - joint * .040 - chip * .022 + brass * .030 + r * .010 + (g.noise(wear, .9, 3) - .5) * .010
    return c, rough, brass * .72, h


def hall_inlay(g):
    """Round floor inlay: triangles that grow outward from a yellow marble disc, in rings of brass."""
    x, y = (g.u - .5) * 10, (g.v - .5) * 10
    wear = g.vec(x, y, 3.0)
    r = (x * x + y * y).sqrt().max(.001)
    turn = g.math("ARCTAN2", y, x) / math.tau + .5
    n, q, r0 = 24, 1.30, .82
    # the fan of triangles
    b = g.math("LOGARITHM", r / r0, q)
    k = b.floor()
    a = turn * n + k * .5
    fa, fb = a.fract(), b.fract()
    lean = 1 - fb - (fa * 2 - 1).abs()                         # above 0: triangle that points outward
    up = lean.step(-.0001, .0001)
    wide = r * math.tau / n
    side = lean.abs() * wide * .46
    d_fan = side.min(fb.min(1 - fb) * r * math.log(q))
    # outer ring of long blocks and the four corner fields
    blocks = turn * 32
    d_ring = (blocks.fract().min(1 - blocks.fract()) * r * math.tau / 32).min((r - 3.95).abs()).min((r - 4.70).abs())
    sq = x.abs().max(y.abs())
    lines = [(r - e).abs() for e in (r0, 3.95, 4.70)]
    corner = ((x.abs() - 4.15) * (x.abs() - 4.15) + (y.abs() - 4.15) * (y.abs() - 4.15)).sqrt()
    d_out = (5 - sq).min((r - 4.70).abs()).min((corner - .50).abs())
    in_fan, in_ring = r.step(3.9501, 3.9500) * r.step(r0, r0 + .0001), r.step(3.95, 3.9501) * r.step(4.7001, 4.70)
    core, out = r.step(r0 + .0001, r0), r.step(4.70, 4.7001)
    d = d_fan * in_fan + d_ring * in_ring + (r - r0).abs() * core + d_out * out
    ids = g.hash((a + (1 - up) * .5).floor().mod(n) + k * 31 + up * 7, k + .5, 2.5)
    idr = g.hash(blocks.floor() + .5, 9.5, 4.5)
    move = (ids[0] * in_fan + idr[0] * in_ring) * 60 + out * 7
    p = g.vec(x + move, y - move * .7, move * 2.1)
    tone = ids[1] * in_fan + idr[1] * in_ring + (core + out) * .5
    dark = _stone(g, p, "#0E1716", "#2C3F3B", "#CFCBBB", tone)
    pale = _stone(g, p, "#B3A892", "#E8DEC9", "#6A675F", tone)
    red = _stone(g, p, "#4A1512", "#8C3529", "#D9B79A", tone, .5)
    gold = _stone(g, p, "#A8742A", "#DDAE5C", "#6E4320", tone, .5)
    odd = k.mod(2).step(.4, .6)
    c = g.mix(g.mix(pale, gold, odd * ids[2].step(.80, .81) * .8), g.mix(dark, red, odd), up)
    c = g.mix(c, g.mix(pale, dark, blocks.floor().mod(2)), in_ring)
    c = g.mix(c, gold, core)
    c = g.mix(c, g.mix(dark, red, corner.step(.5001, .5)), out)
    brass = 0
    for q_ in lines + [(corner - .50).abs() + r.step(4.7, 4.69)]:
        brass = q_.step(.052, .040).max(brass)
    d = d.max(brass * .2)
    return _worn(g, c, d, brass, tone, wear)


def hall_border(g):
    """Floor border, 8 x 2 studs, repeats along u: lozenges and small squares between brass strips."""
    n = 4
    x, y = g.u * n, (g.v - .5) * 2
    i, fx = x.floor(), (x.fract() - .5) * 2                    # one unit = 2 studs, fx in studs
    ids = g.hash(i + .5, 1.5, 6.5)
    ay = y.abs()
    loz = .58 - fx.abs() * .70 - ay                             # big lozenge
    inner = .30 - fx.abs() * .70 - ay
    fz = (((x + .5).fract()) - .5) * 2                          # small square on the point between two lozenges
    dia = .17 - fz.abs() - ay
    d_field = (.64 - ay).abs().min(loz.abs() * .8).min(inner.abs() * .8).min(dia.abs() * .7)
    band = ay.step(.6399, .64)
    j = (g.u * 2).fract()
    d_band = (1 - ay).min((ay - .64).abs()).min(j.min(1 - j) * 4)
    d = g.math("MULTIPLY_ADD", d_band - d_field, band)
    d = d_field * (1 - band) + d_band * band
    big, small, dd = loz.step(-.0001, .0001), inner.step(-.0001, .0001), dia.step(-.0001, .0001)
    move = ids[0] * 40 * big
    around = g.torus(8, 2)
    p = around[0]
    o = g.nt.nodes.new("ShaderNodeVectorMath")
    g.nt.links.new(p.s, o.inputs[0])
    g.nt.links.new(g.vec(move, small * 9 + band * 5, dd * 11).s, o.inputs[1])
    p = M.E(g, o.outputs[0])
    w0 = g.torus(8, 2)
    wear = w0[0]
    tone = ids[1] * big + (1 - big) * .5
    pale = _stone(g, p, "#B3A892", "#E8DEC9", "#6A675F", tone)
    dark = _stone(g, p, "#0E1716", "#2C3F3B", "#CFCBBB", tone)
    red = _stone(g, p, "#4A1512", "#8C3529", "#D9B79A", tone, .5)
    gold = _stone(g, p, "#A8742A", "#DDAE5C", "#6E4320", tone, .5)
    c = g.mix(pale, red, big)
    c = g.mix(c, gold, small)
    c = g.mix(c, dark, dd)
    c = g.mix(c, dark, band)
    brass = (ay - .64).abs().step(.040, .030)
    return _worn(g, c, d.max(brass * .2), brass, tone, wear)


M.MATS["hall_inlay"] = dict(f=hall_inlay, size=10, px=1024, dirt=.2)
M.MATS["hall_border"] = dict(f=hall_border, size=8, px=1024, py=256, dirt=.2)
M.MATS["hall_painting"] = dict(size=10, px=1024, py=640)


def paint_landscape(w=1024, h=640):
    """An own oil painting: evening light over a mountain lake. First a sketch from noise, then thousands of brush strokes."""
    rng = np.random.default_rng(11)

    def fbm(scale, seed, ww=w, hh=h, octaves=7, gain=.52, ax=1.0):
        r2, tot, amp = np.random.default_rng(seed), 0, 1.0
        for o in range(octaves):
            nx, ny = max(2, int(scale * 2 ** o * ax)) + 2, max(2, int(scale * 2 ** o * hh / ww)) + 2
            im = M.Image.fromarray(r2.standard_normal((ny, nx)).astype(np.float32)).resize((ww, hh), M.Image.BICUBIC)
            tot, amp = tot + np.asarray(im) * amp, amp * gain
        return tot / tot.std()
    yy, xx = np.mgrid[0:h, 0:w]
    X, Y = xx / w, yy / w                                          # Y 0..0.625, downwards
    L = lambda s: np.array(M.lin(s))
    lerp = lambda a, b, t: a + (b - a) * np.clip(t, 0, 1)[..., None]
    ss = lambda a, lo, hi: (lambda t: t * t * (3 - 2 * t))(np.clip((a - lo) / (hi - lo), 0, 1))
    hor, sx, sy = .365, .60, .285
    # sky
    c = lerp(L("#27507A"), L("#8FA9AE"), Y / .20)
    c = lerp(c, L("#F2C27A"), ss(Y, .12, .30))
    glow = np.exp(-(((X - sx) / .26) ** 2 + ((Y - sy) / .13) ** 2))
    c = lerp(c, L("#FFE0A0"), glow * .95)
    cl = fbm(3.0, 3, ax=.6) + fbm(9, 4, ax=.5) * .35 + (.18 - Y) * 3.5
    cloud = ss(cl, .1, 1.5)
    lit = ss(np.roll(cl, -9, 0) - cl, -.10, .45)
    c = lerp(c, lerp(L("#5B5878"), L("#F5B27C"), lit * (.45 + glow)), cloud * .88)
    c = lerp(c, L("#FFF4CF"), np.exp(-(((X - sx) ** 2 + (Y - sy) ** 2) / .017 ** 2)) * 1.0)
    # three rows of mountains
    def ridge(base, amp, seed, rough):
        a = fbm(rough, seed, hh=8)[4]
        return base - amp * np.abs(a - a.min()) / np.ptp(a)
    peak = lambda m, s, a: a * np.exp(-np.abs(X[0] - m) / s)
    rock = fbm(9, 21, octaves=8, gain=.60)
    rel = np.gradient(M.blur(rock, 1.5), axis=1) * -np.sign(X - sx + .02) * .8 + np.gradient(M.blur(rock, 1.5), axis=0) * -.5
    rel = np.clip(rel / rel.std(), -2, 2)                          # light and shadow sides of the rock
    for top, lo, hi, warm, k in ((ridge(.335, .05, 5, 5) - peak(.24, .13, .17) - peak(.88, .10, .11), "#6D7FA0", "#B79AA0", "#F6C695", .9),
                                 (ridge(.352, .05, 6, 6) - peak(.05, .12, .13) - peak(.99, .13, .17), "#3E5877", "#7A7F8E", "#E2A06A", .6),
                                 (ridge(.366, .035, 7, 9) - peak(.40, .09, .03), "#27454C", "#4B6A58", "#C99A50", .4)):
        mask = ss(Y, top - .001, top + .002)
        slope = np.gradient(np.broadcast_to(top, (h, w)), axis=1) * w
        lum = ss(-slope * np.sign(X - sx) * .55 + rel * .50, -.5, 1.1)
        q = lerp(L(lo), L(hi), ss(rel, -1, 1.4))
        q = lerp(q, L(warm), lum * k)
        q = lerp(q, L("#E9C08C"), ss(Y, hor - .11, hor) * .35 * glow)
        snow = ss(.245 - Y + rel * .012, 0, .02) * ss(rel, -1.2, .4)
        q = lerp(q, lerp(L("#9FB2D0"), L("#FFE9CF"), lum), snow * .9)
        c = lerp(c, q, mask)
    # lake: the picture above, mirrored and broken by waves
    f = np.clip((Y - hor) / (.625 - hor), 0, 1)
    wave = fbm(26, 31, ax=.25, octaves=5)
    my = np.clip(((2 * hor - Y - .02 * f) * w + wave * (2 + 14 * f)).astype(int), 0, int(hor * w) - 2)
    mx = np.clip((xx + wave * (1 + 7 * f)).astype(int), 0, w - 1)
    lake = c[my, mx] * np.array([.74, .80, .86])
    lake = lerp(lake, L("#1D4356"), .20 + f * .55)
    lane = np.exp(-((X - sx) / (.020 + f * .06)) ** 2) * ss(wave, -.2, .8)
    lake = lerp(lake, L("#FFD98F"), lane * .9 * (1 - f * .3))
    c = np.where((Y > hor)[..., None], lake, c)
    # near shore on the left and right with grass and stones
    a = fbm(5, 41, hh=8)[4]
    b2 = fbm(40, 43, hh=8)[4]
    shore = .565 - .20 * np.exp(-(X[0] / .30) ** 2) - .125 * np.exp(-((X[0] - 1) / .20) ** 2) - a * .006 - b2 * .0025
    land = ss(Y, shore - .001, shore + .002)
    g1, g2 = fbm(20, 45, ax=1.0), fbm(70, 46, ax=2.2)
    q = lerp(L("#141F16"), L("#4E5A24"), ss(g1 + g2 * .5, -.8, 1.4))
    q = lerp(q, L("#D79A3E"), ss(g2 + g1 * .4, .7, 2.0) * ss(shore + .05 - Y, -.02, .05) * .9)
    path = np.exp(-((X - (.10 + (Y - .42) * .95)) / (.012 + (Y - .40) * .11)) ** 2) * (Y > .41)
    q = lerp(q, lerp(L("#7A5B3A"), L("#E0B277"), ss(g2, -.8, 1)), path * .85)
    c = lerp(c, q, land)
    c = lerp(c, L("#0E1D20"), np.exp(-np.abs(Y - shore + .002) / .003) * .6)
    # a stone tower house on the left bank, one lit window
    def poly(pts, col):
        nonlocal c
        im = M.Image.new("L", (w * 2, h * 2))
        M.Image.core  # noqa
        from PIL import ImageDraw
        ImageDraw.Draw(im).polygon([(x_ * w * 2, y_ * w * 2) for x_, y_ in pts], fill=255)
        m = np.asarray(im.resize((w, h), M.Image.LANCZOS)) / 255.0
        c = lerp(c, col if isinstance(col, np.ndarray) and col.ndim == 3 else np.broadcast_to(L(col), c.shape), m)
    sh = 1 + fbm(60, 51)[..., None] * .10
    poly([(.148, .33), (.186, .33), (.188, .425), (.146, .425)], L("#6A5E58") * sh)
    poly([(.176, .33), (.186, .33), (.188, .425), (.177, .425)], L("#D6A777") * sh)
    poly([(.143, .332), (.167, .292), (.191, .332)], L("#4A2A26") * sh)
    poly([(.186, .372), (.238, .372), (.240, .425), (.186, .425)], L("#7C6A5C") * sh)
    poly([(.181, .374), (.192, .345), (.232, .345), (.244, .374)], L("#8A3F2C") * sh)
    poly([(.158, .356), (.166, .356), (.166, .370), (.158, .370)], "#FFC65A")
    poly([(.205, .388), (.214, .388), (.214, .402), (.205, .402)], "#FFB64A")
    # a small sailing boat
    poly([(.505, .438), (.548, .438), (.540, .449), (.512, .449)], "#241A18")
    poly([(.527, .380), (.527, .434), (.549, .434)], "#F4DDB4")
    poly([(.524, .388), (.524, .434), (.509, .434)], "#C79E7E")
    # dark pines on the right, branch by branch
    from PIL import ImageDraw
    im = M.Image.new("RGB", (w * 2, h * 2))
    ma = M.Image.new("L", (w * 2, h * 2))
    di, dm = ImageDraw.Draw(im), ImageDraw.Draw(ma)
    r2 = random.Random(5)
    for tx, foot, ht in ((.965, .575, .40), (.905, .56, .30), (.845, .555, .20), (.80, .57, .13), (.045, .49, .23), (.012, .50, .32), (.085, .47, .12)):
        S = w * 2
        line = [((tx) * S, foot * S), ((tx + .003) * S, (foot - ht) * S)]
        di.line(line, fill=(38, 27, 22), width=max(3, int(ht * 26)))
        dm.line(line, fill=255, width=max(3, int(ht * 26)))
        for i in range(int(900 * ht / .3)):
            t = (i / (900 * ht / .3)) ** .9
            half = ht * .24 * t * (1 + .35 * math.sin(t * 60)) + .002
            s_ = r2.uniform(-1, 1)
            x_, y_ = tx + s_ * half, foot - ht * (1 - t * .93) + abs(s_) * half * .45
            ln_ = .007 + .012 * t
            k_ = r2.random()
            warm = s_ < -.2 if tx > .5 else s_ > .2
            col = (int(16 + 26 * k_), int(38 + 34 * k_), int(34 + 14 * k_))
            if warm and k_ > .55:
                col = (150, 118, 48) if k_ > .8 else (88, 92, 44)
            seg = [(x_ * S, y_ * S), ((x_ + math.copysign(ln_, s_)) * S, (y_ + ln_ * .5) * S)]
            wd = r2.randint(3, 7)
            di.line(seg, fill=col, width=wd)
            dm.line(seg, fill=255, width=wd)
    t_ = M.to_linear(np.asarray(im.resize((w, h), M.Image.LANCZOS)) / 255.0)
    m_ = np.asarray(ma.resize((w, h), M.Image.LANCZOS)) / 255.0
    c = c * (1 - m_[..., None]) + t_
    ref = M.to_srgb(c)
    # brush strokes, large to small; each stroke carries its paint ridge into the height map
    pad = 40
    ref = np.pad(ref, ((pad, pad), (pad, pad), (0, 0)), "edge")
    out, hgt = ref * .55 + np.array([.36, .24, .15]) * .3, np.zeros(ref.shape[:2])
    grey = M.blur(ref @ np.array([.3, .6, .1]), 3)
    gy, gx = np.gradient(grey)
    jxx, jyy, jxy = (M.blur(q_, 7) for q_ in (gx * gx, gy * gy, gx * gy))
    ang = .5 * np.arctan2(2 * jxy, jxx - jyy) + math.pi / 2
    strong = np.hypot(jxx - jyy, 2 * jxy)
    ang = np.where(strong > np.percentile(strong, 35), ang, .12)
    HH, WW = grey.shape
    for size, count, soft in ((17, 4200, 5), (9, 13000, 2.4), (5, 30000, 1.1), (3, 42000, .5)):
        smooth = np.stack([M.blur(ref[..., i], soft) for i in range(3)], -1)
        diff = np.abs(smooth - out).sum(-1)
        prob = M.blur(diff, 3).clip(1e-6).ravel()
        prob = prob ** (1.3 if size < 9 else .3)
        pick = rng.choice(prob.size, count, p=prob / prob.sum())
        for s in pick:
            cy_, cx_ = divmod(int(s), WW)
            R = int(size * 2.1)
            if not (R < cy_ < HH - R - 1 and R < cx_ < WW - R - 1):
                continue
            a_ = ang[cy_, cx_] + rng.normal(0, .16)
            yy_, xx_ = np.mgrid[-R:R + 1, -R:R + 1]
            u = xx_ * math.cos(a_) + yy_ * math.sin(a_)
            v = -xx_ * math.sin(a_) + yy_ * math.cos(a_) + u * u * rng.normal(0, .006)
            ln, wd = size * rng.uniform(1.0, 1.9), size * rng.uniform(.32, .5)
            br = np.sin(v * (5.5 / max(wd, 1.2)) * 1.7 + rng.uniform(0, 6)) * .5 + np.sin(v * 2.4 + rng.uniform(0, 6)) * .5
            m = ss(1 - np.abs(u) / ln + br * .16, 0, .25) * ss(1 - np.abs(v) / wd, 0, .35)
            sl = (slice(cy_ - R, cy_ + R + 1), slice(cx_ - R, cx_ + R + 1))
            col = smooth[cy_, cx_] * (1 + rng.normal(0, .035)) + rng.normal(0, .010, 3)
            m3 = (m * .93)[..., None]
            out[sl] = out[sl] * (1 - m3) + col * (1 + br[..., None] * .035) * m3
            ridge_ = (.55 + .30 * br + .35 * np.exp(-((np.abs(v) / wd - .8) / .16) ** 2)) * min(size, 9) / 9
            hgt[sl] = hgt[sl] * (1 - m) + (ridge_ + hgt[sl] * .45) * m
    out, hgt = out[pad:-pad, pad:-pad], hgt[pad:-pad, pad:-pad]
    # canvas threads, old varnish, fine age cracks
    weave = (np.sin(xx * math.pi * .72) * np.sin(yy * math.pi * .72)) * .10
    web = np.ones((h, w))
    pts = rng.uniform(0, 1, (2600, 2)) * [w, h]
    d1, d2 = np.full((h, w), 1e9), np.full((h, w), 1e9)
    wx, wy = xx + fbm(12, 61) * 5, yy + fbm(12, 62) * 5
    for px_, py_ in pts:
        q = (wx - px_) ** 2 + (wy - py_) ** 2
        d2 = np.where(q < d1, d1, np.minimum(d2, q))
        d1 = np.minimum(d1, q)
    crack = np.clip(1 - (np.sqrt(d2) - np.sqrt(d1)) / .8, 0, 1) * ss(fbm(4, 63), .1, 1.4)
    out = out * (1 - crack[..., None] * .22) * (1 + weave[..., None] * .25)
    out = out * np.array([1.0, .965, .87])                                        # yellowed varnish
    vig = np.minimum(np.minimum(xx, w - xx), np.minimum(yy, h - yy)) / w
    out = out * (.72 + .28 * ss(vig, 0, .05))[..., None]
    z = (hgt * .015 + weave * .005 - crack * .010)
    M.save("hall_painting", "color", out)
    M.save("hall_painting", "normal", M.normal_from_height(z, 10))
    M.save("hall_painting", "roughness", np.clip(.34 + fbm(6, 64) * .04 - (hgt - hgt.mean()) * .10 + crack * .3, .15, .9)[..., None], True)
    M.save("hall_painting", "metalness", np.zeros((16, 16, 1)), True)
    print("BAKED hall_painting", flush=True)


def bake(names):
    for n in names or ["inlay", "border", "painting", "sky"]:
        if n == "sky":
            M.bake_sky_faces(math.atan2(MOON[0][1] - GUESSER[1], MOON[0][0] - GUESSER[0]) / math.tau)
            continue
        paint_landscape() if n == "painting" else M.bake_material(f"hall_{n}")


# ------------------------------------------------------------------ large real surfaces
def sheet(name, rects, maps, coll, uv=None):
    """Several flat rectangles as one mesh: (corner, along, up, width, height). The texture runs on between them."""
    s, v, f, uvs = M.MATS[maps]["size"], [], [], []
    for at, a, u, w, h, *off in rects:
        off = off[0] / s if off else 0
        a, u, o = np.array(a, float), np.array(u, float), np.array(at, float)
        c = [o, o + a * w, o + a * w + u * h, o + u * h]
        f.append(tuple(range(len(v), len(v) + 4)))
        v += [tuple(p) for p in c]
        uvs += uv or [(p @ a / s + off, p @ u / s) for p in c]
    return kit._object(name, v, f, uvs, M.from_maps(maps), coll, "surface", maps)


def opening(x):
    """Height of the window opening at x, in steps of the brick grid."""
    d = abs(x - CX)
    return ZS + math.sqrt(max(WR * WR - d * d, 0)) if d < WR else 0


def surfaces(coll):
    X, Y, Z, NX, NY = (1, 0, 0), (0, 1, 0), (0, 0, 1), (-1, 0, 0), (0, -1, 0)
    gx, gy = GUESSER
    out = kit.floor("HallFloor", (30, 30), "checker", coll, (0, -5, 0))
    for o in out:                                               # room for the round inlay
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if max(abs(f.calc_center_median().x - gx), abs(f.calc_center_median().y - 5 - gy)) < 5], context="FACES")
        bm.to_mesh(o.data)
        bm.free()
    out.append(sheet("HallInlay", [((gx - 5, gy - 5, 0), X, Y, 10, 10)], "hall_inlay", coll, [(0, 0), (1, 0), (1, 1), (0, 1)]))
    v, f, uv = [], [], []
    for (x, y), a, ln in (((-15, F0), X, 30), ((-15, 10), X, 30), ((-15, F0 + 2), Y, 30), ((17, F0 + 2), Y, 30)):
        u = (0, 1) if a == X else (-1, 0)
        f.append(tuple(range(len(v), len(v) + 4)))
        v += [(x, y, 0), (x + a[0] * ln, y + a[1] * ln, 0), (x + a[0] * ln + u[0] * 2, y + a[1] * ln + u[1] * 2, 0), (x + u[0] * 2, y + u[1] * 2, 0)]
        e = round(ln / 2) / 4                                   # whole lozenges only
        uv += [(0, 0), (e, 0), (e, 1), (0, 1)]
    out.append(kit._object("HallBorder", v, f, uv, M.from_maps("hall_border"), coll, "surface", "hall_border"))
    v, f, uv = [], [], []
    for i, (x, y) in enumerate(((-17, F0), (15, F0), (15, 10), (-17, 10))):
        f.append(tuple(range(len(v), len(v) + 4)))
        v += [(x, y, 0), (x + 2, y, 0), (x + 2, y + 2, 0), (x, y + 2, 0)]
        uv += [((i + a) / 4, (i * 2 % 4 + b) / 4) for a, b in ((0, 0), (1, 0), (1, 1), (0, 1))]
    out.append(kit._object("HallCorners", v, f, uv, M.from_maps("floor_dark"), coll, "surface", "floor_dark"))
    # back wall with the window hole, left wall with the door hole
    e0, e1, d0, d1 = CX - WR, CX + WR, DY - DW, DY + DW
    # every piece of wall shows another part of the pictures (last number = shift in studs), so no block comes back at the same place
    out.append(sheet("HallStone", [((-W, D, 0), X, Z, e0 + W, STONE, 2.6), ((e0, D, 0), X, Z, 2 * WR, Z0, 2.6), ((e1, D, 0), X, Z, W - e1, STONE, 2.6),
                                   ((-W, F0, 0), Y, Z, d0 - F0, STONE, 5.1), ((-W, d1, 0), Y, Z, D - d1, STONE, 1.3)], "wall_stone", coll))
    out.append(sheet("HallRightStone", [((W, D, 0), NY, Z, D - F0, STONE, 4.4)], "wall_stone", coll))
    out.append(sheet("HallFrontStone", [((W, F0, 0), NX, Z, 2 * W, STONE, 6.7)], "wall_stone", coll))
    out.append(sheet("HallRightPlaster", [((W, D, STONE), NY, Z, D - F0, H - STONE, 3.7)], "wall_plaster", coll))
    out.append(sheet("HallFrontPlaster", [((W, F0, STONE), NX, Z, 2 * W, H - STONE, 7.9)], "wall_plaster", coll))
    K = STONE
    r = [((-W, D, K), X, Z, e0 + W, H - K), ((e1, D, K), X, Z, W - e1, H - K)]
    for i in range(int(4 * WR)):
        x = e0 + i * .5
        z = opening(x + .25) + .3
        r.append(((x, D, z), X, Z, .5, H - z))
    r += [((-W, F0, K), Y, Z, d0 - F0, H - K, 4.3), ((-W, d1, K), Y, Z, D - d1, H - K, 4.3), ((-W, d0, DH), Y, Z, 2 * DW, H - DH, 4.3)]
    # the next room behind the door
    q, n0, n1 = -29.0, DY - 7, DY + 7
    r += [((-19, n1, 5), NX, Z, 10, 10), ((q, n0, 5), Y, Z, 14, 10), ((q, n0, 15), X, Y, 10, 14)]
    out.append(sheet("HallPlaster", r, "wall_plaster", coll))
    out.append(sheet("HallNextStone", [((-19, n1, 0), NX, Z, 10, 5), ((q, n0, 0), Y, Z, 14, 5)], "wall_stone", coll))
    out.append(sheet("HallCeiling", [((-W, D, H), X, NY, 2 * W, D - F0)], "wall_plaster", coll))
    out.append(sheet("HallNextFloor", [((q, n0, 0), X, Y, 12, 14)], "floor_dark", coll))
    x, z, w, h = PIC
    out.append(sheet("HallPainting", [((x - w / 2, D - .30, z - h / 2), X, Z, w, h)], "hall_painting", coll, [(0, 0), (1, 0), (1, 1), (0, 1)]))
    # window glass
    n = 16
    pts = [(CX - WR, D + .55, Z0), (CX + WR, D + .55, Z0)] + \
          [(CX + WR * math.cos(math.pi * i / n), D + .55, ZS + WR * math.sin(math.pi * i / n)) for i in range(n + 1)]
    # The face looks into the hall. Roblox: Material Glass, Transparency .88, colour #CFE4E4, no SurfaceAppearance, CastShadow off
    pane = kit.glass("HallGlass", kit.Geo(pts, [tuple(range(len(pts)))]), coll, see=.94)
    if pane.data.polygons[0].normal.y > 0:
        pane.data.flip_normals()
    pane.visible_shadow = False
    out.append(pane)
    return out


# ------------------------------------------------------------------ brick work
class Steady(random.Random):
    """The brick builder asks this for its lengths: always as long as it may, so all courses of a column lie at the same height."""
    def choice(self, seq):
        return 4 if tuple(seq) == (1, 2, 2, 3, 3, 4, 4) else super().choice(seq)


def column(coll, x, y, seed):
    """Fluted stone column, 15.5 studs high, 3 studs thick, with a leaf capital. The plan is the same on all four sides: ribs of 1/4 stud
    with grooves between them. Drums of 2.5 studs with a dark joint, bricks of 1 stud that all begin at the same height."""
    b = kit.Bricks("HallColumn", coll, .25, (x, y, 0), seed=5)
    b.rng = Steady(5)
    b.box((-2, -2, 0), (2, 2, .5), "SLATE").box((-2, -2, .5), (2, 2, 1), "MARBLE", bias=-1)
    b.lathe([(1.9, 1), (1.9, 1.5), (1.7, 1.51), (1.7, 2)], ("MARBLE", -.2), wall=.8)
    b.lathe([(1.6, 2), (1.6, 2.5)], ("GOLD", -.8), wall=.8)
    tone = (-.25, .15, -.45, .3, 0)

    def shaft(x_, y_, z):
        u, v = sorted((abs(x_), abs(y_)))                         # v = towards the nearest side of the four
        d = math.hypot(x_, y_)
        rib = 1.25 < v < 1.5 and (u < .25 or .5 < u < .75) or 1.0 < v < 1.25 and 1.0 < u < 1.25
        if d < .8 or not (rib or v < 1.25 and d < 1.46):
            return None
        k = int((z - 2.5) / 2.5)
        t = (z - 2.5) % 2.5
        if t > 2.25:                                               # joint between two drums: no ribs, dark
            return None if rib and v > 1.25 else ("MARBLE", -1.9)
        course = int(t)                                            # the tiny number only parts the bricks of two courses
        return "MARBLE", tone[k % 5] - (0 if rib else .95) + course * 1e-6
    b.fill(shaft, (-1.5, -1.5, 2.5), (1.5, 1.5, 13))
    out = weathered(b, .12, .025, .003, 5).finish(rough=0, upright=1.0)
    c = kit.Bricks("HallCapital", coll, .25, (x, y, 0), seed=45)
    c.lathe([(1.62, 13), (1.62, 13.25), (1.8, 13.26), (1.8, 13.5), (1.40, 13.51), (1.40, 14.4), (1.65, 14.9), (1.9, 15.5)],
            lambda a, d, z: ("GOLD", -.3) if z < 13.5 else ("MARBLE", -2), wall=.8)
    for n, r0, z0, tall, off in ((8, 1.52, 13.5, .95, 0), (8, 1.62, 14.05, 1.15, .5)):          # two rows of eight leaves
        for i in range(n):
            a = math.tau * (i + off) / n
            for k, (t, wide, out_) in enumerate(((.12, 3, 0), (.40, 3, .05), (.68, 3, .14), (.90, 2, .34), (.80, 1, .52))):
                r, z = r0 + out_, z0 + tall * t
                c.loose((r * math.cos(a), r * math.sin(a), z), "MARBLE" if k < 4 else "GOLD", wide,
                        rot=(-14 * k if k < 4 else -70, 0, math.degrees(a) + 90), shade=min(4, (0, 1, 2, 4, 4)[k] + (off > 0 and k == 1)), cell=.25)
    for i in range(4):                                           # four corner scrolls
        a = math.pi / 4 + i * math.pi / 2
        for k in range(9):
            t = k / 8 * 1.5 * math.tau
            r, z = 2.18 + (.34 - .026 * k) * math.cos(t), 15.05 + (.34 - .026 * k) * math.sin(t)
            c.loose((r * math.cos(a), r * math.sin(a), z), "GOLD" if k > 6 else "MARBLE", 2,
                    rot=(0, 0, math.degrees(a) + 90), shade=4 - k // 3, cell=.25)
    return out + c.finish(rough=0)


def column_top(coll, x, y):
    """The block of the cornice that a column carries. It runs to the nearest wall."""
    b = kit.Bricks("HallColumnTop", coll, .5, seed=50)
    back = y > 9
    to_wall = lambda r: ((x - r, y - r), (x + r, D)) if back else ((-W, y - r), (x + r, y + r)) if x < 0 else ((x - r, y - r), (W, y + r))
    for r, z0, z1, bias in ((2, 15.5, 16, .6), (1.5, 16, 17, -.6), (2, 17, 17.5, 0), (2.5, 17.5, 18, .5)):
        (x0, y0), (x1, y1) = to_wall(r) if z0 > 15.6 else ((x - r, y - r), (x + r, y + r))
        b.box((x0, y0, z0), (min(x1, W), y1, z1), "MARBLE", bias=bias)
    return weathered(b, .25, .04, 0, 50).finish(rough=0, upright=.1)


def clear_blocks(b):
    """No cornice, skirting, rail or beam inside a column: two bricks in one place would flicker."""
    for x, y in COLUMNS:
        back = y > 9
        for r, z0, z1 in ((1.5, 16, 17), (2, 17, 17.5), (2.5, 17.5, 18)):
            lo = (x - r if back or x > 0 else -W, y - r)
            hi = (min(x + r, W) if back or x < 0 else W, D if back else y + r)
            b.remove((*lo, z0), (*hi, z1))
        b.remove((x - 2, y - 2, 0), (x + 2, y + 2, 1))
        b.fill(lambda px, py, pz: "" if math.hypot(px - x, py - y) < 1.75 else None, (x - 2, y - 2, 7), (x + 2, y + 2, 9))


def trim(coll):
    """Skirting, rail, cornice, ceiling beams. The walls themselves stay bare: real stone and plaster."""
    b = kit.Bricks("HallTrim", coll, .5, seed=21)
    e0, e1, d0, d1 = CX - WR - 1, CX + WR + 1, DY - DW - 1.5, DY + DW + 1.5

    def run(a, e, z0, z1, deep, fam, wall, **kw):
        lo, hi = {"back": ((a, D - deep), (e, D)), "front": ((a, F0), (e, F0 + deep)), "left": ((-W, a), (-W + deep, e)), "right": ((W - deep, a), (W, e))}[wall]
        b.box((*lo, z0), (*hi, z1), fam, part=wall, **kw)
    parts = [("back", -W, e0), ("back", e0, e1), ("back", e1, W), ("left", F0, d0), ("left", d1, D), ("right", F0, D), ("front", -W, W)]
    for wall, a, e in parts:
        run(a, e, 0, 1, .5, "SLATE", wall, bias=.2)
        if (wall, a) != ("back", e0):                             # rail where the stone ends and the plaster begins
            run(a, e, STONE - .5, STONE, .5, "WALNUT", wall, bias=.2)
            run(a, e, STONE, STONE + .5, 1.0, "WALNUT", wall, plate=True, bias=1.0)
    # pilasters: in the three free corners and on the long walls
    for sx, sy in ((-1, 1), (1, -1), (-1, -1)):
        side, end = ("left" if sx < 0 else "right"), ("back" if sy > 0 else "front")
        x, y = sx * W, D if sy > 0 else F0
        q = lambda dx, dy: ((min(x, x - sx * dx), min(y, y - sy * dy)), (max(x, x - sx * dx), max(y, y - sy * dy)))
        for (lo, hi), z0, z1, fam, bias in ((q(1, 1.5), 0, 16, "MARBLE", -.8), (q(1.5, 1), 0, 16, "MARBLE", -.5), (q(2, 2), 0, 1, "SLATE", 0), (q(2, 2), 15, 15.5, "GOLD", -1)):
            b.box((*lo, z0), (*hi, z1), fam, bias=bias, part=end)
    for wall, m in (("right", -4.0), ("front", 5.0), ("front", -5.0)):
        run(m - 1, m + 1, 1, 15, .5, lambda x, y, z: ("MARBLE", -.4 if int(z / 1.5) % 2 else .2), wall)
        run(m - 1.5, m + 1.5, 0, 1, 1.0, "SLATE", wall)
        run(m - 1.5, m + 1.5, 15, 15.5, 1.0, "GOLD", wall, bias=-1)
        run(m - 1.5, m + 1.5, 15.5, 16, 1.0, "MARBLE", wall, bias=.4)
    # cornice: small tooth row between two steps
    for wall, a, e in (("back", -W, W), ("front", -W, W), ("left", F0, D), ("right", F0, D)):
        run(a, e, 16, 16.5, .5, "MARBLE", wall, bias=-1)
        c = [(p + .5) for p in range(int(a), int(e))]
        run(a, e, 16.5, 17, .5, "SLATE", wall, bias=-.4)
        for p in c:
            run(p - .5, p, 16.5, 17, 1.0, "MARBLE", wall, bias=.2)
        run(a, e, 17, 17.5, 1.5, "MARBLE", wall)
        run(a, e, 17.5, 18, 2.0, "MARBLE", wall, bias=.4)
    clear_blocks(b)
    out = weathered(b, .25, .06, 0, 3).finish(rough=.01)
    b = kit.Bricks("HallBeams", coll, .5, seed=23)
    for x in (-12, -6, 0, 6, 12):
        b.box((x - .5, F0 + 2, 17), (x + .5, D - 2, 18), "WALNUT", bias=-.6)
    for y in (-16, -10, -4, 2, 8):
        b.box((-W + 2, y - .5, 17), (W - 2, y + .5, 18), "WALNUT", bias=-.6)
    b.box((LAMP[0] - 1.5, LAMP[1] - 1.5, 17), (LAMP[0] + 1.5, LAMP[1] + 1.5, 17.5), "WALNUT", bias=.4)
    clear_blocks(b)
    out += b.finish(rough=.01)
    # gold line under the cornice
    g = kit.Bricks("HallLines", coll, .25, seed=25)
    g.box((-W + 2, D - .75, 16), (W, D - .5, 16.25), "GOLD", bias=-.6, part="back").box((-W + .5, F0, 16), (-W + .75, D - 2, 16.25), "GOLD", bias=-.6, part="left")
    clear_blocks(g)
    return out + g.finish(rough=0)


def window(coll):
    b = kit.Bricks("HallWindow", coll, .5, seed=4)
    way = lambda x, z: math.hypot(x - CX, z - ZS) if z > ZS else abs(x - CX)

    def stone(x, y, z):
        d = way(x, z)
        if d < WR:
            return None
        a = math.atan2(z - ZS, x - CX)
        if z > ZS and abs(a - math.pi / 2) < .13 and y > D - 1.5:
            return "GOLD" if d > WR + .5 or y < D - 1 else "MARBLE"          # keystone
        if y > D:
            return ("MARBLE", -1) if d < WR + .5 else None
        if y > D - .5:
            block = int((a / math.pi * 14) if z > ZS else z / 1.0) % 2
            return ("MARBLE", .5 if block else -.6) if d < WR + 1.05 else None
        if y > D - 1 and WR + .4 < d < WR + 1.05:                            # a second, higher rim
            return "MARBLE", .4
        return None
    b.fill(stone, (CX - WR - 1.5, D - 1.5, Z0), (CX + WR + 1.5, D + 1.5, ZS + WR + 1.5))
    for s in (-1, 1):                                                        # small capitals where the arch starts
        x = CX + s * (WR + .5)
        b.box((x - 1, D - 1, ZS - .5), (x + 1, D, ZS), "GOLD", bias=-.4)
        b.box((x - .5, D - 1, Z0 - 1.5), (x + .5, D, Z0 - .5), "MARBLE", bias=-1)
    b.remove((CX - WR, D - 1, ZS - .5), (CX + WR, D, ZS))
    b.box((CX - WR - 1.5, D - 1.5, Z0 - .5), (CX + WR + 1.5, D + 1.5, Z0), "MARBLE", bias=.5)
    b.box((CX - WR - 1, D - 1, Z0 - 1), (CX + WR + 1, D, Z0 - .5), "MARBLE", bias=-.8)
    out = weathered(b, .35, .22, .02, 4).finish(rough=.03)
    g = kit.Bricks("HallSash", coll, .25, seed=6, odd=True)
    m = .27

    def sash(x, y, z):
        d = way(x, z)
        if d >= WR + .1:
            return None
        if d > WR - .3:
            return "WALNUT", -.4
        u = abs(x - CX)
        if z < ZS:
            bar = u < .13 or (abs((z - Z0) % 3.75 - .12) < .13 and z > Z0 + 1)
        else:
            bar = z < ZS + .26 or u < .13
        return ("IRON", -.2) if bar else None
    g.fill(sash, (CX - WR - .5, D + .5, Z0), (CX + WR + .5, D + .9, ZS + WR + .5))
    out += g.finish(rough=0)
    # garden wall and trees outside, only a dark outline before the moon
    t = kit.Bricks("HallGarden", coll, .5, seed=31)
    t.box((-3, 17, 2), (21, 17.5, 3), "SLATE", bias=-1).box((-3, 16.5, 3), (21, 18, 3.5), "SLATE")
    for p in range(-3, 21, 2):
        t.box((p, 17, 3.5), (p + .5, 17.5, 5), "SLATE", bias=-.8)
    t.box((-3, 16.5, 5), (21, 18, 5.5), "SLATE", bias=-.3)
    for x, y, h, r in ((1.5, 21, 11.5, 2.2), (13.5, 22, 8.5, 1.9), (17, 20, 13, 2.2)):
        for k in range(int(2 * h)):
            u = k / (2 * h)
            rr = max(.5, r * (1 - u) ** .7 * (1 if k % 3 else .75))
            t.lathe([(rr, 1 + k * .5), (rr, 1.5 + k * .5)], ("SLATE", -1.2), centre=(x, y))
    trees = t.finish(rough=.08)
    for o in trees:                                               # CastShadow = false: the moonlight must reach the floor
        o.visible_shadow = False
    return out + trees


def door(coll):
    """Stone frame with a low gable, 9 x 12 free, and two open wooden wings."""
    b = kit.Bricks("HallDoor", coll, .5, seed=12)
    a, e = DY - DW, DY + DW
    for s, y0 in ((-1, a - 1.5), (1, e)):
        b.box((-W - 2, y0, 0), (-W + 1, y0 + 1.5, 12), lambda x, y, z: ("MARBLE", -.7 if int(z / 1.5) % 2 else .3))
        b.box((-W, y0 + .5, 2), (-W + 1.5, y0 + 1, 11), "MARBLE", bias=.6)
        b.box((-W - 2, y0 - (.5 if s < 0 else 0), 0), (-W + 2, y0 + (1.5 if s < 0 else 2), 1), "SLATE")
        b.box((-W, y0 - (.5 if s < 0 else 0), 11), (-W + 1.5, y0 + (1.5 if s < 0 else 2), 11.5), "GOLD", bias=-.5)
        b.box((-W, y0 - (.5 if s < 0 else 0), 11.5), (-W + 2, y0 + (1.5 if s < 0 else 2), 12), "MARBLE", bias=.4)
    b.box((-W - 2, a - 1.5, 12), (-W + 1, e + 1.5, 13), lambda x, y, z: ("MARBLE", .4 if int((y + 40) / 1.5) % 2 else -.4))
    b.box((-W, a - 1.5, 13), (-W + .5, e + 1.5, 13.5), "SLATE")
    for i in range(int(2 * DW + 3)):
        b.box((-W, a - 1.5 + i, 13), (-W + 1, a - 1 + i, 13.5), "MARBLE")
    b.box((-W, a - 2, 13.5), (-W + 2, e + 2, 14), "MARBLE", bias=.6)
    for k in range(4):                                             # low gable
        w = DW + 2 - k * 1.5
        b.box((-W, DY - w, 14 + k * .5), (-W + .5, DY + w, 14.5 + k * .5), "SLATE", bias=-.3)
        for s in (-1, 1):
            q = sorted((DY + s * w, DY + s * (w - 2)))
            b.box((-W, q[0], 14 + k * .5), (-W + 1.5, q[1], 14.5 + k * .5), "MARBLE", bias=.3)
    out = weathered(b, .35, .15, .01, 5).finish(rough=.02)
    g = kit.Bricks("HallDoorGold", coll, .25, seed=13)
    # round ornament in the middle of the beam: a blue stone in a gold ring with leaves to both sides
    g.fill(lambda x, y, z: (lambda d: "LAPIS" if d < .45 else "GOLD" if d < .8 else None)(math.hypot(y - DY, z - 12.5)),
           (-W + 1, DY - 1, 11.75), (-W + 1.25, DY + 1, 13.25))
    g.fill(lambda x, y, z: "LAPIS" if math.hypot(y - DY, z - 12.5) < .3 else None, (-W + 1.25, DY - 1, 12), (-W + 1.5, DY + 1, 13))
    for s in (-1, 1):                                              # laurel branch: a stem with pairs of leaves
        g.box((-W + 1, min(DY + s, DY + s * 4), 12.5), (-W + 1.12, max(DY + s, DY + s * 4), 12.6), "BRONZE", plate=True)
        for i in range(6):
            for u in (-1, 1):
                g.loose((-W + 1.10, DY + s * (1.25 + i * .48), 12.5 + u * .17), "GOLD", 2, axis="y",
                        rot=(s * u * 32, 0, 0), shade=2 + (i + (u > 0)) % 3, cell=.19 - i * .008)
    out += g.finish(rough=0)
    # wings stand open against the walls of the passage
    for s, y in ((-1, a), (1, e)):
        w = kit.Bricks("HallDoorWing", coll, .25, seed=14 + s)
        y0, y1 = (y, y + .25) if s < 0 else (y - .25, y)
        x0, x1 = -W - 6.5, -W - 2
        def wood(x, yy, z, x0=x0, x1=x1):
            u, v = min(x - x0, x1 - x), z % 3.9
            return "WALNUT", (.6 if u < .5 or v < .5 else -1.0 if u < .75 or v < .75 or v > 3.65 else -.2)
        w.fill(wood, (x0, y0, 0), (x1, y1, 11.75))
        i0, i1 = (y1, y1 + .25) if s < 0 else (y0 - .25, y0)
        for z in (.75, 4.65, 8.55):
            w.box((x0 + 1.25, i0, z + .5), (x1 - 1.25, i1, z + 2.5), "WALNUT", bias=.2)
        w.box((x0 + .25, i0, 5), (x0 + .75, i1, 6.5), "GOLD")
        w.box((x0 + .25, i0 + (.25 if s < 0 else -.25), 5.25), (x0 + .5, i1 + (.25 if s < 0 else -.25), 6.25), "GOLD", bias=.5)
        out += w.finish(rough=0)
    # rail in the next room
    r = kit.Bricks("HallNextTrim", coll, .5, seed=16)
    n0, n1 = DY - 7, DY + 7
    r.box((-29, n0, 5), (-28.5, n1, 5.5), "WALNUT").box((-29, n0, 0), (-28.5, n1, 1), "SLATE")
    r.box((-28.5, n1 - .5, 5), (-19, n1, 5.5), "WALNUT").box((-28.5, n1 - .5, 0), (-19, n1, 1), "SLATE")
    r.box((-29, n0, 14), (-28.5, n1, 15), "MARBLE")
    return out + r.finish(rough=0)


def sconce(coll, x, y, z, turn, seed=2):
    """Wall lantern: back plate, a bent arm and an eight-sided lantern that hangs from it, with thin glazing bars, a pitched roof and a finial.
    The wall is the plane y = 0 of its own space, it looks to -Y; turn in degrees. z = lower edge of the glass."""
    b = treasures.Mosaic("HallSconce", coll, .125, (x, y, z), turn, seed=2, calm=.6, levels=(2, 1), loose=0)
    Y = -1.3125
    oct_ = lambda x, y, r: max(abs(x), abs(y - Y), (abs(x) + abs(y - Y)) * .7071 * 1.02) < r
    b.box((-.375, -.125, .25), (.375, 0, 2.75), "BRONZE", bias=-.4).box((-.25, -.25, .125), (.25, 0, 2.875), "GOLD", bias=-.5)
    b.box((-.25, -.25, .5), (.25, -.125, 2.5), "BRONZE", bias=.2)
    b.tube([(0, -.2, 1.0), (0, -.45, 1.9), (0, -.62, 2.75), (0, -1.0, 3.0), (0, Y, 2.95)], .10, ("BRONZE", .7))
    b.box((-.0625, Y - .0625, 2.5), (.0625, Y + .0625, 3.0), "GOLD")
    b.fill(lambda x, y, z: ("GOLD", .6) if math.hypot(x, z - 1.62) < .17 else None, (-.25, -.375, 1.375), (.25, -.25, 1.875))
    for r, z0, z1, fam, bias in ((.25, -.5, -.375, "GOLD", 0), (.375, -.375, -.25, "BRONZE", 0), (.60, -.25, -.125, "GOLD", -.2), (.70, -.125, 0, "BRONZE", .3),
                                 (.75, 1.5, 1.625, "GOLD", .3), (.65, 1.625, 1.75, "BRONZE", .2), (.52, 1.75, 1.875, "BRONZE", 0), (.40, 1.875, 2.0, "BRONZE", .2),
                                 (.27, 2.0, 2.25, "BRONZE", 0), (.15, 2.25, 2.5, "GOLD", .5)):
        b.fill(lambda x, y, z: (fam, bias) if oct_(x, y, r) else None, (-.875, Y - .875, z0), (.875, Y + .875, z1))

    def glass(x, y, z):
        if not oct_(x, y, .60):
            return None
        if oct_(x, y, .47) and 0 < z < 1.5:
            return "GLOW", 0
        u, v = abs(x), abs(y - Y)
        if abs(u - v) > .28 and max(u, v) > .5 and .18 < min(u, v) < .32:
            return "BRONZE", .5                                    # eight thin bars
        k = abs(z - .72)
        return ("GLOW", round(1.1 - 3.9 * k, 1)) if max(u, v) < .56 else None
    b.fill(glass, (-.875, Y - .875, 0), (.875, Y + .875, 1.5))
    for s_ in (-1, 1):                                             # one cross bar round the glass
        b.fill(lambda x, y, z: ("BRONZE", .4) if oct_(x, y, .625) and not oct_(x, y, .50) else None, (-.875, Y - .875, 1.0), (.875, Y + .875, 1.125))
    return b.finish(rough=0)


def chandelier(coll):
    """Hanging lamp: bronze ring with eight small brick lanterns, gold body, blue glass drops, chain."""
    cx, cy = LAMP
    R = 2.5
    b = kit.Bricks("HallLamp", coll, .25, origin=(cx, cy, 0), seed=17)
    b.lathe([(.2, 11.5), (.3, 11.75), (.3, 12), (.7, 12.01), (.9, 12.4), (.9, 12.75), (.55, 13.1), (.35, 13.3), (.3, 14.4), (.6, 14.5), (.6, 14.75), (.3, 15), (.3, 15.5)],
            lambda a, d, z: "GOLD" if z < 12 or 12.5 < z < 12.8 or 14.4 < z < 14.8 else ("BRONZE", .6))
    b.fill(lambda x, y, z: ("BRONZE", .5) if R - .2 < math.hypot(x, y) < R + .16 else None, (-3.25, -3.25, 13), (3.25, 3.25, 13.25))
    for i in range(4):
        a = i * math.pi / 2
        p = lambda r, z: (r * math.cos(a), r * math.sin(a), z)
        b.tube([p(.4, 14.6), p(1.2, 14.75), p(2.0, 14.2), p(R - .1, 13.3)], .13, "GOLD")
        b.tube([p(.6, 12.3), p(1.4, 12.2), p(R - .1, 12.95)], .13, "BRONZE")
    out = b.finish(rough=0)
    g = kit.Bricks("HallLampGlass", coll, .125, origin=(cx, cy, 0), seed=18)
    for i in range(8):
        a = math.tau * (i + .5) / 8
        x, y = round(R * math.cos(a) * 4) / 4, round(R * math.sin(a) * 4) / 4
        q = lambda h, z0, z1, fam, **kw: g.box((x - h, y - h, z0), (x + h, y + h, z1), fam, **kw)
        q(.125, 12.75, 13.0, "GOLD", bias=-.6)
        q(.375, 13.25, 13.375, "GOLD")
        q(.25, 13.375, 13.5, "BRONZE")
        q(.25, 13.5, 14.25, "GLOW", bias=.6)
        for sx in (-.375, .25):                                    # lantern corners
            for sy in (-.375, .25):
                g.box((x + sx, y + sy, 13.375), (x + sx + .125, y + sy + .125, 14.25), "BRONZE")
        q(.375, 14.25, 14.375, "GOLD")
        q(.25, 14.375, 14.5, "BRONZE")
        q(.125, 14.5, 14.625, "GOLD")
    out += g.finish(rough=0, upright=.5)
    for i in range(8):                                             # chain
        d = kit.Bricks("HallLampChain", coll, .25, origin=(cx, cy, 0), seed=19) if i == 0 else d
        d.loose((0, 0, 15.6 + i * .2), "BRONZE", 2 if i % 2 else 1, rot=(0, 0, 90 * (i % 2) + 45), shade=2 + i % 2, cell=.2)
    out += d.finish(rough=0)
    d = kit.Bricks("HallLampDrops", coll, .125, origin=(cx, cy, 0), seed=19)
    for i in range(32):                                            # small blue glass drops under the ring
        a = math.tau * i / 32
        for k in range(2 + (i % 2)):
            d.loose((R * math.cos(a), R * math.sin(a), 12.94 - k * .15), "LAPIS" if k else "GOLD", 1, rot=(0, 0, math.degrees(a) + 45 * k), shade=3 + k % 2, cell=.14)
    return out + d.finish()


def picture_frame(coll):
    x, z, w, h = PIC
    b = kit.Bricks("HallFrame", coll, .25, seed=26)
    def f(px, y, pz):
        o = max(abs(px - x) - w / 2, abs(pz - z) - h / 2)           # distance outside of the canvas
        deep = D - y
        if o < -.1 or o > 1.0:
            return None
        lim = (.5, .75, 1.0, .5)[min(3, int(max(o, 0) / .25))]
        if deep > lim:
            return None
        n = min(3, int(max(o, 0) / .25))
        return ("GOLD", (-1.3, .3, .6, -.7)[n])
    b.fill(f, (x - w / 2 - 1, D - 1, z - h / 2 - 1), (x + w / 2 + 1, D, z + h / 2 + 1))
    out = b.finish(rough=.01)
    g = kit.Bricks("HallFrameOrnament", coll, .125, seed=27)
    for sx in (-1, 1):
        for sz in (-1, 1):                                         # leaf fans on the corners
            cx, cz = x + sx * (w / 2 + .5), z + sz * (h / 2 + .5)
            g.loose((cx, D - 1.12, cz), "GOLD", 2, shade=4, cell=.3)
            for i in range(9):
                a = math.radians(-22 + i * 16.7)
                for k in range(3):
                    r = .36 + k * .24
                    dx, dz = -sx * math.cos(a), -sz * math.sin(a)
                    g.loose((cx + dx * r + sx * .25, D - 1.10 + k * .03 + i % 3 * .008, cz + dz * r + sz * .25), "GOLD", 2, axis="x",
                            rot=(0, -math.degrees(math.atan2(dz, dx)), 0), shade=1 + (i + k) % 4, cell=.17 - k * .02)
    for i in range(48):                                            # pearl row on the middle step
        t = (i + .5) / 48
        for s in (-1, 1):
            g.loose((x - w / 2 + w * t, D - .79, z + s * (h / 2 + .37)), "GOLD", 1, rot=(0, 45, 0), shade=3 + i % 2, cell=.125)
    for i in range(30):
        t = (i + .5) / 30
        for s in (-1, 1):
            g.loose((x + s * (w / 2 + .37), D - .79, z - h / 2 + h * t), "GOLD", 1, rot=(0, 45, 0), shade=3 + i % 2, cell=.125)
    # name plate and picture lamp
    g.box((x - 1, D - 1.125, z - h / 2 - .75), (x + 1, D - 1, z - h / 2 - .25), "BRONZE", bias=1)
    out += g.finish(rough=0)
    p = kit.Bricks("HallPictureLamp", coll, .25, seed=28)
    t = z + h / 2 + 1
    for sx in (-2, 1.75):
        p.box((x + sx, D - 2.25, t), (x + sx + .25, D, t + .25), "BRONZE")
    p.box((x - 2.75, D - 2.5, t), (x + 2.75, D - 2, t + .5), "BRONZE", bias=.5)
    p.box((x - 2.5, D - 2.5, t - .25), (x + 2.5, D - 2, t), lambda px, y, pz: ("BRONZE", .5) if int((px - x + 2.5) / .25) % 5 == 4 else ("GLOW", .2))
    return out + p.finish(rough=0)


def ropes(coll, posts, name="HallRope"):
    """Brass posts with a velvet rope between them."""
    b = kit.Bricks(name, coll, .125, seed=33, odd=False)
    for x, y in posts:
        b.lathe([(.80, 0), (.80, .125), (.72, .126), (.72, .25), (.45, .26), (.45, .375), (.20, .376), (.20, 3.1), (.33, 3.11), (.33, 3.375),
                 (.20, 3.38), (.20, 3.5), (.30, 3.51), (.34, 3.75), (.25, 3.95), (.1, 4.0)],
                lambda a, d, z: ("GOLD", -.8 if z < .13 or 2.9 < z < 3.1 else .2), centre=(x, y))
    out = b.finish(rough=0, upright=.6)
    r = kit.Bricks(name + "Velvet", coll, .25, seed=34)
    for (x0, y0), (x1, y1) in zip(posts, posts[1:]):
        ln = math.hypot(x1 - x0, y1 - y0)
        n = max(6, round(ln / .27))
        turn = math.degrees(math.atan2(y1 - y0, x1 - x0))
        for i in range(n):
            t = (i + .5) / n
            s = .045 + .91 * t
            z = 3.2 - 4 * .95 * t * (1 - t)
            slope = -4 * .95 * (1 - 2 * t) / (ln * .88)
            r.loose((x0 + (x1 - x0) * s, y0 + (y1 - y0) * s + i % 2 * .012, z), "RED", 1, rot=(0, -math.degrees(math.atan(slope)), turn),
                    shade=(2, 3, 1, 2, 3)[i % 5], cell=.27)
        for s in (.055, .945):                                      # gold ends
            r.loose((x0 + (x1 - x0) * s, y0 + (y1 - y0) * s, 3.14), "GOLD", 1, rot=(0, (s - .5) * -100, turn), shade=3, cell=.33)
    return out + r.finish(rough=0)


def bench(coll, x, y, turn=0):
    b = kit.Bricks("HallBench", coll, .25, origin=(x, y, 0), rotation_z=turn, seed=35)
    for sx in (-2.5, 2.0):
        for sy in (-.75, .5):
            b.box((sx, sy, 0), (sx + .5, sy + .25, 1.25), "WALNUT", bias=-.5).box((sx, sy, 0), (sx + .5, sy + .25, .25), "GOLD", bias=-1)
    b.box((-2.5, -.5, .5), (2.5, -.25, .75), "WALNUT", bias=-1).box((-2.75, -1, 1.25), (2.75, 1, 1.5), "WALNUT")
    b.box((-2.5, -1, 1.5), (2.5, 1, 1.75), lambda x, y, z: ("RED", -.3 if int((x + 9) / .75) % 2 else .2))
    b.box((-2.75, -1, 1.5), (-2.5, 1, 1.75), "WALNUT", bias=.4).box((2.5, -1, 1.5), (2.75, 1, 1.75), "WALNUT", bias=.4)
    return b.finish(rough=.01)


def plant(coll, x, y, seed, tall=1.0):
    """Palm in a glazed pot."""
    r = random.Random(seed)
    b = kit.Bricks("HallPlant", coll, .25, origin=(x, y, 0), seed=seed)
    b.lathe([(.85, 0), (.85, .25), (.7, .26), (.95, .8), (1.15, 1.3), (1.1, 1.75), (1.3, 1.76), (1.3, 2.0)],
            lambda a, d, z: ("GOLD", .5) if z < .25 or z > 1.75 else ("LAPIS", 1.0 if 1.0 < z < 1.25 else .3), wall=.45)
    b.lathe([(.9, 1.5), (.9, 1.75)], ("WALNUT", -1))
    top = 4.0 * tall
    b.tube([(0, 0, 1.6), (.10, 0, 2.6), (0, .05, top)], lambda t: .30 - .08 * t, lambda t: ("WALNUT", .9 if int(t * 12) % 2 else -.2))      # ringed trunk, 2 studs free
    for i in range(15):                                          # 15 fronds: the golden angle spreads them evenly, the inner ones stand steeper
        a = i * 2.39996 + r.uniform(-.08, .08)
        k_ = i / 14
        ln, up = 2.75 - .55 * k_ + r.uniform(-.12, .12), .30 + 1.0 * k_
        yaw = math.degrees(a)
        for k in range(9):
            t = (k + .5) / 9
            q = ln * math.cos(up) * t + .1
            z = top + ln * (math.sin(up) * t - .62 * t * t * (1.25 - .3 * up))
            slope = math.degrees(math.atan2(math.sin(up) - 1.24 * t * (1.25 - .3 * up), math.cos(up)))
            sh = min(3, max(0, int(.2 + 2.9 * t * t + .6 * r.random())))                 # dark by the trunk, light only at the tips
            b.loose((q * math.cos(a), q * math.sin(a), z), "LEAF", 1, rot=(0, -slope, yaw), shade=sh, cell=.22, plate=k > 1)
            if k > 1:
                wide = .25 + .34 * math.sin(math.pi * min(1, t * 1.05)) ** .7
                for s in (-1, 1):                                 # side leaves hang a little
                    ox, oy = -math.sin(a) * s * wide * .60, math.cos(a) * s * wide * .60
                    b.loose((q * math.cos(a) + ox, q * math.sin(a) + oy, z - .06), "LEAF", 3 if .2 < t < .85 else 2,
                            rot=(0, 24, yaw + s * 52), shade=max(0, sh - (s > 0)), plate=True, cell=.17)
    return b.finish(rough=0)


# ------------------------------------------------------------------ all together
def cull(objs):
    """Take away brick sides that lie on the floor, the walls or the ceiling: nobody can ever see them."""
    gone = 0
    for o in objs:
        if o.get("kind") != "bricks":
            continue
        m, rot = o.matrix_world, o.matrix_world.to_3x3()
        bm = bmesh.new()
        bm.from_mesh(o.data)
        dead = []
        for f in bm.faces:
            f.normal_update()
            p, n = m @ f.calc_center_median(), rot @ f.normal
            in_window = abs(p.x - CX) < WR + .5 and p.z > Z0
            if (n.z < -.9 and abs(p.z) < .01) or (n.z > .9 and abs(p.z - H) < .01) or \
               (n.y > .9 and abs(p.y - D) < .01 and not in_window) or (n.x > .9 and abs(p.x - W) < .01) or (n.y < -.9 and abs(p.y - F0) < .01) or (n.x < -.9 and abs(p.x + W) < .01 and abs(p.y - DY) > DW) or \
               (n.x < -.9 and p.x < -28.9) or (p.x < -18 and ((n.y > .9 and abs(p.y - DY - 7) < .01) or (n.y < -.9 and p.y < DY - 6.9) or (n.z > .9 and p.z > 14.9))) or (n.y > .9 and p.y > D + 1.4 and p.y < 16) or (n.y > .5 and p.y > 16):
                dead.append(f)
        gone += len(dead)
        bmesh.ops.delete(bm, geom=dead, context="FACES")
        bm.to_mesh(o.data)
        bm.free()
    return gone


POSTS = [(-12.25, 8.25), (-8.5, 8.25), (-4.75, 8.25)]
COLUMNS = [(14.5, 10), (-15, 7.5), (15, -16.5)]
SCONCES = [(-W + 1.5, DY + DW + .75, 7.9, 90), (-W + 1.5, DY - DW - .75, 7.9, 90), (-W, 3.4, 10.1, 90), (-29.0, DY + 2.5, 8.75, 90),
           (W, -1.0, 10.1, -90), (9.5, F0, 10.1, 180), (-9.5, F0, 10.1, 180)]        # x, y, height of the glass, turn


def zone(o):
    """The wall a mesh belongs to. All bricks of one wall and one sheet become ONE mesh; a phone draws them at once."""
    n = o.name.split(".")[0]
    for z, starts in (("Lamp", ("HallLamp",)), ("Ceiling", ("HallBeams",)), ("Left", ("HallDoor", "HallNext", "HallTrim_left", "HallLines_left")),
                      ("Right", ("HallTrim_right",)), ("Front", ("HallTrim_front",)), ("Garden", ("HallGarden",))):
        if n.startswith(starts):
            return z
    if n.startswith("HallColumnTop"):
        x = sum(v.co.x for v in o.data.vertices) / len(o.data.vertices)
        y = sum(v.co.y for v in o.data.vertices) / len(o.data.vertices)
        return "Back" if y > 9 else "Left" if x < 0 else "Right"
    return "Back"


def build(collection, origin=(0, 0, 0), rotation_z=0):
    c = collection
    was, kit.GLOW_POWER = kit.GLOW_POWER, 1.25
    out = surfaces(c)
    fixed = trim(c) + window(c) + door(c) + picture_frame(c) + chandelier(c) + ropes(c, POSTS)
    for x, y in COLUMNS:
        fixed += column_top(c, x, y)
    copies = []                                                    # things that stand here more than once: one mesh, many places
    for x, y in COLUMNS:
        copies += column(c, x, y, 50)
    for x, y, z, turn in SCONCES:
        copies += sconce(c, x, y, z, turn)
    copies += bench(c, 15.75, 3.4, -90) + bench(c, 0, F0 + 1.25, 180)
    copies += plant(c, 15, 6.5, 3) + plant(c, -15.4, 3.1, 3) + plant(c, -12.9, F0 + 2.0, 3)
    kit.GLOW_POWER = was
    bpy.context.view_layer.update()
    print("hidden sides taken away:", cull(out + fixed))
    zones = {}
    for o in fixed:
        zones.setdefault((zone(o), o["maps"], bool(o.get("glow"))), []).append(o)
    for (z, maps, glow), objs in sorted(zones.items()):
        shadow = objs[0].visible_shadow
        for o in kit.join(objs, "Hall" + z):
            o.visible_shadow = shadow
            out.append(o)
    out += copies
    # The weak light from everywhere (Roblox Ambient) is world light in Blender: it must pass the right and the front wall, or the closed room is black
    for o in out:
        if o.name.startswith(("HallRight", "HallFront")):
            o.visible_diffuse = False
    place = Matrix.Translation(origin) @ Matrix.Rotation(math.radians(rotation_z), 4, "Z")
    for o in out:
        o.matrix_world = place @ o.matrix_world
    return out


PLAN = []                                          # every light of the picture with its Roblox values, filled by lamp()


def lamp(kind, name, at, target, colour, power, size=.3, angle=60, soft=.6, shadow=False, phone=False, reach=None):
    """One light, in Blender and as a line of the Roblox table. reach = Range in studs, never more than 60 (engine limit).
    phone: it stays on for weak phones (all others are switched off there)."""
    o = kit.light(kind, name, at, target, colour, power, size, angle, soft)
    o.data.use_shadow = shadow
    d = (Vector(target) - Vector(at)).length if kind != "POINT" else 7.0
    if kind != "SUN":
        reach = reach or min(60, max(12, round(d * 1.9)))
        assert reach <= 60 and d < reach * .75, f"{name}: a Roblox light ends at {reach} studs"
        s = power / (d * d) * (1 if kind == "SPOT" else 2 if kind == "POINT" else .8) / 11               # only a first value for Studio
        PLAN.append(dict(name=name, type={"SPOT": "SpotLight", "POINT": "PointLight", "AREA": "SurfaceLight"}[kind], range=reach, brightness=round(min(max(s, .2), 10), 2),
                         angle=round(angle) if kind == "SPOT" else 120 if kind == "AREA" else None, color=colour, shadows=shadow, phone=phone,
                         position=[round(q, 2) for q in at], target=[round(q, 2) for q in target]))
    else:
        PLAN.append(dict(name=name, type="Lighting", color=colour, shadows=True, phone=True, direction=[round(q, 3) for q in (Vector(target) - Vector(at)).normalized()],
                         note="the one directional light: set ClockTime and GeographicLatitude so that it shines this way; Brightness about 2, ShadowSoftness .1"))
    return o


def lights(phone=False):
    """Moonlight is the directional light of the scene, all others are Roblox lights with a range of at most 60 studs. PHONE PLAN: only the moon and
    SmashKey (corner.py) throw shadows, 10 local lights stay on. phone=True makes only those."""
    PLAN.clear()
    kit.ambient(.7)
    warm, cool, wash = kit.LAMP_WARM, kit.MOON_COOL, "#A9CFD6"
    A = Vector((0, 0, 40))
    lamp("SUN", "Moonlight", A, A + MOONWAY, "#8DBCEB", 4.0, .45, phone=True)
    lamp("SPOT", "LampDown", (*LAMP, 11.4), (0, LAMP[1] + 1, 0), warm, 2600, .5, 120, .9, shadow=True)
    lamp("POINT", "LampLight", (*LAMP, 10.6), (0, 0, 0), warm, 330, 1.0, phone=True)
    for k, (x, y, z, turn) in enumerate(SCONCES):
        if k != 3:
            a = math.radians(turn)
            lamp("POINT", f"SconceLight{k + 1}", (x + 1.9 * math.sin(a), y - 1.9 * math.cos(a), z + .8), (0, 0, 0), warm, 230, .3, phone=k == 2)
    lamp("POINT", "NextRoomLight", (-26, DY + 2.5, 9.0), (0, 0, 0), warm, 1000, .4)
    x, z, w, h = PIC
    lamp("SPOT", "PictureLight", (x, D - 4.8, z + h / 2 + 1.6), (x, D, z - 1.2), kit.KEY_WARM, 260, .5, 100, .8, phone=True)
    # grazing light: it runs along the walls, so every block, joint and crack draws its relief. Weak behind the smash: that wall stays dark
    lamp("SPOT", "GrazeBack", (-7.5, D - 2.6, 15.0), (-10.5, D, 1.0), wash, 2300, .6, 100, 1, phone=True)
    lamp("SPOT", "GrazeRight", (13.0, D - 2.6, 15.5), (12.6, D, 3.0), wash, 1000, .6, 110, 1)
    lamp("SPOT", "GrazeLeft", (-W + 2.6, 0, 15.5), (-W, 3.0, 1.0), wash, 2000, .6, 120, 1, phone=True)
    lamp("SPOT", "GrazeEast", (W - 2.6, -6, 15.5), (W, -7.0, 1.0), wash, 1700, .6, 120, 1)
    lamp("AREA", "Fill", (13, -16, 9), (-3, 6, 4), cool, 130, 8, phone=True, reach=42)
    if phone:
        for q in [q for q in PLAN if not q["phone"]]:
            bpy.data.objects.remove(bpy.data.objects[q["name"]])


def haze(strength=.05):
    """Moonlight you can see in the dusty air. In Roblox: Beam objects with textures/light_beam.png (LightEmission 1, Transparency .95), 13 flat strips."""
    vs, fs, uvs = [], [], []
    for x in (3.9, 4.5, 5.1, 5.7, 6.5, 7.0, 7.5, 8.0, 8.5, 9.3, 9.9, 10.5, 11.1):
        lo, hi = Vector((x, D, Z0 + .2)), Vector((x, D, opening(x) - .4))
        ends = [p + MOONWAY * (p.z / -MOONWAY.z) for p in (lo, hi)]
        fs.append(tuple(range(len(vs), len(vs) + 4)))
        vs += [tuple(p) for p in (lo, ends[0], ends[1], hi)]
        uvs += [(0, 0), (1, 0), (1, 1), (0, 1)]
    o = kit._object("HallBeams_Light", vs, fs, uvs, M.alpha_map("light_beam", 1.0, strength), kit.collection("_Sky"), "beam", "")
    for q in ("visible_shadow", "visible_diffuse", "visible_glossy"):
        setattr(o, q, False)
    return o


def sky(c=None):
    """The moon stands at MOON for every camera. In the game: a MeshPart (Sky_Moon in the FBX) with moon_color as its texture and
    Neon-like own light, CastShadow off; Sky_MoonGlow is the halo card behind it; textures/sky_*.png are the 6 pictures of a Sky object."""
    return kit.sky(c or kit.collection("_Sky"), MOON[0], MOON[1], (*GUESSER, 5.5))


VIEWS = {   # eye, target, lens
    "wide": ((1.5, -15.0, 5.6), (-.5, 6, 6.4), 23),
    "right": ((-6.5, -14.5, 5.8), (9, 0, 6.6), 22),
    "back": ((3, 7, 6.5), (-3, -22, 6.6), 22),
    "door": ((3, -10, 5.6), (-17, -12, 6.5), 22),
    "window": ((3, -8, 5.8), (6.5, 12, 8.6), 27),
    "floor": ((5, -20, 5.2), (-.5, -9, 0), 28),
    "picture": ((-5.2, 0.0, 5.8), (-9, 12, 9.6), 30),
    "wall": ((-3, 0, 5.2), (-13, 12, 5.6), 24),
    "column": ((8, 0, 5.2), (14, 10, 6.6), 30),
    "lamp": ((5, -16.5, 8), (0, -10, 12.4), 45),
    "sconce": ((-11, -1.0, 9.0), (-17, 3.4, 11.0), 45),
}

if __name__ == "__main__":
    args = sys.argv[1:]
    kit.reset()
    if args and args[0] == "bake":
        bake(args[1:])
        print(f"{M.total_mb():.1f} MB in the textures folder")
        sys.exit()
    parts = kit.share(build(kit.collection("Hall")))
    kit.check(parts, limit=kit.CORNER)
    if "check" not in args:
        sky()
        lights()
        haze()
        big = "big" in args
        for name in [a for a in args if a in VIEWS]:
            kit.camera(*VIEWS[name])
            kit.render(f"{kit.SCRATCH}/hall_{name}{'_big' if big else ''}.png", (1280, 720) if big else (640, 360), 64 if big else 40)
