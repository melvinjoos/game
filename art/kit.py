"""
kit.py - shared model kit for "Smash the Fake", realistic night museum. Read STYLE.md first, then this text,
then the top of materials.py.

THE LOOK     Floor and walls = realistic surfaces without studs (kit.floor, kit.surface).
             Every object = MINI BRICKS standing on that floor (kit.Bricks). Not smooth, not a toy.
RUN          <blender>/bin/python my_prop.py          SCALE  1 unit = 1 stud, Z up, FRONT looks to -Y, player = 5.5
IMPORT       import sys; sys.path.insert(0, "/home/user/game/art"); import kit

HOW A PROP MODULE LOOKS
    import kit
    def build(collection, origin=(0, 0, 0), rotation_z=0):                 # rotation in degrees
        b = kit.Bricks("Jug", collection, cell=.25, origin=origin, rotation_z=rotation_z, seed=3)
        b.lathe([(.5, 0), (1, .6), (.4, 2)], "LAPIS", wall=.3)             # everything in studs, z = 0 is the floor
        b.box((-1, -1, 2), (1, 1, 2.25), "GOLD", plate=True)
        return b.finish()                                                  # list of Blender objects
    if __name__ == "__main__":
        kit.reset(); objs = build(kit.collection("Jug")); kit.check(objs)
        kit.photo(objs, "/tmp/.../real/jug.png")                           # museum light

BRICK BUILDER   b = kit.Bricks(name, collection, cell=.25, origin, rotation_z, seed=1, odd=False)
    cell   0.5 large things, 0.25 treasures / hammer / curator, 0.125 faces and ornaments. Mix sizes with two builders.
    grid   cell edges lie on multiples of cell, so an even number of cells is centred on 0.
           odd=True moves the grid half a cell in x and y: one cell sits exactly in the middle (thin handles, poles).
    family a name from materials.FAMILY: MARBLE SLATE WALNUT GOLD BRONZE IRON LAPIS AMETHYST IVORY CLAY LEAF OCHRE
           RED NAVY SKIN GLOW PINK MINT. You may also pass (family, shift): shift -2..2 makes it darker or lighter.
           The builder mixes the 5 shades alone: dark low, inside and under overhangs, light on top edges.
    options for all fill calls:  part="Body"  (one part name = own meshes, for lids, arms, things that move)
           plate=True   flat plate, only the lower half of the cell, no stud on its sides     bias=0  shade shift
    b.fill(f, lo, hi)              f(x, y, z) at each cell middle -> None (nothing), "" (take away), family, (family, shift)
    b.box(lo, hi, family)          b.ball(centre, radii, family)          b.remove(lo, hi)
    b.lathe(profile, family, wall=None, centre=(0,0))   profile = [(radius, z), ...] upward; wall = hollow, in studs.
                                   family may be a function(angle, radius, z) -> family: bands, patterns
    b.tube(points, radius, family) handle, branch, rope (points = path; radius = number or function(t))
    b.put(i, j, k, family)         one cell by number        b.cells is the dictionary {(i, j, k): ...}
    b.loose(at, family, length=1, rot=(0,0,0), shade=3, plate=False, axis="x")   one free brick at any angle:
                                   leaves, feathers, broken corner. Use some at edges, silhouettes must not be blocky.
    b.finish(rough=.05)            merges cells to bricks of 1 to 4, hides covered faces, one mesh per part + sheet.
                                   rough = share of edge bricks that stick out a little. upright=.0 share of standing bricks
    b.burst(t=.25, force=9, fake=True, centre=None, keep=None)   the smashed look: bricks in flight after t seconds. fake=True: sides
                                   that were hidden show pink test plaster. NOT the look of the game: smash.py makes the real burst, white inside. keep(x,y,z) -> True: this brick stays in place.
                                   separate=True: one object per brick with its own middle, for moving parts in the game.
    Triangles: about 5 per brick. Limits: NORMAL 10,000  HERO 17,000  CORNER 180,000, one mesh 19,600.

SURFACES     floor(name, size=(x, y), pattern="checker"|"dark"|"pale", coll, centre=(0,0,0))   top at z = 0, whole slabs of 2.5
             surface(name, size=(w, h), maps, coll, at=corner, along=(1,0,0), up=(0,0,1))    flat wall piece; the visible
                 side is along x up. Texture runs on without a break between pieces with the same direction.
             smooth_object(name, geos, maps, coll, uv="box"|"lathe", scale=1)   the few smooth parts (glass, moon, test shapes)
             glass(name, geo, coll)     plain see-through glass
SHAPES       Geo helpers for smooth_object: box cylinder ellipsoid torus lathe extrude sweep loft, outlines circle rect polygon
             arch star round_corners, paths smooth_profile curve arc helix, arrays row ring_of along. All return a Geo or list;
             Geo has .move .turn .scale .mirror .map and +.   They are helpers, not the look.
LIGHT        museum_lights(target, radius)  the light plan of STYLE.md      museum_set(coll)  test hall: floor, wall, tall
             brick window with the giant moon, column, lamp. Free place for a prop at x -4..3, y -4..3.
PICTURES     photo(objs, path, turn=0 or a list, zoom=1, figure=False, size=(640,360), samples=48, close=False)
             render(path, size, samples, exposure)  your own scene and camera(eye, target, lens): the only honest way out,
             it adds bloom and a film curve like Roblox does. Final: size=(1280,720), samples=96.
             A draft takes under 1 minute. A 1280 x 720 picture can take 3 to 5 minutes on 2 cores: run it in the background.
             photo() puts the moon behind the window for its own camera; in your own scene place it with sky(coll, moon_at, moon_r).
             HONEST: things do not mirror each other (Roblox has no real mirror on floors), only lamps shine on them.
             reflections=True switches mirrors on; never use that for a picture that promises how the game looks.
CHECKS       check(objs, limit=NORMAL) prints the table and stops on too many triangles, wrong material or missing UVs.

MISTAKES     a smooth ball made of cubes with no steps: add rims, bands, feet, overhangs. One shade everywhere.
             PINK, MINT, a star or a crack before the reveal: forbidden. GLOW on anything but a lamp: forbidden.
             Bricks of two builders in the same place flicker: let one end where the other begins.
NOT CHECKED  Nothing was seen in Roblox Studio.
"""
import math
import os
import random
import sys

import bpy
import bmesh
import numpy as np
from mathutils import Euler, Matrix, Vector
from mathutils.geometry import tessellate_polygon

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import materials                                    # noqa: E402
from materials import FAMILY, MATS, bake_unique, from_maps, lin, side_uv  # noqa: E402,F401

SCRATCH = "/tmp/claude-0/s/372408467934/scratchpad/real"
NORMAL, HERO, CORNER, MESH_MAX = 10000, 17000, 180000, 19600
PLAYER = 5.5
KEY_WARM, LAMP_WARM, MOON_COOL = "#FFE2BA", "#FFC98A", "#8FC4E8"


# ------------------------------------------------------------------ geometry holder
class Geo:
    """Points and faces, not yet in the scene. Every method returns a new Geo."""
    __slots__ = ("v", "f")

    def __init__(self, verts, faces, clean=True):
        self.v = [tuple(float(c) for c in p) for p in verts]
        self.f = [tuple(q) for q in faces]
        if clean:
            self._clean()

    def _clean(self):
        bm = bmesh.new()
        vs = [bm.verts.new(p) for p in self.v]
        for q in self.f:
            if len(set(q)) >= 3:
                try:
                    bm.faces.new([vs[i] for i in q])
                except ValueError:
                    pass
        bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-5)
        bmesh.ops.dissolve_degenerate(bm, edges=bm.edges[:], dist=1e-6)
        loose = [v for v in bm.verts if not v.link_faces]
        if loose:
            bmesh.ops.delete(bm, geom=loose, context="VERTS")
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        bm.verts.index_update()
        self.v = [tuple(v.co) for v in bm.verts]
        self.f = [tuple(v.index for v in q.verts) for q in bm.faces]
        bm.free()

    @property
    def tris(self):
        return sum(len(q) - 2 for q in self.f)

    @property
    def bounds(self):
        a = np.array(self.v)
        return tuple(a.min(0)), tuple(a.max(0))

    def _with(self, pts, flip=False):
        g = Geo.__new__(Geo)
        g.v = pts
        g.f = [q[::-1] for q in self.f] if flip else list(self.f)
        return g

    def apply(self, matrix):
        m = np.array(matrix)
        a = np.array(self.v) @ m[:3, :3].T + m[:3, 3]
        return self._with([tuple(p) for p in a], np.linalg.det(m[:3, :3]) < 0)

    def move(self, x=0, y=0, z=0):
        return self.apply(Matrix.Translation((x, y, z)))

    def turn(self, rx=0, ry=0, rz=0):
        return self.apply(Euler([math.radians(a) for a in (rx, ry, rz)]).to_matrix().to_4x4())

    def scale(self, x, y=None, z=None):
        return self.apply(Matrix.Diagonal((x, x if y is None else y, x if z is None else z, 1)))

    def mirror(self, axis="x"):
        return self.scale(*[-1 if a == axis else 1 for a in "xyz"])

    def map(self, fn):
        return self._with([tuple(map(float, fn(*p))) for p in self.v])

    def __add__(self, other):
        n = len(self.v)
        g = Geo.__new__(Geo)
        g.v = self.v + other.v
        g.f = self.f + [tuple(i + n for i in q) for q in other.f]
        return g


