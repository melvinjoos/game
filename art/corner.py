"""
corner.py - the whole picture of "Smash the Fake": the museum hall of hall.py, four treasures on their stands in an arc,
and in the middle, before the round floor inlay, a fake vase that bursts under the inspector's hammer. The curator owl is shocked.

RUN     <blender>/bin/python corner.py draft [wide close right left arc phone] [big]    small pictures  scratchpad/real/corner_d_*.png
        <blender>/bin/python corner.py final [wide close right left arc phone]    corner.png 1920 x 1080, corner_close.png 1600 x 900 ...
        <blender>/bin/python corner.py check       tests (room for players, overlap, floating, flicker, light range) and table
        <blender>/bin/python corner.py export      the same, then two FBX files and SmashTheFake_Corner.json
PLAN    The guesser stands on the round inlay. Five stands on a half circle of 14.5 studs round him, in one row, each with a free
        place of 4 x 4 studs for its player. The curator is behind the arc, the door is free (way of 8 studs, tested).
USE     import corner;  groups = corner.build()       dictionary: group name -> objects. corner.lights() = the light plan.

SECRET  No name, sheet, light or shape in SmashTheFake_Corner.fbx says which treasure is the fake: stands are Stand_1 .. Stand_5 from left to right,
        treasures are Treasure_Ram, _King, _RingVase, _Egg, _StagVase. The broken pieces are alone in SmashTheFake_Reveal_SERVER_ONLY.fbx.
        Keep that file in ServerStorage and clone it to the clients only AFTER the reveal. Never write "fake" or "real" in a name, an
        attribute or a tag that a client can read before the reveal (RULES.md 3).
FILES   SmashTheFake_Corner.json lists for every mesh its 5 picture files, emissive strength, transparency, CastShadow, collision and which
        meshes are copies of one shape; also every light with its Roblox range, the sky, the beams and the dust. An FBX cannot carry all that.
STAND-IN  The Inspector is only in the pictures. In the game the guesser's own Roblox avatar stands there with the hammer. He is not exported.
        Splinters, dust and moonbeams are for the pictures too: ParticleEmitter (see smash.py) and Beam objects do that in the game.
NOT CHECKED   Nothing was seen in Roblox Studio or on a phone.
"""
import math
import os
import random
import sys

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit                                       # noqa: E402
import materials as M                            # noqa: E402
import hall                                      # noqa: E402
import treasures                                 # noqa: E402
import smash                                     # noqa: E402
import curator                                   # noqa: E402

# ------------------------------------------------------------------ the plan (studs)
GUESSER = Vector((*hall.GUESSER, 0))             # the guesser stands on the round floor inlay
RADIUS, STEP = 14.5, 33.5                        # half circle of the stands round him; degrees from one stand to the next


def on_arc(angle, radius=RADIUS):
    """angle 0 = straight to the back wall, positive to the right as the guesser sees it."""
    a = math.radians(angle)
    return GUESSER.x + radius * math.sin(a), GUESSER.y + radius * math.cos(a)


FAKE = Vector((*on_arc(0), 0))
ARC = {"StandOwl": ("idol", -2 * STEP), "StandKing": ("bust", -STEP), "StandEgg": ("egg", STEP), "StandVase": ("vase", 2 * STEP)}
ARC = {k: (what, *on_arc(a)) for k, (what, a) in ARC.items()}
PLACES = [on_arc((k + .5 + (.07 if k == 2 else 0)) * STEP, 15.2 if k < 2 else 13.3) for k in range(-2, 3)]       # each player: 4 x 4 studs of free floor to the right of his treasure
CURATOR = ((7.25, 8.6, 0), -14)                    # behind the arc
YAW = 30                                         # the blow goes from the left front to the right back
BIG = 1.2                                        # the hammer is 6 studs long, the upper size in STYLE.md
SWING = 58                                       # how steep the handle stands


def slot(right, back):
    """Place as seen along the blow: studs to the right of the fake and behind it."""
    a = math.radians(YAW)
    return FAKE.x + math.cos(a) * right - math.sin(a) * back, FAKE.y + math.sin(a) * right + math.cos(a) * back


HEAD_AT = Vector((*slot(-1.62, -.30), 6.30))     # middle of the hammer head, just after the hit
VIEWS = {   # eye, look at, lens
    "wide": ((1.1, -13.6, 5.7), (-.30, 6, 5.35), 25),
    "close": ((2.2, -7.0, 5.9), (.30, 5, 5.25), 25.5),
    "arc": ((2, -36, 23), (0, -2, 1), 34),
    "right": ((-6.5, -14.5, 5.8), (8.5, 1, 5.6), 23),
    "man": ((-1.5, -8.0, 4.6), (-2.7, 3, 3.3), 44),
    "left": ((3.5, -14.0, 5.6), (-10.5, .5, 5.2), 27),
}
VIEWS["phone"] = VIEWS["wide"]


def turn_to(x, y):
    return math.degrees(math.atan2(GUESSER.x - x, y - GUESSER.y))


# ------------------------------------------------------------------ the inspector (stand-in for the player)
def bend(a, b, upper, lower, way):
    """Elbow or knee between a and b; it points to `way`."""
    a, b = Vector(a), Vector(b)
    d = b - a
    n = min(d.length, (upper + lower) * .995)
    k = (upper ** 2 - lower ** 2 + n * n) / (2 * n)
    side = Vector(way) - d.normalized() * Vector(way).dot(d.normalized())
    return a + d.normalized() * k + side.normalized() * math.sqrt(max(upper ** 2 - k * k, 0))


