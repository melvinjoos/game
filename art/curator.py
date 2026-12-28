"""
curator.py - the curator who reacts to every smash: an antique bronze eagle owl in an old tailcoat that has come alive.
Read STYLE.md and the top of kit.py first.

RUN     <blender>/bin/python materials.py curator_bricks    draws textures/curator_bricks_*.png again
        <blender>/bin/python curator.py draft|final     pictures to scratch/real/curator_*.png
USE     import curator;  objs = curator.build(collection, origin, rotation_z, pose="shock")      pose: "shock" or "calm"

PARTS   one group of meshes per part, the origin of every mesh is its joint:
        Body -> Head, Tails, ArmL, ArmR, LegL, LegR      ArmL -> ForearmL -> HandL      (same for R; L = his left = +x)
        Every object carries ob["part"], ob["parent_part"] and ob["maps"]. The objects are NOT parented in Blender (kit.photo
        moves them one by one); curator.rig(objs) parents them to empties if you want to animate or export a hierarchy.
        A limb is built hanging down along local -Z, its outside to -Y, so one rotation per joint is a pose (see POSES).
BRICKS  0.25 for body and limbs, 0.125 for face, hands, buttons. Pupils, eyes and most 0.125 bricks have no stud: calm face.
LOOK    large calm colours, one shade per brick: CUR_FEATHER golden brown (owl), CUR_GREEN bottle green (tailcoat), CUR_VEST cream
        (waistcoat), CUR_COAT one dark tone (breeches). Dark patina only in the deepest lines. Not MINT: that belongs to the reveal.
        All colours are rows of one sheet, so every part of the body is ONE mesh with ONE sheet: 13 meshes.
NOT CHECKED  Nothing was seen in Roblox Studio.
"""
import math
import os
import random
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector, noise

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit                                                        # noqa: E402
import materials                                                  # noqa: E402

SHEET = "curator_bricks"                                          # drawn by materials.bake_bricks, colours in materials.FAMILY
F, C, V, W = "CUR_FEATHER", "CUR_COAT", "CUR_GREEN", "CUR_VEST"
GO, IV, IR, RD = "CUR_GOLD", "CUR_IVORY", "CUR_IRON", "CUR_TONGUE"


# ------------------------------------------------------------------ one part = coarse + fine bricks, one joint
class Long(random.Random):
    """The brick builder asks this for its lengths: mostly long bricks, so the figure stays calm (and under 500 bricks)."""
    def choice(self, seq):
        return super().choice((2, 3, 4, 4, 4) if tuple(seq) == (1, 2, 2, 3, 3, 4, 4) else seq)