# ------------------------------------------------------------------ outlines (2D)
def _ccw(pts):
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1]))
    return pts if area > 0 else pts[::-1]


def round_corners(points, r=.1, segs=3, closed=True, min_turn=12):
    """Round the corners of a 2D line. r may be one number or one per point."""
    n = len(points)
    out = []
    for i, p in enumerate(points):
        ri = r[i] if isinstance(r, (list, tuple)) else r
        if ri <= 0 or (not closed and i in (0, n - 1)):
            out.append(tuple(p))
            continue
        p, a, b = Vector(p), Vector(points[i - 1]), Vector(points[(i + 1) % n])
        u, w = a - p, b - p
        if u.length < 1e-6 or w.length < 1e-6:
            continue
        ang = u.angle(w)
        if math.pi - ang < math.radians(min_turn):
            out.append(tuple(p))
            continue
        cut = min(ri / math.tan(ang / 2), u.length * .49, w.length * .49)
        s, e = p + u.normalized() * cut, p + w.normalized() * cut
        rr = cut * math.tan(ang / 2)
        c = p + (u.normalized() + w.normalized()).normalized() * (rr / math.sin(ang / 2))
        a0 = math.atan2(s.y - c.y, s.x - c.x)
        d = (math.atan2(e.y - c.y, e.x - c.x) - a0 + math.pi) % (2 * math.pi) - math.pi
        out += [(c.x + rr * math.cos(a0 + d * k / segs), c.y + rr * math.sin(a0 + d * k / segs))
                for k in range(segs + 1)]
    return out