def inspector(coll, at, rotation_z, grips, look):
    """Night inspector: navy coat with collar, shoulder straps and tails, pale breeches, brown boots, peaked cap, white gloves.
    Every limb has two parts that get thinner to the joint. look = place he turns his head to. Only for pictures: see STAND-IN."""
    place = Matrix.Translation(at) @ Matrix.Rotation(math.radians(rotation_z), 4, "Z")
    lean = Matrix.Translation((0, 0, 2.2)) @ Matrix.Rotation(math.radians(11), 4, "X") @ Matrix.Translation((0, 0, -2.2))
    out = []

    def done(b, m, **kw):
        for o in b.finish(**{"rough": 0, **kw}):
            o.matrix_world = m
            out.append(o)

    def limb(name, seed, length, r0, r1, fam, stripes=.35):
        """Round limb that hangs down from its joint, r0 thick at the top, r1 at the lower end."""
        b = treasures.Mosaic(name, coll, .125, seed=seed, calm=.7, tone=2.3, levels=(2, 1), loose=0)
        n = math.ceil(length / .125) * .125
        b.solid(lambda X, Y, Z: (np.abs(X) ** 3 + np.abs(Y) ** 3) ** (1 / 3) < np.interp(-Z, [-r0 * .6, 0, length], [r0 * .7, r0, r1]),
                (-.625, -.625, -n), (.625, .625, .25), lambda x, y, z: (fam[0], fam[1] + (stripes if int((z + 9) / .25) % 2 else 0)))
        return b
    # ---- coat: shoulders wider than the waist, belt, hem in two steps, slit at the back
    b = kit.Bricks("InspectorCoat", coll, .25, seed=61)

    def coat(x, y, z):
        w, d = (1.0, .5) if z > 3.0 else (.99, .5) if z > 2.5 else (1.0, .5) if z > 2.2 else (1.05, .8)
        if abs(x) > w or abs(y) > d or (abs(x) > .75 and z > 3.75):
            return None
        if z < 2.0 and abs(x) < .25 and abs(y) > .5:
            return None
        if 2.25 < z < 2.5:
            return ("WALNUT", -.4)
        return ("NAVY", -.3 if z > 3.75 else -.8 if z < 2.0 else -.9 if (z > 3 or abs(x) > .5) else -1.3)
    b.fill(coat, (-1.25, -1, 1.5), (1.25, 1, 4))
    b.box((-.25, -.75, 2.25), (.25, -.5, 2.5), "GOLD", bias=.6)
    for s in (-1, 1):
        b.box((min(s * .5, s * 1), -.75, 2.5), (max(s * .5, s * 1), -.5, 2.75), "NAVY", bias=.4)          # pocket flaps
        for k in range(3):                                             # tails: two flaps behind the legs
            b.box((min(s * .25, s * 1), .25 + .25 * (k > 1), 1.25 - .25 * k), (max(s * .25, s * 1), .75 + .25 * (k > 1), 1.5 - .25 * k), "NAVY", bias=(-.8, -1.1, -.9, -.4)[k])
    done(b, place @ lean, rough=.0)
    f = kit.Bricks("InspectorTrim", coll, .125, seed=62)
    for z in (2.75, 3.125, 3.5):
        for x in (-.375, .25):
            f.box((x, -.625, z), (x + .125, -.5, z + .125), "GOLD", bias=.5)
    for s in (-1, 1):                                                  # shoulder straps with a fringe, lapels
        x0, x1 = min(s * .5, s * 1.0), max(s * .5, s * 1.0)
        f.box((x0, -.25, 4.0), (x1, .25, 4.125), "GOLD", bias=.3).box((min(s * 1.0, s * 1.125), -.375, 3.75), (max(s * 1.0, s * 1.125), .375, 4.0), "GOLD", bias=-.4)
        f.box((min(s * .125, s * .375), -.625, 3.625), (max(s * .125, s * .375), -.5, 4.0), "NAVY", bias=1.0)
    f.fill(lambda x, y, z: ("NAVY", .7) if .38 < max(abs(x), abs(y)) < .52 else None, (-.625, -.625, 3.875), (.625, .625, 4.125))       # stand-up collar
    f.box((-.375, .5, 2.625), (-.25, .625, 2.75), "GOLD", bias=.5).box((.25, .5, 2.625), (.375, .625, 2.75), "GOLD", bias=.5)
    done(f, place @ lean)
    # ---- head, turned to the camera. Rows of .125: chin, mouth, moustache, nose, cheek, eyes, brow, cap
    f = kit.Bricks("InspectorHead", coll, .125, seed=66)
    f.box((-.375, -.375, 3.75), (.375, .375, 4.0), ("SKIN", -.9))

    def face(x, y, z):
        if (abs(x) / .645) ** 6 + (abs(y) / .66) ** 6 > 1:
            return None
        if z < 4.125 and (abs(x) > .5 or abs(y) > .5):
            return None
        front, ax = y < -.5, abs(x)
        if y > .20 or (ax > .5 and y > -.10 and z > 4.62):                # grey-black hair at the back, sideburns
            return ("IRON", .3 if int((x + z) * 8) % 2 else -.3)
        if front and 4.62 < z < 4.75 and .125 < ax < .375:                 # eye: two bricks wide, one high; he looks at the vase
            return ("IRON", -3) if (.25 < x < .375 or -.25 < x < -.125) else ("IVORY", 2)
        if front and 4.125 < z < 4.25 and ax < .25:
            return ("RED", -2)                                         # open mouth: he shouts
        if front and 4.5 < z < 4.62 and ax < .5:
            return ("SKIN", .3)
        return ("SKIN", .9 if front else .5)
    f.fill(face, (-.75, -.75, 4.0), (.75, .75, 5.0))
    for s in (-1, 1):
        q = lambda a, b_: (min(s * a, s * b_), max(s * a, s * b_))
        lo, hi = q(.125, .5)
        f.box((lo, -.75, 4.75), (hi, -.625, 4.875), ("IRON", -.8))                  # brow, round the corner to the side
        lo, hi = q(.5, .75)
        f.box((lo, -.625, 4.75), (hi, -.375, 4.875), ("IRON", -.8))
        lo, hi = q(0, .375)
        f.box((lo, -.75, 4.25), (hi, -.625, 4.375), ("IRON", 1.3))                  # grey moustache with ends that turn up
        lo, hi = q(.375, .625)
        f.box((lo, -.75, 4.3125), (hi, -.625, 4.4375), ("IRON", 1.9))
        lo, hi = q(.625, .75)
        f.box((lo, -.125, 4.375), (hi, .125, 4.75), ("SKIN", .2))                   # ear
    f.box((-.125, -.875, 4.375), (.125, -.625, 4.625), ("SKIN", 1.5)).box((-.125, -.75, 4.625), (.125, -.625, 4.75), ("SKIN", .9))
    f.fill(lambda x, y, z: ("GOLD", .3), (-.75, -.75, 5.0), (.75, .75, 5.125))
    f.fill(lambda x, y, z: ("NAVY", -.9) if (abs(x) / .9) ** 4 + (abs(y) / .9) ** 4 < 1 else None, (-1, -1, 5.125), (1, 1, 5.5))
    f.fill(lambda x, y, z: ("NAVY", 0) if (abs(x) / .7) ** 4 + (abs(y) / .7) ** 4 < 1 else None, (-1, -1, 5.5), (1, 1, 5.625))
    f.fill(lambda x, y, z: ("IRON", -.8) if abs(x) < .75 - max(0, -y - .9) else None, (-.75, -1.125, 5.0), (.75, -.75, 5.125))
    f.box((-.125, -1.0, 5.125), (.125, -.875, 5.375), ("GOLD", 1))
    away = (place.inverted() @ Vector(look)).xy
    yaw = max(-62, min(62, math.degrees(math.atan2(away.x, -away.y))))
    done(f, place @ lean @ Matrix.Translation((0, 0, 4)) @ Matrix.Rotation(math.radians(yaw), 4, "Z") @ Matrix.Rotation(math.radians(-6), 4, "X")
         @ Matrix.Translation((0, 0, -4)))
    # ---- legs: thigh, shin and boot look the same way; a wide stance, front knee bent
    for s, foot_y, foot_x in ((-1, .95, .74), (1, -.95, .62)):
        n = "InspectorLegL" if s > 0 else "InspectorLegR"
        hip, ankle = Vector((s * .50, .05, 2.15)), Vector((s * foot_x, foot_y, .80))
        knee = bend(hip, ankle, .88, .84, (0, -1, 0))
        front = place.to_3x3() @ Vector((0, -1, 0))
        done(limb(n + "Thigh", 64 + s, (knee - hip).length, .42, .38, ("MARBLE", -.9)), curator.aim(place @ hip, place @ knee, front))
        done(limb(n + "Shin", 74 + s, (ankle - knee).length, .38, .26, ("MARBLE", -.9)), curator.aim(place @ knee, place @ ankle, front))
        b = kit.Bricks(n + "Boot", coll, .125, seed=84 + s)
        b.box((-.375, -.75, 0), (.375, .375, .125), "WALNUT", bias=-2).box((-.375, -.75, .125), (.375, .375, .375), "WALNUT", bias=-.7)
        b.box((-.25, -.875, 0), (.25, -.75, .25), "WALNUT", bias=-.9).box((-.375, -.5, .375), (.375, .375, .5), "WALNUT", bias=-.2)
        b.box((-.375, -.375, .5), (.375, .375, 1.0), "WALNUT", bias=-1).box((-.5, -.5, 1.0), (.5, .5, 1.125), "WALNUT", bias=.4)
        done(b, place @ Matrix.Translation((ankle.x, ankle.y, 0)), upright=.2)
    # ---- arms: one line from the shoulder over elbow, cuff and glove to the handle
    hm, d = hammer_matrix()
    d = d.normalized()
    for s, grip in zip((-1, 1), grips):
        n = "L" if s > 0 else "R"
        grip = Vector(grip)
        shoulder = place @ lean @ Vector((s * 1.10, -.05, 3.62))
        toward = (shoulder - grip)
        toward = (toward - d * toward.dot(d)).normalized()               # from the handle to the arm, square to the handle
        wrist = grip + toward * .80
        elbow = bend(shoulder, wrist, 1.14, 1.10, place.to_3x3() @ Vector((s * .9, .30, -.8)))
        front = place.to_3x3() @ Vector((0, -1, .3))
        done(limb("InspectorArm" + n, 70 + s, (elbow - shoulder).length, .46, .34, ("NAVY", -1.1), .5), curator.aim(shoulder, elbow, front))
        L = (wrist - elbow).length
        b = limb("InspectorForearm" + n, 90 + s, L - .2, .36, .26, ("NAVY", -1.1), .5)
        ring = lambda r: (lambda X, Y, Z: (np.abs(X) ** 3 + np.abs(Y) ** 3) ** (1 / 3) < r)
        e = math.ceil(L / .125) * .125
        b.solid(ring(.40), (-.5, -.5, -e + .125), (.5, .5, -e + .375), ("NAVY", .5)).solid(ring(.40), (-.5, -.5, -e), (.5, .5, -e + .125), ("GOLD", .3))
        done(b, curator.aim(elbow, wrist, front))
        # hand space: z along the handle, -y from the handle to the wrist, x round it
        y = -toward
        m = Matrix((y.cross(d), y, d)).transposed().to_4x4()
        b = kit.Bricks("InspectorHand" + n, coll, .125, seed=80 + s)
        b.fill(lambda x, yy, z: ("IVORY", -1.4) if abs(x) < .36 - .2 * max(0, -yy - .55) else None, (-.375, -.75, -.375), (.375, -.375, .375))   # palm
        for k in range(4):                                                # each finger: six short bricks round the handle, one light, one darker
            z = -.32 + .21 * k
            for q in range(6):
                a = math.radians(-62 + 45 * q + (7 if k in (1, 2) else 0))
                b.loose((.47 * math.cos(a), .47 * math.sin(a), z), "IVORY", 2, (0, 0, math.degrees(a) + 90), shade=(2, 1, 2, 1)[k] - (q == 0), cell=.19)
        for k in range(3):                                                # thumb: the other way round, over the finger tips
            a = math.radians(-128 - 34 * k)
            b.loose((.60 * math.cos(a), .60 * math.sin(a), .30 + .05 * k), "IVORY", 1, (0, 0, math.degrees(a) + 90), shade=4 - k, cell=.24)
        done(b, Matrix.Translation(grip) @ m)
    return out


