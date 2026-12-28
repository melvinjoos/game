"""Checks the hall, the stands, the hammer and the test figures on a PC: python tests/test_server_museum.py
Shapes and places only. How it looks can only be seen in Roblox Studio."""
import math
from server_world import Server, xyz

s = Server()
Stage, Stand, L = s.module("Stage"), s.module("ServerStandIns"), s.module("Layout")
Stage.start()
museum = s.fake.workspace.Museum
checks = 0

def check(ok, what):
    global checks
    assert ok, what
    checks += 1

def parts(root):
    return [o for o in root.GetDescendants(root).values() if o.ClassName == "Part"]

def box(p):
    """Smallest and largest corner in the world, for any turn. A ball gets its box."""
    r, size = list(p.CFrame.r.values()), xyz(p.Size)
    half = [sum(abs(r[a * 3 + b]) * size[b] / 2 for b in range(3)) for a in range(3)]
    return [c - h for c, h in zip(xyz(p.Position), half)], [c + h for c, h in zip(xyz(p.Position), half)]

def flat(p):
    return all(min(abs(x), abs(abs(x) - 1)) < 1e-6 for x in p.CFrame.r.values()) and p.Shape != "PartType.Ball"

# What is there ----------------------------------------------------------------------
check({c.Name for c in museum.GetChildren(museum).values()} == {"Hall", "Stands", "Bots"}, "folders")
stands = list(museum.Stands.GetChildren(museum.Stands).values())
check([c.Name for c in stands] == [f"Stand_{i}" for i in range(1, 6)], "5 stands")
hall = museum.Hall
everything = parts(museum)
check(len(everything) < 600, f"{len(everything)} parts")
check(all(p.Anchored for p in everything), "all anchored")
for o in museum.GetDescendants(museum).values():
    check(not any(w in o.Name.lower() for w in ("real", "fake", "truth", "liar", "treasure")), f"name {o.Name}")

# Stands: 3 high, about 3 x 3, exactly alike, on their places, front to the inspector ---------
def shape(model):
    pivot = model.GetPivot(model)
    return [(p.Name, *[round(v, 4) for v in xyz(p.Size)], *[round(v, 4) for v in xyz(pivot.ToObjectSpace(pivot, p.CFrame).Position)],
             *[round(v, 3) for v in p.Color.values()], p.Material) for p in parts(model)]
for i, m in enumerate(stands, 1):
    check(shape(m) == shape(stands[0]), "stands are alike")
    x, z = L.stand(i).values()
    at = m.GetPivot(m)
    check(math.dist(xyz(at.Position), (x, 0, z)) < 1e-6, f"stand {i} place")
    look, to = xyz(at.LookVector), (0 - x, 10 - z)
    check(look[0] * to[0] + look[2] * to[1] > 0.999 * math.hypot(*to), "front to the inspector")
flat_stand = parts(Stand.stand(1))
low, high = [min(box(p)[0][a] for p in flat_stand) for a in range(3)], [max(box(p)[1][a] for p in flat_stand) for a in range(3)]
check(abs(low[1]) < 1e-6 and abs(high[1] - L.STAND_TOP) < 1e-6, f"stand height {low[1]} to {high[1]}")
check(max(-low[0], high[0], -low[2], high[2]) <= 1.7, "stand width")

# The hall keeps the free places free, and the cameras see through -----------------------------
solid = [(p, *box(p)) for p in parts(hall) if p.Transparency < 0.5]
def blocked(point, room=0.0):
    return [p.Name for p, a, b in solid if all(a[k] - room < point[k] < b[k] + room for k in range(3))]
def line_blocked(a, b):
    n = 60
    return [x for i in range(n + 1) for x in blocked([a[k] + (b[k] - a[k]) * i / n for k in range(3)])]
for i in range(1, 10):
    for x, z in (L.seat(i).values(), L.stand(i).values(), L.smashSpot(i).values()):
        for dx, dz in ((0, 0), (1.9, 1.9), (-1.9, 1.9), (1.9, -1.9), (-1.9, -1.9)):
            for y in (0.5, 3, 5.4):
                check(not blocked((x + dx, y, z + dz)), f"place {i}: {blocked((x + dx, y, z + dz))}")
    for shot in (L.standShot, L.smashShot):
        cam, look = (list(v.values()) for v in shot(i))
        check(not blocked(cam, 0.3) and not line_blocked(cam, look), f"camera {i} {line_blocked(cam, look)}")
