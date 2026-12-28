"""Checks the client on a PC: pip install lupa; python tests/test_client.py
The views come from the real Match.lua. The last parts run the whole client and the real Stage in a small
fake Roblox (ui_preview_roblox.lua). Look, touch, sound and the arm of a real character need Studio."""
import random as pyrandom
import re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from ui_preview_world import World, ME, ROOT, SCREENS, py, read

checks = 0

def same(got, want, what):
    global checks
    assert got == want, f"{what}: got {got!r}, want {want!r}"
    checks += 1

def yes(value, what):
    same(bool(value), True, what)

w = World()
L, lua = w.logic, w.lua
table = lua.table_from

def screen(view, **state):
    return py(L.screen(view, table(state)))

def words(value):
    """All texts in a screen or a tree of the fake Roblox."""
    if isinstance(value, dict):
        own = [value[k] for k in ("text", "Text", "word", "points") if isinstance(value.get(k), str) and value.get("Visible") is not False]
        return own + [t for k, v in value.items() if k not in ("Text", "text") and value.get("Visible") is not False for t in words(v)]
    return [t for v in value for t in words(v)] if isinstance(value, list) else []

def text(value):
    return " | ".join(words(value))

# Sizes and colours -----------------------------------------------------------------
for name, (W, H, *_) in SCREENS.items():
    for with_help in (False, True):
        area = L.pillWidth(W, H, with_help) * 40 + (44 * 44 if with_help else 0)
        yes(area <= 0.04 * W * H, f"{name}: always visible is at most 4 %")
    s = L.sizes(W, H)
    yes(s.panelWidth <= 560 and s.dockWidth <= W * 0.6, f"{name}: widths")
    yes(s.button >= 44 and s.bigButton >= 52, f"{name}: buttons")
    yes(min(s.text.values()) / 1.257 >= 12 or min(s.text.values()) / 1.219 >= 12, f"{name}: text")
    # with three buttons and one long one, the row still fits between the thumbs
    stop = len("Stop: keep 8 points") * (16 if s.phone else s.text.button) * 0.46 + 26
    yes(2 * s.button + (96 if s.phone else 150) + stop + 32 + (8 if s.phone else 24) <= s.dockWidth, f"{name}: the row of buttons fits")

def light(color):
    parts = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in (color.R, color.G, color.B)]
    return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]

def mix(front, back, clear):
    return type("C", (), {k: getattr(front, k) * (1 - clear) + getattr(back, k) * clear for k in "RGB"})

client = w.F.services.ReplicatedStorage.Client
color = w.F.require(client.Ui).color
white = type("C", (), dict(R=1, G=1, B=1))
panel = mix(color.panel, white, 0.1)  # the worst case: a white wall behind the panel
for name, front, back in [("text", color.text, panel), ("soft", color.soft, panel), ("hint", color.hint, panel), ("fake", color.fake, panel),
                          ("real", color.real, panel), ("main", color.mainText, color.main), ("second", color.text, color.second),
                          ("own row", color.text, mix(color.second, panel, 0.45)), ("own row, points", color.hint, mix(color.second, panel, 0.45)),
                          ("field", color.text, color.field), ("example", color.soft, color.field)]:
    a, b = sorted((light(front), light(back)))
    yes((b + 0.05) / (a + 0.05) >= 4.5, f"contrast of {name}: {(b + 0.05) / (a + 0.05):.1f}")

# Every phase and role, with real views ------------------------------------------------
seen = set()
REAL = "REALANSWER"