# ------------------------------------------------------------------ all together
def _stand_for_fake(coll, lamp=True):
    """The fake stands on exactly the same stand as all others, with the same kind of name plate: nothing may hint at a fake."""
    return treasures.build_stand(coll, FAKE, turn_to(*FAKE.xy), "urn", lamp)


def hammer_matrix():
    a = math.radians(SWING)
    r = Matrix.Rotation(math.radians(YAW), 3, "Z")
    d, s = r @ Vector((math.cos(a), .0, math.sin(a))), r @ Vector((math.sin(a), 0, -math.cos(a)))      # handle to the head, way of the blow
    y = -s
    m = Matrix((y.cross(d), y, d)).transposed().to_4x4()
    return Matrix.Translation(HEAD_AT - d * 3.0 * BIG) @ m @ Matrix.Scale(BIG, 4), d


def smash_group(coll, whole=False, separate=False, lamp=True):
    """lamp=False: at the moment of the blow the small lamp of this stand is swept away (pictures). The stand itself always has one."""
    was = smash.TOP, smash._plinth
    smash.TOP, smash._plinth = treasures.STAND_TOP, lambda c, o, r: _stand_for_fake(c, lamp)
    out = smash.build_whole_vase(coll, FAKE, turn_to(*FAKE.xy)) if whole else smash.build_broken_vase(coll, FAKE, YAW - 6, separate=separate)
    smash.TOP, smash._plinth = was
    return out


def build(game=False):
    """game=True: what the FBX needs: the vase before the hit (Smash_Whole), every flying piece alone (Smash_Pieces), no splinters."""
    g = {"Hall": hall.build(kit.collection("Hall"))}
    for name, (what, x, y) in ARC.items():
        g[name] = treasures.build(kit.collection(name), (x, y, 0), turn_to(x, y), what)
    g["Smash"] = smash_group(kit.collection("Smash"), separate=True, lamp=game)
    g["Hammer"] = smash.build_hammer(kit.collection("Hammer"))
    m, d = hammer_matrix()
    for o in g["Hammer"]:
        o.matrix_world = m @ o.matrix_world
    grip = m.translation
    for n in list(g):                                             # one mesh for each stand and sheet, one for each treasure part and sheet
        if n.startswith("Stand"):
            g[n] = fewer(g[n])
    g["Curator"] = curator.build(kit.collection("Curator"), *CURATOR)
    body = grip + Matrix.Rotation(math.radians(YAW), 3, "Z") @ Vector((-1.75, .05, 0))
    body.z = 0
    g["Inspector"] = inspector(kit.collection("Inspector"), body, YAW + 90, (grip + d * .72, grip - d * .72), VIEWS["wide"][0])
    bpy.context.view_layer.update()
    clear_way(g)
    for o in g["Smash"]:                                          # splinters that dip into the marble lie on it now
        if o.get("part") == "Crumbs":
            up = o.matrix_world.inverted()
            for v in o.data.vertices:
                w = o.matrix_world @ v.co
                if w.z < .004:
                    v.co = up @ Vector((w.x, w.y, .004))
    if game:
        keep = ("Shard", "Piece", "Foot", "Powder")
        parts = g.pop("Smash")
        fake = ("Vase", "Shard", "Piece")
        crumbs = [o for o in parts if o.get("part") == "Crumbs"]
        g["Smash_Pieces"] = [o for o in parts if o.get("part") in keep and o.name.startswith(fake)]
        g["StandFake"] = fewer([o for o in parts if o not in crumbs and not o.name.startswith(fake)])
        whole = smash_group(kit.collection("Whole"), whole=True)
        n = len(whole) - 1                                        # the vase is one mesh, the last one
        assert whole[n].name.startswith("Vase") and not whole[n - 1].name.startswith("Vase")
        g["Smash_Whole"] = whole[n:]
        for o in whole[:n] + crumbs:
            bpy.data.objects.remove(o)
        hall.sky()
        bpy.data.objects.remove(bpy.data.objects["Sky"])
        g["Sky"] = [bpy.data.objects["Moon"], bpy.data.objects["MoonGlow"]]
    trim_floor([o for k in g if k not in ("Hall", "Sky") for o in g[k]])
    for _ in range(4):                                            # the one can undo the other: repeat until both are quiet
        a, b = floating(g, settle=True), unflicker(g)
        print("sides moved out of a shared plane:", b)
        if not a + b:
            break
    names(g)
    for k in g:
        if k != "Inspector":
            kit.share(g[k])
    kit.share([o for k in g if k.startswith("Stand") for o in g[k]])
    return g