for shot in (L.overviewShot, L.tieShot):
    cam, look = (list(v.values()) for v in shot())
    check(not blocked(cam, 0.3) and not line_blocked(cam, look), "camera")
for i in range(1, 6):
    x, z = L.stand(i).values()
    check(not line_blocked((0, 9, 20.5), (x, 5, z)), f"overview sees stand {i}")
for item in range(1, 10):
    check(not blocked(L.tieItem(item), 0.5), "tie shelf")
    (x, z), (vx, _, vz) = L.tieSpot(item).values(), L.tieItem(item)
    check(not blocked((x, 3, z), 1.5) and (abs(x) > 5.6 or z > 4), f"free place for the picker of vase {item}")
    for n in range(1, 10):  # nobody stands in the picker, and no stand
        check(min(math.dist((x, z), tuple(p(n).values())) for p in (L.seat, L.stand)) > 2.9, f"vase {item}, stand {n}")
for x in range(-16, 17):  # you stand on the floor, you cannot fall or walk out, and no light comes in
    for z in range(-11, 22):
        check(blocked((x, -0.3, z)), f"floor at {x} {z}")
        check(blocked((x, 18.5, z)), f"ceiling at {x} {z}")
check(blocked((-17.4, -0.1, 13)), "no gap under the door")
for y in (1, 4, 7, 9, 13, 17):
    for u in [k * .37 - 11.9 for k in range(92)]:
        check(line_blocked((-16, y, u), (-20, y, u)) and line_blocked((16, y, u), (20, y, u)), f"side wall {y} {u}")
    for u in [k * .37 - 16.9 for k in range(92)]:
        check(line_blocked((u, y, 21), (u, y, 25)), f"front wall {y} {u}")
        if not (3 < u < 12.2 and 3 < y < 15.6):
            check(line_blocked((u, y, -11), (u, y, -15)), f"back wall {y} {u}")
check(max(b[1] for p, a, b in solid if p.Name in ("Inlay", "Slab", "Edge")) < 0.08, "flat floor")

# The moon hangs in the window, seen from the overview and from the inspector
moon = hall.Moon
for eye in ((0, 9, 20.5), (0, 4.5, 10)):
    m, r = xyz(moon.Position), moon.Size.X / 2
    t = (-12 - eye[2]) / (m[2] - eye[2])
    x, y = (eye[k] + (m[k] - eye[k]) * t for k in (0, 1))
    check(3.5 < x < 11.5 and 3.5 + r * t * .8 < y < 15 - r * t * .8, f"moon at {x:.1f}, {y:.1f}, radius {r * t:.1f}")

# Flicker: two sides that look the same way in one plane -----------------------------------------
def flicker(items):
    found = []
    boxes = [(p.Name, *box(p), p.Shape) for p in items if flat(p)]
    for i, (n1, a1, b1, s1) in enumerate(boxes):
        for n2, a2, b2, s2 in boxes[:i]:
            for axis in range(3):
                u, v = [k for k in range(3) if k != axis]
                if min(b1[u], b2[u]) - max(a1[u], a2[u]) > .01 and min(b1[v], b2[v]) - max(a1[v], a2[v]) > .01:
                    for side1, side2 in ((a1, a2), (b1, b2)):
                        if abs(side1[axis] - side2[axis]) < .004:
                            found.append((n1, n2, "xyz"[axis], round(side1[axis], 3)))
    return found
def visible(found):  # outside of the hall nobody sees it
    limits = {"x": (-18.4, 18.4), "y": (-.3, 18.0), "z": (-13.4, 23.4)}
    return [f for f in found if limits[f[2]][0] < f[3] < limits[f[2]][1]]
