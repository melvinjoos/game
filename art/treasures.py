"""
treasures.py - a museum stand and four brick-built treasures for "Smash the Fake". Read STYLE.md and kit.py first.

    build(collection, origin, rotation_z, which="all")   four stands in a row, each with its treasure and label;
                                                         which="vase" (idol, bust, egg): one stand with that treasure
    build_stand(collection, origin, rotation_z, label="vase", lamp=True)      top of the stand: z = STAND_TOP
    build_vase / build_idol / build_bust / build_egg(collection, origin, rotation_z)      foot on z = 0 of the origin
    burst_treasure(which, collection, origin, rotation_z, **options of kit.Bricks.burst)  the smashed look
    lamp_light(origin, rotation_z) -> (position, target)   where the SpotLight of the stand lamp belongs in the game
    All build functions return a list of objects. Part names: Stand has Body + Lamp, the egg has Body + Key.

MAPS         made by   python treasures.py bake   (about half a minute)
    treasures_label    five engraved brass plates below each other. All bricks use the shared sheets of materials.py.
PICTURES     python treasures.py vase idol bust egg  front side right close full label  [big]      python treasures.py row|broken [big]

BRICKS       Mosaic = kit.Bricks with mixed brick sizes: big calm bricks where the shape is calm, small ones where it is fine.
LIMITS       In the pictures the lamps do not mirror in the metal; triangles: stand 3,500, each treasure 5,000 to 6,000.
NOT CHECKED  Nothing was seen in Roblox Studio.
"""
import math
import os
import random
import sys

import bpy                                          # noqa: F401  (before mathutils)
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit                                          # noqa: E402
import materials                                    # noqa: E402

STAND_TOP = 3.0
NAMES = ("vase", "idol", "bust", "egg")
LABELS = {"vase": "THE STAG VASE", "idol": "THE GOLDEN RAM", "bust": "KING ORVANE", "egg": "THE CLOCKWORK EGG", "urn": "THE RING VASE"}
PLATES = tuple(LABELS)                               # urn = the vase of smash.py; its plate looks like all others

# the old names of the first treasure sheets: they are rows of the shared brick sheets now (fewer pictures to load)
for _new, _old in (("OLDGOLD", "GOLD"), ("VERDIGRIS", "BRONZE"), ("STATUE", "MARBLE"), ("RUBY", "RED")):
    materials.FAMILY[_new] = materials.FAMILY[_old]
materials.MATS.setdefault("treasures_label", dict(size=1, px=512))