def fewer(objs):
    """All bricks of one stand with the same sheet become one mesh, the same for its treasure. The key of the egg stays alone: it turns."""
    sets, out = {}, []
    for o in objs:
        if o.get("kind") != "bricks":
            out.append(o)
            continue
        thing = "Stand" if o.name.startswith("Stand") else "Key" if o.get("part") == "Key" else "Treasure"
        sets.setdefault((thing, o["maps"], bool(o.get("glow"))), []).append(o)
    for (thing, maps, _), q in sets.items():
        at = q[0].matrix_world.copy()                              # keep the own space of the stand: then all five stands are the same mesh
        new = kit.join(q, thing + "_x")
        for o in new:
            o.data.transform(at.inverted())
            o.matrix_world = at
        out += new
    bpy.context.view_layer.update()
    return out


# ------------------------------------------------------------------ no two sides in one plane
def _shared(g, near=.004, least=2e-4):
    """Pairs of sides that look the same way, lie in the same plane and cover each other: Roblox would let them flicker.
    Returns the list of sides [(object, polygon number, normal, area)] and the pairs (i, j, common area)."""
    sides, corners, keys = [], [], {}
    for k, objs in g.items():
        if k in ("Sky", "Inspector"):
            continue
        for o in objs:
            if o.type != "MESH" or o.get("part") in ("Crumbs", "Powder"):
                continue
            m = o.matrix_world
            for p in o.data.polygons:
                q = [m @ o.data.vertices[i].co for i in p.vertices]
                n = (q[1] - q[0]).cross(q[2] - q[0])
                if n.length < 1e-9 or len(q) != 4:
                    continue
                n.normalize()
                keys.setdefault(tuple(round(c, 2) + 0. for c in n), []).append(len(sides))
                corners.append(np.array([tuple(c) for c in q]))
                sides.append((o, p.index, n, np.linalg.norm(np.cross(corners[-1][1] - corners[-1][0], corners[-1][3] - corners[-1][0]))))

    def common(a, b):
        """Area of the common part of two convex quads (2D)."""
        def turn(p):
            return p if np.dot(p[:, 0], np.roll(p[:, 1], -1)) > np.dot(p[:, 1], np.roll(p[:, 0], -1)) else p[::-1]
        out, b = [tuple(p) for p in turn(a)], turn(b)
        for i in range(4):
            p, q = b[i], b[(i + 1) % 4]
            d = [(q[0] - p[0]) * (c[1] - p[1]) - (q[1] - p[1]) * (c[0] - p[0]) for c in out]
            new = []
            for j in range(len(out)):
                k = (j + 1) % len(out)
                if d[j] >= 0:
                    new.append(out[j])
                if (d[j] >= 0) != (d[k] >= 0):
                    t = d[j] / (d[j] - d[k])
                    new.append((out[j][0] + (out[k][0] - out[j][0]) * t, out[j][1] + (out[k][1] - out[j][1]) * t))
            out = new
            if len(out) < 3:
                return 0
        x, y = np.array(out).T
        return abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))) / 2
    pairs = []
    for key, ids in keys.items():
        if len(ids) < 2:
            continue
        n = np.array(sides[ids[0]][2])
        u = np.cross(n, (0, 0, 1) if abs(n[2]) < .9 else (1, 0, 0))
        u /= np.linalg.norm(u)
        w = np.cross(n, u)
        c = np.array([corners[i] for i in ids])
        h, flat = (c @ n).mean(1), np.stack([c @ u, c @ w], -1)
        order = np.argsort(h)
        lo, hi = flat.min(1), flat.max(1)
        for a, i in enumerate(order):
            js = order[a + 1:np.searchsorted(h[order], h[i] + near, "right")]
            if len(js):
                js = js[((lo[js] < hi[i] - .004) & (hi[js] > lo[i] + .004)).all(1)]
                pairs += [(ids[i], ids[j], s) for j in js for s in [common(flat[i], flat[j])] if s > least]
    return sides, pairs


def unflicker(g, step=.02):
    """Of two sides in one plane the smaller one comes forward by .02 stud (of three the smallest by .04)."""
    moved = 0
    for _ in range(4):
        sides, pairs = _shared(g)
        if not pairs:
            break
        near = {}
        for i, j, _s in pairs:
            near.setdefault(i, []).append(j)
            near.setdefault(j, []).append(i)
        level = {}
        for i in sorted(near, key=lambda i: (-round(sides[i][3], 4), i)):
            level[i] = max([level[j] + 1 for j in near[i] if j in level], default=0)
        for i, k in level.items():
            if k:
                o, p, n, _a = sides[i]
                d = o.matrix_world.to_3x3().inverted() @ (n * step * k)
                for v in o.data.polygons[p].vertices:
                    o.data.vertices[v].co += d
                moved += 1
    return moved


def trim_floor(objs):
    for o in objs:
        if o.get("kind") != "bricks":
            continue
        m, rot = o.matrix_world, o.matrix_world.to_3x3()
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if (m @ f.calc_center_median()).z < .01 and (rot @ f.normal).z < -.95], context="FACES")
        bm.to_mesh(o.data)
        bm.free()


def tree(objs, grow=0.0):
    v, f = [], []
    for o in objs:
        n = len(v)
        v += [o.matrix_world @ q.co for q in o.data.vertices]
        f += [tuple(i + n for i in p.vertices) for p in o.data.polygons]
    return BVHTree.FromPolygons(v, f, epsilon=grow)


def solid(objs):
    return [o for o in objs if o.type == "MESH" and o.get("kind") in ("bricks", "surface", "smooth")]


def _cut(o, dead):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[i] for i in dead], context="FACES")
    bm.to_mesh(o.data)
    bm.free()


def _islands(o):
    """Bricks of one mesh: faces that share a corner place."""
    key, up = {}, list(range(len(o.data.polygons)))

    def find(i):
        while up[i] != i:
            up[i] = up[up[i]]
            i = up[i]
        return i
    for p in o.data.polygons:
        for i in p.vertices:
            k = tuple(round(c, 3) for c in o.data.vertices[i].co)
            if k in key:
                up[find(p.index)] = find(key[k])
            key[k] = p.index
    out = {}
    for i in range(len(up)):
        out.setdefault(find(i), []).append(i)
    return list(out.values())