class Plain:
    """A match without the fake Roblox."""
    def __init__(self, n, seed):
        self.now, self.rng = 50.0, pyrandom.Random(seed)
        random = lambda c: self.rng.randint(1, int(c))
        self.ids = [11 + i if i < 2 else -1000000 - i for i in range(n)]
        questions = table([table(dict(id=f"q{i}", question=f"Question {i}?", answer=f"{REAL}{i}")) for i in range(1, 31)])
        self.m = w.M.new(table(dict(rules=w.rules, clock=lambda: self.now, random=random, players=table(self.ids), standOrder=w.layout.STAND_ORDER,
                                    nextQuestion=w.M.newQuestionPool(questions, random))))

    def view(self, who):
        view = w.M.viewFor(self.m, who)
        for entry in view.players.values():
            entry.name = f"P{abs(entry.id) % 1000}"
        return view

    def look(self):
        m = self.m
        for who in list(m.players.values()):
            view = self.view(who)
            chosen = L.chooseStand(view, None, 0) if m.phase == "reveal" else None
            s = screen(view, chosen=chosen, text="x")
            role = view.role or "any"
            seen.add((m.phase, role))
            yes(m.phase == "reveal" and not chosen or s.get("top"), f"{m.phase} {role} has a panel")
            same(s["chat"], False, f"{m.phase}: no chat over the panels")
            same(s["freeToMove"], m.phase == "end", f"{m.phase}: thumbstick")
            if m.phase in ("question", "think", "present", "reveal"):
                t = text(s) + text(py(L.pill(view, 5, None)))
                if role == "guesser":
                    yes("Real answer" not in t and "TRUTH" not in t and "truth" not in t, "no secret for the inspector")
                    if not any(e.presented for e in view.players.values()):
                        yes(REAL not in t, "no real answer for the inspector")
                labels = [set(item) for item in py(L.labels(view, False))]
                yes(all(item == {"id", "name"} for item in labels), "labels are all alike")
                for item in s["dock"]["buttons"] if s.get("dock") else []:
                    yes(item["action"] in ("previous", "smash", "next", "stop"), "buttons of the inspector")

for seed in range(60):
    g = Plain(4 + seed % 7, seed)
    m = g.m
    before = {}
    for _ in range(300):
        g.look()
        for who in list(m.players.values()):
            view = g.view(who)
            news = py(L.news(before.get(who), view))
            if who in before and before[who].round == view.round and view.smashed and before[who].smashed:
                same(len(news), len(list(view.smashed.values())) - len(list(before[who].smashed.values())), "each smash is new once")
            same(py(L.news(view, view)), [], "nothing is new twice")
            before[who] = view
        if m.phase == "end":
            break
        r = g.rng.random()
        if r < 0.02:
            w.M.leave(m, g.rng.choice(list(m.players.values())))
        elif m.phase == "think" and r < 0.85:
            who = g.rng.choice(list(m.round.tellers.values()))
            w.M.submitAnswer(m, who, m.question.answer if who == m.round.real else f"made up {abs(who)}")
        elif m.phase == "reveal" and r < 0.8:
            view = g.view(m.round.guesser)
            stand = L.chooseStand(view, g.rng.choice([None, 1, 3, 9]), g.rng.choice([-1, 0, 1]))
            if stand:
                yes(w.M.reveal(m, m.round.guesser, L.atStand(view, stand).id), "a chosen stand can be smashed")
        else:
            g.now = m.deadline + 0.01
            w.M.step(m)
    same(m.phase, "end", "the match ends")
for phase in ("question", "think", "present", "reveal", "score"):
    for role in ("guesser", "truth", "liar"):
        yes((phase, role) in seen, f"seen: {phase} {role}")
yes(("tie", "any") in seen and ("end", "any") in seen, "seen: tie and end")

# The words of each screen ------------------------------------------------------------
g = Plain(6, 1)
m = g.m
guesser, truth = m.round.guesser, m.round.real
liar = next(t for t in m.round.tellers.values() if t != truth)
at = lambda who, **state: screen(g.view(who), **state)
yes("You have the hammer!" in text(at(guesser)), "question, inspector")
same(at(truth), at(liar), "question: the same screen for truth and liar")
g.now = m.deadline; w.M.step(m)
same((at(truth)["top"]["focus"], at(liar)["top"]["focus"]), ("send", "input"), "gamepad: Send for the truth, the box for a fake")
yes("You tell the TRUTH." in text(at(truth)) and "Press Send. Act like it is a fake!" in text(at(truth)), "think, truth")
yes(f"Real answer: {m.question.answer}" in text(at(liar)) and "Make up a FAKE." in text(at(liar)), "think, liar")
yes("They write their stories. 0 of 5" in text(at(guesser)), "think, inspector")
t = text(at(liar, message="Use normal letters.", text="abc"))
yes("Use normal letters." in t and "Make up a FAKE." not in t, "the reason stands in the panel")
late = at(liar, timeUp=True, text="abc")
box = next(b for b in late["top"]["blocks"] if b["kind"] == "input")
yes("Time is up!" in text(late) and box["off"] and box["button"]["off"], "at 0 the box and Send are off")
w.M.submitAnswer(m, liar, "a big spoon")
yes("Ready! 1 of 5" in text(at(liar)), "think, sent")
yes("1 of 5" in text(at(guesser)), "the inspector sees how many are ready")
w.M.submitAnswer(m, liar, "again")
both = []
for who in (truth, liar):  # the same view for the inspector, whoever was first
    m.answers = table({who: "Same"})
    both.append((py(g.view(guesser)), at(guesser), py(L.labels(g.view(guesser), False))))