# ------------------------------------------------------------------ the brick builder with mixed sizes
class Mosaic(kit.Bricks):
    """Cells of `cell` studs. Full blocks of 4 and 2 cells of one family become one larger brick, half blocks become plates.
    detail(x, y, z) -> True: here single small cells may stay. Elsewhere the shape is rounded to blocks of 2 cells.
    calm: how little the shades jump (0 lively .. 1 one tone)."""

    def __init__(self, name, coll=None, cell=.125, origin=(0, 0, 0), rotation_z=0, seed=1, detail=None, calm=.35,
                 levels=(2, 1), tone=2.45, loose=.03):
        super().__init__(name, coll, cell, origin, rotation_z, seed)
        self.detail, self.calm, self.levels, self.tone, self.loose_share = detail, calm, levels, tone, loose

    def solid(self, test, lo, hi, family, part="Body", bias=0):
        """test(X, Y, Z) on numpy arrays -> mask. family: name, (name, shift), "" = carve, or a function (x, y, z)."""
        c = self.cell
        ax = [np.arange(math.floor(a / c + 1e-6), math.ceil(b / c - 1e-6)) for a, b in zip(lo, hi)]
        I = np.meshgrid(*ax, indexing="ij")
        X, Y, Z = [(q + .5) * c for q in I]
        m = test(X, Y, Z)
        for i, j, k, x, y, z in zip(*[q[m] for q in I], X[m], Y[m], Z[m]):
            q = family(x, y, z) if callable(family) else family
            if q is not None:
                self.put(int(i), int(j), int(k), q, part, False, bias)
        return self

    def finish(self, rough=None, upright=0.0):
        return super().finish(self.loose_share if rough is None else rough, upright)

    def _snap(self):
        """Round the shape to blocks of 2 cells where no fine detail is wanted."""
        if not self.detail:
            return
        blocks = {}
        for p, q in self.cells.items():
            blocks.setdefault((p[0] >> 1, p[1] >> 1, p[2] >> 1), []).append(q)
        for b, qs in blocks.items():
            mid = [(2 * a + 1) * self.cell for a in b]
            if self.detail(*mid):
                continue
            best = max(set(qs), key=qs.count)
            for d in range(8):
                p = (b[0] * 2 + (d & 1), b[1] * 2 + (d >> 1 & 1), b[2] * 2 + (d >> 2))
                if len(qs) >= 4:
                    self.cells[p] = best
                else:
                    self.cells.pop(p, None)

    def _bricks(self, rough, upright):
        if not self.cells:
            return list(self.free)
        self._snap()
        cells, rng, c = self.cells, self.rng, self.cell
        P = np.array(list(cells))
        pad = 12
        lo = P.min(0) - pad
        size = P.max(0) - lo + pad + 1
        occ = np.zeros(size, np.float32)
        occ[tuple((P - lo).T)] = 1

        def blur(sig):                                          # how much stone is around a place: hollows and edges
            k = np.ones(1)
            for a, n in enumerate(size):
                f = np.fft.fftfreq(n) if a < 2 else np.fft.rfftfreq(n)
                k = k * np.exp(-2 * (math.pi * sig / c) ** 2 * f ** 2).reshape([-1 if q == a else 1 for q in range(3)])
            return np.fft.irfftn(np.fft.rfftn(occ) * k, s=tuple(size), axes=(0, 1, 2))
        wide, near, tiny = blur(.30), blur(.13), blur(.07) if c < .1 else None

        def at(field, q):
            i = np.clip(np.floor(np.array(q) / c).astype(int) - lo, 0, size - 1)
            return float(field[tuple(i)])

        # units: (first cell, size in cells x y z)
        unit, taken = {}, set()
        order = sorted(cells, key=lambda p: (p[2], p[1], p[0]))
        for s in self.levels:
            for half in ((s, max(s // 2, 1)) if s > 1 else (1,)):
                for p in order:
                    if p in taken or p[0] % s or p[1] % s or p[2] % half:
                        continue
                    block = [(p[0] + a, p[1] + b, p[2] + h) for h in range(half) for a in range(s) for b in range(s)]
                    if all(q in cells and q not in taken and cells[q] == cells[p] for q in block):
                        unit[p] = (s, half)
                        taken.update(block)

        def sides(p, s, h):
            """For each of the 6 directions: is something of this side open to the air?"""
            r, t, v = range(s), range(s), range(h)
            x, y, z = p
            return [any((x + s, y + a, z + b) not in cells for a in t for b in v), any((x - 1, y + a, z + b) not in cells for a in t for b in v),
                    any((x + a, y + s, z + b) not in cells for a in r for b in v), any((x + a, y - 1, z + b) not in cells for a in r for b in v),
                    any((x + a, y + b, z + h) not in cells for a in r for b in t), any((x + a, y + b, z - 1) not in cells for a in r for b in t)]
        out = {p: sides(p, *u) for p, u in unit.items()}
        shell = {p for p, q in out.items() if any(q)}
        used, recs = set(), []
        z0, z1 = P[:, 2].min() * c, (P[:, 2].max() + 1) * c
        for p in sorted(shell, key=lambda p: (p[2], p[1], p[0])):
            if p in used:
                continue
            s, h = unit[p]
            q = out[p]
            ax = 0 if (q[2] or q[3]) and not (q[0] or q[1]) else 1 if (q[0] or q[1]) and not (q[2] or q[3]) else (p[2] // h + rng.randint(0, 1)) % 2
            if upright and rng.random() < upright and h == s:
                ax = 2
            d = [0, 0, 0]
            d[ax] = s if ax < 2 else h
            run, want = [p], rng.choice((1, 2, 2, 3, 3, 4))
            while len(run) < want:
                n = tuple(a + b for a, b in zip(run[-1], d))
                if n in shell and n not in used and unit[n] == (s, h) and cells[n] == cells[p]:
                    run.append(n)
                else:
                    break
            used.update(run)
            fam, bias, part, _ = cells[p]
            show = [any(out[r][i] for r in run) for i in range(6)]
            dims = [s * c, s * c, h * c]
            dims[ax] *= len(run)
            mid = Vector([p[i] * c + dims[i] / 2 for i in range(3)])
            shut = []
            for i, e in enumerate(kit._DIR):
                w = mid + Vector([e[k] * (dims[k] / 2 + .10) for k in range(3)])
                a = .6 * at(wide, w) + .4 * at(near, w) - .30
                if s == 1 and tiny is not None:                 # very small cells: look at the close hollows too
                    a = .5 * a + .5 * (at(tiny, mid + Vector([e[k] * (dims[k] / 2 + .04) for k in range(3)])) - .28)
                shut.append(a if show[i] else 0)
            seen = [a for a, b in zip(shut, show) if b]
            mean = sum(seen) / len(seen)
            t = (mid.z - z0) / max(z1 - z0, .01)
            edge = .5 if show[4] and any(show[:4]) else 0
            jump = rng.choice((-1.1, -.5, 0, 0, .4, .9)) * (1 - self.calm) * (.35 if s * c < .1 else 1)
            sh = self.tone + bias + jump + edge + .8 * (t - .5) - 4.2 * mean
            dark = [int(b and (a - mean > .13)) + int(i == 5) for i, (a, b) in enumerate(zip(shut, show))]
            rec = dict(at=mid, dims=dims, ax=ax, n=len(run), family=fam, shade=int(min(max(round(sh), 0), 4)), part=part,
                       plate=h < s, show=show, rot=Matrix.Identity(3), dark=dark)
            if edge and rng.random() < rough and s * c < .3:
                i = rng.choice([i for i in range(4) if show[i]])
                off = s * c * rng.uniform(.10, .22)              # it grows outward, so no gap opens behind it
                rec["at"] = mid + Vector(kit._DIR[i]) * off / 2
                rec["dims"][i // 2] += off
                rec["show"] = [True] * 6
                rec["show"][i ^ 1] = False
            recs.append(rec)
        return recs + self.free


def ell(c, r):
    """Mask function of an ellipsoid; mirror=True gives the pair left and right."""
    return lambda X, Y, Z: ((X - c[0]) / r[0]) ** 2 + ((Y - c[1]) / r[1]) ** 2 + ((Z - c[2]) / r[2]) ** 2 <= 1


def pair(c, r):
    return lambda X, Y, Z: ((abs(X) - c[0]) / r[0]) ** 2 + ((Y - c[1]) / r[1]) ** 2 + ((Z - c[2]) / r[2]) ** 2 <= 1


def around(x, y):
    """Angle seen from the front: 0 = front (-Y), positive to the right."""
    return math.atan2(x, -y)


# ------------------------------------------------------------------ stand
LAMP_AT, LAMP_AIM = (-.62, -.30, 7.45), (0, 0, 4.7)


def lamp_light(origin=(0, 0, 0), rotation_z=0):
    m = Matrix.Translation(origin) @ Matrix.Rotation(math.radians(rotation_z), 4, "Z")
    return tuple(m @ Vector(LAMP_AT)), tuple(m @ Vector(LAMP_AIM))


def build_stand(collection=None, origin=(0, 0, 0), rotation_z=0, label="vase", lamp=True):
    b = Mosaic("Stand", collection, .125, origin, rotation_z, seed=31, calm=.45, loose=.015)
    H = STAND_TOP
    sq = lambda r, z0, z1, fam, bias=0: b.box((-r, -r, z0), (r, r, z1), fam, bias=bias)
    sq(1.75, 0, .25, "SLATE", -.7)
    sq(1.625, .25, .5, "SLATE", 0)
    sq(1.5, .5, .625, "OLDGOLD", .2)
    sq(1.25, .5, 2.5, "WALNUT", -1.7)                               # the deep panels
    # posts, rails and a raised field in every panel
    b.fill(lambda x, y, z: ("WALNUT", .2) if min(abs(x), abs(y)) > .99 or z < .875 or z > 2.25 else None, (-1.5, -1.5, .625), (1.5, 1.5, 2.5))
    b.remove((-1.24, -1.24, .625), (1.24, 1.24, .626))

    def field(x, y, z):
        a, n = min(abs(x), abs(y)), max(abs(x), abs(y))
        if n < 1.25 or n > 1.375 or a > .99:
            return None
        r = min(1 - a, z - .875, 2.25 - z)
        return ("OLDGOLD", -.3) if .125 < r < .25 else ("WALNUT", .5) if r > .25 else None
    b.fill(field, (-1.375, -1.375, .875), (1.375, 1.375, 2.25))
    sq(1.5, 2.5, 2.625, "OLDGOLD", .2)
    sq(1.625, 2.625, 2.75, "MARBLE", -.8)
    sq(1.75, 2.75, 3, "MARBLE", -.3)
    b.fill(lambda x, y, z: ("SLATE", .2) if 1.12 < max(abs(x), abs(y)) < 1.25 else None, (-1.75, -1.75, 2.875), (1.75, 1.75, H))
    # frame of the label plate on the front
    b.box((-1, -1.625, 1.25), (1, -1.375, 1.875), "OLDGOLD", bias=.2).remove((-.875, -1.625, 1.375), (.875, -1.375, 1.75))
    b.fill(lambda x, y, z: ("WALNUT", -2), (-.875, -1.5, 1.375), (.875, -1.375, 1.75))
    if lamp:                                                        # brass gallery lamp on the back corner
        k = dict(part="Lamp")
        b.box((-1.625, 1.125, 3), (-1.125, 1.625, 3.125), "OLDGOLD", **k).box((-1.5, 1.25, 3.125), (-1.25, 1.5, 3.25), "OLDGOLD", **k)
        path = [(-1.375, 1.375, 3.2), (-1.375, 1.375, 5.2), (-1.375, 1.40, 6.8), (-1.30, 1.15, 7.65), (-1.05, .55, 7.95), (-.80, .02, 7.85)]
        b.tube(path, .105, lambda t: ("VERDIGRIS", -.5) if int(t * 60) % 14 else ("OLDGOLD", .2), **k)
        shade = [(.5, 7.375), (.5, 7.5), (.42, 7.51), (.36, 7.7), (.24, 7.74), (.17, 7.95)]
        b.lathe(shade, lambda a, d, z: ("OLDGOLD", .5) if z < 7.5 else ("SLATE", -.8), centre=(-.625, -.25), **k)
        b.solid(lambda X, Y, Z: np.hypot(X + .625, Y + .25) < .34, (-1.25, -.875, 7.25), (0, .375, 7.5), "GLOW", part="Lamp")
    out = b.finish()
    n, h = PLATES.index(label), 1 / len(PLATES)
    g = kit.surface("Stand_Label", (1.75, .375), "treasures_label", collection, (-.875, -1.535, 1.375))       # .035 in front: no flicker
    for li, uv in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
        g.data.uv_layers["UVMap"].data[li].uv = (uv[0], 1 - (n + 1 - uv[1]) * h)
    g.matrix_world = Matrix.Translation(origin) @ Matrix.Rotation(math.radians(rotation_z), 4, "Z") @ g.matrix_world
    return out + [g]


# ------------------------------------------------------------------ vase
def _stag(n=28):
    """A leaping stag as n x n dots (own drawing), True = dark paint."""
    from PIL import Image, ImageDraw
    im = Image.new("L", (n * 8, n * 8), 0)
    d = ImageDraw.Draw(im)
    k = n * 8 / 28
    P = lambda *q: [(x * k, y * k) for x, y in q]
    d.polygon(P((7, 12), (10, 13), (16, 14.2), (22, 13), (24.6, 14.6), (24.6, 18), (22, 20.2), (17, 18.6), (11, 19), (8, 17.4)), 255)      # body
    d.polygon(P((6.2, 7), (9.6, 7.4), (12.4, 13), (8, 17.8), (6.6, 12)), 255)                                            # neck
    d.polygon(P((1.2, 9.4), (5.6, 5.2), (9.4, 5.6), (9, 9.2), (5.4, 10.8), (2, 11.4)), 255)                              # head
    line = lambda w, *q: d.line(P(*q), 255, int(w * k), joint="curve")
    line(1.7, (7.6, 6), (7.8, 3.4), (5.6, .6)), line(1.6, (7.8, 3.4), (3.6, 2.6)), line(1.7, (8.6, 5.8), (12, 4), (13.6, .6)), line(1.6, (12, 4), (16.4, 3.8))
    line(2.2, (9, 17), (5.4, 19.4), (2, 18.4)), line(2, (10.6, 18), (7.8, 22), (3.6, 22.6))                              # front legs
    line(2.6, (22.6, 18), (23.4, 21.4), (27.2, 23.6)), line(2.1, (21.4, 19), (20.6, 22.8), (24, 26))                     # hind legs
    line(1.8, (24.2, 14.8), (27, 12.4))
    return np.asarray(im.resize((n, n), Image.BOX)) > 118


def vase(collection=None, origin=(0, 0, 0), rotation_z=0):
    paint = lambda x, y, z: 1.12 < z < 2.62 and max(abs(x), abs(y)) > .8
    b = Mosaic("Vase", collection, .0625, origin, rotation_z, seed=7, calm=.5, detail=paint, levels=(4, 2, 1))
    prof = [(.72, 0), (.72, .125), (.62, .13), (.56, .30), (.40, .38), (.40, .5), (.62, .62), (.92, .85), (1.15, 1.15), (1.27, 1.55),
            (1.27, 1.95), (1.15, 2.25), (.88, 2.50), (.56, 2.62), (.45, 2.76), (.43, 2.95), (.50, 3.12), (.72, 3.26), (.78, 3.27), (.78, 3.5)]
    zs, rs = [q[1] for q in prof], [q[0] for q in prof]
    stag = _stag(22)
    eighth = lambda v: (np.floor(v / .125) + .5) * .125               # the shape keeps steps of .125, only the paint is finer

    def skin(x, y, z):
        d, a = math.hypot(x, y), math.atan2(y, x)
        k = int(z / .125)
        t = around(x, y) / math.tau
        if k == 0 or k == 27:
            return ("OLDGOLD", .2)
        if k < 3:
            return ("LAPIS", -.6)
        if k in (3, 22):
            return ("OLDGOLD", 0)
        if k == 6:
            return ("IVORY", 0)
        if k < 8:
            return ("LAPIS", 0)
        if k == 8:
            return ("OLDGOLD", -.2)
        if k == 21:
            return ("LAPIS", -.3)
        if k < 21:                                                 # frieze: a stag on each of the four sides, a branch between
            u = x if abs(y) > abs(x) else y
            u *= -1 if y > 0 and abs(y) > abs(x) or x < 0 and abs(y) <= abs(x) else 1
            row, col = math.floor((2.5625 - z) / .0625), math.floor(u / .0625) + 11
            if 0 <= row < 22 and 0 <= col < 22 and stag[row, col]:
                return ("LAPIS", -1.2)
            f = abs((t * 4) % 1 - .5) * math.tau / 4 * d        # studs from the middle between two stags
            v = (z - 1.2) % .3125
            if 1.19 < z < 2.45 and (f < .045 or f < .29 and abs(v - f * .75 - .03) < .05 and f < (2.5 - z) * .5):
                return ("CLAY", .1)
            return ("IVORY", -.1)
        if k == 24:
            return ("CLAY", .2)
        return ("LAPIS", .1)
    b.solid(lambda X, Y, Z: np.hypot(eighth(X), eighth(Y)) <= np.interp(eighth(Z), zs, rs), (-1.375, -1.375, 0), (1.375, 1.375, 3.5), skin)
    b.solid(lambda X, Y, Z: (np.hypot(X, Y) < .30) | (np.hypot(X, Y) < .55) & (Z > 3.25), (-1, -1, 3), (1, 1, 3.5), "")          # open mouth
    b.solid(lambda X, Y, Z: (np.hypot(X, Y) < .30), (-1, -1, 2.875), (1, 1, 3.0), ("LAPIS", -3))
    for s in (-1, 1):                                                # two gilded handles
        b.tube([(s * .52, 0, 3.0), (s * .95, 0, 3.14), (s * 1.28, 0, 2.95), (s * 1.30, 0, 2.60), (s * 1.10, 0, 2.28)], .13, ("OLDGOLD", .1))
    return b


# ------------------------------------------------------------------ ram
def idol(collection=None, origin=(0, 0, 0), rotation_z=0):
    """A ram that stands sideways and looks at you: golden fleece in curls, black iron face and legs, two ivory horns, a blue saddle cloth.
    Four clearly different materials, so it is not one yellow lump."""
    head = lambda x, y, z: x > .30 and z > 2.2
    b = Mosaic("Idol", collection, .0625, origin, rotation_z, seed=11, calm=.62, tone=2.3, detail=head, levels=(4, 2, 1), loose=.01)
    G, I = "OLDGOLD", "IRON"
    L, U = (-1.75, -1.25, 0), (1.75, 1.25, 3.75)
    b.box((-1.5, -.875, 0), (1.5, .875, .25), "SLATE", bias=-.9).box((-1.375, -.75, .25), (1.375, .75, .375), "SLATE", bias=.3)
    HX = .8125                                                     # middle of the head
    # legs: upper part thick, slim cannon bone, hoof; the near front leg stands a step forward
    for x, y, lean in ((.52, -.34, .12), (.28, .34, -.05), (-1.02, -.34, -.14), (-.80, .34, .08)):
        hind = x < 0
        b.tube([(x, y, 1.45), (x + (.10 if hind else 0), y, 1.12), (x + lean + (-.12 if hind else 0), y, .82), (x + lean, y, .42)],
               lambda t: .23 - .125 * min(1, t * 1.5), (I, .6))
        b.box((x + lean - .1875, y - .1875, .375), (x + lean + .1875, y + .1875, .5625), I, bias=-1.6)
    # fleece: a shape with curls of 1/4 stud that stand out in turn, their hollows stay dark
    def fleece(X, Y, Z):
        up = (np.floor(X / .25) + np.floor(Z / .25) + np.floor(Y / .25)) % 2
        k = .075 * up
        q = lambda c, r: ((X - c[0]) / (r[0] + k)) ** 2 + ((Y - c[1]) / (r[1] + k)) ** 2 + ((Z - c[2]) / (r[2] + k)) ** 2 <= 1
        return q((-.34, 0, 1.74), (1.10, .60, .62)) | q((-.98, 0, 1.80), (.46, .56, .56)) | q((.50, 0, 2.02), (.52, .52, .78)) | q((.66, -.06, 2.46), (.40, .42, .46))

    def curl(x, y, z):
        up = (math.floor(x / .25) + math.floor(z / .25) + math.floor(y / .25)) % 2
        return (G, .75 if up else -1.5) if z > 1.35 else (G, .1 if up else -1.9)
    b.solid(fleece, L, U, curl)
    b.solid(ell((-1.50, 0, 1.86), (.17, .15, .28)), L, U, (G, -.6))                    # tail
    # saddle cloth: blue with a gold hem and red stones
    def cloth(X, Y, Z):
        d = ((Y) / .74) ** 2 + ((Z - 1.74) / .775) ** 2
        return (np.abs(X + .375) < .50) & (d <= 1) & (Z > 1.375) & (d > .55)
    b.solid(cloth, L, U, lambda x, y, z: (G, .7) if abs(x + .375) > .375 or z < 1.5 else ("LAPIS", -.7 if (math.floor(x / .125) + 2 * math.floor(z / .125)) % 5 else 1.0))
    for i in (-1, 0, 1):
        b.box((-.375 + i * .25 - .0625, -.8125, 1.375), (-.375 + i * .25 + .0625, -.625, 1.5), "RUBY", bias=.6)
    # head: black, long face to the player, pale nose, gold eyes
    b.solid(ell((HX, -.44, 2.80), (.31, .40, .33)), L, U, (I, .5))
    b.solid(lambda X, Y, Z: (np.abs(X - HX) < np.interp(Y, [-1.06, -.90, -.55], [.13, .19, .26])) & (np.abs(Z - np.interp(Y, [-1.06, -.50], [2.50, 2.70])) < np.interp(Y, [-1.06, -.9, -.5], [.13, .19, .26]))
            & (Y > -1.06) & (Y < -.45), L, U, lambda x, y, z: (I, 2.4 if y < -.93 else 1.0 if abs(x - HX) < .1 else .1))
    for s in (-1, 1):
        b.box((HX + s * .0938 - .0313, -1.125, 2.5), (HX + s * .0938 + .0313, -1.0, 2.5625), I, bias=-3)           # nostrils
        x = HX + s * .25
        b.box((x - .0625, -.8125, 2.75), (x + .0625, -.625, 2.875), G, bias=2).box((x - .0313 + s * .0313, -.875, 2.75), (x + .0313 + s * .0313, -.8125, 2.8125), I, bias=-3)     # eyes
        b.box((min(HX + s * .125, HX + s * .375), -.875, 2.875), (max(HX + s * .125, HX + s * .375), -.6875, 2.9375), I, bias=-1)      # brow
        # horn: from the brow over the side in one and a quarter turns, ribbed, thinner to the tip
        pts = []
        for k in range(26):
            t = k / 25
            a = math.radians(118 - 455 * t)
            r = .47 - .25 * t
            pts.append((HX + s * (.56 + r * math.cos(a)), -.28 - .46 * t ** 1.2, 2.80 + r * math.sin(a)))
        b.tube(pts, lambda t: .175 - .105 * t, lambda t: ("IVORY", .3 if int(t * 26) % 2 else -1.5))
    b.solid(ell((HX, -.34, 3.12), (.17, .26, .14)), L, U, (G, .6))                       # curls between the horns
    return b


# ------------------------------------------------------------------ bust
def bust(collection=None, origin=(0, 0, 0), rotation_z=0):
    fine = lambda x, y, z: y < .05 and abs(x) < .82 and 1.36 < z < 2.74
    b = Mosaic("Bust", collection, .0625, origin, rotation_z, seed=5, detail=fine, calm=.62, levels=(4, 2, 1), tone=2.2, loose=.012)
    S = "STATUE"
    L, U = (-1.75, -1.25, 0), (1.75, 1.25, 3.75)
    b.box((-.75, -.625, 0), (.75, .625, .25), "SLATE", bias=-.8)
    b.lathe([(.56, .25), (.56, .375), (.42, .38), (.42, .5)], (S, -.4))
    # shoulders with a cloak that falls in folds from the brooch; the lower edge is a curve
    zz = [.25, .45, .65, .85, 1.00, 1.12, 1.22, 1.36]
    fold = lambda X, Z: np.sin((Z * 1.0 - np.abs(X - .70) * .62) * math.tau / .34)
    def torso(X, Y, Z):
        w = np.interp(Z, zz, [.62, 1.02, 1.25, 1.31, 1.25, 1.02, .74, .46])
        d = np.interp(Z, zz, [.42, .54, .60, .60, .56, .52, .46, .42])
        k = .055 * fold(X, Z)
        return (Z < 1.4) & (Z > .42 + .34 * (np.abs(X) / 1.3) ** 2) & ((np.abs(X) / (w + k)) ** 2.4 + (np.abs(Y - .04) / (d + k)) ** 2.4 <= 1)
    b.solid(torso, L, U, lambda x, y, z: ("RED", -.9 if fold(x, z) < -.35 else .5 if fold(x, z) > .5 else -.2))
    b.solid(lambda X, Y, Z: ((X / .44) ** 2 + ((Y - .06) / .44) ** 2 <= 1) & (Z > .9) & (Z < 2), L, U, (S, -.5))
    b.solid(lambda X, Y, Z: (np.abs(np.hypot(X / 1.1, Y - .04) - .56) < .10) & (np.abs(Z - 1.24 - .22 * Y) < .09), L, U, (S, .3))   # rolled hem
    b.solid(ell((.70, -.46, 1.02), (.18, .22, .18)), L, U, ("OLDGOLD", .3))
    # the head is made with bricks one sixth larger: it must be read from the place of the guesser
    k = 1.17
    h = Mosaic("BustHead", collection, .0625, Vector(origin) - Vector((0, 0, 1.38 * (k - 1))), rotation_z, seed=6, detail=lambda x, y, z: fine(x / k, y / k, z / k),
               calm=.62, levels=(4, 2, 1), tone=2.2, loose=.012)
    head(h, S)
    for q in [q for q in h.cells if q[2] < 22]:
        del h.cells[q]
    h.cell *= k
    return Together(b, h)


class Together:
    """Several brick builders that are one treasure."""
    def __init__(self, *parts):
        self.parts = parts

    def finish(self, **kw):
        return [o for b in self.parts for o in b.finish(**kw)]

    def burst(self, **kw):
        return [o for b in self.parts for o in b.burst(**kw)]


def face_front(x, z):
    """How far the face reaches to the front (-y) at a place: a relief made of soft hills and hollows, like a carver works."""
    a = np.abs(x)
    w = np.interp(z, [1.40, 1.55, 1.85, 2.20, 2.80], [.30, .40, .50, .57, .60])
    dep = np.interp(z, [1.40, 1.60, 2.00, 2.50, 2.80], [.50, .58, .62, .66, .62])
    f = dep * np.sqrt(np.clip(1 - (a / w) ** 2.7, 0, 1))
    g = lambda cx, cz, sx, sz, amp: amp * np.exp(-(((a - cx) / sx) ** 2 + ((z - cz) / sz) ** 2) / 1.4)
    f = f + g(.25, 2.50 + .03 * np.sin(a * 6), .17, .05, .08) + g(0, 2.50, .07, .06, .07)                 # brows
    f = f + g(.25, 2.33, .13, .085, -.22) + g(.13, 2.34, .035, .06, -.05) + g(.25, 2.312, .10, .055, .14) + g(.25, 2.406, .14, .022, .10) + g(.25, 2.22, .11, .022, .05)     # eyes
    k = np.clip((2.50 - z) / .42, 0, 1)
    f = f + np.where((z > 2.03) & (z < 2.52), (.05 + .15 * k) * np.exp(-(a / (.055 + .035 * k)) ** 4), 0) + g(.105, 2.09, .05, .045, .10)     # nose
    f = f + g(.36, 2.17, .13, .10, .05) + g(.24, 2.00, .05, .08, -.03)                                       # cheeks
    f = f + g(0, 1.906, .13, .024, .07) + g(0, 1.844, .10, .03, .07) + g(0, 1.875, .17, .012, -.04)          # lips
    return f


def beard(x, z):
    """1 where hair grows on the face, and the depth of its locks."""
    a = np.abs(x)
    tash = np.abs(z - (2.0 - .42 * np.clip(a - .06, 0, 1))) < .045
    tash = tash & (a < .32)
    full = ((z < 1.79) | (a > .30 + .15 * (z - 1.9))) & (z < 2.02 + 1.3 * np.clip(a - .36, 0, 1))
    lock = np.sin((x + .035 * np.sin(z * 17)) * math.pi * 2 / .1875)
    return tash, full, lock


def head(b, S):
    L, U = (-1.0, -1.25, 1.25), (1.0, 1.25, 3.75)
    c = b.cell
    gx, gz = np.meshgrid((np.arange(-20, 20) + .5) * c, (np.arange(20, 50) + .5) * c, indexing="ij")
    tash, full, lock = beard(gx, gz)
    low = 1.52 - .10 * np.cos(gx * 7)                                               # the beard ends in points
    F = face_front(gx, gz) + np.where(full, .10 + .045 * lock, 0) + np.where(tash, .11, 0)
    F = np.where((full & (gz < low + .05 * lock)) | (np.abs(gx) > .60), 0, F)
    soft = sum(np.roll(F, (i, j), (0, 1)) for i in range(-2, 3) for j in range(-2, 3)) / 25
    tone = np.round(np.clip((F - soft) * 19, -2.4, 1.2) / .6) * .6 - np.where(full | tash, 1.5, 0) - np.where(full & (lock < -.3), 1.5, 0)
    tone = tone + np.where((np.abs(np.abs(gx) - .25) < .13) & (np.abs(gz - 2.33) < .05), .6, 0)      # bright eyes
    b.solid(ell((0, .10, 2.55), (.62, .74, .60)), L, U, S)                          # skull
    b.solid(ell((0, .0, 1.95), (.46, .40, .50)), L, U, S)
    for i in range(gx.shape[0]):
        for j in range(gx.shape[1]):
            for q in range(1, int(round(F[i, j] / c)) + 1):
                b.put(i - 20, -q, j + 20, (S, float(tone[i, j]) * .85 + .75))
    for s in (-1, 1):                                                                 # drilled pupils
        for x, z in ((.21, 2.34), (.27, 2.34), (.21, 2.29), (.27, 2.29), (.21, 2.40), (.27, 2.40)):
            i, j = math.floor(s * x / c), math.floor(z / c)
            q = min(k[1] for k in b.cells if k[0] == i and k[2] == j)
            b.put(i, q, j, "")
            b.put(i, q + 1, j, ("IRON", -3))
    # hair in heavy locks below the crown, over the ears and in the neck
    def hair(X, Y, Z):
        a = np.arctan2(X, -Y + .1)
        k = np.where(Y > .1, .08 * np.sin(a * 9 + Z * 7), .055 * np.sin(a * 17 + Z * 8))      # broad locks in the neck, fine ones in front
        r = np.hypot(X / (.70 + k), (Y - .12) / (.80 + k))
        return (r <= 1) & (np.abs(a) > .98 - .5 * (Z > 2.62)) & (Z > 1.62 + .12 * np.sin(a * 5)) & (Z < 2.8) & ((r > .6) | (Y > .1))
    b.solid(hair, L, U, lambda x, y, z: (S, -1.0 - 1.1 * (math.sin(math.atan2(x, -y + .1) * (9 if y > .1 else 17) + z * (7 if y > .1 else 8)) < -.2)))
    # crown: a band with stones and stepped points
    def crown(x, y, z):
        d = math.hypot(x / .72, (y - .08) / .86)
        a = around(x / .72, (y - .08) / .86) / math.tau * 9
        k = abs((a + .5) % 1 - .5)
        top = 2.98 + (.42 if k < .10 else .30 if k < .20 else .14 if k < .32 else 0) + (.12 if abs(a) < .1 else 0)
        if .84 < d < 1.03 and 2.72 < z < top:
            return ("OLDGOLD", .5 if z > top - .13 else -.2)
        if d < 1.12 and d > .84 and (2.69 < z < 2.78 or 2.93 < z < 2.99):
            return ("OLDGOLD", .6)
    b.fill(crown, L, U)


# ------------------------------------------------------------------ egg
def egg(collection=None, origin=(0, 0, 0), rotation_z=0):
    zc = 2.125
    fine = lambda x, y, z: y < -.3 and (x / .72) ** 2 + ((z - zc) / .76) ** 2 < 1
    b = Mosaic("Egg", collection, .0625, origin, rotation_z, seed=23, detail=fine, calm=.45, levels=(4, 2, 1), loose=.015)
    G = "OLDGOLD"
    L, U = (-1.5, -1.5, 0), (1.5, 1.5, 3.75)
    R = lambda Z: np.sqrt(np.clip(1 - ((Z - 1.80) / np.where(Z > 1.80, 1.44, 1.22)) ** 2, 0, 1)) * 1.06
    # foot: ring, four bent legs with paws
    b.lathe([(.95, 0), (.95, .125), (.70, .13), (.70, .25)], (G, -.1))
    for i in range(4):
        a = math.radians(45 + 90 * i)
        p = lambda r, z: (r * math.sin(a), -r * math.cos(a), z)
        b.tube([p(1.14, .1), p(1.04, .32), p(.80, .48), p(.78, .75), p(.95, 1.02)], lambda t: .16 - .04 * math.sin(t * 3.1), (G, .3))
        x, y, _ = p(1.12, 0)
        b.box((x - .19, y - .19, 0), (x + .19, y + .19, .19), G, bias=.5)
    b.lathe([(.36, .25), (.26, .4), (.30, .62), (.45, .7)], (G, -.3))
    # shell of enamel, gold ribs and belts
    def skin(x, y, z):
        a = around(x, y) / math.tau * 8
        r = math.hypot(x, y)
        if z < .80 or z > 3.0:
            return (G, .2 if int(a * 2 + 40) % 2 else -.6)
        rib = abs(a % 1 - .5) * math.tau / 8 * max(r, .2)
        if rib < .105 or abs(z - .875) < .07 or abs(z - 2.9375) < .07:
            return (G, .3)
        return ("AMETHYST", .35)
    b.solid(lambda X, Y, Z: np.hypot(X, Y) <= R(Z), L, U, skin)
    b.solid(lambda X, Y, Z: (np.abs(Z - 1.375) < .125) & (np.hypot(X, Y) <= R(Z) + .09), L, U, lambda x, y, z: (G, .3 if z > 1.375 else -.3))
    q = lambda v: math.floor(v / .125 + 1e-6) * .125
    for i in range(16):                                              # stones in the belt, one over the other
        a = math.tau * i / 16
        x, y = q(1.05 * math.sin(a)), q(-1.05 * math.cos(a))
        b.box((x, y, 1.3125), (x + .125, y + .125, 1.4375), "LAPIS" if i % 2 else "RUBY", bias=.8 if i % 2 else 0)
    # window with the clockwork
    oval = lambda k: (lambda X, Y, Z: (X / (.50 + k)) ** 2 + ((Z - zc) / (.53 + k)) ** 2 <= 1)
    b.solid(lambda X, Y, Z: oval(.09)(X, Y, Z) & (np.hypot(X, Y) <= R(Z) + .10) & (Y < -.6), L, U, (G, .7))
    b.solid(lambda X, Y, Z: oval(-.02)(X, Y, Z) & (Y < -.5), L, U, "")
    b.solid(lambda X, Y, Z: oval(.03)(X, Y, Z) & (Y < -.40) & (Y > -.5625), L, U, ("IRON", -1.6))

    def gear(cx, cz, r, n, y0, y1, fam, turn=0):
        def f(X, Y, Z):
            a = np.arctan2(X - cx, Z - cz) + turn
            d = np.hypot(X - cx, Z - cz)
            hole = (d > r * .48) & (d < r * .78) & (np.abs(np.sin(a * 2)) > .93) if r > .25 else d < 0
            return (d < np.where(np.cos(a * n) > 0, r, r - .07)) & ~hole & (Y > y0) & (Y < y1) & oval(-.02)(X, Y, Z)
        b.solid(f, L, U, fam)
    gear(-.27, 1.76, .21, 6, -.63, -.55, ("VERDIGRIS", .9))
    gear(.22, 1.80, .27, 7, -.75, -.55, (G, .5), .3)
    gear(-.03125, 2.28, .43, 11, -.75, -.60, (G, .2))
    # ivory dial with twelve marks and two hands, it sits on the big wheel
    X0, Z0 = -.03125, 2.28125
    b.solid(lambda X, Y, Z: (np.hypot(X - X0, Z - Z0) < .335) & (Y > -.8125) & (Y < -.7), L, U, ("IVORY", .3))
    dot = lambda x, z, fam, y=-.8125: b.box((x - .03125, y, z - .03125), (x + .03125, y + .0625, z + .03125), fam)
    snap = lambda v, o: round((v - o) / .0625) * .0625 + o
    for i in range(12):
        a = math.tau * i / 12
        dot(snap(X0 + .275 * math.sin(a), X0), snap(Z0 + .275 * math.cos(a), Z0), ("LAPIS", -2))
    for i in (1, 2):
        dot(X0 - i * .0625, Z0 + i * .0625, ("IRON", -2), -.875)      # short hand
    for i in (1, 2, 3):
        dot(X0 + round(i * .7) * .0625, Z0 + i * .0625, ("IRON", -2), -.875)      # long hand
    dot(X0, Z0, ("RUBY", 1), -.875)
    b.box((.1875, -.875, 1.75), (.25, -.56, 1.8125), "RUBY", bias=1)
    # crown on top
    b.lathe([(.42, 3.125), (.42, 3.25), (.25, 3.26), (.25, 3.375)], (G, .5))
    b.loose((0, 0, 3.5), "RUBY", 1, cell=.25, shade=3)
    for x, y in ((-.31, 0), (.31, 0), (0, -.31), (0, .31)):
        b.box((x - .06, y - .06, 3.25), (x + .06, y + .06, 3.44), G, bias=.9)
    # winding key on the right side
    k = dict(part="Key")
    b.tube([(1.05, 0, 1.94), (1.62, 0, 1.94)], .09, ("VERDIGRIS", .8), **k)
    for s in (-1, 1):
        b.solid(lambda X, Y, Z: (np.hypot(X - 1.72, Z - 1.94 - s * .27) < .30) & (np.hypot(X - 1.72, Z - 1.94 - s * .27) > .14) & (abs(Y) < .10),
                (1.3, -.25, 1.2), (2.25, .25, 2.75), ("VERDIGRIS", .9), part="Key")
    for q in [q for q in b.cells if q[2] < 0]:                      # paws stand flat
        del b.cells[q]
    return b


# ------------------------------------------------------------------ public functions
MAKE = dict(vase=vase, idol=idol, bust=bust, egg=egg)


def build_vase(collection=None, origin=(0, 0, 0), rotation_z=0):
    return vase(collection, origin, rotation_z).finish()


def build_idol(collection=None, origin=(0, 0, 0), rotation_z=0):
    return idol(collection, origin, rotation_z).finish()


def build_bust(collection=None, origin=(0, 0, 0), rotation_z=0):
    return bust(collection, origin, rotation_z).finish()


def build_egg(collection=None, origin=(0, 0, 0), rotation_z=0):
    return egg(collection, origin, rotation_z).finish()


def burst_treasure(which, collection=None, origin=(0, 0, 0), rotation_z=0, **options):
    return MAKE[which](collection, origin, rotation_z).burst(**options)


def build(collection=None, origin=(0, 0, 0), rotation_z=0, which="all", lamp=True, space=6.0):
    out = []
    turn = Matrix.Rotation(math.radians(rotation_z), 3, "Z")
    for i, n in enumerate(NAMES if which == "all" else (which,)):
        o = Vector(origin) + (turn @ Vector(((i - 1.5) * space, 0, 0)) if which == "all" else Vector())
        out += build_stand(collection, o, rotation_z, n, lamp)
        out += MAKE[n](collection, o + Vector((0, 0, STAND_TOP)), rotation_z).finish()
    return out


# ------------------------------------------------------------------ maps
def bake():
    label_maps()
    print(f"textures folder: {materials.total_mb():.1f} MB")


FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"


def label_maps():
    """Engraved plates of light, clean brass, 512 x 102 pixels each, below each other (drawn at double size). One line, big letters."""
    from PIL import Image, ImageDraw, ImageFont
    m = materials
    n, h = 1024, 1024 / len(PLATES)
    deep = Image.new("L", (n, n), 0)
    d = ImageDraw.Draw(deep)
    for i, k in enumerate(PLATES):
        y = i * h
        d.rounded_rectangle((16, y + 14, n - 17, y + h - 15), 14, outline=150, width=4)
        size = 104
        f = ImageFont.truetype(FONT, size)
        while f.getlength(LABELS[k]) > 900:
            size -= 2
            f = ImageFont.truetype(FONT, size)
        d.text((n / 2, y + h / 2), LABELS[k], 255, f, anchor="mm")
    e = m.blur(np.asarray(deep) / 255, .9)
    old = m.blur(np.asarray(deep) / 255, 6)
    rng = np.random.default_rng(12)
    brush = m.blur(rng.standard_normal((n, n)), .7) * .5 + np.repeat(rng.standard_normal((n, n // 32)), 32, 1) * .5        # polished along the plate
    cloud = m.blur(rng.standard_normal((n, n)), 30)
    cloud /= cloud.std()
    col = np.array(m.lin("#EDBE6A")) * (1 + brush * .05 + cloud * .035)[..., None] * (1 - .16 * old)[..., None]
    k = np.clip(e * 1.1, 0, 1)[..., None]
    col = col * (1 - k) + np.array(m.lin("#1E1006")) * k
    nn = m.normal_from_height(-e * 4 + brush * .05, n) * 2 - 1
    half = lambda a: (a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2]) / 4
    m.save("treasures_label", "color", m.to_srgb(half(col)))
    m.save("treasures_label", "normal", half(nn) * .5 + .5)
    m.save("treasures_label", "roughness", half(.38 + cloud * .02 + k[..., 0] * .4)[..., None], True)
    m.save("treasures_label", "metalness", half(.35 * (1 - k[..., 0]))[..., None], True)


# ------------------------------------------------------------------ pictures
def place_moon(eye, look, view):
    """Big moon behind the window for this camera (kit.photo does the same)."""
    moon = bpy.data.objects["Moon"]
    see = Vector((6.6, 8, min(max(look.z + view * .62, 6.5), 12)))
    k = 105 / max((see - eye).y, 1)
    moon.location = eye + (see - eye) * k
    moon.scale = (2.9 / 14.5 * k,) * 3


def lineup(path, size=(960, 400), samples=28, broken=None):
    """All four stands in the test hall; broken = name of a treasure that is just being smashed."""
    kit.reset()
    c = kit.collection("Treasures")
    _, win = kit.museum_set(kit.collection("_Museum"))
    kit.ambient(1.25)
    space = 4.6
    for i, n in enumerate(NAMES):
        x = (i - 1.5) * space
        kit.check(build_stand(c, (x, 0, 0), 0, n), quiet=True)
        if n == broken:
            burst_treasure(n, c, (x, 0, STAND_TOP), t=.14, force=8, centre=(-.4, -.4, 2.2))
        else:
            MAKE[n](c, (x, 0, STAND_TOP)).finish()
        kit.light("SPOT", "Key", (x - 4, -6, 11), (x, 0, 4), kit.KEY_WARM, 5200, .35, 34, .7)
        kit.light("SPOT", "StandLamp", *lamp_light((x, 0, 0)), kit.LAMP_WARM, 150, .12, 80, .8)
    kit.light("SPOT", "Rim", (9, 6, 12), (0, 0, 4), kit.MOON_COOL, 6500, .8, 90)
    kit.light("AREA", "Fill", (9, -11, 5), (0, 0, 3.5), kit.MOON_COOL, 420, 6)
    kit.light("SPOT", "Moonlight", (win[0] + 6, win[1] + 17, win[2] + 12), (win[0] - 4.5, win[1] - 9, win[2] - 8), kit.MOON_COOL, 42000, .35, 50, .3)
    eye, look = Vector((-1.2, -24.5, 6.6)), Vector((0, 0, 4.4))
    place_moon(eye, look, 2.6)
    kit.camera(eye, look, 42)
    return kit.render(path, size, samples)


def pictures(names, shots, big=False, folder=None):
    """shots: name -> (turn of the camera round the treasure, height, half height of the view, look z, lens)"""
    kit.reset()
    c = kit.collection("Treasures")
    _, win = kit.museum_set(kit.collection("_Museum"))
    for o in kit.museum_lights((0, 0, 4.4), 2.4, win):
        if o.name.startswith("Key"):                                 # lower and more from the side: it draws the relief
            o.data.energy *= .62
            o.location = (-5.2, -5.0, 9.2)
            o.rotation_euler = (Vector((0, 0, 4.2)) - o.location).to_track_quat("-Z", "Y").to_euler()
    kit.light("SPOT", "StandLamp", *lamp_light(), kit.LAMP_WARM, 150, .12, 80, .8)
    done = []
    for n in names:
        s, t = build_stand(c, label=n), MAKE[n](c, (0, 0, STAND_TOP)).finish()
        kit.check(s, quiet=True), kit.check(t, limit=kit.HERO, quiet=True)
        for k in shots:
            turn, up, view, z, lens = SHOTS[k]
            look = Vector((0, 0, z))
            a = math.radians(turn)
            eye = look + Vector((math.sin(a), -math.cos(a), up)).normalized() * view / math.tan(math.atan(18 / lens) * 9 / 16)
            place_moon(eye, look, view)
            kit.camera(eye, look, lens)
            f = f"{folder or kit.SCRATCH + '/treasures'}/{n}_{k}.png"
            done.append(kit.render(f, *((1280, 720), 64) if big else ((640, 360), 28)))
        for o in s + t:
            bpy.data.objects.remove(o)
    return done


SHOTS = dict(front=(-9, .10, 2.55, 4.55, 50), side=(-42, .22, 2.75, 4.6, 50), close=(12, .06, 1.35, 5.1, 60), full=(-12, .16, 4.5, 4.0, 45),
             right=(35, .15, 2.6, 4.7, 50), label=(-14, .10, .75, 1.7, 60))


if __name__ == "__main__":
    arg = sys.argv[1:]
    if "bake" in arg:
        kit.reset()
        bake()
    elif "row" in arg or "broken" in arg:
        k = dict(size=(1280, 540), samples=64) if "big" in arg else {}
        lineup(f"{kit.SCRATCH}/treasures/{'broken' if 'broken' in arg else 'row'}.png", broken="vase" if "broken" in arg else None, **k)
    else:
        want = [a for a in arg if a in NAMES] or list(NAMES)
        pictures(want, [a for a in arg if a in SHOTS] or ["front"], "big" in arg)