def clear_way(g):
    """Small pieces and splinters that would stick in the hammer, the curator, the inspector or each other are taken away whole.
    The three big shards must be free: that is tested in test()."""
    t, gone = tree([o for k in g if k not in ("Smash", "Hall") for o in solid(g[k])], .02), 0
    inv = hammer_matrix()[0].inverted()

    def inside(p):                                                 # head and handle are hollow shells
        q = inv @ p
        return abs(q.x) < .95 and abs(q.y) < 1.6 and 2.1 < q.z < 3.95 or (abs(q.x) < .5 and abs(q.y) < .5 and -1.2 < q.z < 2.3)
    keep = tree([o for o in g["Smash"] if o.get("part") in ("Shard", "Foot")])
    for n in {o["chunk"] for o in g["Smash"] if o.get("part") == "Piece"}:
        same = [q for q in g["Smash"] if q.get("part") == "Piece" and q["chunk"] == n]          # one piece, one mesh for each colour sheet
        if any(tree([q], .02).overlap(t) or tree([q]).overlap(keep) or any(inside(q.matrix_world @ v.co) for v in q.data.vertices) for q in same):
            gone += 1
            for q in same:
                g["Smash"].remove(q)
                bpy.data.objects.remove(q)
    for o in g["Smash"]:
        if o.get("part") != "Crumbs":
            continue
        dead = []
        for isl in _islands(o):
            ids = sorted({i for f in isl for i in o.data.polygons[f].vertices})
            at = {i: n for n, i in enumerate(ids)}
            vs = [o.matrix_world @ o.data.vertices[i].co for i in ids]
            if BVHTree.FromPolygons(vs, [tuple(at[i] for i in o.data.polygons[f].vertices) for f in isl], epsilon=.02).overlap(t) or any(inside(p) for p in vs):
                dead += isl
                gone += 1
        if dead:
            _cut(o, dead)
    print("pieces taken out of the way of other things:", gone)


SHEETS = {"bricks_hall": "Stone", "bricks_metal": "Metal", "bricks_glaze": "Glaze", "bricks_earth": "Clay", "bricks_cloth": "Cloth",
          "bricks_sign": "Glow", "smash_bricks": "Steel", "curator_bricks": "", "vase_bricks": ""}
# names that a client may see: they never tell which one is the fake (see SECRET)
STANDS = {"StandOwl": ("Stand_1", "Treasure_Ram"), "StandKing": ("Stand_2", "Treasure_King"), "StandFake": ("Stand_3", "Treasure_RingVase"),
          "StandEgg": ("Stand_4", "Treasure_Egg"), "StandVase": ("Stand_5", "Treasure_StagVase"), "Smash_Whole": ("Stand_3", "Treasure_RingVase")}


def names(g):
    """Thing_Part_Sheet, every name once."""
    used = set()
    for k, objs in g.items():
        for o in objs:
            raw = o.name.split(".")[0]
            sheet = SHEETS.get(o.get("maps"), "") if o.get("kind") == "bricks" else ""
            if k in STANDS:
                stand, treasure = STANDS[k]
                n = treasure if raw.startswith(("Treasure", "Vase", "Key")) else stand
                raw = "Label" if "Label" in raw else "Key" if raw.startswith("Key") else ""
            elif k == "Smash_Pieces":
                n, raw = "Reveal", raw.rsplit("_", 1)[0]
            elif k == "Sky":
                n = "Sky"
            else:
                n, raw = k, raw.removeprefix(k)
                raw = "_".join(q for q in raw.strip("_").split("_") if q not in ("Body", "hall", "metal", "glaze", "earth", "cloth", "glow", "smash", "bronze"))
            n = base = "_".join(q for q in (n, raw, sheet) if q)
            i = 2
            while n in used:
                n, i = f"{base}_{i}", i + 1
            used.add(n)
            o.name, o["group"] = "~" + n, k
            o["final"] = n
    for objs in g.values():
        for o in objs:
            o.name = o["final"]
            o.data.name = o["final"]


# ------------------------------------------------------------------ tests
def free_floor(g, step=.25, figures=()):
    """Grid over the hall floor: distance of every point to the next thing between knee and head (z .4 to 5.5), walls included."""
    x0, y0, nx, ny = -30.0, hall.F0 - 2, int(48 / step), int((hall.D - hall.F0 + 3) / step)
    full = np.zeros((nx, ny), bool)
    for k, objs in g.items():
        if k in ("Inspector", "Hammer", "Smash_Pieces", "Sky"):
            continue
        for o in objs:
            if o.get("part") in ("Shard", "Piece", "Loose", "Crumbs", "Powder") or o.get("kind") == "decal":
                continue
            for p in o.data.polygons:
                q = np.array([tuple(o.matrix_world @ o.data.vertices[i].co) for i in p.vertices])
                if q[:, 2].max() < .4 or q[:, 2].min() > 5.5:
                    continue
                n = [max(2, int(np.linalg.norm(q[a] - q[b]) / (step * .8)) + 2) for a, b in ((1, 0), (3, 0))]
                u, v = np.meshgrid(np.linspace(0, 1, n[0]), np.linspace(0, 1, n[1]))
                pts = q[0] + u.reshape(-1, 1) * (q[1] - q[0]) + v.reshape(-1, 1) * (q[3] - q[0])
                pts = pts[(pts[:, 2] >= .4) & (pts[:, 2] <= 5.5)]
                i, j = ((pts[:, 0] - x0) / step).astype(int), ((pts[:, 1] - y0) / step).astype(int)
                ok = (i >= 0) & (j >= 0) & (i < nx) & (j < ny)
                full[i[ok], j[ok]] = True
    for x, y, turn in figures:                                       # players: 4 studs wide, 2 deep
        for a in np.arange(-2, 2.01, step / 2):
            for b in np.arange(-1, 1.01, step / 2):
                t = math.radians(turn)
                full[int((x + a * math.cos(t) - b * math.sin(t) - x0) / step), int((y + a * math.sin(t) + b * math.cos(t) - y0) / step)] = True
    X, Y = np.meshgrid(x0 + (np.arange(nx) + .5) * step, y0 + (np.arange(ny) + .5) * step, indexing="ij")
    ob = np.argwhere(full)
    rim = np.array([p for p in ob if not full[max(p[0] - 1, 0):p[0] + 2, max(p[1] - 1, 0):p[1] + 2].all()])
    a, b = np.stack([X.ravel(), Y.ravel()], 1), np.stack([X[tuple(rim.T)], Y[tuple(rim.T)]], 1)
    far = np.concatenate([np.sqrt(((c[:, None] - b[None]) ** 2).sum(-1).min(1)) for c in np.array_split(a, 60)]).reshape(X.shape)
    far[full] = 0
    return X, Y, far, full


def _widest(X, Y, far, start, goal):
    """Width in studs of the widest way between two places."""
    import heapq
    at = lambda x, y: (int(np.abs(X[:, 0] - x).argmin()), int(np.abs(Y[0] - y).argmin()))
    a, goal = at(*start), at(*goal)
    best, todo = {a: far[a]}, [(-far[a], a)]
    while todo:
        w, p = heapq.heappop(todo)
        if p == goal:
            break
        for d in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            q = (p[0] + d[0], p[1] + d[1])
            if 0 <= q[0] < X.shape[0] and 0 <= q[1] < X.shape[1]:
                k = min(-w, far[q])
                if k > best.get(q, 0):
                    best[q] = k
                    heapq.heappush(todo, (-k, q))
    return 2 * best.get(goal, 0)


