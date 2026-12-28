"""Pictures of the screens without Studio: python tests/ui_preview.py OUT_FOLDER TOOLS_FOLDER [scene ...]
TOOLS_FOLDER needs node_modules with three, @fontsource/merriweather and @fontsource/montserrat.
The screens come from the real client code. Chromium lays them out, so sizes are close, not exact.
Light and materials of Roblox are only imitated."""
import json, math, os, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from ui_preview_world import World, SCREENS, py


def lobby_help(w):
    w.lobby(secondsLeft=8.4)

def lobby(w):
    w.lobby(secondsLeft=7.4); w.click("closeHelp")

def lobby_chat(w):
    lobby(w); w.run(4.5)

def question(w):
    w.start(); w.run(1)

def think(w, role):
    w.start(first=False); w.until_role(role); w.leave_question(); w.run(1)

def truth(w):
    think(w, "truth")

def liar(w):
    think(w, "liar")

def liar_refused(w):
    think(w, "liar")
    w.answer(next(t for t in w.tellers if t != 11))
    w.F.find("Answer").Text = w.match.question.answer
    w.click("send"); w.run(1)

def time_up(w):
    think(w, "truth"); w.run(w.match.deadline - 2 - w.F.now + 0.2)

def ready(w):
    think(w, "liar")
    w.F.find("Answer").Text = "A very old spoon"
    w.click("send"); w.run(0.5)

def inspector_waits(w):
    w.start(); w.leave_question(); w.answer(w.tellers[0]); w.answer(w.tellers[2]); w.run(1)

def present(w):
    inspector_waits(w)
    for t in w.tellers:
        w.answer(t)
    w.run(1)

def present_me(w):
    think(w, "liar"); w.F.find("Answer").Text = "They used it to keep the soup warm in winter"; w.click("send")
    w.answers(skip=(11,))
    while w.match.presenter != 11:
        w.do("donePresenting", w.match.presenter)
    w.run(1)

def choose(w):
    present(w); w.skip_presenting(); w.run(1)

def smash_high(w, fake=True):
    choose(w); w.click("next")
    want = next(e for e in w.view().players.values() if e.id != 11 and (e.id != w.real) == fake)
    while w.F.find("smash") and py(w.logic.atStand(w.view(), want.stand))["name"] not in str(py(w.F.tree(w.F.find("Top")))):
        w.click("next")
    w.click("smash"); w.F.run(0.55)

def smash_fake(w):
    smash_high(w); w.F.run(0.55)

def smash_real(w):
    smash_high(w, False); w.F.run(0.55)

def choose_after(w):
    smash_fake(w); w.run(2.5)

def watch(w):
    think(w, "truth"); w.answers(); w.skip_presenting(); w.run(1)

def score(w):
    choose(w)
    fakes = [t for t in w.tellers if t != w.real]
    w.do("reveal", 11, fakes[0]); w.run(3); w.do("reveal", 11, fakes[1]); w.run(3); w.click("stop"); w.run(1)

def score_10(w):
    score(w)

def to_tie(w, mine):
    w.start(); w.match.queue = w.lua.table()
    w.leave_question(); w.answers(); w.skip_presenting(); w.do("reveal", 11, w.real); w.run(3)
    for who in w.match.players.values():
        w.match.totals[who] = 5 if who in (11, -1000002) else 2
    w.next_round()
    assert w.phase == "tie"
    if (w.match.tie.tied[w.match.tie.turn] == 11) != mine:
        w.do("pickTie", w.match.tie.tied[w.match.tie.turn], next(i for i in range(2, 10) if i != w.match.tie.real))
    w.run(4)

def tie(w):
    to_tie(w, True)

def tie_watch(w):
    to_tie(w, False)

def pick(w, item):
    to_tie(w, True)
    w.match.tie.real = item % 9 + 1
    w.click(f"pick{item}") if w.F.find(f"pick{item}").Active is not False else w.do("pickTie", 11, item)
    w.F.run(0.87)

def end(w):
    to_tie(w, True); w.do("pickTie", 11, w.match.tie.real); w.run(3)

def end_few(w):
    choose(w)
    for who in w.tellers[:3]:
        w.do("leave", who)
    w.run(1)

def truth_long(w):
    longest(w); truth(w)

def liar_long(w):
    longest(w); liar(w)

def refused_long(w):
    longest(w); think(w, "liar"); w.F.find("Answer").Text = LONG[:30] + ' ' + w.match.question.answer; w.click("send"); w.run(1)

def present_long(w):
    longest(w); think(w, "liar"); w.F.find("Answer").Text = LONG; w.click("send"); w.answers(skip=(11,))
    while w.match.presenter != 11:
        w.do("donePresenting", w.match.presenter)
    w.run(1)

def choose_long(w):
    longest(w)
    choose(w)
    for t in w.tellers:
        w.match.answers[t] = LONG
    w.match.version += 1
    w.push(); w.run(1)

