"""One real player with 5 test players, whole matches on a PC: python tests/test_server_solo.py
Faster in two processes: test_server_solo.py solo 4 and test_server_solo.py other.
Runs the real server files against the small fake Roblox. It does not replace a test in Studio."""
import json
import math
import sys
from server_world import Server, is_same, xyz

checks = 0
ME = 12345

def check(ok, what):
    global checks
    assert ok, what
    checks += 1

def near(a, b, far=0.11):
    return math.dist(a, b) <= far

class Solo:
    """Follows one match and checks the museum after every step."""
    def __init__(self, seed, kind="R15"):
        self.s = Server()
        self.s.lua.execute(f"math.randomseed({seed})")
        self.s.start()
        self.L = self.s.module("Layout")
        self.me = self.s.fake.join(ME, kind)
        self.seen = set()
        self.last, self.pick, self.picks = None, None, 0  # pick: (who, until when, item)

    def view(self):
        return self.s.view(self.me)

    def character(self, i):
        bots = self.s.fake.workspace.Museum.Bots
        return self.me.Character if i == ME else bots.FindFirstChild(bots, str(int(i)))

    def hammers(self):
        w = self.s.fake.workspace
        return [o for o in w.GetDescendants(w).values() if o.Name == "Hammer"]

    def check(self):
        v, L = self.view(), self.L
        now, old = self.s.fake.now, self.last
        self.last = v
        if old and old["phase"] == "tie" and v["phase"] in ("tie", "end") and v["tie"]["items"] != old["tie"]["items"]:
            item = next(i for i, (a, b) in enumerate(zip(old["tie"]["items"], v["tie"]["items"]), 1) if a != b)
            self.pick = (old["tie"]["turn"], now + 2.5, item)
            self.picks += 1
        if self.pick and (now > self.pick[1] + 0.21 or v["phase"] not in ("tie", "end")):
            self.pick = None
        if self.pick:
            if now < self.pick[1] - 0.21:  # the picker is still at the shelf, with the only hammer
                who, hammer = self.character(self.pick[0]), self.hammers()
                x, _, z = xyz(who.HumanoidRootPart.Position)
                check(near((x, z), tuple(L.tieSpot(self.pick[2]).values())) and who.HumanoidRootPart.Anchored, "the picker stands before the vase")
                vx, _, vz = L.tieItem(self.pick[2])
                face = who.HumanoidRootPart.CFrame.LookVector
                check(face.X * (vx - x) + face.Z * (vz - z) > 0.99 * math.dist((x, z), (vx, vz)), "and looks at it")
                check(len(hammer) == 1 and is_same(hammer[0].Parent, who), "the picker has the hammer")
            return
        if v["phase"] in ("lobby", "away", "end"):
            check(self.hammers() == [], "no hammer outside a round")
            root = self.me.Character.HumanoidRootPart
            check(not root.Anchored and self.me.Character.Humanoid.DisplayDistanceType.endswith("Viewer"), "free to walk, name back")
            return
        tie = v["phase"] == "tie"
        last = v["smashed"][-1]["stand"] if v.get("smashed") else None
        holder = v["tie"]["turn"] if tie else v["guesser"]
        for p in v["players"]:
            c = self.character(p["id"])
            root = c.HumanoidRootPart
            check(root.Anchored, "stands still")
            if tie and p["id"] == holder:
                spot, look = L.TIE_PLAYER, L.TIE_CENTRE
            elif not tie and p["id"] == holder:
                spot, look = (L.smashSpot(last), L.stand(last)) if last else (L.INSPECTOR, None)
            else:
                spot, look = (L.seat(p["stand"]) if p.get("stand") else L.SIDE), L.INSPECTOR
            x, y, z = xyz(root.Position)
            check(near((x, z), tuple(spot.values())), f"{v['phase']}: {p['name']} at {x, z}, want {tuple(spot.values())}")
            if last and p["id"] == holder and not tie:
                check(math.dist((x, z), tuple(L.stand(last).values())) <= 4.01, "close enough to hit the treasure")
            to = (look[1] - x, look[2] - z) if look else (0, -1)
            face = root.CFrame.LookVector
            check(face.X * to[0] + face.Z * to[1] > 0.99 * math.hypot(*to), "looks the right way")
            feet = y - (3 if p["id"] != ME or c.FindFirstChild(c, "Right Leg") else root.Size.Y / 2 + c.Humanoid.HipHeight)
            check(abs(feet) < 0.11, f"feet on the floor {feet}")
        hammer = self.hammers()
        check(len(hammer) == 1 and is_same(hammer[0].Parent, self.character(holder)), "one hammer, in the right hand")
        hand = self.character(holder)
        hand = hand.FindFirstChild(hand, "RightHand") or hand["Right Arm"]
        grip = hand.HammerGrip
        check(is_same(grip.Part0, hand) and is_same(grip.Part1, hammer[0].PrimaryPart), "grip")
        up = hand.CFrame.ToObjectSpace(hand.CFrame.Inverse(hand.CFrame), grip.C0).UpVector
        check(up.Y > 0.7 and (hand.CFrame.LookVector.Dot(hand.CFrame.LookVector, up)) > 0.2, "head up and a little forward")

    def act(self, v):
        """What the owner does: plays along and presses each button once per view."""
        fire, me = self.s.fake.fire, self.me
        if v["phase"] == "think" and v["role"] != "guesser" and not next(p for p in v["players"] if p["id"] == ME)["answered"]:
            fire("SubmitAnswer", me, v["realAnswer"] if v["role"] == "truth" else "My own silly story")
            self.s.fake.finishFilters()
        elif v["phase"] == "present" and v["presenter"] == ME:
            fire("DonePresenting", me)
        elif v["phase"] == "reveal" and v["role"] == "guesser":
            open_ = [p["id"] for p in v["players"] if p["id"] != ME and "revealed" not in p]
            fire("Reveal", me, open_[0])
        elif v["phase"] == "tie" and v["tie"]["turn"] == ME:
            fire("PickTieItem", me, v["tie"]["items"].index("hidden") + 1)

    def match(self, act=True):
        """Plays until the end of one match. Returns all views of it."""
        start = len(self.s.sent(self.me))
        for _ in range(20000):
            self.s.fake.tick(0.2)
            v = self.view()
            self.check()
            if v["phase"] == "end":
                return [a[0] for a in self.s.sent(self.me)[start:]]
            if act:
                self.act(v)
        raise AssertionError("the match does not end")