def game_test(g):
    """Can the game be played here? Way from the door to the guesser at least 8 studs wide, a free 4 x 4 place beside each treasure."""
    door, me = (-hall.W - 1, hall.DY), tuple(GUESSER.xy)
    X, Y, far, full = free_floor(g)
    way = _widest(X, Y, far, door, me)
    print(f"widest way from the door to the guesser, empty hall: {way:.2f} studs (at least 8)")
    assert way >= 8
    for n, (x, y) in enumerate(PLACES):
        a = math.radians(turn_to(x, y))
        u = (X - x) * math.cos(a) + (Y - y) * math.sin(a)
        v = -(X - x) * math.sin(a) + (Y - y) * math.cos(a)
        cells = full & (abs(u) < 2) & (abs(v) < 2)
        hit = int(cells.sum())
        print(f"  player place {n + 1} at ({x:.1f}, {y:.1f}), 4 x 4 studs: {'free' if not hit else str(hit) + ' cells blocked at ' + str(list(zip(X[cells], Y[cells])))}")
        assert not hit
    men = [(x, y, turn_to(x, y)) for x, y in PLACES]
    far2 = free_floor(g, figures=men)[2]
    way2 = _widest(X, Y, far2, door, me)
    print(f"the same with a player of 4 x 2 studs on each of the five places: {way2:.2f} studs")
    far3 = free_floor(g, figures=men + [(*me, 0)])[2]
    last = min(_widest(X, Y, far3, door, on_arc((k + .5) * STEP, 10.5 if k < 2 else 8.5)) for k in range(-2, 3))
    print(f"and with the guesser there too, narrowest way from the door to the front of any player: {last:.2f} studs (at least 4)")
    assert way2 >= 8 and last >= 4


def floating(g, settle=False):
    """Distance of every brick island to its nearest neighbour in the same group (or the walls). settle: move such a brick to its neighbour."""
    bad = 0
    for k, objs in g.items():
        if k.startswith("Smash") or k == "Sky":
            continue
        v, isl = [], []
        for o in objs:
            if o.get("kind") != "bricks" or "Garden" in o.name:
                continue
            for i in _islands(o):
                ids = sorted({q for f in i for q in o.data.polygons[f].vertices})
                pts = [o.matrix_world @ o.data.vertices[q].co for q in ids]
                isl.append(((o, ids), pts, [tuple(o.matrix_world @ o.data.vertices[q].co for q in o.data.polygons[f].vertices) for f in i]))
        far = {}
        vs, fs, own = [], [], []
        for n, (_, _, faces) in enumerate(isl):
            for q in faces:
                fs.append(tuple(range(len(vs), len(vs) + len(q))))
                vs += q
                own.append(n)
        if k == "Hall":
            for o in objs:
                if o.get("kind") == "surface":
                    for p in o.data.polygons:
                        fs.append(tuple(range(len(vs), len(vs) + len(p.vertices))))
                        vs += [o.matrix_world @ o.data.vertices[i].co for i in p.vertices]
                        own.append(-1)
        t = BVHTree.FromPolygons(vs, fs)
        for n, ((o, ids), pts, faces) in enumerate(isl):
            name = o.name
            probe = pts + [(a + b) / 2 for q in faces for a, b in zip(q, q[1:] + q[:1])] + [sum(q, Vector()) / len(q) for q in faces]
            near, way = min(((h[3], tuple(h[0] - p)) for p in probe for h in t.find_nearest_range(p, .5) if own[h[2]] != n), default=(9, None))
            lo = min(p.z for p in pts)
            if near > .03 and lo > .03:
                if settle and way:
                    d = o.matrix_world.to_3x3().inverted() @ (Vector(way) * (1 - .008 / near))
                    for i in ids:
                        o.data.vertices[i].co += d
                far.setdefault(name, []).append((round(near, 2), *[round(q, 1) for q in sum(pts, Vector()) / len(pts)]))
        for name, q in far.items():
            bad += len(q)
            settle or print(f"  FLOATS {name}: {len(q)} islands, largest gap and place {sorted(q)[-3:]}")
    print("bricks moved to their neighbour:" if settle else "bricks with a gap of more than .03 to their neighbour (must be 0):", bad)
    return bad


def holes(n=4000):
    """The hall is a closed room: rays in all directions must meet something nearer than 60 studs, or leave through window or door."""
    dep = bpy.context.evaluated_depsgraph_get()
    dep.update()
    out = 0
    for i in range(n):
        z = 1 - 2 * (i + .5) / n
        a, r = i * 2.39996, math.sqrt(1 - z * z)
        d = Vector((r * math.cos(a), r * math.sin(a), z))
        o = GUESSER + Vector((0, 0, 5.5))
        hit, at, *_ = bpy.context.scene.ray_cast(dep, o, d, distance=60)
        if hit:
            continue
        k = (hall.D - o.y) / d.y if d.y > 0 else 0
        p = o + d * k
        m = (-hall.W - o.x) / d.x if d.x < 0 else 0
        q = o + d * m
        if not (k and abs(p.x - hall.CX) < hall.WR + .3 and hall.Z0 - .3 < p.z < hall.ZS + hall.WR + .3 or m and abs(q.y - hall.DY) < hall.DW + .2 and q.z < hall.DH + .2):
            out += 1
    return out


def test(g):
    """Overlap between groups, parts that touch nothing, room for the players."""
    game_test(g)
    loose = floating(g)
    sides, pairs = _shared(g)
    print(f"sides in one plane that would flicker: {len(pairs)} (must be 0)", [(sides[i][0].name, sides[j][0].name, round(s, 3)) for i, j, s in pairs[:4]])
    bricks = [o for v in g.values() for o in v if o.get("kind") == "bricks" and o.get("part") != "Crumbs"]
    print(f"worst squeezed picture on a brick side: {max(kit.stretch(o) for o in bricks):.2f} (at most 1.5)")
    open_ = holes()
    print(f"rays from the guesser's place that leave the hall anywhere but through window or door: {open_} of 4000 (must be 0)")
    assert not loose and not pairs and not open_ and max(kit.stretch(o) for o in bricks) <= 1.5
    lights()
    hall.PLAN and print(f"lights: {sum(q['type'] != 'Lighting' for q in hall.PLAN)} local, {sum(q['phone'] and q['type'] != 'Lighting' for q in hall.PLAN)} of them on a phone, "
                        f"with shadow {[q['name'] for q in hall.PLAN if q['shadows']]}, longest range {max(q.get('range', 0) for q in hall.PLAN)} (limit 60)")
    flat = ("Hall_Floor", "Hall_Inlay", "Hall_Border", "Hall_Corners")
    g = {k: [o for o in v if not o.name.startswith(flat)] for k, v in g.items() if k not in ("Sky", "Smash_Whole")}      # everything stands on the floor: tested by its height
    t = {k: tree(solid(v)) for k, v in g.items()}
    sm = g.get("Smash") or g["Smash_Pieces"]
    big = {}
    for o in sm:
        if o.get("part") == "Shard":
            big.setdefault(o["chunk"], []).append(o)
    rest = tree([o for o in sm if o.get("part") == "Foot"])
    ks = list(big)
    print("big shards that cut the foot or each other:", sum(bool(tree(big[a]).overlap(rest)) for a in ks)
          + sum(bool(tree(big[a]).overlap(tree(big[b]))) for i, a in enumerate(ks) for b in ks[i + 1:]))
    ks, bad = list(g), 0
    for i, a in enumerate(ks):
        for b in ks[i + 1:]:
            if {a, b} == {"StandFake", "Smash_Pieces"}:
                continue
            n = len(t[a].overlap(t[b]))
            if n:
                hit = [(o.name, p.name) for o in solid(g[a]) for p in solid(g[b]) if tree([o]).overlap(tree([p]))]
                print(f"OVERLAP {a} / {b}: {n} pairs of sides   {hit[:4]}")
                bad += 1
    print("overlapping groups:", bad)
    for k, v in g.items():
        lo, hi = kit.bounds([o for o in v if o.get("kind") != "decal"])
        print(f"  {k:12s} x {lo[0]:6.2f}..{hi[0]:6.2f}   y {lo[1]:6.2f}..{hi[1]:6.2f}   z {lo[2]:6.3f}..{hi[2]:6.2f}")