same(both[0], both[1], "the inspector cannot see who was first")
m.answers = table({liar: "A big spoon"})
w.M.submitAnswer(m, truth, m.question.answer)
g.now = m.deadline; w.M.step(m)
while m.phase == "present":
    who = m.presenter
    s = at(who)
    yes(("All read your story now." in text(s)) == bool(m.answers[who]) and "Tell" not in text(s) and s["top"]["side"]["action"] == "done", "present, own turn")
    other = text(at(guesser))
    yes(("“" in other) if m.answers[who] else ("has no story." in other), "present, others")
    same(at(guesser)["shot"], dict(kind="stand", stand=m.stands[who]), "camera at the one who speaks")
    yes("side" not in at(guesser)["top"], "no button for others")
    w.M.donePresenting(m, who)
s = at(guesser, chosen=3)
same([b["text"] for b in s["dock"]["buttons"]], ["<", "Smash", ">"], "no Stop before the first fake")
yes("picks a treasure..." in text(at(liar)) and "You made up a fake." in text(at(liar)), "reveal, liar")
yes("You tell the truth." in text(at(truth)), "reveal, truth")
w.M.reveal(m, guesser, liar)
s = at(guesser, chosen=L.chooseStand(g.view(guesser), m.stands[liar], 0))
yes(s["dock"]["buttons"][3]["apart"], "Stop stands apart")
m.swingUntil = 0
yes("Stop: keep 1 point" in text(s) and "Stop: keep 1 points" not in text(s), "one point")
stands = sorted(m.stands[i] for i in m.round.tellers.values() if i != liar)
v = g.view(guesser)
same([L.chooseStand(v, a, 1) for a in stands], stands[1:] + stands[:1], "next, round and round")
same([L.chooseStand(v, a, -1) for a in stands], stands[-1:] + stands[:-1], "previous")
same(L.chooseStand(v, None, 0), stands[0], "starts at the lowest")
yes(all(L.chooseStand(v, m.stands[liar], step) in stands for step in (-1, 0, 1)), "never one that is smashed")
w.M.stop(m, guesser)
s = at(liar)
rows = next(b for b in s["top"]["blocks"] if b["kind"] == "rows")["rows"]
same(sorted(r["mark"] for r in rows), ["fake"] * 4 + ["hammer", "real"], "score: who lied")
yes("stops." in text(s) and f"Real answer: {m.question.answer}" in text(s) and "Next: round 2" in text(s), "score")
same(py(L.labels(g.view(liar), True)), [], "phone: no names over the signs in the score")
for ending, want in dict(real_early="Oh no! That was real.", real_last="All fakes found!", guesser_left="The inspector left. No points.",
                         truth_left="A player left. We play this turn again.").items():
    v = g.view(liar); v.ending = ending
    yes(want in text(screen(v)), ending)

def end_view(winners, reason="finished", totals=(3, 3, 1)):
    return table(dict(phase="end", you=11, round=3, winners=table(winners), endReason=reason,
                      players=table([table(dict(id=i, name=n, total=t)) for i, n, t in zip((11, 12, 13), ("Ada", "Ben", "Cleo"), totals)])))
for winners, want in [((11,), "You win!"), ((12,), "Ben wins!"), ((11, 12), "Ada and Ben win!"), ((11, 12, 13), "Ada, Ben and Cleo win!"), ((), "The match is over.")]:
    yes(want in text(screen(end_view(list(winners)))), want)
yes("Some players went away. We need 4 to play." in text(screen(end_view([11], "not_enough_players"))), "too few players")
names = lambda v: [r["name"] for b in screen(v)["top"]["blocks"] if b["kind"] == "rows" for r in b["rows"]]
same(names(end_view([12])), ["1.  Ben", "2.  Ada", "3.  Cleo"], "the winner of the tie-break is first")
same(names(end_view([11, 12])), ["1.  Ada", "1.  Ben", "3.  Cleo"], "two winners")