class Part:
    def __init__(self, name, parent, seed, odd=False, creep=.10):
        self.name, self.parent, self.creep = name, parent, creep
        self.big = kit.Bricks("Curator", None, .25, seed=seed, odd=odd)
        self.fine = kit.Bricks("Curator", None, .125, seed=seed + 50)
        self.seed = seed
        self.big.rng, self.fine.rng = Long(seed), Long(seed + 50)

    @staticmethod
    def split(r):
        """Loose bricks longer than 4 cells become several bricks: the sheet has strips of 1 to 4."""
        if r["n"] <= 4:
            return [r]
        ax, a = r["ax"], r["n"] // 2
        c, out = r["dims"][ax] / r["n"], []
        for n, mid in ((a, -(r["n"] - a) / 2), (r["n"] - a, a / 2)):
            q = dict(r, n=n, dims=list(r["dims"]), show=list(r["show"]), shade=max(r["shade"] - (n == a), 0))
            q["dims"][ax] = c * n
            q["at"] = r["at"] + r["rot"] @ Vector([mid * c if i == ax else 0 for i in range(3)])
            out += Part.split(q)
        return out

    @staticmethod
    def join(recs):
        """Short straight neighbours in one line become one longer brick (at most 4 cells): fewer, calmer bricks."""
        key = lambda v: tuple(round(a * 32) for a in v)
        free = [r for r in recs if min(r["rot"][i][i] for i in range(3)) < .99999]
        todo = {key(r["at"]): r for r in recs if min(r["rot"][i][i] for i in range(3)) >= .99999}
        rest = [r for r in recs if min(r["rot"][i][i] for i in range(3)) >= .99999 and todo[key(r["at"])] is not r]
        again = True
        while again:
            again = False
            for k in list(todo):
                r = todo.get(k)
                if r is None or r["n"] > 3:
                    continue
                for ax in (0, 1):
                    if r["n"] > 1 and r["ax"] != ax:
                        continue
                    c = r["dims"][ax] / r["n"]
                    for m in range(1, 5 - r["n"]):
                        step = Vector([c * (r["n"] + m) / 2 if i == ax else 0 for i in range(3)])
                        o = todo.get(key(r["at"] + step))
                        if o is None or o is r or o["n"] != m or (m > 1 and o["ax"] != ax) or o["family"] != r["family"] or abs(o["shade"] - r["shade"]) > 1:
                            continue
                        if any(abs(o["dims"][i] - r["dims"][i]) > 1e-4 for i in range(3) if i != ax) or abs(o["dims"][ax] - c * m) > 1e-4:
                            continue
                        n = r["n"] + m
                        del todo[k], todo[key(o["at"])]
                        dims = list(r["dims"])
                        dims[ax] = c * n
                        new = dict(r, at=r["at"] + Vector([c * m / 2 if i == ax else 0 for i in range(3)]), n=n, ax=ax, dims=dims,
                                   show=[a or b for a, b in zip(r["show"], o["show"])], dark=[min(a, b) for a, b in zip(r["dark"], o["dark"])],
                                   shade=max(r["shade"], o["shade"]) if n % 2 else r["shade"])
                        todo[key(new["at"])] = new
                        again = True
                        break
                    else:
                        continue
                    break
        return list(todo.values()) + rest + free

    def records(self):
        big, fine = self.big._bricks(.05, 0), self.fine._bricks(0, 0)
        for r in fine:
            r["plate"] = r["dims"][2] < .2 or r["dims"][0] < .2                                             # only the map: small bricks carry no stud
        recs = [q for r in self.join(big) + self.join(fine) for q in self.split(r)]
        for r in recs:
            r["part"] = self.name                                        # patina creeps over whole bricks in calm, dark places
            if r["family"] == F and r["shade"] <= 1 and r["dims"][0] * r["dims"][1] * r["dims"][2] > .01:
                if noise.noise(Vector(r["at"]) * 1.3 + Vector((self.seed * 3.1, 0, 0))) > .62 - self.creep:
                    r["family"] = V
        # hide sides that lie fully against another straight brick of this part
        solid = {}
        q = .125

        def cells(r):
            lo, hi = r["at"] - Vector(r["dims"]) / 2, r["at"] + Vector(r["dims"]) / 2
            rg = [range(math.ceil(lo[i] / q - .01), math.floor(hi[i] / q + .01)) for i in range(3)]
            return ((a, b, c) for a in rg[0] for b in rg[1] for c in rg[2])
        straight = [r for r in recs if min(r["rot"][i][i] for i in range(3)) > .99999]
        for r in straight:
            for p in cells(r):
                solid[p] = 1
        for (i, j, k), v in self.big.cells.items():                     # inside bricks that were never made
            if not v[3]:
                x, y, z = self.big.middle(i, j, k)
                a = [round(t / q - 1) for t in (x, y, z)]
                for p in ((a[0] + u, a[1] + v_, a[2] + w) for u in (0, 1) for v_ in (0, 1) for w in (0, 1)):
                    solid[p] = 1
        for r in straight:
            own = list(cells(r))
            on_grid = all(abs(t / q - round(t / q)) < .01 for t in [*(r["at"] - Vector(r["dims"]) / 2), *(r["at"] + Vector(r["dims"]) / 2)])
            if not own or not on_grid:
                continue
            for i, d in enumerate(kit._DIR):
                if r["show"][i]:
                    ax = [abs(t) for t in d].index(1)
                    ext = (max if d[ax] > 0 else min)(p[ax] for p in own)
                    if all((p[0] + d[0], p[1] + d[1], p[2] + d[2]) in solid for p in own if p[ax] == ext):
                        r["show"][i] = False
        return [r for r in recs if any(r["show"])]

    def finish(self, coll):
        out = []
        self.big.coll = coll
        for (part, sheet, glow), recs in self.big._groups(self.records()).items():
            ob = self.big._mesh(f"Curator_{self.name}_bronze", recs, sheet, glow)
            ob["part"], ob["parent_part"] = self.name, self.parent
            out.append(ob)
        return out