LONG = "Wide mountain warriors who always warm their wonderful woolly mammoths with milk"
def longest(w):
    """The longest question with the longest real answer. Made-up answers have 80 letters."""
    assert len(LONG) == 80
    question = max(w.questions.values(), key=lambda q: len(q.question))
    answer = max((q.answer for q in w.questions.values()), key=len)
    w.questions = w.lua.table_from([w.lua.table_from(dict(id=question.id, question=question.question, answer=answer))])
    w.bot_answers[question.id] = [LONG[:70] + str(i) for i in range(4)]

def away(w):
    w.F.send("State", w.lua.table_from(dict(phase="away")))


SCENES = dict(lobby_help=lobby_help, lobby=lobby, lobby_chat=lobby_chat, question=question, truth=truth, liar=liar, liar_refused=liar_refused, ready=ready,
              inspector_waits=inspector_waits, present=present, present_me=present_me, choose=choose, smash_high=smash_high,
              smash_fake=smash_fake, smash_real=smash_real, choose_after=choose_after, watch=watch, score=score, score_10=score_10,
              truth_long=truth_long, liar_long=liar_long, refused_long=refused_long, present_long=present_long, choose_long=choose_long,
              tie=tie, tie_watch=tie_watch, end=end, away=away, time_up=time_up, end_few=end_few)
PICKS = {f"pick_{i}": lambda w, i=i: pick(w, i) for i in range(1, 10)}  # the moment of the hit
SCENES |= PICKS


def make(scene, size, heights):
    world = World(count=10 if scene.endswith("_10") else 6, size=size)
    world.F.abs.Top = world.lua.table_from([100, heights.get(f"{scene}@{size}", 120)])
    SCENES[scene](world)
    assert not list(world.F.warnings.values()), list(world.F.warnings.values())
    if scene not in ("smash_high", "smash_fake", "smash_real", *PICKS):  # there the exact moment counts
        world.F.run(1.2)
    return dict(name=scene, size=SCREENS[size], chat=world.F.core.Chat, guis=world.F.guis(), scene=world.F.scene(), points=points(world))


def points(world):
    """Things that no panel may cover: { name: [x, y, z] }"""
    props = world.F.services.Workspace.LocalProps
    pointer, layout = props.FindFirstChild(props, "Pointer"), world.layout
    if props.FindFirstChild(props, "TieShelf"):
        return {f"vase {i}": [layout.tieItem(i)[0] - 0.55, layout.tieItem(i)[1] + 0.7, layout.tieItem(i)[2]] for i in range(1, 10)}
    if not pointer:
        return {}
    at = pointer.GetPivot(pointer).Position
    stand = min(range(1, 6), key=lambda n: abs(layout.stand(n)[1] - at.X) + abs(layout.stand(n)[2] - at.Z))
    (x, z), (sx, sz) = list(layout.stand(stand).values()), list(layout.seat(stand).values())
    return {"treasure top": [x, 6.1, z], "treasure foot": [x, 3.2, z], "head": [sx, 5.6, sz], "body": [sx, 3, sz]}


def check_picture(jobs, measured):
    """The person who speaks, the treasure and the vases are in the picture and not under a panel."""
    count, problems = 0, []
    for job in jobs:
        if job["name"] in ("end", "end_few", "smash_high"):
            continue
        W, H = job["size"][:2]
        eye, look, tan = job["scene"]["camera"]["eye"], job["scene"]["camera"]["look"], math.tan(math.radians(job["scene"]["camera"]["fov"] / 2))
        flat = math.hypot(look[0], look[2])
        right = [-look[2] / flat, 0, look[0] / flat]
        up = [right[1] * look[2] - right[2] * look[1], right[2] * look[0] - right[0] * look[2], right[0] * look[1] - right[1] * look[0]]
        for name, point in job["points"].items():
            d = [a - b for a, b in zip(point, eye)]
            far, x, y = (sum(a * b for a, b in zip(d, v)) for v in (look, right, up))
            x, y = W / 2 + x / far / tan * H / 2, H / 2 - y / far / tan * H / 2
            count += 1
            if not (0 <= x <= W and 0 <= y <= H):
                problems.append(f"{job['key']} {name} is out of the picture: {x:.0f}, {y:.0f}")
            for r in measured[job["key"]]:
                if r["name"] in ("Top", "Dock", "Pad", "Hit") and r["x"] < x < r["x"] + r["w"] and r["y"] < y < r["y"] + r["h"]:
                    problems.append(f"{job['key']} {name} is under {r['name']}")
    assert not problems, "\n" + "\n".join(problems)
    return count


def lua_json(value):
    from lupa import lua_type
    if lua_type(value) != "table":
        return value
    keys = list(value.keys())
    if not keys:
        return []
    if all(isinstance(k, int) for k in keys):
        return [lua_json(value[i]) for i in range(1, len(keys) + 1)]
    return {k: lua_json(v) for k, v in value.items()}


def shoot(out, tools, jobs, pictures):
    """Returns the measured places of everything: { "scene@size": [ {name, class, x, y, w, h, ...} ] }"""
    out.mkdir(parents=True, exist_ok=True)
    data, result = out / "_jobs.json", out / "_measured.json"
    data.write_text(json.dumps(jobs))
    subprocess.run(["node", str(Path(__file__).parent / "ui_preview_shoot.cjs"), str(data), str(result), str(out), str(tools), "1" if pictures else "0"],
                   check=True, timeout=600)
    return json.loads(result.read_text())