def table(g):
    total = 0
    print(f"\n{'object':44s}{'triangles':>10s}   maps")
    for k, v in g.items():
        if k == "Inspector":
            continue
        for o in v:
            print(f"{o.name:44s}{kit.tris([o]):10d}   {o.get('maps') or o.data.materials[0].name.split('|')[0]}")
    print(f"\n{'group':14s}{'meshes':>8s}{'triangles':>11s}{'limit':>9s}{'largest mesh':>14s}")
    for k, v in g.items():
        n = kit.tris(v)
        limit = kit.CORNER if k == "Hall" else kit.HERO
        print(f"{k:14s}{len(v):8d}{n:11d}{limit:9d}{max(kit.tris([o]) for o in v):14d}{'   not exported' if k == 'Inspector' else ''}")
        assert n <= limit and max(kit.tris([o]) for o in v) <= kit.MESH_MAX
        total += n if k != "Inspector" else 0
    objs = [o for k, v in g.items() if k != "Inspector" for o in v]
    print(f"{'CORNER':14s}{len(objs):8d}{total:11d}{kit.CORNER:9d}")
    files = {f.name: f for o in objs for m in o.data.materials for f in [n.image for n in m.node_tree.nodes if n.type == "TEX_IMAGE"]}
    big = max(max(f.size) for f in files.values())
    print(f"materials {len({m.name for o in objs for m in o.data.materials})}, map files used {len(files)}, largest {big} px (limit 1024),"
          f" textures folder {M.total_mb():.1f} MB (limit 60)")
    assert total <= kit.CORNER and big <= 1024
    assert all("UVMap" in o.data.uv_layers for o in objs)
    return objs


# ------------------------------------------------------------------ light and extras of the pictures
def lights(phone=False):
    """The light plan for the game and for the pictures: the same one. PHONE PLAN: the moon (Lighting) and SmashKey throw shadows, 10 local
    lights stay on. The picture corner_phone.png is made with only those."""
    hall.lights(phone)
    n = len(hall.PLAN)
    L = hall.lamp
    mid = FAKE + Vector((.35, 0, 5.0))
    L("SPOT", "SmashKey", mid + Vector((3.6, -8.0, 8.6)), mid, kit.KEY_WARM, 17500, .30, 31, .75, shadow=True, phone=True)
    L("SPOT", "SmashRim", mid + Vector((4.6, 5.0, 7.0)), mid + Vector((.4, 0, .4)), kit.MOON_COOL, 5200, .3, 44, .8)      # cool edge from the window
    # one warm key for the two treasures of each side
    for name, a in (("KeyLeft", -1.5 * STEP), ("KeyRight", 1.5 * STEP)):
        (x, y), (fx, fy) = on_arc(a, RADIUS), on_arc(a * .62, 3.0)
        L("SPOT", name, (fx, fy, 14.0), (x, y, 4.0), "#FFC98A", 6400, .35, 78, .7, shadow=True, phone=True)
    x, y, _ = CURATOR[0]
    L("SPOT", "CuratorKey", (x - 3.4, y - 8.5, 9.5), (x, y, 4.2), kit.KEY_WARM, 4600, .4, 34, .8, phone=True)
    L("SPOT", "CuratorRim", (x + 2.6, y + 2.7, 10.5), (x, y, 4.2), kit.MOON_COOL, 1500, .3, 60, .8)
    b = Vector(slot(-5.0, 0))
    L("SPOT", "InspectorRim", (b.x - 4.5, b.y + 4.5, 9.5), (b.x, b.y, 3.4), kit.MOON_COOL, 3000, .4, 48, .8)
    L("SPOT", "InspectorFill", (b.x + 3.0, b.y - 9, 3.6), (b.x, b.y, 3.0), "#E8DCCB", 800, .8, 46, 1)      # soft, from knee height, reaches under the cap
    for name, (what, x, y) in ARC.items():
        L("SPOT", name + "Lamp", *treasures.lamp_light((x, y, 0), turn_to(x, y)), kit.LAMP_WARM, 300, .12, 80, .8, reach=12)
    assert sum(q["phone"] and q["type"] != "Lighting" for q in hall.PLAN) <= 10
    if phone:
        for q in [q for q in hall.PLAN[n:] if not q["phone"]]:
            bpy.data.objects.remove(bpy.data.objects[q["name"]])
        for q in hall.PLAN:
            if q["name"] in bpy.data.objects and q["name"] not in ("Moonlight", "SmashKey"):
                bpy.data.objects[q["name"]].data.use_shadow = False


def shoot(names, size, samples, tag, out=None, exposure=0.0, players=False):
    hall.sky()                                                    # one moon, one place: hall.MOON
    lights(phone="phone" in names)
    hall.haze(.05)
    if players:                                                   # grey figures of 5.5 studs show the place of every player
        c = kit.collection("_Players")
        for x, y in PLACES + [tuple(GUESSER.xy)]:
            for o in kit.scale_figure(c, (0, 0, 0)):
                o.matrix_world = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(math.radians(turn_to(x, y) if (x, y) != tuple(GUESSER.xy) else 0), 4, "Z")
        for o in bpy.data.objects:                                # no ceiling: the camera looks in from above
            if o.name.startswith(("Hall_Ceiling", "Hall_Lamp", "Hall_Front", "Hall_Right")):
                o.hide_render = True
    for n in names:
        eye, look, lens = VIEWS[n]
        for o in [o for o in bpy.data.objects if o.name.startswith("DustCards")]:
            bpy.data.objects.remove(o)
        smash.build_dust(kit.collection("_Dust"), FAKE + Vector((.6, 0, .4)), eye, count=9)
        kit.camera(eye, look, lens)
        kit.render(out[n] if out else f"{kit.SCRATCH}/corner_{tag}{n}.png", size if isinstance(size, tuple) else size[n], samples, exposure)


# ------------------------------------------------------------------ export
def export(objs, path):
    """One mesh per shape. Things that stand here more than once keep their place and turn and share the mesh; all others get rotation 0."""
    bpy.context.view_layer.update()
    users = {}
    for o in objs:
        users.setdefault(o.data.name, []).append(o)
    for o in objs:
        w = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = w
        if len(users[o.data.name]) > 1:
            continue
        at = w.translation.copy()
        o.data = o.data.copy()
        o.data.transform(Matrix.Translation(-at) @ w)
        o.matrix_world = Matrix.Translation(at)
        o.data.name = o.name
    for m in {m for o in objs for m in o.data.materials}:
        m.name = m.name.replace("|0|0", "").replace("|", "_")
    for o in bpy.context.view_layer.objects:
        o.select_set(o in objs)
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"MESH"}, apply_scale_options="FBX_SCALE_ALL", mesh_smooth_type="FACE",
                             use_mesh_modifiers=False, use_tspace=False, bake_anim=False, path_mode="RELATIVE")
    print(f"FBX {path} {os.path.getsize(path) / 1e6:.1f} MB, {len(objs)} objects, {len(users)} different meshes")