# ------------------------------------------------------------------ the parts, each in its own joint space
def head():
    p = Part("Head", "Body", 3)
    b, f = p.big, p.fine

    def skull(x, y, z):
        d = (x / 1.12) ** 2 + ((y - .08) / .92) ** 2 + ((z - .86) / .90) ** 2
        if d > 1 or y < -.5:
            return None
        return (C, .9) if int((z + .01) / .25) % 2 and (y > -.3 or z > 1.2) else (F, -.45)              # rows of feathers
    b.fill(skull, (-1.25, -.5, 0), (1.25, 1.0, 1.75))
    b.box((-.75, -.5, 0), (.75, .5, .25), F, bias=-1.2)
    for s in (-1, 1):                                                    # ruffled cheeks
        for a, zz, l, sh in ((16, 1.16, 2, 2), (28, .80, 3, 1), (38, .42, 3, 2)):
            b.loose((s * (1.05 + .02 * l), -.28, zz), F, l, (0, s * a, s * 24), sh, True, "z", cell=.25)
    X, Z = .53, 1.0                                                      # middle of an eye

    def disc(x, y, z):
        ax = abs(x)
        r = math.hypot(ax - X, z - Z)
        low = math.hypot(ax * .9, z - .45)
        if r < .43 or (ax < .30 and z < .56):
            return None
        if r < .76 or (low < .60 and z > .0):
            return (F, 1.5 + max(0, .75 - z) * 1.6)                      # the face stays light down to the chin
        return (C, .2) if r < .88 or low < .72 else None                 # dark rim of the face
    f.fill(disc, (-1.3, -.625, 0), (1.3, -.5, 1.75))
    f.fill(lambda x, y, z: (C, .1) if .75 < math.hypot(abs(x) - X, z - Z) < .88 and abs(x) > .7 and z < 1.4 else None,
           (-1.35, -.75, .25), (1.35, -.625, 1.7))
    for s in (-1, 1):
        f.fill(lambda x, y, z: (F, 0) if math.hypot(x - s * X, z - Z) < .20 else (GO, 0) if math.hypot(x - s * X, z - Z) < .44 else None, (s * X - .625, -.75, Z - .625), (s * X + .625, -.5, Z + .625))
        f.fill(lambda x, y, z: (C, -2) if .44 < math.hypot(x - s * X, z - Z) < .56 else None, (s * X - .75, -.75, Z - .75), (s * X + .75, -.5, Z + .75))
        f.loose((s * X, -.735, Z - .02), IR, 1, shade=0, cell=.23)             # small pupil in a wide open golden eye: fright
        f.loose((s * X - .10, -.80, Z + .12), IV, 1, shade=4, cell=.125)     # the light in the eye
        for dx, dz, l, a, fam, sh in ((-.20, .80, 3, 24, C, 2), (.17, .73, 3, 34, C, 3), (-.16, .95, 3, 22, F, 3), (.24, .85, 3, 36, F, 4)):
            f.loose((s * (X + dx), -.84, Z + dz), fam, l, (0, s * a, 0), sh, cell=.15)          # brows shot up, their outer ends hang down
        for k, (z, a) in enumerate(((.86, 62), (.58, 70), (.30, 80))):                             # stepped feathers beside the face
            f.loose((s * (1.16 - .07 * k), -.42, z), F if k % 2 else C, 3, (0, s * a, s * 20), 2 + k % 2, True, cell=.2)
    # beak of pale horn, wide open: dark mouth, red tongue
    f.box((-.125, -.75, .75), (.125, -.5, 1.125), F, bias=1.2)
    f.box((-.25, -.875, .625), (.25, -.5, .75), IV).box((-.125, -.875, .75), (.125, -.75, .875), IV)
    f.box((-.125, -1.0, .5), (.125, -.75, .625), IV).box((-.125, -1.0, .625), (.125, -.875, .75), IV)       # hooked tip
    f.box((-.375, -.5625, -.125), (.375, -.5, .625), C, bias=-3).box((-.375, -.625, -.125), (.375, -.5, .625), C, bias=-3)
    f.box((-.125, -.875, -.125), (.125, -.625, .125), RD).box((-.125, -.75, .125), (.125, -.625, .25), RD)            # tongue
    f.box((-.25, -.875, -.25), (.25, -.5, -.125), IV).box((-.125, -1.0, -.25), (.125, -.875, -.125), IV)
    f.box((-.375, -.75, -.125), (-.25, -.5, .125), IV).box((.25, -.75, -.125), (.375, -.5, .125), IV)
    for s in (-1, 1):                                                    # ear tufts stand straight up from fright
        b.box((s * .75 - .25, -.25, 1.25), (s * .75 + .25, .25, 1.75), F, bias=-.8)
        for dx, z, l, a, sh, fam in ((.66, 1.92, 3, 2, 3, F), (.84, 2.08, 4, 13, 1, C), (1.02, 1.94, 3, 25, 2, F)):
            f.loose((s * dx, -.14, z), fam, l, (-6, s * a, 0), sh, axis="z", cell=.18)
        f.loose((s * .90, .05, 2.0), C, 4, (6, s * 18, 0), 0, axis="z", cell=.18)
    for x, z, a in ((-.17, 1.82, -12), (.14, 1.86, 9)):                    # ruffled crown
        f.loose((x, -.1, z), F, 2, (-20, a, 0), 3, axis="z", cell=.17)
    return p