def secrets(views, questions):
    """Before the score nothing may tell the inspector who is real or what the answer is."""
    answers = {q.question: q.answer for q in questions.values()}
    for v in views:
        text = json.dumps(v)
        known = {"phase", "you", "round", "secondsLeft", "players", "guesser", "role", "question", "roundsLeft", "smashed", "realAnswer",
                 "presenter", "ending", "tie", "winners", "endReason", "waiting", "needed", "matchRunning", "testPlayers", "ready"}
        check(set(v) <= known, f"unknown field {set(v) - known}")
        for p in v.get("players", []):
            check(set(p) <= {"id", "total", "name", "bot", "stand", "answered", "presented", "answer", "revealed", "points"}, f"field {p}")
        if v["phase"] == "think":
            check([p["id"] for p in v["players"] if "answered" in p] == [v["you"]], "nobody sees who is ready first")
        if v["phase"] in ("question", "think", "present", "reveal"):
            check(not any(p.get("revealed") == "real" for p in v["players"]) and '"real"' not in text, "who is real")
            if v["role"] == "guesser":
                check("realAnswer" not in v, "the inspector gets no answer")
                hidden = [p for p in v["players"] if not p["presented"]]
                check(not any("answer" in p for p in hidden), "stories one by one")
            else:
                check(("realAnswer" in v) == (v["phase"] != "question"), "tellers get the answer in think")
        elif v["phase"] in ("tie", "end"):
            check("realAnswer" not in v and not (v["phase"] == "tie" and '"real"' in text), "tie")
        elif v["phase"] == "score":
            check(v["realAnswer"] == answers[v["question"]], "answer in the score")