lobby = lambda **f: table(dict(phase="lobby", waiting=2, needed=4, matchRunning=False) | f)
same(L.lobbyMessage(lobby(testPlayers=True)), "Test players join you.", "test players")
same([L.lobbyMessage(lobby(waiting=n)) for n in (1, 3, 4, 6)], ["We need 4 players."] * 2 + ["The match starts soon."] * 2, "enough players, countdown not there yet")
same(L.lobbyMessage(lobby(matchRunning=True)), "A match is on. You are next.", "match is on")
same(py(L.pill(lobby(), None, None))["word"], "Waiting 2 of 4", "waiting")
p = py(L.pill(lobby(), 8, None))
same((p["word"], p["clock"]), ("Start in", "8"), "countdown")
yes("How to play" in text(screen(lobby(), helpOpen=True)) and "helpButton" in screen(lobby()), "help")
yes("Are you there?" in text(screen(table(dict(phase="away")))) and "I am back" in text(screen(table(dict(phase="away")))), "away")

# Typing -----------------------------------------------------------------------------
same(L.limitText("a" * 90), "a" * 80, "80 letters")
same(L.limitText("é" * 90), "é" * 80, "80 letters that are not ASCII")
same(L.limitText("ok"), "ok", "short text stays")
known = set(re.findall(r'return nil, "([^"]+)"', read("src/shared/Match.lua"))) & {
    "not text", "too long", "only plain letters", "empty", "must have the real answer", "must be made up", "type again", "already answered"}
same(len(known), 8, "the reasons are still in Match.lua")
for reason in known | {"too fast"}:
    yes(L.reasonWords(reason), f"words for {reason}")
same([L.reasonWords("not now"), L.reasonWords("not a teller"), L.reasonWords("?")], [None] * 3, "no words")

# Nobody does anything, with the automatic answer of the client: silence says nothing about who is real.
silent = {True: 0, False: 0}
gone = 0
for seed in range(12):
    g = Plain(6, 500 + seed)
    typing = {i: table(dict(text="")) for i in g.ids}
    while g.m.phase not in ("end", "tie"):
        m = g.m
        w.M.step(m)
        if m.phase == "think":
            for who in g.ids:
                view = g.view(who)
                if view.role == "truth":
                    typing[who].text = view.realAnswer
                yes(not L.autoSend(view, typing[who], view.secondsLeft, g.now), "nothing was typed, nothing goes")
        elif m.phase == "reveal":
            for p in py(g.view(m.round.guesser))["players"]:
                if p["id"] != m.round.guesser:
                    silent[p["id"] == m.round.real] += "answer" not in p
            g.now = m.deadline
        elif m.phase != "think":
            g.now = m.deadline
        g.now += 0.5
    gone += sum(bool(w.M.isAway(g.m, i)) for i in g.ids)
same((silent[True], silent[False], gone), (72, 288, 72), "all are silent, the truth teller too, and all are away")

# The swing ----------------------------------------------------------------------------
step = lambda t, result: L.swingPose(t, result)
for i in range(0, 85):
    same(step(i / 100, "fake"), step(i / 100, "real"), "before the hit nothing tells the result")
yes(step(0.95, "fake") != step(0.95, "real"), "after the hit it does")
for result in ("fake", "real"):
    poses = [step(i / 100, result) for i in range(0, 251)]
    yes(max(abs(a - b) for p, q in zip(poses, poses[1:]) for a, b in zip(p, q)) < 25, "no jumps")
    same(poses[-1], poses[0], "back at rest")
print(f"screens: {checks} checks, all good")

# The whole client in a fake Roblox -------------------------------------------------------
def on_screen(world):
    return text(lua_tree(world))

def lua_tree(world):
    return [py(t) for t in world.F.guis().values()]

def fired(world):
    return [list(i.values()) for i in world.F.fired.values()]

def props(world):
    return sorted(c.Name for c in world.F.services.Workspace.LocalProps.children.values())

def good(world):
    same(list(world.F.warnings.values()), [], "no warnings")