def body():
    p = Part("Body", "", 7)
    b, f = p.big, p.fine
    zs = [0, .3, .8, 1.5, 2.1, 2.45, 2.75]
    rx = [1.05, 1.02, .90, 1.25, 1.27, 1.02, .55]
    ry = [.80, .82, .82, .95, .88, .70, .45]

    def torso(x, y, z):
        a, c = np.interp(z, zs, rx), np.interp(z, zs, ry)
        gap = float(np.interp(z, [0, .9, 2.2, 2.75], [.62, .38, .62, .5]))
        if (x / a) ** 2 + (y / c) ** 2 > 1:
            return None
        if y < 0 and abs(x) < gap:                                       # the coat stands open over the waistcoat
            return None if (x / a) ** 2 + ((y - .2) / c) ** 2 > 1 else (W, .6 if int(x / .25 + 20) % 2 else -.6)
        if z < .5 and y < -.1 and abs(x) < .62 + z * .5:
            return (C, .4)
        return V, .3
    b.fill(torso, (-1.25, -1, .25), (1.25, 1, 2.75))
    b.remove((-.5, -.25, 2.5), (.5, .25, 2.75))
    b.box((-.5, -.5, .0), (.5, .5, .25), F, bias=-1)                     # seat of the breeches
    b.box((-.75, .25, 2.5), (.75, .75, 2.75), V, bias=.8).box((-.75, .5, 2.75), (.75, .75, 3.0), V, bias=1.2)   # high collar
    for s in (-1, 1):
        b.box((s * .75 - .125, -.25, 2.5), (s * .75 + .125, .5, 2.75), V, bias=.9)
        # lapels: broad stepped flaps with one rubbed bright edge
        for i, (x, y, z) in enumerate(((.58, -.70, 2.40), (.70, -.84, 2.17), (.72, -.90, 1.94), (.66, -.93, 1.71), (.56, -.92, 1.48))):
            f.loose((s * x, y, z), V, 2, (0, s * 12, s * 14), 3, cell=.25 if i < 3 else .22)
        for x, z, l, a in ((.40, 2.20, 3, -20), (.44, 1.76, 3, 8), (.37, 1.38, 3, 14)):
            f.loose((s * x, -.98, z), F, l, (0, s * a, 0), 3, axis="z", cell=.13)
        f.loose((s * .62, -.87, .92), GO, 1, (0, 0, s * 25), 2, cell=.16)     # coat buttons
        f.loose((s * .84, -.70, .30), V, 3, (0, s * 6, s * 35), 3, cell=.16)     # pocket flap
    for s in (-1, 1):                                                    # rubbed hem of the waistcoat, two points
        f.loose((s * .27, -.80, .33), W, 3, (0, s * 20, 0), 3, cell=.16)
    # waistcoat: buttons, points, watch chain
    for z in (1.50, 1.05):
        f.loose((0, -.80 if z > .6 else -.76, z), GO, 1, (0, 0, 0), 2, cell=.12)
    # cravat: three folds of pale old bronze green
    f.box((-.375, -.75, 2.25), (.375, -.375, 2.5), IV)
    f.box((-.25, -.875, 2.125), (.25, -.625, 2.375), IV)
    f.box((-.125, -1.0, 2.125), (.125, -.75, 2.375), IV)
    f.box((-.25, -.875, 1.875), (.25, -.625, 2.0), IV).box((-.125, -.875, 2.0), (.125, -.625, 2.125), IV)
    f.loose((0, -1.02, 2.25), GO, 1, (0, 45, 0), 4, cell=.13)
    return p