def solo(seed, kind):
    g = Solo(seed, kind)
    s = g.s
    first = s.view(g.me)
    check(first["phase"] == "lobby" and first["testPlayers"] is True and first["waiting"] == 1, "lobby says that test players come")
    s.tick(9.6)
    check(s.view(g.me)["phase"] == "lobby" and 9 < s.view(g.me)["secondsLeft"] <= 10, "countdown")
    views = g.match()
    v = next(x for x in views if x["phase"] == "question")
    check((v["role"], v["guesser"], len(v["players"])) == ("guesser", ME, 6), "the owner has the hammer in round 1")
    me = next(p for p in v["players"] if p["id"] == ME)
    check(me["name"] == f"Name {ME}" and "bot" not in me and "stand" not in me, "own row")
    bots = [p for p in v["players"] if p["id"] != ME]
    check(sorted(p["name"] for p in bots) == [f"Test {n}" for n in ("Ada", "Ben", "Cleo", "Dan", "Eva")] and all(p["bot"] for p in bots), "test players")
    check(sorted(p["stand"] for p in bots) == [1, 2, 3, 4, 5], "5 stands")
    check(max(x["round"] for x in views) == 6 and len({x["guesser"] for x in views if x["phase"] == "question"}) == 6, "everybody guesses once")
    check(views[-1]["endReason"] == "finished" and len(views[-1]["winners"]) == 1, "a winner")
    check(g.picks > 0 or not any(x["phase"] == "tie" for x in views), "picks were checked")
    secrets(views, s.fake.storageModule("Questions"))
    # every test player told a story, and no two told the same one
    for number in range(1, 7):
        last = [x for x in views if x["round"] == number and x["phase"] == "reveal"][-1]
        told = [p.get("answer") for p in last["players"] if p["id"] != last["guesser"]]
        check(None not in told and len(set(told)) == len(told), f"stories {told}")
    # smashes only grow in a round, one at a time
    for a, b in zip(views, views[1:]):
        if a["round"] == b["round"] and "smashed" in a and "smashed" in b:
            before, after = a["smashed"] or [], b["smashed"] or []  # an empty list comes out as {}
            check(after[:len(before)] == before and len(after) - len(before) <= 1, "one smash at a time")
    check(not list(s.fake.warnings.values()), f"warnings {list(s.fake.warnings.values())}")
    # then the next match, with new figures and no old ones
    s.tick(11)
    museum = s.fake.workspace.Museum
    check(s.view(g.me)["phase"] == "lobby" and len(museum.Bots.GetChildren(museum.Bots)) == 0, "test figures away")
    s.tick(10.6)
    check(s.view(g.me)["phase"] == "question" and len(museum.Bots.GetChildren(museum.Bots)) == 5, "next match")
    return views, any(x["phase"] == "tie" for x in views)

def trouble():
    """Loading late, dying, falling asleep and leaving."""
    g = Solo(5)
    s, fake = g.s, g.s.fake
    # the character is not there yet when the match starts
    fake.quit(g.me)
    g.me = fake.join(ME)
    s.tick(10.6)
    check(s.view(g.me)["phase"] == "question" and g.hammers() == [], "match runs without a character")
    character = fake.spawn(g.me, "R15")
    s.tick(0.4); g.check()
    # Roblox can put a new character at the start place a moment later
    character.PivotTo(character, fake.CFrame.new(-8, 9, 14))
    s.tick(0.4); g.check()
    # avatar parts come later: another hand, another height
    character.RightHand.Destroy(character.RightHand)
    s.tick(0.4)
    check(g.hammers() == [], "no loose hammer without a hand")
    hand = fake.instance("Part", "RightHand", character)
    hand.CFrame = character.HumanoidRootPart.CFrame
    character.Humanoid.HipHeight = 2.6
    s.tick(0.4); g.check()
    # dies and comes back
    character.Humanoid.Health = 0
    s.tick(1)
    fake.spawn(g.me, "R6")
    s.tick(0.4); g.check()
    # does nothing: away after the match, and no new match without a real player
    g.match(act=False)
    s.tick(11)
    check(s.view(g.me) == {"phase": "away"}, "away")
    count = len(fake.sent)
    s.tick(60, 1)
    check(len(fake.sent) == count, "no match of test players alone")
    fake.fire("JoinLobby", g.me)
    s.tick(11)
    check(s.view(g.me)["phase"] == "question", "back again")
    # the last real player leaves: everything stops at once
    fake.quit(g.me)
    bots = fake.workspace.Museum.Bots
    check(len(bots.GetChildren(bots)) == 0 and g.hammers() == [], "closed at once")
    count = len(fake.sent)
    s.tick(60, 1)
    check(len(fake.sent) == count, "nothing goes on")
    check(not list(fake.warnings.values()), "no warnings")