w = World(count=6, seed=5)
same(fired(w), [["JoinLobby"]], "the client says that it is there")
same(w.F.localPlayer.CameraMinZoomDistance, 6, "no first person")
w.lobby(secondsLeft=9.6)
core = lambda: (w.F.core.Chat, w.F.core.PlayerList, w.F.core.Backpack, w.F.core.EmotesMenu)
same(core(), (False, False, True, True), "no chat over How to play, no player list over the help button")
yes("How to play" in on_screen(w) and "Start in | 10" in on_screen(w), "first lobby")
w.click("closeHelp")
yes("Test players join you." in on_screen(w), "message")
w.run(5)
yes("Test players join you." not in on_screen(w), "message closes")
same(core(), (True, False, True, True), "now there is room for the chat")
w.F.find("Help").Activated.Fire(w.F.find("Help").Activated)
yes("How to play" in on_screen(w) and w.F.core.Chat is False, "How to play again: no chat")
w.click("closeHelp"); w.run(5)
same(w.F.core.Chat, True, "chat")
# The camera of Roblox had come so close that the own character is hidden.
for part in w.me_character.GetDescendants(w.me_character).values():
    part.LocalTransparencyModifier = 1
yes(w.F.find("Help").Visible, "help button")
w.start()
same(core() + (w.F.services.GuiService.TouchControlsEnabled,), (False,) * 5, "Roblox parts are off")
same(w.F.services.Workspace.CurrentCamera.CameraType.Name, "Custom", "normal camera until the next frame")
w.run(1)
same(w.F.services.Workspace.CurrentCamera.CameraType.Name, "Scriptable", "fixed camera")
same({p.LocalTransparencyModifier for p in w.me_character.GetDescendants(w.me_character).values() if p.IsA(p, "BasePart")}, {0}, "the own character is there again")
same(props(w), sorted("Treasure_" + n for n in ("Ram", "King", "RingVase", "Egg", "StagVase")), "five whole treasures")
w.leave_question(); w.answers(); w.skip_presenting(); w.run(0.5)
same(w.phase, "reveal", "reveal")
fakes = [t for t in w.tellers if t != w.real]

def choose(world, who):
    for _ in range(6):
        button = world.F.find("smash")
        name = py(world.F.tree(world.F.find("Top")))
        if world.names[who] in words(name):
            return
        world.click("next")
    raise AssertionError("cannot choose")

yes("Pointer" in props(w), "arrow over the chosen treasure")
choose(w, fakes[0])
button = w.F.find("smash")
button.Activated.Fire(button.Activated)
button.Activated.Fire(button.Activated)
same(fired(w), [["Reveal", fakes[0]]], "one message for two presses")
w.wishes()
same(len(list(w.match.smashed.values())), 1, "server decided")
w.F.run(0.8)
yes("FAKE" not in on_screen(w) and "Smash!" in on_screen(w), "no result before the hit")
same(len([p for p in props(w) if p.startswith("Treasure")]), 5, "still whole")
w.F.run(0.12)
yes("FAKE! +1" in on_screen(w), "result after the hit")
yes("Pieces" in props(w) and "Sign" in props(w) and "Dust" in props(w), "burst")
same(len([p for p in props(w) if p.startswith("Treasure")]), 4, "broken")
w.run(2.5)
yes("FAKE! +1" not in on_screen(w) and "Stop: keep 1 point" in on_screen(w), "next choice")
w.run(4)
same([p for p in props(w) if p in ("Dust", "Flash")], [], "dust is gone")

# A second smash that comes in the middle of the swing of the first, and a player who leaves.
w.do("reveal", ME, fakes[1]); w.F.run(0.4)
w.do("reveal", ME, fakes[2]); w.F.run(0.2)
w.do("leave", fakes[3]); w.run(6)
same(props(w).count("Sign"), 3, "every smash was shown once")
yes(w.names[fakes[3]] not in on_screen(w), "a player who left cannot be chosen")
choose(w, w.real)
w.click("smash"); w.F.run(0.6)
yes("REAL" not in on_screen(w) and "Real answer" not in on_screen(w) and "Points" not in on_screen(w), "real: nothing before the hit")
w.run(3)
yes("All fakes found!" in on_screen(w) and "Real answer" in on_screen(w), "score")
same(core(), (False,) * 4, "no chat over the points")
good(w)

# Before the hit, fake and real look the same for everybody.
def plain(things):
    return sorted(str(sorted(thing.items())) for thing in things)  # Lua gives the keys in any order

def just_before(fake):
    world = World(count=6, seed=8)
    world.start(); world.leave_question(); world.answers(); world.skip_presenting(); world.run(0.5)
    target = world.tellers[0]
    world.match.round.real = world.tellers[1] if fake else target
    world.do("reveal", ME, target)
    world.F.run(0.83)
    scene = py(world.F.scene())
    return on_screen(world), props(world), scene["camera"], plain(scene["parts"]), plain(scene["lights"])