bad = visible(flicker([p for p in parts(hall) if not p.Parent.Name.startswith("StandLamp")]))
check(not bad, f"flicker in the hall: {len(bad)} {sorted(set(bad))[:12]}")
for name, model in (("stand", Stand.stand(1)), ("hammer", Stand.hammer()), ("figure", Stand.figure(1))):
    bad = [f for f in flicker([p for p in parts(model) if p.Transparency < 1]) if not (f[2] == "y" and f[3] == 0)]
    check(not bad, f"flicker in {name}: {bad[:6]}")

# Lights ----------------------------------------------------------------------------------
def lights():
    return [o for o in museum.GetDescendants(museum).values() if o.IsA(o, "Light") and o.Enabled]
def show(stand_numbers):
    ids = [100 + n for n in stand_numbers]
    Stage.show(s.lua.table_from(dict(phase="question", players=s.lua.table_from([1] + ids), guesser=1,
                                     stands=s.lua.table_from({100 + n: n for n in stand_numbers}))))
def lit():
    return sorted(int(o.Parent.Parent.Name[-1]) for o in lights() if o.ClassName == "SpotLight")
for order in ([3, 2, 4], [3, 2, 4, 1, 5], [3, 2, 4, 1, 5, 6, 7, 8, 9], [3, 2, 4, 1, 5, 6]):
    show(order)
    check(lit() == sorted(order), f"a spot on each stand in use {lit()}")
    check(len(lights()) <= 10 and all(o.Range <= 60 for o in lights()), f"{len(lights())} lights")
    names = sorted(m.Name for m in museum.Stands.GetChildren(museum.Stands).values())
    check(names == [f"Stand_{i}" for i in range(1, max(5, len(order)) + 1)], f"stands {names}")
spots = [o for o in lights() if o.ClassName == "SpotLight"]
check(len({(o.Brightness, o.Range, o.Angle, *[round(v, 3) for v in o.Color.values()]) for o in spots}) == 1, "all spots alike")
for o in spots:  # the light reaches the treasure and shines on it
    number = int(o.Parent.Parent.Name[-1])
    x, z = L.stand(number).values()
    frame, to = o.Parent.CFrame, [a - b for a, b in zip((x, 5, z), xyz(o.Parent.Position))]
    far = math.hypot(*to)
    angle = math.degrees(math.acos(sum(a * b for a, b in zip(xyz(frame.LookVector), to)) / far))
    check(far < o.Range and angle < o.Angle / 4, f"spot {number}: {angle:.0f} degrees off")
Stage.finish()
check(len(museum.Stands.GetChildren(museum.Stands)) == 5 and len(lights()) <= 10, "5 stands again")

# Hammer ---------------------------------------------------------------------------------
hammer = Stand.hammer()
pieces = parts(hammer)
low, high = min(box(p)[0][1] for p in pieces), max(box(p)[1][1] for p in pieces)
check(abs(high - low - 5.5) < 0.06, f"hammer {high - low}")
check(all(p.Massless and not p.CanCollide and not p.Anchored and not p.CanTouch for p in pieces), "light and loose")
check(hammer.PrimaryPart.Name == "Handle" and len([o for o in hammer.GetDescendants(hammer).values() if o.ClassName == "Weld"]) == len(pieces) - 1, "welded")

# Test figure --------------------------------------------------------------------------------
figure = Stand.figure(2)
pieces = [p for p in parts(figure) if p.Transparency < 1]
check(abs(min(box(p)[0][1] for p in pieces)) < 1e-6 and abs(max(box(p)[1][1] for p in pieces) - 5.5) < 1e-6, "5.5 high, feet at 0")
check([p.Name for p in parts(figure) if p.Anchored] == ["HumanoidRootPart"], "only the root is anchored")
shoulder = figure.Torso["Right Shoulder"]
check(shoulder.ClassName == "Motor6D" and shoulder.Part1.Name == "Right Arm", "arm joint")
check(xyz(figure["Right Arm"].Position)[0] > 1 and xyz(figure["Left Arm"].Position)[0] < -1, "right arm on the right")
check(xyz(figure.Visor.Position)[2] < xyz(figure.Head.Position)[2], "looks to the front")
check(not any(o.ClassName == "Humanoid" for o in figure.GetDescendants(figure).values()), "no Humanoid")
print(f"museum: {checks} checks, all good; {len(everything)} parts")