def manifest(main, reveal, path):
    """What an FBX cannot carry: all picture files, own light, transparency, shadow, collision, copies, lights, sky. Read it with any script."""
    import json
    first, rows = {}, []
    for o in main + reveal:
        maps, kind = o.get("maps") or "", o.get("kind")
        m = o.data.materials[0]
        row = dict(name=o.name, file="reveal" if o in reveal else "corner", position=[round(q, 3) for q in o.matrix_world.translation],
                   turn_z=round(math.degrees(o.matrix_world.to_euler().z), 2), triangles=kit.tris([o]))
        if o.data.name in first:
            row["copy_of"] = first[o.data.name]
        first.setdefault(o.data.name, o.name)
        for k in ("color", "normal", "roughness", "metalness", "emissive"):
            f = M.path_of(maps, k) if maps else None
            if k == "emissive" and not o.get("glow"):
                f = None
            row[k] = os.path.basename(f) if f else None
        glow = bool(o.get("glow"))
        row.update(emissive_strength=2 if glow else 0, emissive_tint=[255, 200, 110] if glow else None, transparency=0, material="SurfaceAppearance")
        n = o.name
        thin = kind in ("decal", "surface") or glow
        row["cast_shadow"] = not (kind == "decal" or glow or "Garden" in n or n.startswith("Sky") or "Glass" in n)
        row["collision"] = "Box" if n.startswith(("Stand", "Hall_Column", "Hall_Bench")) or (kind == "surface" and "Painting" not in n and "Plaster" not in n) else \
            "Hull" if n.startswith(("Hall_Plant", "Hall_Left", "Hall_Back_Stone")) and not thin else "Off"
        if "Glass" in n and "Lamp" not in n:
            row.update(material="Glass", transparency=.94, part_color="#CFE4E4")
        if "Powder" in n:
            row.update(color="smash_powder_color.png", alpha_mode="Transparency")
        if n == "Sky_Moon":
            row.update(color="moon_color.png", normal=None, roughness=None, metalness=None, emissive_strength=1.35, emissive="moon_color.png (its own light: SurfaceGui, Neon or emissive map; try in Studio)")
        if n == "Sky_MoonGlow":
            row.update(color="moon_glow.png", alpha_mode="Transparency", emissive_strength=1)
        rows.append(row)
    faces = {k: f"sky_{k}_color.png" for k in ("Ft", "Bk", "Lf", "Rt", "Up", "Dn")}
    miss = [r[k] for r in rows for k in ("color", "normal", "roughness", "metalness") if r[k] and not os.path.exists(f"{M.TEX}/{r[k]}")]
    miss += [f for f in faces.values() if not os.path.exists(f"{M.TEX}/{f}")]
    assert not miss, miss
    data = dict(textures="game/art/textures", scale="1 unit = 1 stud; positions are Blender X, Y, Z (Z up). Roblox: X = X, Y = Z, Z = -Y", not_checked="nothing of this was tried in Roblox Studio",
                secret="load the meshes of file 'reveal' on the clients only after the reveal", meshes=rows, lights=hall.PLAN,
                sky=dict(faces=faces, note="pictures seen from inside; Ft hangs behind the window (+Y here, -Z in Roblox). If Lf and Rt look changed, swap them", stars=0, celestial_bodies=False),
                beams=dict(texture="light_beam.png", count=13, transparency=.95, light_emission=1), dust=dict(texture="smash_dust.png", note="ParticleEmitter values: top of smash.py"),
                phone="below quality level 5 or on a touch device: switch off all lights with phone = false, shadows only for Lighting and SmashKey")
    with open(path, "w") as f:
        json.dump(data, f, indent=1)
    bad = [r["name"] for r in rows if r["file"] == "corner" and any(w in r["name"].lower() for w in ("fake", "smash", "whole", "real", "reveal"))]
    print(f"LIST {path}: {len(rows)} meshes, {sum('copy_of' in r for r in rows)} of them copies; names that give the secret away: {bad}")
    assert not bad


def verify(path, objs, more=(), path2=None):
    want2 = {o.name: np.concatenate(kit.bounds([o])) for o in more}
    want = {o.name: np.concatenate(kit.bounds([o])) for o in objs}
    kit.reset()
    _read_back(path, want)
    if more:
        kit.reset()
        _read_back(path2, want2)


def _read_back(path, want):
    bpy.ops.import_scene.fbx(filepath=path)
    o = list(bpy.data.objects)
    bpy.context.view_layer.update()
    lo, hi = kit.bounds(o)
    off = max(np.abs(np.concatenate(kit.bounds([q])) - want[q.name]).max() for q in o)
    lost = [i.filepath for i in bpy.data.images if not os.path.exists(bpy.path.abspath(i.filepath))]
    print(f"largest difference of any object's place or size: {off:.4f} studs, map files the FBX names but cannot find: {len(lost)}")
    print(f"READ BACK {len(o)} objects ({len(want)} written), {kit.tris(o)} triangles, types {sorted({q.type for q in o})}, size "
          f"{' x '.join(f'{a:.2f}' for a in hi - lo)}, scales {sorted({tuple(round(s, 4) for s in q.scale) for q in o})}, "
          f"names unique and unchanged: {set(q.name for q in o) == set(want)}")


if __name__ == "__main__":
    if os.environ.get("PYTHONHASHSEED") != "0":                   # some modules walk through sets: the same bricks at every start
        os.environ["PYTHONHASHSEED"] = "0"
        os.execv(sys.executable, [sys.executable, *sys.argv])
    arg = sys.argv[1:] or ["draft"]
    kit.reset()
    groups = build(game=arg[0] in ("export", "check"))
    if arg[0] == "draft":
        shoot([a for a in arg[1:] if a != "big"] or ["wide"], ((960, 540) if "big" in arg else (640, 360)), 24, "d_", players="arc" in arg)
    elif arg[0] == "check":
        test(groups)
        table(groups)
    elif arg[0] == "final":
        todo = arg[1:] or ["wide", "close"]
        f = {n: f"{kit.SCRATCH}/corner{'' if n == 'wide' else '_' + n}.png" for n in VIEWS}
        size = {"wide": (1920, 1080), "close": (1600, 900)}
        shoot(todo, {n: size.get(n, (1280, 720)) for n in todo}, 72, "", f, players="arc" in todo)
    elif arg[0] == "export":
        test(groups)
        objects = table(groups)
        pieces = groups["Smash_Pieces"]
        rest = [o for o in objects if o not in pieces]
        base = f"{kit.SCRATCH}/SmashTheFake_"
        manifest(rest, pieces, base + "Corner.json")
        export(rest, base + "Corner.fbx")
        export(pieces, base + "Reveal_SERVER_ONLY.fbx")
        verify(base + "Corner.fbx", rest, pieces, base + "Reveal_SERVER_ONLY.fbx")