for what, one, other in zip(("words", "things", "camera", "parts", "lights"), just_before(True), just_before(False)):
    yes(one == other, f"0.83 s: the same {what} for fake and real")

# The hammer meets the treasure.
for who in range(5):
    world = World(count=6, seed=8)
    world.start(); world.leave_question(); world.answers(); world.skip_presenting(); world.run(0.5)
    target = world.tellers[who]
    stand = world.layout.stand(world.match.stands[target])
    world.do("reveal", ME, target)
    world.F.run(0.84, 0.01)
    world.F.solve()
    head = world.me_character.Hammer.Head.CFrame.Position
    flat = ((head.X - stand[1]) ** 2 + (head.Z - stand[2]) ** 2) ** 0.5
    yes(flat < 1.6 and 3 < head.Y < 7.5, f"head of the hammer at the treasure: {flat:.1f} beside, {head.Y:.1f} high")
    good(world)

# Typing with the real client.
w = World(count=6, seed=4)
w.start(first=False); w.until_role("liar"); w.leave_question(); w.run(1)
same(w.F.focus.Name, "Answer", "mouse and keyboard: the box is ready to type")
w.F.find("Answer").Text = w.match.question.answer
w.click("send"); w.run(0.2)
yes("That is the real one! Make up a fake." in on_screen(w) and w.F.focus is not None, "refused")
same(w.F.find("Answer").Text, w.match.question.answer, "the text stays")
w.answer(next(t for t in w.tellers if t != ME)); w.run(0.3)
same((w.F.find("Answer").Text, w.F.focus.Name), (w.match.question.answer, "Answer"), "a new view keeps text and focus")
w.F.find("Answer").Text = "A" * 100
same(len(w.F.find("Answer").Text), 80, "never more than 80")
yes("Make up a FAKE." in on_screen(w), "the reason goes away when typing")
w.F.find("Answer").Text = "An old lamp"
left = lambda: w.match.deadline - 2 - w.F.now
w.run(left() - 1.3)
yes(not w.match.answers[ME], "not sent yet")
w.run(0.5)
same(w.match.answers[ME], "An old lamp", "sent by itself about 1 second before the end")
yes("Ready!" in on_screen(w) and w.F.focus is None, "ready")
good(w)

w = World(count=6, seed=4)
w.start(first=False); w.until_role("truth"); w.leave_question()
same(w.F.find("Answer").Text, w.match.question.answer, "truth: the answer is filled in")
w.run(left() - 0.05)
same(w.match.answers[ME], None, "truth: a filled box does not go by itself")
yes("Time is up!" not in on_screen(w), "not yet")
w.run(0.3)
yes("Time is up!" in on_screen(w) and w.F.find("send").Active is False and w.F.find("Answer").TextEditable is False, "time is up")
w.run(2.5)
same((w.phase, w.match.answers[ME]), ("present", None), "an idle truth teller is silent, like an idle liar")
good(w)

w = World(count=6, seed=4)
w.start(first=False); w.until_role("truth"); w.leave_question()
w.click("send")
same(w.match.answers[ME], w.match.question.answer, "truth: one press")
w.answers(skip=(ME,))
while w.match.presenter != ME:
    w.do("donePresenting", w.match.presenter)
w.click("done")
yes(w.match.presenter != ME, "Done")
good(w)

# Still typing in the last second: everything goes at the end, not only the first letter.
w = World(count=6, seed=4)
w.start(first=False); w.until_role("liar"); w.leave_question()
w.run(left() - 0.9)
story = "Banana bread"
for i in range(1, len(story) + 1):
    box = w.F.find("Answer")
    if not box:
        break
    box.Text = story[:i]
    w.run(0.1)
yes(len(w.match.answers[ME]) >= 7 and story.startswith(w.match.answers[ME]), f"typed until the end: {w.match.answers[ME]}")
good(w)
# Two seconds of typing, a stop, and then nothing: goes by itself.
w = World(count=6, seed=4)
w.start(first=False); w.until_role("liar"); w.leave_question()
w.run(left() - 1.1); w.F.find("Answer").Text = "Cheese"; w.run(0.3)
yes(not w.match.answers[ME], "may still type")
w.run(0.3)
same(w.match.answers[ME], "Cheese", "0.4 s without a letter")