def slow_loading():
    """The client says "I am here" when it is loaded. Then the seconds are sent again."""
    left = lambda: s.view(me).get("secondsLeft")
    s = Server().start()
    me = s.fake.join(ME, "R15")
    s.tick(4)
    check(len(s.sent(me)) == 2 and left() == 10, "until then only the old message with 10 seconds")
    s.fake.fire("JoinLobby", me)
    check(left() == 10, "Studio: the whole countdown again")
    s.tick(4)
    s.fake.fire("JoinLobby", me)
    count = len(s.sent(me))
    s.tick(5)
    check(len(s.sent(me)) == count and s.view(me)["phase"] == "lobby", "a second message changes nothing")
    s.tick(1.6)
    check(s.view(me)["phase"] == "question", "10 seconds after the first message")
    s.fake.fire("JoinLobby", me)
    check(s.view(me)["phase"] == "question", "in a match it does nothing")
    # A real server: only the right seconds, and only for this player. Nobody can make the others wait.
    s = Server(studio=False).start()
    people = [s.fake.join(i, "R15") for i in (11, 22, 33, 44)]
    me = people[0]
    s.tick(4)
    counts = [len(s.sent(p)) for p in people]
    s.fake.fire("JoinLobby", me)
    check(5.9 < left() < 6.5, f"seconds that are left: {left()}")
    check([len(s.sent(p)) - n for p, n in zip(people, counts)] == [1, 0, 0, 0], "only for the one who asked")
    s.tick(6.6)
    check(s.view(me)["phase"] == "question", "the match does not wait")

def text_filter():
    def answer(g, player, text="My silly story"):
        g.s.fake.fire("SubmitAnswer", player, text)
        g.s.fake.finishFilters()
        return g.s.sent(player, "AnswerResult")[-1]

    def to_think(g, player, role=None):
        for _ in range(3000):
            v = g.s.view(player)
            if v["phase"] == "think" and v["role"] in ("truth", "liar") and v.get("secondsLeft", 0) > 0 and not \
                    next(p for p in v["players"] if p["id"] == player.UserId)["answered"]:
                return v["realAnswer"] if v["role"] == "truth" else "My silly story"
            g.s.fake.tick(0.2)
        raise AssertionError("never a teller")

    # alone in Studio: the filter fails, the text is used, and one warning is given
    g = Solo(3); g.s.fake.filterMode = "error"
    good = to_think(g, g.me)
    check(answer(g, g.me, good)[0] is True, "a broken filter does not stop the owner")
    g.s.tick(30)
    good = to_think(g, g.me)
    check(answer(g, g.me, good)[0] is True and len(g.s.fake.warnings) == 1, "one warning")
    check(good not in g.s.fake.warnings[1], "the warning tells no answer")
    # filtered to ####: never shown, also in Studio
    g = Solo(3); g.s.fake.filterMode = "hash"
    check(answer(g, g.me, to_think(g, g.me)) == [False, "type again"], "#### is refused")
    # a second real player who is not from the local test server: strict
    g = Solo(3); g.s.fake.filterMode = "error"
    other = g.s.fake.join(777, "R15")
    check(answer(g, g.me, to_think(g, g.me)) == [False, "type again"], "strict with two real players")
    v = g.s.view(other)
    check(len(v["players"]) == 6 and sum("bot" in p for p in v["players"]) == 4, "2 real players and 4 test players")
    # Studio's local test server: ids -1, -2
    g = Solo(3); g.s.fake.quit(g.me); g.s.fake.filterMode = "error"
    a, b = g.s.fake.join(-1, "R15"), g.s.fake.join(-2, "R15")
    check(answer(g, a, to_think(g, a))[0] is True, "local test server")
    check(sum("bot" in p for p in g.s.view(b)["players"]) == 4, "their ids are no test players")