def tails():
    p = Part("Tails", "Body", 11)
    b = p.big
    for s in (-1, 1):
        for i, (x0, x1, y0, y1) in enumerate(((.25, 1.0, .0, .25), (.25, 1.25, -.25, .5), (.25, 1.25, .0, .5), (.25, 1.25, .25, .75), (.25, 1.25, .5, .75),
                                              (.5, 1.0, .5, 1.0))):
            lo, hi = sorted((s * x0, s * x1))
            b.box((lo, y0, -.25 * (i + 1)), (hi, y1, -.25 * i), V, bias=1.2 if i % 2 else .5)
        b.box((min(0, s * .25), .0, -.25), (max(0, s * .25), .25, 0), V)
        p.fine.loose((s * .55, .32, -.10), GO, 1, (0, 0, 0), 3, cell=.18)
    for x, l, a, sh in ((-.26, 3, 7, 2), (.0, 4, 0, 3), (.26, 3, -7, 2)):      # his own barred tail below
        for i in range(l):
            b.loose((x - math.sin(math.radians(a)) * i * .4, .06 + .08 * i, -.2 - .4 * i), F, 2, (12, a, 0), sh if i % 2 else 1, axis="z", cell=.22)
    return p


def leg(side):
    s = 1 if side == "L" else -1
    p = Part(f"Leg{side}", "Body", 13 + s, odd=True)
    b, f = p.big, p.fine
    # dark breeches, then a thick feathered thigh in four browns, narrower to the foot
    ring = lambda q: (lambda x, y, z: math.hypot(x, y) < q)
    b.fill(lambda x, y, z: (C, .9 if int((x + 9) / .25) % 2 else .5) if ring(.60)(x, y, z) else None, (-.625, -.625, -.5), (.625, .625, .25))
    b.fill(lambda x, y, z: (C, 1.7) if ring(.60)(x, y, z) else None, (-.625, -.625, -.75), (.625, .625, -.5))
    f.loose((s * .30, -.64, -.62), GO, 2, shade=3, cell=.13)
    for k, (z, r_) in enumerate(((-.86, .50), (-1.08, .43), (-1.30, .33))):
        for i in range(8):
            a = math.tau * (i + .5 * (k % 2)) / 8
            f.loose((r_ * math.sin(a), -r_ * math.cos(a), z), F, 2, (0, 0, math.degrees(a)), (1, 3, 1)[k] if i % 3 else (2, 2, 2)[k], axis="z",
                    cell=.20)
    b.box((-.125, -.125, -1.5), (.125, .125, -.75), F, bias=-.6)
    b.box((-.125, -.375, -1.75), (.125, .375, -1.5), F, bias=.2)
    for a in (-34, 0, 34):                                               # toes and claws
        d = Vector((math.sin(math.radians(a)), -math.cos(math.radians(a)), 0))
        for i, (t, w) in enumerate(((.46, .23), (.68, .19))):
            f.loose(d * t + Vector((0, 0, -1.75 + w / 2)), F, 1, (0, 0, a), 2 + i, cell=w)
        f.loose(d * .86 + Vector((0, 0, -1.63)), IR, 2, (22, 0, a), 1, axis="y", cell=.10)
    f.loose((0, .46, -1.66), IR, 2, (-25, 0, 0), 1, axis="y", cell=.10)
    return p


def arm(side):
    s = 1 if side == "L" else -1
    p = Part(f"Arm{side}", "Body", 21 + s, odd=True)
    b = p.big
    b.box((-.375, -.375, -1.0), (.375, .375, .25), V)
    b.box((-.625, -.375, -.25), (.625, .375, .0), V, bias=.5)
    b.box((-.375, -.625, -.25), (.375, .625, .0), V, bias=.5)
    b.remove((-.375, -.375, .0), (-.125, .375, .25)) if s < 0 else b.remove((.125, -.375, .0), (.375, .375, .25))
    b.box((-.125, -.125, -1.25), (.125, .125, -1.0), V, bias=-1)
    for y in (-.47,):
        p.fine.loose((0, y, -.55), V, 3, (0, 20, 0), 3, cell=.16)         # folds in the sleeve
        p.fine.loose((0, y + .03, -.85), V, 3, (0, -14, 0), 2, cell=.16)
    return p