# Refused in the last second: not sent again and again.
w = World(count=6, seed=4)
w.start(first=False); w.until_role("liar"); w.leave_question()
w.F.find("Answer").Text = w.match.question.answer
sent = 0
while w.phase == "think" and left() > 0:
    w.run(0.1)
    sent += sum(f[0] == "SubmitAnswer" for f in w.last_fired)
same(sent, 1, "a refused text goes only once")
# No answer of the server: the button works again after 6 seconds.
w = World(count=6, seed=4)
w.start(first=False); w.until_role("liar"); w.leave_question()
w.F.find("Answer").Text = "a spoon"
w.F.find("send").Activated.Fire(w.F.find("send").Activated)
same(w.F.find("send").Text, "...", "waiting")
w.F.fired = w.lua.table()
w.F.run(6.3)
same(w.F.find("send").Text, "Send", "not for ever")

# Somebody who comes in the middle of a round sees the result without a swing.
w = World(count=6, seed=6)
w.start(); w.leave_question(); w.answers(); w.skip_presenting(); w.run(0.3)
fakes = [t for t in w.tellers if t != w.real]
late = World(count=6, seed=6)
for t in fakes[:2]:
    w.do("reveal", ME, t); w.run(3)
def copy(world, value):
    if isinstance(value, dict):
        return world.lua.table_from({k: copy(world, v) for k, v in value.items()})
    return world.lua.table_from([copy(world, v) for v in value]) if isinstance(value, list) else value
late.F.send("State", copy(late, py(w.view()))); late.F.run(0.2)
same((props(late).count("Sign"), "Smash" in on_screen(late)), (2, True), "late: signs, and the buttons at once")
good(late)

# Somebody leaves while the points or the final list are open: the list is made again, names stay known.
def to_score(world):
    world.start(); world.leave_question(); world.answers(); world.skip_presenting(); world.do("reveal", ME, world.real); world.run(4)
for count in (5, 9, 10):
    w = World(count=count, seed=9)
    to_score(w)
    same(w.phase, "score", "score")
    gone = w.ids[2]
    w.do("leave", gone); w.run(0.5)
    yes(w.names[gone] not in on_screen(w) and w.names[w.ids[3]] in on_screen(w), f"{count} players: gone from the points")
    good(w)
    w.match.queue = w.lua.table()
    for who in w.match.players.values():
        w.match.totals[who] = 9 if who == w.ids[1] else 1
    w.next_round(); w.run(0.5)
    yes(w.names[w.ids[1]] + " wins!" in on_screen(w), "final list")
    w.do("leave", w.ids[3]); w.run(0.5)
    yes(w.names[w.ids[3]] not in on_screen(w), f"{count} players: gone from the final list")
    w.do("leave", w.ids[1]); w.run(0.5)
    yes(w.names[w.ids[1]] + " wins!" in on_screen(w) and "A player" not in on_screen(w) and ".  " + w.names[w.ids[1]] not in on_screen(w), "the winner left: the name stays")
    good(w)

# The tie-break, with the real buttons.
from ui_preview import to_tie
w = World(count=6, seed=3)
to_tie(w, True)
same(len([p for p in props(w) if p.startswith("TieItem")]), 9 - sum(bool(v) for v in w.match.tie.revealed.values()), "the vases that are left")
wrong = next(i for i in range(1, 10) if i != w.match.tie.real and not w.match.tie.revealed[i])
w.click(f"pick{wrong}")
def picker_hits(world, actor, item):
    """Just after the hit: the hammer is in the hand of the picker, at the shelf."""
    world.F.run(0.85, 0.01); world.stage.step(); world.F.run(0.01); world.F.solve()
    root, place = actor.HumanoidRootPart.CFrame.Position, world.layout.tieSpot(item)
    yes(abs(root.X - place[1]) + abs(root.Z - place[2]) < 0.1, "the picker is before the vase")
    yes(actor.FindFirstChild(actor, "Hammer"), "the picker has the hammer")