def real_server():
    """Not Studio: test players never come, and their files are not even opened."""
    s = Server(studio=False).start()
    one = s.fake.join(11, "R15")
    s.tick(120, 1)
    v = s.view(one)
    check(v["phase"] == "lobby" and "secondsLeft" not in v and "testPlayers" not in v, "waits for real players")
    people = [one] + [s.fake.join(i, "R15") for i in (22, 33, 44)]
    s.tick(11)
    check([len(s.view(p)["players"]) for p in people] == [4] * 4, "4 real players")
    bots = s.fake.workspace.Museum.Bots
    for _ in range(4000):
        s.fake.tick(1)
        if s.view(one)["phase"] == "end":
            break
    check(s.view(one)["phase"] == "end" and len(bots.GetChildren(bots)) == 0, "no figures")
    check('"bot"' not in json.dumps([s.sent(p) for p in people]) and "Test " not in json.dumps([s.sent(p) for p in people]), "no test players")
    check(not s.fake.opened["Bots"] and not s.fake.opened["BotAnswers"], "files not opened")

def fast_messages():
    """A changed client that smashes and picks as fast as it can: one blow for each swing."""
    g = Solo(7); s = g.s; smashes, picks = [], []
    for _ in range(20000):
        v = g.view()
        if v["phase"] == "end":
            break
        if v["phase"] == "reveal" and v["role"] == "guesser":
            for p in v["players"]:
                if p["id"] != ME and "revealed" not in p:
                    s.fake.fire("Reveal", g.me, p["id"])
                    break
            if len(g.view()["smashed"] or []) > len(v["smashed"] or []):
                smashes.append(s.fake.now)
        elif not (v["phase"] == "tie" and v["tie"]["turn"] != ME):
            g.act(v)
        s.fake.tick(0.2)
        g.check()
    gaps = [b - a for a, b in zip(smashes, smashes[1:])]
    check(len(smashes) >= 2 and min(gaps) >= 2.5, f"time between two smashes {gaps}")

def leaves_in_the_pick():
    """The picker or somebody else leaves while the vase breaks: the next one gets the hammer, no errors."""
    done = set()
    for seed in range(7, 60):
        s = Server(studio=False); s.lua.execute(f"math.randomseed({seed})"); s.start()
        people = {i: s.fake.join(i, "R15") for i in (11, 22, 33, 44, 55, 66)}
        s.tick(10.6)
        for _ in range(3000):
            v = next(s.view(p) for p in people.values())
            if v["phase"] in ("tie", "end"):
                break
            s.fake.tick(1)
        check(v["phase"] == "tie", "nobody did anything, so everybody has the same points")
        by, what = v["tie"]["turn"], "picker" if seed % 2 else "other"
        s.fake.fire("PickTieItem", people[by], 1)
        v = s.view(people[by])
        if v["phase"] == "end":
            continue
        gone = by if what == "picker" else v["tie"]["turn"]
        s.fake.quit(people.pop(gone))
        s.tick(0.4)
        hammers = lambda: [o.Parent.Name for o in s.fake.workspace.GetDescendants(s.fake.workspace).values() if o.Name == "Hammer"]
        turn = s.view(next(iter(people.values())))["tie"]["turn"]
        check(hammers() == [people[turn if what == "picker" else by].Character.Name], f"{what} leaves: {hammers()}")
        s.tick(3)
        check(hammers() == [people[turn].Character.Name], "then the next one")
        check(not list(s.fake.warnings.values()), "no warnings")
        done.add(what)
        if len(done) == 2:
            return
    raise AssertionError(done)