def circle(r=1, n=32, cx=0, cy=0):
    return [(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def polygon(points, r=0, segs=3):
    pts = _ccw([tuple(p) for p in points])
    return round_corners(pts, r, segs) if r else pts


def rect(w, h, r=0, segs=3, cx=0, cy=0):
    x, y = w / 2, h / 2
    return polygon([(cx - x, cy - y), (cx + x, cy - y), (cx + x, cy + y), (cx - x, cy + y)], r, segs)


def arch(w, h, n=16):
    """Door shape, foot on y = 0, middle x = 0; h is the full height."""
    r = w / 2
    return [(-r, 0), (r, 0)] + [(r * math.cos(math.pi * i / n), h - r + r * math.sin(math.pi * i / n))
                                for i in range(n + 1)]


def star(r=1, r2=.5, n=5, round=0, segs=2):
    pts = [((r if i % 2 == 0 else r2) * math.sin(math.pi * i / n),
            (r if i % 2 == 0 else r2) * math.cos(math.pi * i / n)) for i in range(2 * n)]
    return polygon(pts, round, segs)


# ------------------------------------------------------------------ paths (3D)
def curve(points, n=24, closed=False):
    """Smooth line through the given 3D points, n steps, evenly spaced."""
    p = [Vector(q) for q in points]
    k = len(p)
    if k == 2 and not closed:
        return [tuple(p[0].lerp(p[1], i / n)) for i in range(n + 1)]
    get = (lambda i: p[i % k]) if closed else (
        lambda i: p[i] if 0 <= i < k else (2 * p[0] - p[1] if i < 0 else 2 * p[-1] - p[-2]))
    fine = []
    spans = k if closed else k - 1
    for i in range(spans):
        a, b, c, d = get(i - 1), get(i), get(i + 1), get(i + 2)
        for j in range(24):
            t = j / 24
            fine.append(.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t
                              + (3 * b - a - 3 * c + d) * t ** 3))
    fine.append(get(spans).copy())
    dist = np.concatenate([[0], np.cumsum([(b - a).length for a, b in zip(fine, fine[1:])])])
    want = np.linspace(0, dist[-1], n + 1)
    arr = np.array([tuple(q) for q in fine])
    pts = np.stack([np.interp(want, dist, arr[:, c]) for c in range(3)], 1)
    return [tuple(q) for q in (pts[:-1] if closed else pts)]


def arc(r, a0=0, a1=180, n=16, plane="xz", centre=(0, 0, 0)):
    out = []
    for i in range(n + 1):
        a = math.radians(a0 + (a1 - a0) * i / n)
        d = {plane[0]: r * math.cos(a), plane[1]: r * math.sin(a)}
        out.append(tuple(centre[k] + d.get(ax, 0) for k, ax in enumerate("xyz")))
    return out


def helix(r, height, turns=3, n=48):
    return [(r * math.cos(2 * math.pi * turns * i / n), r * math.sin(2 * math.pi * turns * i / n), height * i / n)
            for i in range(n + 1)]


def smooth_profile(points, n=16):
    """Flowing 2D line through a few points: use it for the belly of a vase, a knob, a bell (then lathe)."""
    return [(max(x, 0), z) for x, _, z in curve([(x, 0, z) for x, z in points], n)]


# ------------------------------------------------------------------ shapes
def loft(rings, closed=False, caps=True):
    """Skin over rings of 3D points (all equally long)."""
    m = len(rings[0])
    if any(len(r) != m for r in rings):
        raise ValueError("loft: every ring needs the same number of points")
    v = [p for r in rings for p in r]
    k = len(rings)
    f = [(a * m + j, a * m + (j + 1) % m, ((a + 1) % k) * m + (j + 1) % m, ((a + 1) % k) * m + j)
         for a in range(k if closed else k - 1) for j in range(m)]
    if caps and not closed:
        f += [tuple(range(m))[::-1], tuple((k - 1) * m + j for j in range(m))]
    return Geo(v, f)


def _inset(pts, d):
    """Move an anti-clockwise outline inward by d."""
    out, n = [], len(pts)
    for i in range(n):
        a, p, b = Vector(pts[i - 1]), Vector(pts[i]), Vector(pts[(i + 1) % n])
        n1, n2 = Vector((a.y - p.y, p.x - a.x)).normalized(), Vector((p.y - b.y, b.x - p.x)).normalized()
        s = n1 + n2
        if s.length < 1e-6:
            s = n1
        s.normalize()
        out.append(tuple(p + s * (d / max(s.dot(n1), .4))))
    return out


def extrude(outline, depth, bevel=.04, segs=2, holes=()):
    outer = _ccw([tuple(p) for p in outline])
    loops = [(outer, 1)] + [(_ccw([tuple(p) for p in h]), -1) for h in holes]
    bevel = min(bevel, depth * .499)
    steps = []  # (inset, z)
    if bevel > 0:
        for k in range(segs + 1):
            a = math.pi / 2 * k / segs
            steps.append((bevel * (1 - math.sin(a)), bevel * (1 - math.cos(a))))
        steps += [(i, depth - z) for i, z in steps[::-1]]
    else:
        steps = [(0, 0), (0, depth)]
    v, f, caps = [], [], ([], [])
    for pts, sign in loops:
        base, m = len(v), len(pts)
        for i, z in steps:
            v += [(x, y, z) for x, y in _inset(pts, i * sign)]
        for a in range(len(steps) - 1):
            f += [(base + a * m + j, base + a * m + (j + 1) % m, base + (a + 1) * m + (j + 1) % m, base + (a + 1) * m + j)
                  for j in range(m)]
        caps[0].append([base + j for j in range(m)])
        caps[1].append([base + (len(steps) - 1) * m + j for j in range(m)])
    for cap in caps:
        if len(cap) == 1:
            f.append(tuple(cap[0]))
        else:
            flat = [i for c in cap for i in c]
            f += [tuple(flat[i] for i in t) for t in tessellate_polygon([[Vector((*v[i][:2], 0)) for i in c] for c in cap])]
    return Geo(v, f)


def box(size, bevel=.06, segs=2):
    x, y, z = size
    b = min(bevel, min(size) * .499)
    if b <= 0:
        return extrude(rect(x, y), z, 0).move(0, 0, -z / 2)
    rings = []
    lat = [(-math.pi / 2 + math.pi / 2 * k / segs, -1) for k in range(segs + 1)] + \
          [(math.pi / 2 * k / segs, 1) for k in range(segs + 1)]
    for a, s in lat:
        ring = []
        for q, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
            for k in range(segs + 1):
                t = math.pi / 2 * (q + k / segs)
                ring.append((sx * (x / 2 - b) + b * math.cos(a) * math.cos(t),
                             sy * (y / 2 - b) + b * math.cos(a) * math.sin(t), s * (z / 2 - b) + b * math.sin(a)))
        rings.append(ring)
    return loft(rings)


def lathe(profile, sides=32, round=0, round_segs=2, wave=None):
    prof = [tuple(p) for p in profile]
    if round:
        prof = round_corners(prof, round, round_segs, closed=False)
    rings = []
    for r, z in prof:
        ring = []
        for j in range(sides):
            a = 2 * math.pi * j / sides
            rr = wave(a, r, z) if wave and r > 1e-6 else r
            ring.append((rr * math.cos(a), rr * math.sin(a), z))
        rings.append(ring)
    return loft(rings, caps=True)


def cylinder(r, h, bevel=.05, sides=32, r_top=None, segs=2):
    t = r if r_top is None else r_top
    return lathe([(0, 0), (r, 0), (t, h), (0, h)], sides, min(bevel, h * .49, max(min(r, t), .01) * .49), segs)


def ellipsoid(radii, sides=24, rings=12):
    rx, ry, rz = (radii,) * 3 if isinstance(radii, (int, float)) else radii
    prof = [(math.sin(math.pi * k / rings), -math.cos(math.pi * k / rings)) for k in range(rings + 1)]
    prof[0], prof[-1] = (0, -1), (0, 1)
    return lathe(prof, sides).scale(rx, ry, rz)


def torus(R, r, sides=32, tube=10):
    return sweep(arc(R, 0, 360, sides, "xy")[:-1], r, closed=True, sides=tube)


def sweep(path, section=.1, scale=None, closed=False, up=(0, 0, 1), twist=0, sides=10):
    """Move a section along a path. section: radius (round, 'sides' points) or outline [(x, y), ...].
    scale: function(t) or list with one thickness per path point. Taper to 0.02 for a pointed end."""
    sec = circle(section, sides) if isinstance(section, (int, float)) else _ccw([tuple(p) for p in section])
    p = [Vector(q) for q in path]
    n = len(p)
    tan = []
    for i in range(n):
        a = p[(i - 1) % n] if closed or i else p[0]
        b = p[(i + 1) % n] if closed or i < n - 1 else p[-1]
        tan.append((b - a).normalized())
    nrm = Vector(up) - tan[0] * Vector(up).dot(tan[0])
    if nrm.length < 1e-3:
        nrm = tan[0].orthogonal()
    nrm.normalize()
    normals = [nrm]
    for i in range(1, n):
        normals.append((tan[i - 1].rotation_difference(tan[i]) @ normals[-1]).normalized())
    slip = 0
    if closed:  # spread the leftover turn over the whole loop
        end = tan[-1].rotation_difference(tan[0]) @ normals[-1]
        slip = math.atan2(end.cross(normals[0]).dot(tan[0]), end.dot(normals[0]))
    rings = []
    for i in range(n):
        t = i / (n if closed else n - 1)
        s = 1 if scale is None else (scale(t) if callable(scale) else scale[i])
        q = Matrix.Rotation(math.radians(twist) * t + slip * t, 3, tan[i])
        y = q @ normals[i]
        x = y.cross(tan[i])
        rings.append([tuple(p[i] + x * (a * s) + y * (b * s)) for a, b in sec])
    return loft(rings, closed=closed)


# ------------------------------------------------------------------ arrays
def row(geo, count, step, centre=True):
    o = (count - 1) / 2 if centre else 0
    return [geo.move(*[(i - o) * s for s in step]) for i in range(count)]


def ring_of(geo, count, radius=0, start=0):
    """Copies around the Z axis; the -Y side of geo looks outward. start in degrees (0 = front)."""
    return [geo.move(0, -radius, 0).turn(0, 0, start + 360 * i / count) for i in range(count)]


def along(geo, path, count, align=True):
    """Copies spread evenly on a path; +X of geo follows the path when align is on."""
    pts = curve(path, max(count - 1, 1)) if len(path) > 2 else curve(path, max(count - 1, 1))
    out = []
    for i, p in enumerate(pts):
        d = Vector(pts[min(i + 1, len(pts) - 1)]) - Vector(pts[max(i - 1, 0)])
        g = geo
        if align and d.length > 1e-6:
            g = geo.apply(d.to_track_quat("X", "Z").to_matrix().to_4x4())
        out.append(g.move(*p))
    return out


# ------------------------------------------------------------------ scene objects
def reset():
    """Empty scene. Call once at the start of a script, never inside build()."""
    bpy.ops.wm.read_factory_settings(use_empty=True)


def collection(name):
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    if c.name not in bpy.context.scene.collection.children:
        bpy.context.scene.collection.children.link(c)
    return c


def _object(name, verts, faces, uvs, mat, coll, kind, maps, smooth=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    lay = me.uv_layers.new(name="UVMap")
    lay.uv.foreach_set("vector", np.asarray(uvs, np.float32).ravel())
    if smooth:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        me.set_sharp_from_angle(angle=math.radians(smooth))
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    (coll or bpy.context.scene.collection).objects.link(ob)
    ob["kind"], ob["maps"] = kind, maps
    return ob


def smooth_object(name, geos, maps, coll=None, uv="box", scale=1.0, emission=0.0, mat=None, smooth=45):
    """A smooth mesh with one baked material. uv box = projected from 6 sides, seams only on sharp edges;
    lathe = wrapped round the Z axis (one clean seam at the back). scale > 1 = bigger texture."""
    geos = [geos] if isinstance(geos, Geo) else list(geos)
    size = (MATS[maps]["size"] if maps else 4) * scale
    v, f, uvs = [], [], []
    for g in geos:
        n, p = len(v), np.array(g.v)
        rmax = max(np.hypot(p[:, 0], p[:, 1]).max(), 1e-6)
        around = max(1, round(math.tau * rmax * .8 / size))
        # length along the profile: from height and radius steps
        order = {}
        if uv == "lathe":
            key = {}
            for x, y, z in g.v:
                key.setdefault((round(z, 4), round(math.hypot(x, y), 4)))
            last, s = None, 0
            for k in key:                          # lathe() makes its rings in profile order
                s += math.dist(k, last) if last else 0
                order[k], last = s, k
        for q in g.f:
            pts = p[list(q)]
            nrm = np.cross(pts[1] - pts[0], pts[2] - pts[0])
            if uv == "lathe":
                a = [math.atan2(y, x) / math.tau for x, y, z in pts]
                r = [math.hypot(x, y) for x, y, z in pts]
                ref = a[int(np.argmax(r))]
                a = [ref if rr < 1e-5 else ref + (t - ref + .5) % 1 - .5 for t, rr in zip(a, r)]
                if min(r) < 1e-5:
                    mid = np.mean([t for t, rr in zip(a, r) if rr >= 1e-5])
                    a = [mid if rr < 1e-5 else t for t, rr in zip(a, r)]
                uvs += [(t * around, order[(round(z, 4), round(math.hypot(x, y), 4))] / size) for t, (x, y, z) in zip(a, pts)]
            else:
                ax = int(np.argmax(np.abs(nrm)))
                sg = 1 if nrm[ax] >= 0 else -1
                ij = {0: (1, 2, sg), 1: (0, 2, -sg), 2: (0, 1, sg)}[ax]
                uvs += [(t[ij[0]] * ij[2] / size, t[ij[1]] / size) for t in pts]
        v += g.v
        f += [tuple(i + n for i in q) for q in g.f]
    return _object(name, v, f, uvs, mat or from_maps(maps, emission), coll, "smooth", maps or "", smooth)


def surface(name, size, maps, coll=None, at=(0, 0, 0), along=(1, 0, 0), up=(0, 0, 1)):
    """One flat rectangle. at = its lower left corner. UVs come from the world place, so neighbours fit together."""
    a, u, o = Vector(along).normalized(), Vector(up).normalized(), Vector(at)
    s = MATS[maps]["size"]
    c = [o, o + a * size[0], o + a * size[0] + u * size[1], o + u * size[1]]
    return _object(name, [tuple(p) for p in c], [(0, 1, 2, 3)], [(p.dot(a) / s, p.dot(u) / s) for p in c],
                   from_maps(maps), coll, "surface", maps)


def floor(name, size, pattern="checker", coll=None, centre=(0, 0, 0)):
    """Marble floor of whole 2.5 stud slabs. checker gives two meshes (dark and pale) whose joints meet exactly."""
    q = 2.5
    nx, ny = max(1, round(size[0] / q)), max(1, round(size[1] / q))
    x0, y0 = -(nx // 2), -(ny // 2)
    if pattern != "checker":
        maps = {"dark": "floor_dark", "pale": "floor_pale"}[pattern]
        ob = surface(name, (nx * q, ny * q), maps, coll, (x0 * q, y0 * q, 0), up=(0, 1, 0))
        ob.location = centre
        return [ob]
    out = []
    for w, maps in enumerate(("floor_dark", "floor_pale")):
        v, f, uv = [], [], []
        for i in range(x0, x0 + nx):
            for j in range(y0, y0 + ny):
                if (i + j) % 2 == w:
                    c = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
                    f.append(tuple(range(len(v), len(v) + 4)))
                    v += [(a * q, b * q, 0) for a, b in c]
                    k = (i * 7 + j * 3) % 4, (i * 5 + j * 11) % 4          # another slab each time: no visible repeat
                    uv += [((a - i + k[0]) / 4, (b - j + k[1]) / 4) for a, b in c]
        ob = _object(f"{name}_{maps}", v, f, uv, from_maps(maps), coll, "surface", maps)
        ob.location = centre
        out.append(ob)
    return out


def glass(name, geo, coll=None, tint="#CFE4E4", see=.88):
    m = bpy.data.materials.get("glass")
    if not m:
        m = bpy.data.materials.new("glass")
        m.use_nodes = True
        b = materials._principled(m)
        b.inputs["Base Color"].default_value = (*lin(tint), 1)
        b.inputs["Roughness"].default_value = .04
        b.inputs["Alpha"].default_value = 1 - see
    return smooth_object(name, geo, "", coll, mat=m)


# ------------------------------------------------------------------ mini bricks
_DIR = [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)]


class Bricks:
    """See the top of this file."""

    def __init__(self, name, coll=None, cell=.25, origin=(0, 0, 0), rotation_z=0, seed=1, odd=False):
        self.name, self.coll, self.cell = name, coll, cell
        self.origin, self.rotation_z = origin, rotation_z
        self.rng = random.Random(seed)
        self.shift = .5 if odd else 0
        self.cells, self.free = {}, []

    # ---- filling
    def middle(self, i, j, k):
        c, s = self.cell, self.shift
        return (i + .5 - s) * c, (j + .5 - s) * c, (k + .5) * c

    def put(self, i, j, k, family, part="Body", plate=False, bias=0):
        if isinstance(family, tuple):
            family, bias = family[0], family[1] + bias
        if family == "":
            self.cells.pop((i, j, k), None)
        elif family:
            if family not in FAMILY:
                raise ValueError(f"unknown family {family!r}; use one of {', '.join(FAMILY)}")
            self.cells[i, j, k] = (family, bias, part, plate)
        return self

    def fill(self, fn, lo, hi, part="Body", plate=False, bias=0):
        c = self.cell
        s = (self.shift, self.shift, 0)
        a = [math.floor(lo[n] / c + s[n] + 1e-4) for n in range(3)]
        b = [math.ceil(hi[n] / c + s[n] - 1e-4) for n in range(3)]
        for i in range(a[0], b[0]):
            for j in range(a[1], b[1]):
                for k in range(a[2], b[2]):
                    x, y, z = self.middle(i, j, k)
                    if lo[0] - 1e-4 <= x <= hi[0] + 1e-4 and lo[1] - 1e-4 <= y <= hi[1] + 1e-4 and lo[2] - 1e-4 <= z <= hi[2] + 1e-4:
                        q = fn(x, y, z)
                        if q is not None and q is not False:
                            self.put(i, j, k, q, part, plate, bias)
        return self

    def box(self, lo, hi, family, **kw):
        return self.fill(family if callable(family) else lambda x, y, z: family, lo, hi, **kw)

    def remove(self, lo, hi):
        return self.fill(lambda x, y, z: "", lo, hi)

    def ball(self, centre, radii, family, **kw):
        r = (radii,) * 3 if isinstance(radii, (int, float)) else radii
        c = centre
        pick = family if callable(family) else lambda x, y, z: family
        return self.fill(lambda x, y, z: pick(x, y, z) if sum(((p - q) / s) ** 2 for p, q, s in zip((x, y, z), c, r)) <= 1 else None,
                         [q - s for q, s in zip(c, r)], [q + s for q, s in zip(c, r)], **kw)

    def lathe(self, profile, family, wall=None, centre=(0, 0), **kw):
        zs, rs = [p[1] for p in profile], [p[0] for p in profile]
        R = max(rs)

        def f(x, y, z):
            dx, dy = x - centre[0], y - centre[1]
            d, r = math.hypot(dx, dy), float(np.interp(z, zs, rs))
            if d > r or (wall and d < r - wall):
                return None
            return family(math.atan2(dy, dx), d, z) if callable(family) else family
        return self.fill(f, (centre[0] - R, centre[1] - R, zs[0]), (centre[0] + R, centre[1] + R, zs[-1]), **kw)

    def tube(self, points, radius, family, **kw):
        n = max(2, int(sum(math.dist(a, b) for a, b in zip(points, points[1:])) / self.cell * 2))
        pts = np.array(curve(points, n))
        rad = np.array([radius(i / n) if callable(radius) else radius for i in range(n + 1)])
        m = rad.max()

        def f(x, y, z):
            d = np.linalg.norm(pts - (x, y, z), axis=1) - rad
            i = int(d.argmin())
            if d[i] > 0:
                return None
            return family(i / n) if callable(family) else family
        return self.fill(f, pts.min(0) - m, pts.max(0) + m, **kw)

    def loose(self, at, family, length=1, rot=(0, 0, 0), shade=3, plate=False, axis="x", part="Body", cell=None):
        c = cell or self.cell
        dims = [c, c, c * (.5 if plate else 1)]
        ax = "xyz".index(axis)
        dims[ax] = c * length
        self.free.append(dict(at=Vector(at), dims=dims, ax=ax, n=length, family=family, shade=shade, part=part, plate=plate,
                              show=[True] * 6, rot=Euler([math.radians(a) for a in rot]).to_matrix(), dark=[0] * 6))
        return self

    # ---- cells -> bricks
    def _bricks(self, rough, upright):
        cells, rng = self.cells, self.rng
        if not cells:
            return list(self.free)
        full = {p for p, q in cells.items() if not q[3]}
        ks = [p[2] for p in cells]
        k0, k1 = min(ks), max(ks)
        add = lambda p, d, n=1: (p[0] + d[0] * n, p[1] + d[1] * n, p[2] + d[2] * n)

        def shown(p, d):
            """Is this side of the cell open to the air?"""
            q = add(p, d)
            if cells[p][3]:                                   # plates lie in the lower half of their cell
                return True if d == (0, 0, 1) else q not in cells
            if d == (0, 0, 1):
                return q not in cells
            return q not in full if d[2] == 0 else q not in full
        outside = {p: [shown(p, d) for d in _DIR] for p in cells}
        shell = {p for p, s in outside.items() if any(s)}
        used, out = set(), []
        order = sorted(shell, key=lambda p: (p[2], p[1], p[0]))
        for p in order:
            if p in used:
                continue
            s = outside[p]
            ax = 0 if (s[2] or s[3]) and not (s[0] or s[1]) else 1 if (s[0] or s[1]) and not (s[2] or s[3]) else (p[2] + rng.randint(0, 1)) % 2
            if upright and rng.random() < upright:
                ax = 2
            want = rng.choice((1, 2, 2, 3, 3, 4, 4))
            d = [(1, 0, 0), (0, 1, 0), (0, 0, 1)][ax]
            run = [p]
            while len(run) < want:
                q = add(run[-1], d)
                if q in shell and q not in used and cells[q] == cells[p]:
                    run.append(q)
                else:
                    break
            used.update(run)
            fam, bias, part, plate = cells[p]
            n = len(run)
            show = [any(outside[q][i] for q in run) for i in range(6)]
            t = (p[2] - k0) / max(k1 - k0, 1)
            near = sum(1 for q in run for d6 in _DIR[:5] if add(q, d6) in cells) / n
            edge = any(outside[q][4] and any(outside[q][:4]) for q in run)
            roof = any(add(add(q, _DIR[i]), (0, 0, 1)) in full for q in run for i in range(4) if outside[q][i])
            sh = 1.35 + 1.0 * t + rng.choice((-.9, -.45, 0, 0, .35, .7)) + (.95 if edge else 0) - (.8 if roof else 0) \
                - (.7 if near >= 4 else 0) + bias
            dark = [0] * 6
            for i in range(4):                                  # side below an overhang: one step darker
                if show[i] and all(add(add(q, _DIR[i]), (0, 0, 1)) in full for q in run):
                    dark[i] = 1
            if show[4] and all(add(q, (0, 0, 2)) in full for q in run):
                dark[4] = 1
            c = self.cell
            a, b = Vector(self.middle(*run[0])), Vector(self.middle(*run[-1]))
            at = (a + b) / 2
            dims = [c, c, c]
            dims[ax] = c * n
            if plate:
                dims[2], at.z = (c / 2 if ax != 2 else dims[2]), at.z - (c / 4 if ax != 2 else 0)
            rec = dict(at=at, dims=dims, ax=ax, n=n, family=fam, shade=int(min(max(round(sh), 0), 4)), part=part,
                       plate=plate, show=show, rot=Matrix.Identity(3), dark=dark)
            if edge and rng.random() < rough:                   # a loose edge brick sticks out a little
                i = rng.choice([i for i in range(4) if show[i]])
                off = c * rng.uniform(.12, .3)                  # it grows outward: no gap opens behind it
                rec["at"] = at + Vector(_DIR[i]) * off / 2
                rec["dims"][i // 2] += off
                rec["show"] = [True] * 6
                rec["show"][i ^ 1] = False
            out.append(rec)
        return out + self.free

    # ---- bricks -> meshes
    def _mesh(self, name, recs, sheet, glow, raw=False, at=None):
        v, f, uv = [], [], []
        for r in recs:
            ax = Vector([(1, 0, 0), (0, 1, 0), (0, 0, 1)][r["ax"]])
            half = Vector(r["dims"]) / 2
            for i, d in enumerate(_DIR):
                hidden = not r["show"][i]
                if hidden and not raw:
                    continue
                n = Vector(d)
                end = abs(n.dot(ax)) > .5
                u = Vector((0, 0, 1)) if end and r["ax"] != 2 else Vector((1, 0, 0)) if end else ax
                if end and r["ax"] != 2:
                    u = n.cross(Vector((0, 0, 1)))
                if self.rng.random() < .5:
                    u = -u
                w = n.cross(u)
                hu, hw = (abs(sum(a * b for a, b in zip(u, half))), abs(sum(a * b for a, b in zip(w, half))))
                c = n * abs(n.dot(half))
                base = len(v)
                for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    q = r["rot"] @ (c + u * (hu * a) + w * (hw * b)) + r["at"] - (at or Vector())
                    v.append(tuple(q))
                f.append((base, base + 1, base + 2, base + 3))
                flat = r.get("flat") or (r["plate"] and abs(d[2]) < .5)
                uv += side_uv(r["family"], r["shade"] - r["dark"][i], 1 if end else r["n"], 2 * hu, 2 * hw, not flat, hidden and raw == "fake")
        ob = _object(name, v, f, uv, from_maps(sheet, GLOW_POWER if glow else 0), self.coll, "bricks", sheet)
        ob["prop"], ob["bricks"], ob["glow"] = self.name, len(recs), bool(glow)
        place = Matrix.Translation(self.origin) @ Matrix.Rotation(math.radians(self.rotation_z), 4, "Z")
        ob.matrix_world = place @ Matrix.Translation(at) if at else place
        return ob

    def _groups(self, recs):
        g = {}
        for r in recs:
            g.setdefault((r["part"], FAMILY[r["family"]][0], r["family"] == "GLOW"), []).append(r)
        return g

    def finish(self, rough=.05, upright=0.0):
        """Build the meshes. Large groups are cut into several meshes below the Roblox limit."""
        out = []
        for (part, sheet, glow), recs in self._groups(self._bricks(rough, upright)).items():
            tag = "glow" if glow else sheet.replace("bricks", "").strip("_")
            chunk, count, n = [], 0, 0
            for r in recs + [None]:
                t = 0 if r is None else 2 * sum(r["show"])
                if chunk and (r is None or count + t > MESH_MAX - 100):
                    out.append(self._mesh(f"{self.name}_{part}_{tag}" + (f"_{n}" if n else ""), chunk, sheet, glow))
                    out[-1]["part"] = part
                    chunk, count, n = [], 0, n + 1
                if r:
                    chunk.append(r)
                    count += t
        return out

    def burst(self, t=.25, force=9, fake=True, centre=None, keep=None, separate=False, floor_z=0.0, max_bricks=700):
        """Loose bricks after a hit at `centre`. Every brick is a closed box."""
        recs = self._bricks(0, 0)
        pts = np.array([tuple(r["at"]) for r in recs])
        c = Vector(centre) if centre is not None else Vector(pts.mean(0))
        rng, stay, fly = random.Random(99), [], []
        for r in recs:
            (stay if keep and keep(*r["at"]) else fly).append(r)
        rng.shuffle(fly)
        for r in fly[:max_bricks]:
            d = r["at"] - c
            far = d.length + .25
            vel = d.normalized() * force * rng.uniform(.35, 1.25) / (.6 + far * .35) + Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(.6, 2.6))) * force * .22
            q = r["at"] + vel * t + Vector((0, 0, -16 * t * t))
            spin = [rng.uniform(-1, 1) * 420 * t for _ in range(3)]
            low = max(r["dims"]) * .35 + floor_z
            if q.z < low:
                q.z, spin = min(r["dims"]) / 2 + floor_z, [0, 0, spin[2]]
            r["at"], r["rot"] = q, Euler([math.radians(a) for a in spin]).to_matrix()
        mode, out = "fake" if fake else "real", []
        for n, ((part, sheet, glow), g) in enumerate(self._groups(stay + fly[:max_bricks]).items()):
            if separate:
                out += [self._mesh(f"{self.name}_Loose_{n}_{i}", [r], sheet, glow, mode, r["at"].copy()) for i, r in enumerate(g)]
            else:
                for i in range(0, len(g), 1600):
                    out.append(self._mesh(f"{self.name}_Burst_{part}_{sheet[7:]}_{i}", g[i:i + 1600], sheet, glow, mode))
        return out


GLOW_POWER = 2.0


# ------------------------------------------------------------------ fewer meshes for the phone
def join(objs, name):
    """Bricks with the same sheet become one mesh (more only above the Roblox limit). Places are kept, the new mesh stands at 0, 0, 0."""
    out, todo, n = [], list(objs), 0
    bpy.context.view_layer.update()
    while todo:
        v, f, uv, count, used = [], [], [], 0, []
        for o in todo:
            t = tris([o])
            if v and count + t > MESH_MAX:
                continue
            b, m = len(v), o.matrix_world
            v += [tuple(m @ q.co) for q in o.data.vertices]
            f += [tuple(i + b for i in p.vertices) for p in o.data.polygons]
            uv += [tuple(q.uv) for q in o.data.uv_layers["UVMap"].data]
            count += t
            used.append(o)
        a = used[0]
        q = _object(name + ("" if not n else str(n + 1)), v, f, uv, a.data.materials[0], a.users_collection[0], a["kind"], a["maps"])
        for k in ("glow", "part"):
            if k in a:
                q[k] = a[k]
        q["bricks"], q["prop"] = sum(o.get("bricks", 0) for o in used), name
        out.append(q)
        for o in used:
            todo.remove(o)
            bpy.data.objects.remove(o)
        n += 1
    return out


def share(objs):
    """Objects with the same shape and picture use ONE mesh (instances): the game loads and draws it once."""
    seen = {}
    for o in objs:
        m = o.data
        a, b = np.empty(len(m.vertices) * 3, np.float32), np.empty(len(m.loops) * 2, np.float32)
        m.vertices.foreach_get("co", a)
        m.uv_layers["UVMap"].uv.foreach_get("vector", b)
        k = (m.materials[0].name, len(m.polygons), np.round(a * 200).astype(int).tobytes(), np.round(b * 2000).astype(int).tobytes())
        if k in seen and seen[k] is not m:
            o.data = seen[k]
        else:
            seen[k] = m
    return objs


# ------------------------------------------------------------------ checks
def tris(objs):
    return sum(len(p.vertices) - 2 for o in objs if o.type == "MESH" for p in o.data.polygons)


def bounds(objs):
    bpy.context.view_layer.update()
    pts = np.array([tuple(o.matrix_world @ v.co) for o in objs if o.type == "MESH" for v in o.data.vertices])
    return pts.min(0), pts.max(0)


def stretch(o):
    """How much the worst brick side squeezes its picture: 1 = not at all."""
    lay, w = o.data.uv_layers["UVMap"].data, 1.0
    for p in o.data.polygons:
        a, b, c = [o.data.vertices[i].co for i in p.vertices[:3]]
        u = [lay[i].uv for i in p.loop_indices[:3]]
        x, y = (b - a).length / max((u[1] - u[0]).length, 1e-6), (c - b).length / max((u[2] - u[1]).length, 1e-6)
        w = max(w, x / y, y / x)
    return w


def check(objs, limit=NORMAL, quiet=False):
    """Print the triangle table; stop on anything Roblox or the plan does not allow."""
    bad, total = [], 0
    for o in objs:
        n = tris([o])
        total += n
        if not quiet:
            print(f"  {n:6d}  {o.name}   maps {o.get('maps') or '-'}" + (f"   {o['bricks']} bricks" if "bricks" in o else ""))
        if n > MESH_MAX:
            bad.append(f"{o.name}: {n} triangles, more than {MESH_MAX} in one mesh")
        if len(o.data.materials) != 1:
            bad.append(f"{o.name}: needs exactly one material")
        elif o.get("maps") and o.data.materials[0].get("maps") != o["maps"]:
            bad.append(f"{o.name}: not a from_maps material")
        if o.get("kind") == "bricks" and o.get("part") != "Crumbs" and stretch(o) > 1.5:
            bad.append(f"{o.name}: a brick side squeezes its picture {stretch(o):.2f} times")
        if "UVMap" not in o.data.uv_layers:
            bad.append(f"{o.name}: no UVMap")
    if total > limit:
        bad.append(f"total {total} triangles, limit {limit}")
    lo, hi = bounds(objs)
    print(f"CHECK {total} triangles / {limit}, {len(objs)} meshes, size {' x '.join(f'{d:.2f}' for d in hi - lo)} studs,"
          f" bottom z {lo[2]:.2f}")
    if bad:
        raise SystemExit("CHECK FAILED\n  " + "\n  ".join(bad))
    return total


# ------------------------------------------------------------------ light, camera, picture
def light(kind, name, at, target, colour, power, size=.3, angle=60, soft=.6):
    """kind SPOT, POINT or AREA (= SurfaceLight): the lights Roblox has. SUN = the one directional light of Lighting (moonlight)."""
    d = bpy.data.lights.new(name, kind)
    d.color, d.energy = lin(colour), power
    if kind == "AREA":
        d.size = size
    elif kind == "SUN":
        d.angle = math.radians(size)
    else:
        d.shadow_soft_size = size
    if kind == "SPOT":
        d.spot_size, d.spot_blend = math.radians(angle), soft
    o = bpy.data.objects.new(name, d)
    bpy.context.scene.collection.objects.link(o)
    o.location = at
    o.rotation_euler = (Vector(target) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    return o


def ambient(strength=1.0):
    """Weak cool light from everywhere (Roblox Ambient) and what shiny things reflect (Roblox sky reflection)."""
    s = bpy.context.scene
    w = s.world = bpy.data.worlds.get("Museum") or bpy.data.worlds.new("Museum")
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out, bg = nt.nodes.new("ShaderNodeOutputWorld"), nt.nodes.new("ShaderNodeBackground")
    co, sep, ramp = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeSeparateXYZ"), nt.nodes.new("ShaderNodeValToRGB")
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation, mul.inputs[1].default_value = "MULTIPLY_ADD", .5
    mul.inputs[2].default_value = .5
    e = ramp.color_ramp.elements
    for i, (p, c) in enumerate(((.0, "#0C1418"), (.45, "#2B4A5C"), (.56, "#7E6A4C"), (.70, "#27455A"), (1, "#16303F"))):
        if i > 1:
            e.new(p)
        e[min(i, len(e) - 1)].position = p
        e[min(i, len(e) - 1)].color = (*lin(c), 1)
    nt.links.new(co.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs[2], mul.inputs[0])
    nt.links.new(mul.outputs[0], ramp.inputs[0])
    nt.links.new(ramp.outputs[0], bg.inputs[0])
    bg.inputs[1].default_value = strength
    nt.links.new(bg.outputs[0], out.inputs[0])


def museum_lights(target=(0, 0, 2.5), radius=2.5, window=None):
    """STYLE.md light plan around one treasure. window = middle of a window: moonlight falls in from there."""
    t, r = Vector(target), max(radius, 1.2)
    e = r * r
    ambient(1.25)
    out = [light("SPOT", "Key", t + Vector((-1.5, -2.2, 2.9)) * r, t, KEY_WARM, 1700 * e, .16 * r, 44, .7),
           light("SPOT", "Rim", t + Vector((1.9, 1.7, 2.2)) * r, t, MOON_COOL, 520 * e, .3 * r, 60, .6),
           light("AREA", "Fill", t + Vector((2.6, -2.4, .9)) * r, t, MOON_COOL, 26 * e, 1.6 * r)]
    if window:
        w = Vector(window)
        out.append(light("SPOT", "Moonlight", w + Vector((6, 17, 12)), w + Vector((-4.5, -9, -8)), MOON_COOL, 42000, .35, 50, .3))
    return out


def camera(eye, target, lens=50):
    s = bpy.context.scene
    if not s.camera:
        s.camera = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
        s.collection.objects.link(s.camera)
    s.camera.location = eye
    s.camera.rotation_euler = (Vector(target) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    s.camera.data.lens = lens
    s.camera.data.clip_end = 3000
    return s.camera


def render(path, size=(640, 360), samples=48, exposure=0.0, bloom=.16, threads=2, reflections=False):
    """Cycles picture, then bloom and film curve. path ends on .png."""
    s = materials._cycles(samples)
    s.cycles.use_adaptive_sampling = True
    s.cycles.max_bounces, s.cycles.transparent_max_bounces = 4, 12
    s.cycles.sample_clamp_indirect, s.cycles.sample_clamp_direct = 3, 30
    s.cycles.caustics_reflective = s.cycles.caustics_refractive = False
    try:
        s.cycles.use_denoising, s.cycles.denoiser = True, "OPENIMAGEDENOISE"
    except TypeError:
        s.cycles.use_denoising = False
    if not reflections:
        for o in s.objects:
            if o.type == "MESH":
                o.visible_glossy = False
    s.render.threads = threads
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = *size, 100
    s.render.image_settings.file_format, s.render.image_settings.color_depth = "OPEN_EXR", "16"
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    s.render.filepath = tmp = f"{path}.exr"
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(tmp)
    im.colorspace_settings.name = "Non-Color"
    a = materials._pixels(im) * 2 ** exposure
    bpy.data.images.remove(im)
    os.remove(tmp)
    # bloom: only what is brighter than white spreads
    hot = np.clip(a - 1.0, 0, 6)
    pad = 64
    hot = np.pad(hot, ((pad, pad), (pad, pad), (0, 0)))
    glow = np.zeros_like(hot)
    for rad, k in ((.004, .45), (.014, .35), (.045, .30)):
        for ch in range(3):
            glow[..., ch] += materials.blur(hot[..., ch], rad * size[0]) * k
    a = a + np.clip(glow[pad:-pad, pad:-pad], 0, None) * bloom * 4
    # film curve (fitted ACES, as Roblox uses it), a little more colour
    a = np.clip(a, 0, None)
    grey = a @ np.array([.2126, .7152, .0722])
    a = np.clip(grey[..., None] + (a - grey[..., None]) * 1.08, 0, None) * .8
    a = np.clip(a * (2.51 * a + .03) / (a * (2.43 * a + .59) + .14), 0, 1)
    materials.Image.fromarray((materials.to_srgb(a) * 255 + .5).astype(np.uint8)).save(path)
    print("PICTURE", path, flush=True)
    return path


# ------------------------------------------------------------------ the test hall
def scale_figure(coll, at=(0, 0, 0)):
    """Plain grey 5.5 stud person, only to show size. Never export it."""
    b = Bricks("ScaleFigure", coll, .5, at)
    b.box((-1, -.5, 0), (1, .5, 2), "IRON").box((-2, -.5, 2), (2, .5, 4), "IRON").box((-.5, -.5, 4), (.5, .5, 5.5), "IRON", bias=1)
    return b.finish(0)


def sky(coll, moon_at=(38, 95, 34), moon_r=14.5, seen_from=(0, -10, 5.5)):
    """Night sky and the giant moon. Their maps carry their own light; they throw no shadow. The soft light in the sky map
    is turned to the place where the moon is seen from `seen_from`."""
    shell = ellipsoid(400, 96, 48)
    shell = shell._with(shell.v, True)
    out = [smooth_object("Sky", shell, "night_sky", coll, "lathe", mat=from_maps("night_sky", 1.0)),
           smooth_object("Moon", ellipsoid(moon_r, 64, 32), "moon", coll, "lathe", mat=from_maps("moon", 1.35))]
    way = Vector(moon_at) - Vector(seen_from)
    turn = math.atan2(way.y, way.x) / math.tau
    lay = out[0].data.uv_layers["UVMap"]
    for p in out[0].data.polygons:                 # sky: the map goes round 4 times, -10 to 80 degrees high
        pts = [out[0].data.vertices[i].co for i in p.vertices]
        mid = math.atan2(sum(q.y for q in pts), sum(q.x for q in pts)) / math.tau
        for li, q in zip(p.loop_indices, pts):
            a = mid if math.hypot(q.x, q.y) < .4 else math.atan2(q.y, q.x) / math.tau
            a = mid + (a - mid + .5) % 1 - .5
            e = math.degrees(math.asin(max(-1, min(1, q.z / 400))))
            lay.data[li].uv = (.5 - (a - turn) * 4, min(max((e + 10) / 90, .002), .998))
    lay = out[1].data.uv_layers["UVMap"]
    to_eye = Matrix.Rotation(-math.tau / 64 * round((turn - .25) * 64), 3, "Z")       # whole steps of the mesh, so the mirror line lies on an edge
    for l in out[1].data.loops:                    # moon: the half towards the eye; the back is its mirror picture, so there is no seam
        q = to_eye @ out[1].data.vertices[l.vertex_index].co
        a = math.atan2(-abs(q.y), q.x) if math.hypot(q.x, q.y) > 1e-3 * moon_r else -math.pi / 2
        lay.data[l.index].uv = (a / math.pi + 1, .5 + math.asin(max(-1, min(1, q.z / moon_r))) / math.pi)
    for o in out:
        for q in ("visible_shadow", "visible_diffuse", "visible_glossy"):
            setattr(o, q, False)
        b = materials._principled(o.data.materials[0])
        for s in ("Base Color", "Normal"):
            for k in list(b.inputs[s].links):
                o.data.materials[0].node_tree.links.remove(k)
        b.inputs["Base Color"].default_value, b.inputs["Specular IOR Level"].default_value = (0, 0, 0, 1), 0
    out[1].location = moon_at
    e = way.normalized()                             # thin halo: a flat card a little behind the middle of the moon
    x = e.cross(Vector((0, 0, 1))).normalized()
    y, k = x.cross(e), moon_r * 1.5
    pts = [x * (a * k) + y * (b * k) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    halo = _object("MoonGlow", [tuple(q) for q in pts], [(0, 1, 2, 3)], [(0, 0), (1, 0), (1, 1), (0, 1)], materials.alpha_map("moon_glow", 1.0), coll, "decal", "")
    halo.parent, halo.location = out[1], e * moon_r * .1
    for q in ("visible_shadow", "visible_diffuse", "visible_glossy"):
        setattr(halo, q, False)
    return out + [halo]


def museum_set(coll=None):
    """Test hall behind a prop. Wall at y = 8. Returns (objects, middle of the window)."""
    c = coll or collection("_Museum")
    out = floor("Floor", (45, 40), "checker", c)
    Y, X0, X1, Z0, Z1 = 8.0, 2.5, 8.5, 3.5, 15.5                     # window hole
    top = 20
    out += [surface("Stone", (22.5 + X0, 5), "wall_stone", c, (-22.5, Y, 0)), surface("Stone", (X1 - X0, Z0), "wall_stone", c, (X0, Y, 0)),
            surface("Stone", (22.5 - X1, 5), "wall_stone", c, (X1, Y, 0)),
            surface("Plaster", (22.5 + X0, top - 5), "wall_plaster", c, (-22.5, Y, 5)),
            surface("Plaster", (22.5 - X1, top - 5), "wall_plaster", c, (X1, Y, 5)),
            surface("Plaster", (X1 - X0, top - Z1), "wall_plaster", c, (X0, Y, Z1))]
    # brick window: stepped round arch, sill, thin dark bars
    cx, r = (X0 + X1) / 2, 2.5
    b = Bricks("Window", c, .5, seed=4)

    def frame(x, y, z):
        d = math.hypot(x - cx, z - (Z1 - 3)) if z > Z1 - 3 else abs(x - cx)
        if d < r:
            return None
        if y < Y - .5:
            return "MARBLE" if d < r + 1.1 and (int(z / .5) % 4 or d < r + .6) else None
        return "WALNUT" if d < r + .5 else "SLATE"
    b.fill(frame, (X0 - .5, Y - 1, Z0 - .5), (X1 + .5, Y + .5, Z1 + 1))
    b.box((X0 - 1, Y - 1.5, Z0 - 1), (X1 + 1, Y, Z0 - .5), "MARBLE").box((X0 - 1, Y - 1.5, Z0 - .5), (X1 + 1, Y + .5, Z0), "MARBLE", plate=True)
    b.box((X0 - .5, Y - 1, Z0 - 1.5), (X0 + .5, Y, Z0 - 1), "MARBLE", bias=-1).box((X1 - .5, Y - 1, Z0 - 1.5), (X1 + .5, Y, Z0 - 1), "MARBLE", bias=-1)
    out += b.finish()
    g = Bricks("Bars", c, .25, seed=6, odd=True)
    g.fill(lambda x, y, z: "IRON" if (abs(x - cx) < .2 or (abs((z - Z0) % 3) < .25 and z > Z0 + .5)) and
           (math.hypot(x - cx, max(z - (Z1 - 3), 0)) < r) else None, (X0, Y, Z0), (X1, Y + .25, Z1))
    out += g.finish(0)
    # rail between stone and plaster, with a small step
    b = Bricks("Rail", c, .5, seed=8)
    for a, e in ((-22, X0 - 1), (X1 + 1, 22)):
        b.box((a, Y - .5, 5), (e, Y, 5.5), "WALNUT").box((a, Y - 1, 5.5), (e, Y, 6), "WALNUT", plate=True)
        b.box((a, Y - .5, 0), (e, Y, 1), "SLATE", bias=-.5).box((a, Y - .5, 1), (e, Y, 1.5), "SLATE", plate=True)
    out += b.finish()
    # column on the left
    b = Bricks("Column", c, .5, seed=9)
    x, y = -7.5, 5.5
    b.box((x - 2, y - 2, 0), (x + 2, y + 2, .5), "MARBLE", bias=-1)
    b.lathe([(1.95, .5), (1.95, 1), (1.6, 1.01), (1.6, 1.5), (1.4, 1.51), (1.3, 17), (1.7, 17.5), (2.1, 18.5)],
            lambda a, d, z: ("GOLD", 0) if 1.5 < z < 2 or 16 < z < 16.5 else ("MARBLE", -.7 if int((a + math.pi) / math.tau * 12) % 2 else .3), wall=1.1, centre=(x, y))
    b.box((x - 2.5, y - 2.5, 18.5), (x + 2.5, y + 2.5, 19), "MARBLE").box((x - 2, y - 2, 19), (x + 2, y + 2, 20), "MARBLE", bias=-1)
    out += b.finish(upright=.35)
    # wall lamp between column and window
    b = Bricks("Lamp", c, .25, seed=2)
    x = -2.5
    b.box((x - .5, Y - .25, 8), (x + .5, Y, 9.75), "GOLD").box((x - .25, Y - 1.25, 8.25), (x + .25, Y - .25, 8.5), "BRONZE")
    b.box((x - .5, Y - 1.75, 8.5), (x + .5, Y - .75, 8.75), "GOLD").box((x - .25, Y - 1.5, 8.75), (x + .25, Y - 1, 9.75), "GLOW")
    for i in (-.5, .25):
        for j in (-1.75, -1):
            b.box((x + i, Y + j, 8.75), (x + i + .25, Y + j + .25, 9.75), "BRONZE")
    b.box((x - .75, Y - 2, 9.75), (x + .75, Y - .5, 10), "GOLD", plate=True).box((x - .25, Y - 1.5, 10), (x + .25, Y - 1, 10.25), "GOLD")
    out += b.finish(0)
    out.append(light("POINT", "LampLight", (x, Y - 2.3, 9.3), (x, 0, 9), LAMP_WARM, 2300, .3))
    out.append(light("SPOT", "WallWash", (-1, 1, 17), (-1, Y, 7), MOON_COOL, 5200, 1.2, 110, 1))     # lifts the wall from the dark
    out += sky(c)
    return out, (cx, Y, (Z0 + Z1) / 2)


def photo(objs, path, turn=0, zoom=1.0, figure=False, size=(640, 360), samples=48, close=False, exposure=0.0, height=.16, lens=50,
          reflections=False):
    """Prop in the test hall. turn = degrees (or a list: pictures next to each other). close = tight detail view."""
    sc = bpy.context.scene
    lo, hi = bounds(objs)
    mid, rad = Vector((lo + hi) / 2), float(np.linalg.norm(hi - lo)) / 2
    hidden = [o for o in sc.objects if o not in set(objs) and not o.hide_render]
    for o in hidden:
        o.hide_render = True
    c = collection("_Museum")
    extra, win = museum_set(c)
    if figure:
        extra += scale_figure(c, (-(hi[0] - lo[0]) / 2 - 2.6, 1.5, 0))
    put = Vector((-mid.x, -mid.y, -lo[2]))
    was = [(o, o.matrix_world.copy()) for o in objs]
    t = Vector((0, 0, (hi[2] - lo[2]) / 2))
    extra += museum_lights(t, rad, win)
    view = max(rad, PLAYER / 2 if figure else 0) * (.6 if close else 1.22)
    dist = view / math.tan(math.atan(18 / lens) * size[1] / size[0]) / zoom * 1.08
    look = t + Vector((.12 * view, 0, view * (.35 if close else .20)))
    eye = look + Vector((-.16, -1, height)).normalized() * dist
    eye.z = max(eye.z, .6)
    see = Vector((win[0] + 1.35, win[1], min(max(look.z + view * .60, 6.5), 12)))      # keep the moon in the window for this camera
    moon = bpy.data.objects["Moon"]
    moon.location = eye + (see - eye) * (105 / (see - eye).y)
    moon.scale = (2.9 / 14.5 * 105 / (see - eye).y,) * 3
    cam, sc.camera = sc.camera, None
    camera(eye, look, lens)
    turns = turn if isinstance(turn, (list, tuple)) else [turn]
    files = []
    for i, a in enumerate(turns):
        for o, m in was:
            o.matrix_world = Matrix.Rotation(math.radians(a), 4, "Z") @ Matrix.Translation(put) @ m
        f = path if len(turns) == 1 else f"{path}.{i}.png"
        files.append(render(f, size, samples, exposure, reflections=reflections))
    if len(files) > 1:
        ims = [materials.Image.open(f) for f in files]
        col = 2
        sheet = materials.Image.new("RGB", (size[0] * col, size[1] * math.ceil(len(ims) / col)))
        for i, im in enumerate(ims):
            sheet.paste(im, (i % col * size[0], i // col * size[1]))
        sheet.save(path)
        for f in files:
            os.remove(f)
    for o, m in was:
        o.matrix_world = m
    for o in extra:
        bpy.data.objects.remove(o)
    bpy.data.objects.remove(sc.camera)
    sc.camera = cam
    for o in hidden:
        o.hide_render = False
    return path


# ------------------------------------------------------------------ worked examples (python kit.py board|vase|burst [close] [big])
def example(coll=None, origin=(0, 0, 0), rotation_z=0):
    """A blue-glazed amphora with gold bands on a display stand: normal use of the brick builder."""
    s = Bricks("Stand", coll, .25, origin, rotation_z, seed=12)
    s.box((-1.75, -1.75, 0), (1.75, 1.75, .25), "SLATE", bias=-1).box((-1.5, -1.5, .25), (1.5, 1.5, .5), "SLATE")
    s.box((-1.5, -1.5, .5), (1.5, 1.5, .75), "GOLD", plate=True)
    s.box((-1.25, -1.25, .5), (1.25, 1.25, 2.5), "WALNUT", bias=-.6)                       # body, then posts and rails on it
    s.fill(lambda x, y, z: "WALNUT" if max(abs(x), abs(y)) > 1.25 and (min(abs(x), abs(y)) > 1 or z > 2.25) else None,
           (-1.5, -1.5, .75), (1.5, 1.5, 2.5), bias=.5)
    s.box((-1.75, -1.75, 2.5), (1.75, 1.75, 2.75), "MARBLE", bias=-.6).box((-1.5, -1.5, 2.75), (1.5, 1.5, 3), "MARBLE", plate=True, bias=.5)
    s.box((-.75, -1.5, 1.25), (.75, -1.25, 1.75), "GOLD", bias=-.3)                           # name plate
    v = Bricks("Amphora", coll, .25, Vector(origin) + Vector((0, 0, 2.875)), rotation_z, seed=5)

    def skin(a, d, z):
        k, n = int(z / .25), int((a + math.pi) / math.tau * 24)
        if k in (0, 4, 8, 14):
            return "GOLD"
        if k in (5, 7):
            return "IVORY" if (n + k // 2) % 2 else "LAPIS"
        return ("LAPIS", -.8 if k == 6 else .2)
    v.lathe([(.8, 0), (.8, .24), (.5, .26), (.55, .5), (1.05, .8), (1.48, 1.4), (1.5, 1.9), (1.2, 2.45), (.62, 2.8), (.55, 3.4), (.85, 3.51), (.85, 3.75)],
            skin, wall=.45)
    for sx in (-1, 1):
        v.box((sx * 1.25 - .25 * (sx < 0), -.25, 2.25), (sx * 1.25 + .25 * (sx > 0) + (0 if sx > 0 else 0), .25, 2.5), "GOLD")
        v.tube([(sx * 1.2, 0, 2.3), (sx * 1.62, 0, 2.7), (sx * 1.45, 0, 3.25), (sx * .7, 0, 3.3)], .25, "GOLD")
    return s, v


def board(path=f"{SCRATCH}/board.png", size=(1280, 720), samples=64):
    """All surface materials on one curved test shape."""
    c = collection("_Board")
    names = [n for n in MATS if not MATS[n].get("bricks") and n not in ("moon", "night_sky") and MATS[n]["size"]]
    shape = lathe([(0, 0)] + [(1.0, 0), (1.08, .06), (1.08, .22), (.98, .30)] + smooth_profile([(.80, .36), (.62, .62), (.80, 1.05), (1.02, 1.5), (.92, 2.0), (.5, 2.38), (.2, 2.48)], 40)
                  + [(0, 2.5)], 72)
    for i, n in enumerate(names):
        o = smooth_object(f"Test_{n}", shape, n, c, "lathe", scale=.62 if MATS[n]["size"] == 4 else .5)
        o.location = ((i % 6 - 2.5) * 2.7 + (1.35 if i > 5 else 0), -(i // 6) * 3.3, 0)
    surface("BoardFloor", (30, 20), "wall_stone", c, (-15, -11, 0), up=(0, 1, 0))
    surface("BoardWall", (40, 14), "wall_plaster", c, (-20, 4, 0))
    ambient(1.0)
    light("SPOT", "Key", (-7, -12, 11), (0, -1, 1), KEY_WARM, 22000, .6, 70)
    light("AREA", "Fill", (10, -7, 5), (0, -1, 1), MOON_COOL, 700, 5)
    light("SPOT", "Rim", (6, 3.5, 9), (0, -1, 1), MOON_COOL, 7000, .5, 100)
    camera((0, -17, 9.5), (0, -1.5, .75), 41)
    return render(path, size, samples)


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "vase"
    big = "big" in sys.argv
    look = dict(size=(1280, 720), samples=96) if big else {}
    reset()
    if what == "board":
        board(**(look if big else dict(size=(960, 540), samples=32)))
    else:
        s, v = example(collection("Example"))
        if what == "burst":
            parts = s.finish() + v.burst(t=.16, force=9, centre=(-.4, -.3, 1.9))
        else:
            parts = s.finish() + v.finish()
        check(parts, limit=HERO)
        photo(parts, f"{SCRATCH}/{what}{'_close' if 'close' in sys.argv else ''}.png", close="close" in sys.argv, **look)