picker_hits(w, w.me_character, wrong)
w.run(3)
yes(not w.me_character.FindFirstChild(w.me_character, "Hammer"), "then the next one has it")
yes(w.match.tie.revealed[wrong] and f"TieItem_{wrong}" not in props(w), "a fake vase breaks")
yes("picks..." in on_screen(w), "the other one picks")
real_vase = w.match.tie.real
w.do("pickTie", w.match.tie.tied[w.match.tie.turn], real_vase)
w.F.run(0.5)
yes("win" not in on_screen(w), "no winner before the hit")
winner = w.F.services.Workspace.Museum.Bots.FindFirstChild(w.F.services.Workspace.Museum.Bots, str(w.match.winners[1]))
picker_hits(w, winner, real_vase)
w.run(3)
yes("wins!" in on_screen(w) and "Sign" in props(w), "winner after it")
same(w.F.services.Workspace.CurrentCamera.CameraType.Name, "Custom", "free camera")
good(w)

# The hammer meets each of the nine vases, and before the hit nobody can see what is in it.
def pick_vase(item, fake):
    world = World(count=6, seed=3)
    to_tie(world, True)
    world.match.tie.revealed = world.lua.table_from([False] * 9)
    world.match.tie.real = item % 9 + 1 if fake else item
    world.do("pickTie", ME, item)
    world.F.run(0.84, 0.01)
    before = sorted(str(sorted(thing.items())) for thing in py(world.F.scene())["parts"])
    world.F.run(0.02, 0.01); world.F.solve()
    head, (x, y, z) = world.me_character.Hammer.Head.CFrame.Position, world.layout.tieItem(item)
    flat = ((head.X - x) ** 2 + (head.Z - z) ** 2) ** 0.5
    if fake:  # the real one already sends the hammer back
        yes(flat < 0.5 and 0.6 < head.Y - y < 1.3, f"vase {item}: hammer {flat:.2f} beside, {head.Y - y:.2f} above its foot")
    good(world)
    return before
for item in range(1, 10):
    yes(pick_vase(item, True) == pick_vase(item, False), f"vase {item}: the same picture for fake and real")

w.lobby()
same(props(w), [], "the hall is empty again")
w.F.send("State", w.lua.table_from(dict(phase="away")))
w.F.find("join").Activated.Fire(w.F.find("join").Activated)
same(fired(w)[-1], ["JoinLobby"], "I am back")
good(w)

# Whole matches, played only with the real buttons of this client.
for seed in range(4):
    w = World(count=6, seed=20 + seed)
    w.start()
    for _ in range(900):
        if w.phase == "end":
            break
        w.run(0.5)
        if w.phase == "think":
            w.answers(skip=(ME,))
            if w.phase == "think" and ME in w.tellers and not w.match.answers[ME] and w.view().role == "liar":
                w.F.find("Answer").Text = "made up by me"
            elif w.phase == "think" and w.F.find("send") and w.view().role == "truth":
                w.click("send")
        elif w.phase == "present":
            if w.match.presenter == ME:
                w.click("done")
            else:
                w.do("donePresenting", w.match.presenter)
        elif w.phase == "reveal":
            if w.guesser == ME and w.F.find("smash"):
                w.click(w.rng.choice(["smash", "next", "previous", "smash", "stop" if w.F.find("stop") else "smash"]) if w.F.find("next").Active is not False else "smash")
            elif w.guesser != ME:
                w.do("reveal", w.guesser, w.rng.choice([t for t in w.tellers if not w.match.round.revealed[t]]))
                w.run(3)
        elif w.phase == "tie":
            if w.match.tie.tied[w.match.tie.turn] == ME and w.F.find("Pad"):
                w.click(f"pick{next(i for i in range(1, 10) if not w.match.tie.revealed[i])}")
            else:
                w.run(3)
    same(w.phase, "end", "a whole match")
    w.run(4)
    yes("Next match soon." in on_screen(w), "final list")
    good(w)

# No secrets in what every device gets --------------------------------------------------------
code = "\n".join(p.read_text(encoding="utf-8") for folder in ("src/client", "src/shared") for p in sorted((ROOT / folder).glob("*.lua")))
strings = {s.lower() for s in re.findall(r'"([^"\n]{4,})"', code)}
for item in w.questions.values():
    yes(item.question not in code and item.answer.lower() not in strings, f"{item.id} is not in the client")
yes("rbxassetid" not in code and "http" not in code, "no asset ids")
same(set(re.findall(r"rbxasset://[\w/.]+", code)), {"rbxasset://sounds/impact_explosion_03.mp3", "rbxasset://sounds/action_jump_land.mp3", "rbxasset://sounds/volume_slider.ogg"}, "sounds")
print(f"with the fake Roblox: {checks} checks, all good")