def jobs_for(scenes, sizes, heights):
    return [{k: v if k in ("name", "size", "points", "chat") else lua_json(v) for k, v in make(s, z, heights).items()} | {"key": f"{s}@{z}"} for s in scenes for z in sizes]


def heights_of(measured):
    return {key: next((r["h"] for r in rects if r["name"] == "Top"), 0) for key, rects in measured.items()}


def check(jobs, measured):
    """Sizes and places in numbers. Returns the number of checks; fails with a clear text."""
    count, problems = 0, []

    def must(ok, *what):
        nonlocal count
        count += 1
        if not ok:
            problems.append(" ".join(str(x) for x in what))

    for job in jobs:
        key, (W, H, *_), rects = job["key"], job["size"], measured[job["key"]]
        one = {r["name"]: r for r in rects}
        hud = [r for r in rects if r["gui"].startswith("Hud") and r["name"] in ("Pill", "Help")]
        share = sum(r["w"] * r["h"] for r in hud) / (W * H)
        must(share <= 0.04, key, "always visible", round(share * 100, 2), "%")
        panels = [one[n] for n in ("Top", "Dock", "Pad", "Hit") if n in one]
        area = sum(r["w"] * r["h"] for r in panels) / (W * H)
        must(area <= 0.35, key, "panels cover", round(area * 100, 1), "%")
        for r in panels + hud:
            must(r["w"] <= 561, key, r["name"], "wide", r["w"])
            must(r["x"] >= 0 and r["y"] >= 0 and r["x"] + r["w"] <= W and r["y"] + r["h"] <= H, key, r["name"], "out of the screen", r)
        flat = panels + hud
        for i, a in enumerate(flat):
            for b in flat[i + 1:]:
                gap = max(b["x"] - a["x"] - a["w"], a["x"] - b["x"] - b["w"], b["y"] - a["y"] - a["h"], a["y"] - b["y"] - b["h"])
                must(gap >= 4, key, a["name"], "and", b["name"], "gap", round(gap, 1))
        # the corners for the thumbs, when players can walk
        if job["name"] in ("lobby", "lobby_help", "away", "end", "end_few"):
            for r in flat:
                must(r["y"] + r["h"] <= H * 0.55 or (r["x"] >= W * 0.2 and r["x"] + r["w"] <= W * 0.8), key, r["name"], "in the way of the thumbs")
        for r in panels:
            if r["name"] in ("Dock", "Pad"):
                must(r["x"] >= W * 0.2 - 1 and r["x"] + r["w"] <= W * 0.8 + 1, key, r["name"], "in a corner")
        buttons = [r for r in rects if r["class"] in ("TextButton", "TextBox")]
        for i, r in enumerate(buttons):
            must(r["w"] >= 44 and r["h"] >= 44, key, r["name"], "small button", r["w"], r["h"])
            for b in buttons[i + 1:]:
                gap = max(b["x"] - r["x"] - r["w"], r["x"] - b["x"] - b["w"], b["y"] - r["y"] - r["h"], r["y"] - b["y"] - b["h"])
                must(gap >= 7.99, key, r["name"], b["name"], "gap", round(gap, 1))
        for r in rects:
            if r.get("text"):
                must(r["size"] >= 12, key, "small text", r["text"], round(r["size"], 1))
                if not r["text"].startswith("SuperLong"):
                    must(r["tw"] <= r["w"] + 1 and r["th"] <= r["h"] + 1, key, "text does not fit:", r["text"], round(r["tw"]), round(r["w"]), round(r["th"]), round(r["h"]))
        if "Chat window" in one:  # Roblox draws it itself, so it must not come over our things
            c = one["Chat window"]
            for r in flat:
                must(r["y"] + r["h"] <= c["y"] or r["x"] >= c["x"] + c["w"], key, "the chat lies over", r["name"])
        if "points" in one and "Pill" in one:
            must(one["points"]["x"] + one["points"]["w"] <= one["Pill"]["x"] + one["Pill"]["w"] - 8, key, "pill too full")
    assert not problems, "\n" + "\n".join(problems)
    return count


if __name__ == "__main__":
    out, tools = Path(sys.argv[1]), Path(sys.argv[2])
    only_check = "--check" in sys.argv
    sizes = os.environ.get("SIZES", ",".join(SCREENS)).split(",")
    scenes = [a for a in sys.argv[3:] if a != "--check"] or list(SCENES)
    jobs = jobs_for(scenes, sizes, {})
    measured = shoot(out, tools, jobs, False)
    print(f"sizes on the screen: {check(jobs, measured)} checks, all good")
    jobs = jobs_for(scenes, sizes, heights_of(measured))
    print(f"people and treasures: {check_picture(jobs, measured)} checks, all good")
    if not only_check:
        shoot(out, tools, jobs, True)
        print(f"{len(jobs)} pictures in {out}")