def forearm(side):
    s = 1 if side == "L" else -1
    p = Part(f"Forearm{side}", f"Arm{side}", 31 + s, odd=True)
    b, f = p.big, p.fine
    b.box((-.375, -.375, -.5), (.375, .375, .25), V)
    for k, z in enumerate((-.625, -.875)):                               # turned cuff, one brick thick
        for e in (-.375, .375):
            f.loose((e, 0, z), V, 4, shade=2 + k, axis="y", cell=.25)
            f.loose((0, e, z), V, 2, shade=2 + k, cell=.25)
    for x in (-.24, .24):
        f.loose((x, -.53, -.68), GO, 1, shade=2, cell=.13)
    for a in range(4):                                                   # rubbed braid round the cuff
        f.loose(Matrix.Rotation(a * math.pi / 2, 3, "Z") @ Vector((0, -.50, -.96)), F, 8, (0, 0, a * 90), 3, cell=.115)
    f.box((-.25, -.25, -1.125), (.25, .25, -1.0), F, bias=1.6)               # shirt cuff
    return p


def hand(side):
    """A wing that behaves like a hand: four stiff primaries and a thumb. Back of the hand to -Y, thumb to the body."""
    s = 1 if side == "L" else -1
    p = Part(f"Hand{side}", f"Forearm{side}", 41 + s)
    f = p.fine
    f.box((-.25, -.125, -.375), (.25, .125, 0), F, bias=-.2)
    f.loose((0, -.13, -.20), F, 2, (6, 0, 0), 3, cell=.24)                # coverts on the back of the hand
    for i, (x, a, l) in enumerate(((-.31, 19, 2), (-.105, 6, 3), (.105, -7, 3), (.31, -21, 2))):
        d = Vector((-math.sin(math.radians(a)), 0, -math.cos(math.radians(a))))
        o = Vector((x, -.03 * (i % 2), -.30))
        for k in range(l):                                               # barred feathers, dark tips, narrower to the end
            w = (.235, .215, .17)[k + (3 - l)]
            f.loose(o + d * (.18 + .37 * k) + Vector((0, .03 * k * k, 0)), F if k < l - 1 else C, 2, (-5 * k, a, 0), (2 + i % 2, 1, 1)[k + (3 - l)], axis="z", cell=w)
    for k in range(2):                                                   # thumb
        f.loose((-s * (.36 + .15 * k), -.04, -.10 - .17 * k), F, 1, (0, s * 40, 0), (3, 1)[k], cell=.21 - .03 * k)
    return p


# ------------------------------------------------------------------ poses
def aim(at, to, front, twist=0):
    """Matrix of a limb: joint at `at`, local -Z runs to `to`, local -Y looks as well as it can to `front`."""
    z = (Vector(at) - Vector(to)).normalized()
    y = -Vector(front)
    y = (y - z * y.dot(z)).normalized()
    m = Matrix((y.cross(z), y, z)).transposed().to_4x4()
    return Matrix.Translation(at) @ m @ Matrix.Rotation(math.radians(twist), 4, "Z")


def turn(at, x=0, y=0, z=0):
    r = lambda a, k: Matrix.Rotation(math.radians(a), 4, k)
    return Matrix.Translation(at) @ r(z, "Z") @ r(y, "Y") @ r(x, "X")