def ten_players():
    s = Server(studio=False).start()
    people = [s.fake.join(i, "R6" if i % 2 else "R15") for i in range(101, 111)]
    s.tick(11)
    v = s.view(people[0])
    check(len(v["players"]) == 10 and sorted(p["stand"] for p in v["players"] if "stand" in p) == list(range(1, 10)), "9 stands")
    where = [xyz(p.Character.HumanoidRootPart.Position) for p in people]
    check(min(math.dist(a, b) for i, a in enumerate(where) for b in where[:i]) > 3, "nobody inside another player")
    stands = s.fake.workspace.Museum.Stands
    check(len(stands.GetChildren(stands)) == 9, "9 stands are there")

def chat():
    s = Server(studio=False)
    old = s.fake.instance("TextChannel", "RBXGeneral", s.fake.chat)
    s.start()
    new = s.fake.instance("TextChannel", "RBXWhisper", s.fake.chat)
    s.fake.instance("Folder", "Other", s.fake.chat)
    people = [s.fake.join(i, "R15") for i in (11, 22, 33, 44)]
    source = lambda i: s.lua.table_from(dict(UserId=i))
    ask = lambda channel, a, b: channel.ShouldDeliverCallback(s.lua.table_from(dict(TextSource=source(a) if a else None)), source(b))
    check(ask(old, 11, 22) is True, "chat in the lobby")
    s.tick(11)
    late = s.fake.join(55, "R15")
    phases = set()
    for _ in range(600):
        phase = s.view(people[0])["phase"]
        closed = phase in ("question", "think", "present", "reveal")
        phases.add(phase)
        for channel in (old, new):
            check(ask(channel, 11, 22) is not closed and ask(channel, 11, 55) is not closed and ask(channel, 55, 11) is not closed, f"chat in {phase}")
            check(ask(channel, 55, 55) is True and ask(channel, None, 11) is True, "others and the system")
        if phase == "score":
            break
        s.fake.tick(1)
    check(phases == {"question", "think", "present", "reveal", "score"}, f"{phases}")

def no_secret_files():
    """Things that every device can read: src/shared and src/client."""
    from server_world import ROOT
    s = Server()
    answers = [a for q in s.fake.storageModule("BotAnswers").values() for a in q.values()]
    text = "\n".join(p.read_text(encoding="utf-8") for d in ("shared", "client") for p in (ROOT / "src" / d).glob("*.lua"))
    for q in s.fake.storageModule("Questions").values():
        check(q.question not in text, f"{q.id} in a file of the client")
    long = [a for a in answers if len(a) > 11]
    check(len(long) > 100 and not [a for a in long if a in text], "test answers in a file of the client")
    for file in ("Bots", "Stage", "ServerStandIns", "ChatGuard"):
        source = (ROOT / f"src/server/{file}.lua").read_text(encoding="utf-8")
        check(".real" not in source.replace("view.realAnswer", ""), f"{file} never reads who is real")
        check("print(" not in source, "prints nothing")

if __name__ == "__main__":
    part = sys.argv[1] if len(sys.argv) > 1 else "all"
    if part in ("all", "solo"):
        # at least so many matches, and on until one had a tie-break
        least, played, ties = int(sys.argv[2]) if len(sys.argv) > 2 else 3, 0, 0
        while played < least or (ties == 0 and played < 40):
            ties += solo(7 + played, "R15" if played % 2 else "R6")[1]
            played += 1
        check(ties > 0, "a match with a tie-break")
        print(f"{played} matches, {ties} with a tie-break")
    if part in ("all", "other"):
        for test in (trouble, slow_loading, text_filter, real_server, fast_messages, leaves_in_the_pick, ten_players, chat, no_secret_files):
            test()
    print(f"server {part}: {checks} checks, all good")