# joint -> world matrix of the part, for a statue that stands at 0,0,0. L is his left (+x); R is mirrored with small differences.
def pose_matrices(pose):
    m = {"Body": turn((0, 0, 1.5), x=0), "Tails": turn((0, .62, 1.75), x=-6)}
    m["LegL"], m["LegR"] = turn((.66, -.02, 1.73), z=16), turn((-.66, .06, 1.73), z=-22)
    if pose == "shock":
        m["Head"] = turn((0, -.02, 4.20), x=-6, y=-5, z=6)
        S, E, W, H = (1.24, .0, 3.72), (2.42, -.34, 3.42), (2.02, -.62, 4.42), (1.50, -.72, 5.30)
        out = {"L": (S, E, W, H), "R": ((-1.24, .0, 3.72), (-2.40, -.30, 3.58), (-1.96, -.58, 4.56), (-1.42, -.70, 5.44))}
        for s, (a, b, c, d) in out.items():
            k = 1 if s == "L" else -1
            m["Arm" + s] = aim(a, b, (0, -1, .3))
            m["Forearm" + s] = aim(b, c, (k * .25, -1, 0))
            m["Hand" + s] = aim(c, d, (k * .35, -1, .1))
    else:
        m["Head"] = turn((0, -.02, 4.10))
        for s, k in (("L", 1), ("R", -1)):
            a, b, c, d = (k * 1.22, 0, 3.72), (k * 1.55, .05, 2.60), (k * 1.50, -.45, 1.62), (k * 1.42, -.72, .8)
            m["Arm" + s], m["Forearm" + s], m["Hand" + s] = aim(a, b, (k * .4, -1, 0)), aim(b, c, (k, -.6, 0)), aim(c, d, (k, -.5, 0))
    return m


def build(collection=None, origin=(0, 0, 0), rotation_z=0, pose="shock"):
    parts = [body(), head(), tails()] + [q(s) for s in "LR" for q in (leg, arm, forearm, hand)]
    place = Matrix.Translation(Vector(origin) + Vector((0, 0, .02))) @ Matrix.Rotation(math.radians(rotation_z), 4, "Z")
    m, out = pose_matrices(pose), []
    for p in parts:
        for ob in p.finish(collection):
            ob.matrix_world = place @ m[p.name]
            out.append(ob)
    return out


def rig(objs):
    """Parent everything to one empty per joint. Returns {part: empty}; rotate the empties to animate."""
    bpy.context.view_layer.update()
    e, up = {}, {o["part"]: o["parent_part"] for o in objs}
    for o in objs:
        if o["part"] not in e:
            q = e[o["part"]] = bpy.data.objects.new("Joint_" + o["part"], None)
            bpy.context.scene.collection.objects.link(q)
            q.matrix_world = o.matrix_world.copy()
    bpy.context.view_layer.update()
    for child, ob in [(e[k], e[v]) for k, v in up.items() if v] + [(o, e[o["part"]]) for o in objs]:
        w = child.matrix_world.copy()
        child.parent, child.matrix_parent_inverse = ob, ob.matrix_world.inverted()
        child.matrix_world = w
    return e


# ------------------------------------------------------------------ pictures
VIEWS = {   # eye, look at, lens
    "front": ((-2.0, -15.5, 4.2), (.45, 0, 3.42), 43),
    "small": ((-2.0, -15.5, 4.2), (.45, 0, 3.42), 43),
    "side": ((10.2, -10.2, 4.7), (-.2, .1, 3.3), 40),
    "back": ((5.5, 6.8, 4.6), (.0, .2, 3.1), 24),
    "close": ((-2.3, -7.9, 5.0), (.14, -.3, 4.72), 46),
    "legs": ((2.6, -6.6, 2.6), (.0, -.2, 1.6), 50),
}


def pictures(names, tag="", size=(640, 360), samples=40, pose="shock"):
    kit.reset()
    objs = build(kit.collection("Curator"), pose=pose)
    kit.check(objs, kit.HERO)
    print("BRICKS", sum(o["bricks"] for o in objs), "MESHES", len(objs))
    _, win = kit.museum_set(kit.collection("_Museum"))
    kit.museum_lights((0, 0, 3.1), 3.0, win)
    for n in names:
        eye, look, lens = VIEWS[n]
        kit.camera(eye, look, lens)
        e = Vector(eye)
        if n in ("front", "small", "close", "legs"):
            see = Vector((win[0] + 1.0, win[1], 8.6 if n in ("front", "small") else 6.6))
            moon = bpy.data.objects["Moon"]
            moon.location = e + (see - e) * (105 / (see - e).y)
            moon.scale = (2.9 / 14.5 * 105 / (see - e).y,) * 3
        kit.render(f"{kit.SCRATCH}/curator_{n}{tag}.png", (356, 200) if n == "small" else size, samples)


if __name__ == "__main__":
    a = sys.argv[1:] or ["draft"]
    if a[0] == "draft":
        pictures(a[1:] or ["front", "close"], "_d")
    elif a[0] == "final":
        pictures(a[1:] or ["front", "side", "close"], "", (960, 540), 64)
