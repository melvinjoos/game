"""Checks a whole match on a PC: pip install lupa; python tests/test_match.py
The last part runs MatchServer.server.lua against a small fake Roblox."""
import random as pyrandom
from pathlib import Path
from lupa import LuaRuntime, lua_type

ROOT = Path(__file__).parent.parent
lua = LuaRuntime(unpack_returned_tuples=True)
R = lua.execute((ROOT / "src/shared/RoundRules.lua").read_text(encoding="utf-8"))
M = lua.execute((ROOT / "src/shared/Match.lua").read_text(encoding="utf-8"))
LAYOUT = lua.execute((ROOT / "src/shared/Layout.lua").read_text(encoding="utf-8"))
STAND_ORDER = list(LAYOUT.STAND_ORDER.values())
checks = 0

def same(got, want, what):
    global checks
    assert got == want, f"{what}: got {got!r}, want {want!r}"
    checks += 1

def refused(result, reason, what):
    same(tuple(result), (None, reason), what)

def py(value):
    """Lua table to Python; fails on tables that a RemoteEvent would break."""
    if lua_type(value) != "table":
        return value
    keys = list(value.keys())
    if keys and all(isinstance(k, int) for k in keys):
        assert sorted(keys) == list(range(1, len(keys) + 1)), f"list with gaps: {keys}"
        return [py(value[i]) for i in range(1, len(keys) + 1)]
    assert all(isinstance(k, str) for k in keys), f"mixed keys: {keys}"
    return {k: py(v) for k, v in value.items()}

SECRET = "SECRET"
def questions(n=30):
    return lua.table_from([lua.table_from(dict(
        id=f"id{i}", question=f"Question {i}?", answer=f"{SECRET} {i}", category="x")) for i in range(1, n + 1)])

def pool(rng, items):
    return M.newQuestionPool(items, lambda c: rng.randint(1, int(c)))

class Game:
    def __init__(self, n, seed=1, first=None):
        self.now = 100.0
        self.rng = pyrandom.Random(seed)
        self.ids = [1000 + 7 * i for i in range(n)]
        self.m = M.new(lua.table_from(dict(
            rules=R, clock=lambda: self.now, random=lambda c: self.rng.randint(1, int(c)),
            players=lua.table_from(self.ids), nextQuestion=pool(self.rng, questions()),
            standOrder=LAYOUT.STAND_ORDER, first=self.ids[first] if first is not None else None)))
        self.texts = {}
        self.stands = {}  # [round number] = the stands at its start
        self.check()

    phase = property(lambda s: s.m.phase)
    guesser = property(lambda s: s.m.round.guesser)
    real = property(lambda s: s.m.round.real)
    here = property(lambda s: list(s.m.players.values()))
    tellers = property(lambda s: list(s.m.round.tellers.values()))
    liars = property(lambda s: [t for t in s.tellers if t != s.real])

    def view(self, who):
        return py(M.viewFor(self.m, who))

    def wait(self, seconds=None):
        self.now = self.now + seconds if seconds is not None else self.m.deadline + 0.01
        M.step(self.m)
        self.check()

    def do(self, name, *args):
        if name in ("reveal", "stop", "pickTie"):  # a player waits until the hammer is down
            self.now += M.swingLeft(self.m)
        result = getattr(M, name)(self.m, *args)
        self.check()
        if isinstance(result, tuple) and result[0] is not None:
            return result[0]
        return result

    def text(self, who):
        if who == self.real:
            return f"It must be {self.m.question.answer.lower()}, really!"
        return f"made up by {who}"

    def send(self, who, text):
        """The two steps of the server, with a filter that changes nothing."""
        result = self.do("checkAnswer", who, text)
        return self.do("submitAnswer", who, text) if result is True else result

    def answer(self, who):
        return self.send(who, self.text(who))

    def to(self, phase):
        for _ in range(500):
            if self.phase == phase:
                return self
            self.wait()
        raise AssertionError(f"never reached {phase}")

    def check(self):
        """Secrecy of every view, after every single change."""
        global checks
        m = self.m
        for who in self.here:
            v = self.view(who)
            assert (v["phase"], v["you"]) == (self.phase, who)
            assert [p["id"] for p in v["players"]] == self.here
            assert v.get("secondsLeft", 0) >= 0
            stands = {p["id"]: p.get("stand") for p in v["players"]}
            first_seen = self.stands.setdefault(v["round"], stands)
            assert stands == {i: first_seen[i] for i in stands}, "a stand never changes in a round"
            used = [s for s in first_seen.values() if s]
            assert sorted(used) == sorted(STAND_ORDER[:len(used)]) and len(used) == len(first_seen) - 1
            if self.phase in ("tie", "end"):
                assert not {"role", "realAnswer", "question", "guesser"} & set(v)
                assert SECRET not in str(v)
                assert "'truth'" not in str(v)
                assert ("tie" in v) == bool(m.tie)
                if m.tie:
                    items = v["tie"]["items"]
                    assert [i != "hidden" for i in items] == [bool(m.tie.revealed[i]) for i in range(1, 10)]
                    assert items.count("real") == bool(m.tie.revealed[m.tie.real])
                    assert "real" not in items or (self.phase == "end" and items.index("real") + 1 == m.tie.real)
                    assert ("turn" in v["tie"]) == (self.phase == "tie")
                checks += 1
                continue
            over = self.phase == "score"
            want = "guesser" if who == self.guesser else "truth" if who == self.real else "liar"
            assert v["role"] == want
            if who == self.guesser and not over:
                assert "realAnswer" not in v
            if who != self.guesser:
                assert ("realAnswer" in v) == (self.phase != "question")
            for p in v["players"]:
                assert ("stand" in p) == (p["id"] != self.guesser)
                # only yourself: nobody else's role or unshown answer
                shown = m.presented[p["id"]]
                if self.phase == "think":
                    assert ("answered" in p) == (p["id"] == who), "who is ready first is a hint"
                if p["id"] != who and not shown:
                    assert "answer" not in p, "answer shown too soon"
                if not over:
                    assert p.get("revealed") != "real", "truth teller leaked"
                    assert ("revealed" in p) == bool(m.round.revealed[p["id"]])
            assert ("ready" in v) == (self.phase == "think")
            if "ready" in v:
                assert v["ready"] == sum(bool(m.answers[i]) for i in self.here)
            assert [(s["id"], s["result"]) for s in v["smashed"] if s["result"] == "real"] == \
                ([(self.real, "real")] if over and m.round.revealed[self.real] else [])
            assert {s["id"] for s in v["smashed"]} == set(m.round.revealed.keys())
            assert all(set(s) == {"id", "stand", "result"} and s["stand"] == self.stands[v["round"]].get(s["id"], s["stand"]) for s in v["smashed"])
            if not over:
                known = {"phase", "you", "round", "players", "secondsLeft", "roundsLeft",
                         "guesser", "presenter", "question", "role", "realAnswer", "smashed", "ready"}
                assert set(v) <= known, f"new field, is it secret? {set(v) - known}"
            checks += 1
        # Swap the truth teller: nothing may change for the guesser and the uninvolved liars.
        if self.phase in ("question", "think", "present", "reveal"):
            old = self.real
            others = [t for t in self.liars if not m.round.revealed[t]]
            for new in others:
                watchers = [w for w in self.here if w not in (old, new)]
                before = [self.view(w) for w in watchers]
                m.round.real = new
                after = [self.view(w) for w in watchers]
                m.round.real = old
                assert before == after, "a view depends on who the truth teller is"
                checks += 1

# Full matches with 4 to 10 players, played at random ---------------------------
for n in range(4, 11):
    for seed in range(4):
        g = Game(n, seed)
        guessed, ties = [], 0
        totals = {i: 0 for i in g.ids}
        last_round = 0
        for _ in range(5000):
            if g.phase == "end":
                break
            if g.m.roundNumber != last_round:
                last_round = g.m.roundNumber
                guessed.append(g.guesser)
            if g.phase == "think":
                for t in g.tellers:
                    if g.rng.random() < 0.9:
                        same(g.answer(t), True, "answer")
                if g.phase == "think":
                    g.wait()
            elif g.phase == "present":
                g.do("donePresenting", g.m.presenter)
            elif g.phase == "reveal":
                hidden = [t for t in g.tellers if not g.m.round.revealed[t]]
                if g.rng.random() < 0.15:
                    g.do("stop", g.guesser)
                else:
                    g.do("reveal", g.guesser, g.rng.choice(hidden))
                if g.phase == "score":
                    want = dict(R.score(g.m.round).items())
                    silent = [t for t in g.tellers if not g.m.answers[t]]
                    if g.real in silent and g.m.ending == "real_early":
                        want[g.guesser] = g.m.round.fakesFound
                    want.update({t: 0 for t in silent})
                    for k, p in want.items():
                        totals[k] += p
                    same({p["id"]: p["total"] for p in g.view(g.ids[0])["players"]},
                         {i: totals[i] for i in g.here}, "totals")
                    same(sorted(p.get("revealed", "") for p in g.view(g.ids[0])["players"]),
                         [""] + ["fake"] * (n - 2) + ["real"], "all shown after the round")
            elif g.phase == "tie":
                ties += 1
                g.do("pickTie", g.m.tie.tied[g.m.tie.turn], g.rng.randint(1, 9))
            else:
                g.wait()
        same(g.phase, "end", "match ends")
        turns = 2 if n <= 5 else 1
        same(sorted(guessed), sorted(g.ids * turns), f"everybody guesses {turns}x with {n}")
        v = g.view(g.ids[0])
        best = max(totals.values())
        same(len(v["winners"]), 1, "one winner")
        same(totals[v["winners"][0]], best, "winner has the most points")
        same(v["endReason"], "finished", "reason")
        same(ties > 0, sum(t == best for t in totals.values()) > 1, "tie-break only with a tie")
        refused(g.do("reveal", g.ids[0], g.ids[1]), "not now", "nothing after the end")

# The test in Studio: a chosen player guesses first
for seed in range(10):
    g = Game(6, seed, first=seed % 6)
    same(g.guesser, g.ids[seed % 6], "guesses first")
    same(sorted([g.guesser, *g.m.queue.values()]), sorted(g.ids), "everybody still guesses once")
g = Game(4)
g.to("score")
same(round(g.view(g.guesser)["secondsLeft"]), 10, "10 seconds for the points")

# A match in which nobody ever does anything also ends
for n in range(4, 11):
    g = Game(n).to("end")
    same(len(g.view(g.ids[0])["winners"]), 1, "idle match has a winner")

# Time limits -----------------------------------------------------------------
g = Game(4)
same(g.view(g.guesser)["phase"], "question", "starts with the question")
refused(g.answer(g.real), "not now", "answer too soon")
g.wait()
same(round(g.view(g.real)["secondsLeft"]), 15, "15 seconds to think")
g.wait(14.9)
same(g.do("checkAnswer", g.real, g.text(g.real)), True, "sent just in time")
g.wait(0.6)
same(g.phase, "think", "a little extra for the text filter")
same(g.view(g.real)["secondsLeft"], 0, "but the clock says 0")
same(g.do("checkAnswer", g.liars[0], "new"), True, "typed until 0 and on its way: still good")
g.wait(0.6)
refused(g.do("checkAnswer", g.liars[0], "new"), "not now", "no new answers in the last second of the extra time")
same(g.do("submitAnswer", g.liars[0], "was in the filter"), True, "the filter may use the extra time")
g.now += 2  # the time is up, step was not called yet
refused(g.answer(g.real), "not now", "late answer")
same(g.phase, "present", "time is up")

# Nobody typed: the truth teller looks the same as a liar
g = Game(4).to("present")
same(round(g.view(g.guesser)["secondsLeft"]), 3, "short turn without an answer")
g.to("reveal")
rows = [p for p in g.view(g.guesser)["players"] if p["id"] != g.guesser]
same(len({str({k: v for k, v in p.items() if k not in ("id", "stand")}) for p in rows}), 1, "no answer gives nothing away")
g.do("reveal", g.guesser, g.liars[0])
g.now = g.m.deadline
refused(g.do("reveal", g.guesser, g.liars[1]), "not now", "late reveal")
same((g.phase, g.m.ending, g.m.totals[g.guesser]), ("score", "stopped", 1), "too slow = stop, keeps points")

# Silent players get no points, and a silent truth teller costs the guesser nothing
def silent_game(silent):
    g = Game(6).to("think")
    quiet = [g.real if s == "real" else g.liars[s] for s in silent]
    for t in g.tellers:
        if t not in quiet:
            same(g.answer(t), True, "answer")
    g.to("reveal")
    return g, g.guesser, g.real, g.liars
g, guesser, real, liars = silent_game(["real", 3])
for t in liars[:2]:
    g.do("reveal", guesser, t)
same(g.do("reveal", guesser, real), "real_early", "silent truth teller found early")
same([g.m.roundPoints[t] for t in [guesser, real] + liars], [2, 0, 0, 0, 1, 0], "silent points")
same(g.m.totals[guesser], 2, "total")
g, guesser, real, liars = silent_game([3])
g.do("reveal", guesser, liars[0])
g.do("reveal", guesser, real)
same([g.m.roundPoints[t] for t in [guesser, real] + liars], [0, 3, 0, 1, 1, 0], "a truth teller who answered gets 1 per fake still standing")

# Away: two missed turns in a row
g = Game(6)
first, tellers = g.guesser, g.tellers
g.to("present")
same([bool(M.isAway(g.m, t)) for t in g.here], [False] * 6, "one missed turn is allowed")
g.to("score").to("think")
back = [t for t in tellers if t != g.guesser][0]
g.do("checkAnswer", back, "")  # refused, but it is a try
g.to("reveal")
same(M.isAway(g.m, back), False, "a try counts")
same(M.isAway(g.m, first), True, "missed as guesser and as teller")
same(sum(M.isAway(g.m, t) for t in tellers), 3, "the others missed two")
guesser = g.guesser
g.do("stop", guesser)
same(M.isAway(g.m, guesser), False, "guesser is here")
same("missed" in str(g.view(guesser)), False, "not in a view")

# Questions: all are used before one comes back, and not soon after
for size in (1, 2, 3, 30, 100):
    items = questions(size)
    take = pool(pyrandom.Random(size), items)
    seen = [take().id for _ in range(size * 4)]
    for start in range(0, len(seen), size):
        same(len(set(seen[start:start + size])), size, "every question once")
    gaps = [seen.index(x, i + 1) - i for i, x in enumerate(seen[:size * 3])]
    same(min(gaps) > size // 2, True, f"far apart with {size}: {min(gaps)}")

# Messages that are not allowed -------------------------------------------------
g = Game(5).to("think")
liar = g.liars[0]
for bad, why in [(None, "not text"), (5, "not text"), (True, "not text"), (lua.table(), "not text"),
                 ("", "empty"), (" \n\t ", "empty"), ("#### ##", "empty"), ("a" * 81, "too long"), ("a" * 9999, "too long")]:
    refused(g.do("checkAnswer", liar, bad), why, f"bad text {str(bad)[:9]!r}")
raw = LuaRuntime(encoding=None, unpack_returned_tuples=True)
RawM = raw.execute((ROOT / "src/shared/Match.lua").read_bytes())
refused(RawM.cleanText(b"\xff\xfe"), b"not text", "broken utf-8")
same(M.cleanText("  hello \n  you "), "hello you", "tidy text")
same(M.cleanText("é" * 80), "é" * 80, "80 letters, not bytes")
refused(g.do("submitAnswer", g.guesser, "hi"), "not a teller", "guesser cannot answer")
refused(g.do("submitAnswer", 5, "hi"), "not a teller", "stranger cannot answer")
refused(g.do("checkAnswer", liar, g.m.question.answer.upper() + "!"), "must be made up", "liar with the real answer")
refused(g.do("checkAnswer", g.real, "no idea"), "must have the real answer", "truth teller must tell it")
refused(g.do("submitAnswer", g.real, "#### 5"), "type again", "the filter hid the real answer")
same(g.do("submitAnswer", liar, g.m.question.answer + "0"), True, "whole words only")
refused(g.do("submitAnswer", liar, "again"), "already answered", "second answer")
refused(g.do("donePresenting", liar), "not now", "done too soon")
refused(g.do("reveal", g.guesser, liar), "not now", "reveal too soon")
refused(g.do("stop", g.guesser), "not now", "stop too soon")
refused(g.do("pickTie", liar, 1), "not now", "no tie now")
for t in g.tellers:
    if t != liar:
        g.answer(t)
same(g.phase, "present", "goes on when all have answered")
same(sum("answer" in p for p in g.view(g.guesser)["players"]), 1, "answers shown one by one")
refused(g.do("submitAnswer", liar, "x"), "not now", "answer during the show")
other = [t for t in g.tellers if t != g.m.presenter][0]
refused(g.do("donePresenting", other), "not your turn", "wrong presenter")
g.to("reveal")
same(sum("answer" in p for p in g.view(g.guesser)["players"]), 4, "all answers shown")
refused(g.do("reveal", liar, g.real), "not the guesser", "teller cannot reveal")
refused(g.do("stop", liar), "not the guesser", "teller cannot stop")
for bad in (None, "x", 5, g.guesser, float("nan"), True, lua.table()):
    refused(g.do("reveal", g.guesser, bad), "not a teller", "bad target")
g.do("reveal", g.guesser, liar)
refused(g.do("reveal", g.guesser, liar), "already revealed", "same target twice")
g.do("stop", g.guesser)
same(g.m.totals[g.guesser], 1, "one point")
refused(g.do("stop", g.guesser), "not now", "double stop")
same(g.m.totals[g.guesser], 1, "not counted twice")
same(M.viewFor(g.m, 5), None, "no view for strangers")
view = M.viewFor(g.m, liar)
view.players[1].total = 999
same(g.view(liar)["players"][0]["total"] == 999, False, "a view is a copy")

# Capitals and full stops do not show who only had to press Send
for typed, stored in [("snow", "Snow"), ("snow.", "Snow"), ("Snow!!", "Snow"), ("snow ...", "Snow"), ("a.b", "A.b"), ("7 cats", "7 cats"),
                      ("\u00e9clair.", "\u00e9clair"), ("why?", "Why?")]:
    g = Game(5).to("think")
    g.m.question.answer = typed
    same(g.do("submitAnswer", g.real, typed), True, "truth")
    same(g.m.answers[g.real], stored, f"truth {typed!r}")
    g.m.question.answer = "x"
    same(g.do("submitAnswer", g.liars[0], typed), True, "liar")
    same(g.m.answers[g.liars[0]], stored, f"liar {typed!r}")

# One blow at a time: nothing for the time of a swing, also with a changed client
g = Game(6).to("reveal")
same(M.reveal(g.m, g.guesser, g.liars[0])[0], "fake", "first smash")
for later in (0, 1, 1.4):
    g.now += later
    refused(M.reveal(g.m, g.guesser, g.liars[1]), "not now", "a second smash in the swing")
    refused(M.stop(g.m, g.guesser), "not now", "stop in the swing")
g.now += 0.11
same(M.reveal(g.m, g.guesser, g.liars[1])[0], "fake", "after 2.5 seconds")
same(len(list(g.m.smashed.values())), 2, "two smashes")

g = Game(5).to("think")
g.m.question.answer = "The big-eyed koala"
refused(g.do("checkAnswer", g.liars[0], "a BIG eyed  Koala?"), "must be made up", "case, dashes and articles do not matter")
same(g.do("submitAnswer", g.real, "big eyed koala, I think"), True, "without the article")

# Every way to type an answer: the same rule for the truth teller and the liars
def says(answer, text):
    g = Game(4).to("think")
    g.m.question.answer = answer
    truth, lie = g.do("checkAnswer", g.real, text), g.do("checkAnswer", g.liars[0], text)
    if truth is True:
        refused(lie, "must be made up", f"{text!r} for {answer!r}")
        return True
    refused(truth, "must have the real answer", f"{text!r} for {answer!r}")
    same(lie, True, f"liar may say {text!r}")
    return False

for answer, text in [
    ("cow's milk", "cow\u2019s milk"), ("cow's milk", "cows milk"), ("cow\u2019s milk", "cow's milk"),
    ("koala", "\u201ckoala\u201d"), ("koala", "\u2018koala\u2019"), ("koala", "'koala'"), ("koala", "koala\u2026"),
    ("koala", "koala\u2014yes"), ("koala", "koala\u2013yes"), ("koala", "the\u00a0koala"), ("koala", "koala\U0001F428"),
    ("koala", "ko\u200bala"), ("koala", "koala\u200b"), ("koala", "ko\u00adala"), ("koala", "koalas"),
    ("The koala", "k o a l a"), ("koala", "ko-ala"), ("koala", "k.o.a.l.a"), ("ice cream", "icecream"),
    ("Under an anthill", "under an anthill"), ("Under an anthill", "under the anthill"), ("Cubes", "a cube"), ("A", "a"),
]:
    same(says(answer, text), True, f"{text!r} says {answer!r}")
for answer, text in [("Ice", "rice"), ("Ice", "nice"), ("Black", "a blackboard"), ("Blue", "bluebell"),
                     ("koala", "caf\u00e9"), ("koala", "ko"), ("In a cave", "in a car")]:
    same(says(answer, text), False, f"{text!r} is not {answer!r}")
real_questions = lua.execute((ROOT / "src/serverstorage/Questions.lua").read_text(encoding="utf-8"))
for q in real_questions.values():
    for text in (q.answer, q.answer.upper(), q.answer.replace("'", "\u2019"), f"\u201c{q.answer}\u201d"):
        same(says(q.answer, text), True, f"{q.id} can be typed")
for bad in ("\u200b", "\u3164", "\u00a0", "\u2026", "\u200b\u2019\ufeff"):
    refused(M.cleanText(bad), "empty", f"invisible {bad!r}")
for bad in ("k\u043eala", "k\u03bfala", "\uff4boala", "\U0001d424oala"):
    refused(M.cleanText(bad), "only plain letters", f"lookalike {bad!r}")
same(M.cleanText("ko\u200bala\u00a0\u202ebear"), "koala bear", "invisible characters are taken out")
same(M.cleanText("cr\u00e8me br\u00fbl\u00e9e \U0001F600"), "cr\u00e8me br\u00fbl\u00e9e \U0001F600", "accents and emoji stay")

# Leaving ---------------------------------------------------------------------
ROUND_PHASES = ["question", "think", "present", "reveal"]
for phase in ROUND_PHASES:
    # guesser: round cancelled, no points, the next one guesses
    g = Game(6).to(phase)
    gone = g.guesser
    same(g.do("leave", gone), True, "guesser leaves")
    same((g.phase, g.m.ending, set(g.m.totals.values())), ("score", "guesser_left", {0}), f"guesser left in {phase}")
    same(M.viewFor(g.m, gone), None, "no view after leaving")
    same(g.do("leave", gone), False, "leaving twice")
    g.wait()
    same(g.phase == "question" and g.guesser != gone, True, "next guesser")

    # truth teller: cancelled, same guesser again with another question
    g = Game(6).to(phase)
    guesser, question, gone = g.guesser, g.m.question.question, g.real
    g.do("leave", gone)
    same((g.phase, g.m.ending, set(g.m.totals.values())), ("score", "truth_left", {0}), f"truth teller left in {phase}")
    g.wait()
    same((g.guesser, g.m.question.question != question), (guesser, True), "guesser tries again")
    same(gone in g.tellers, False, "gone")

    # liar: the round goes on, and can still be played perfectly
    g = Game(6).to(phase)
    gone = g.liars[0]
    g.do("leave", gone)
    same((g.phase, gone in g.tellers), (phase, False), f"liar left in {phase}")
    g.to("reveal")
    refused(g.do("reveal", g.guesser, gone), "not a teller", "reveal somebody who left")
    for t in g.liars:
        same(g.do("reveal", g.guesser, t), "fake", "liar")
    same(g.do("reveal", g.guesser, g.real), "real_last", "perfect round after a leaver")
    same(g.m.totals[g.guesser], 4, "points for who was there")

    # fewer than 4 left ends the match
    for who in ("guesser", "real", "liar"):
        g = Game(4).to(phase)
        g.do("leave", g.liars[0] if who == "liar" else getattr(g, who))
        same((g.phase, g.m.endReason), ("end", "not_enough_players"), f"{who} of 4 left in {phase}")
        same(len(g.view(g.here[0])["winners"]), 3, "shared win")

# a liar who was already found: the guesser keeps the point
g = Game(6).to("reveal")
found = g.liars[0]
g.do("reveal", g.guesser, found)
stand = g.view(g.guesser)["smashed"][0]["stand"]
g.do("leave", found)
same(g.view(g.guesser)["smashed"], [{"id": found, "stand": stand, "result": "fake"}], "a smashed stand stays after leaving")
for t in g.liars:
    if t != found:
        same(g.do("reveal", g.guesser, t), "fake", "others")
same(g.do("reveal", g.guesser, g.real), "real_last", "still perfect")
same(g.m.totals[g.guesser], 5, "point kept")

# the presenter leaves: the next one goes; the last one missing an answer leaves: go on
g = Game(6)
while g.phase != "present" or g.m.presenter == g.real:
    g.wait()
gone = g.m.presenter
g.do("leave", gone)
same(g.m.presenter not in (None, gone), True, "next presenter")
g = Game(6).to("think")
slow = g.liars[0]
for t in g.tellers:
    if t != slow:
        g.answer(t)
g.do("leave", slow)
same(g.phase, "present", "no need to wait for somebody who left")

# leaving in the score phase
g = Game(6).to("score")
g.do("leave", g.here[2])
same(g.phase, "score", "score stays")
g = Game(4).to("score")
g.do("leave", g.here[0])
same(g.phase, "end", "too few to go on")
g = Game(4)
while not (g.phase == "score" and len(g.m.queue) == 0):
    g.wait()
g.m.totals[g.here[1]] = 50
g.do("leave", g.here[0])
same(g.phase, "score", "all rounds were played")
g.wait()
same((g.phase, g.m.endReason, list(g.m.winners.values())), ("end", "finished", [g.here[0]]), "normal end")

# Tie-break -------------------------------------------------------------------
def tie_game(tied):
    g = Game(4)
    while not (g.phase == "score" and len(g.m.queue) == 0):
        g.wait()
    for i, who in enumerate(g.here):
        g.m.totals[who] = 50 if i < tied else 0
    g.wait()
    same((g.phase, len(g.m.tie.tied)), ("tie", tied), "tie")
    return g

def turn(g):
    return g.m.tie.tied[g.m.tie.turn]

def tie_left():
    """A tie-break in which everybody but the first player leaves."""
    g = tie_game(3)
    for who in [i for i in g.here if i != 1000]:
        g.do("leave", who)
    return g.m

g = tie_game(3)
fakes = [i for i in range(1, 10) if i != g.m.tie.real]
first = turn(g)
idle = [p for p in g.here if p not in list(g.m.tie.tied.values())][0]
refused(g.do("pickTie", idle, 1), "not your turn", "not in the tie")
for bad in (0, 10, 1.5, "1", None, float("nan"), float("inf"), lua.table()):
    refused(g.do("pickTie", first, bad), "no such item", "bad item")
same(g.do("pickTie", first, fakes[0]), "fake", "fake item")
refused(g.do("pickTie", first, fakes[1]), "not your turn", "one pick each")
refused(g.do("pickTie", turn(g), fakes[0]), "already revealed", "item twice")
second, third = turn(g), g.m.tie.tied[3]
g.do("pickTie", second, 0)  # not an item; waits until the hammer is down
g.do("leave", idle)
same((g.phase, turn(g)), ("tie", second), "somebody else leaves the tie-break")
g.do("leave", first)
same(turn(g), second, "still the same turn")
g.do("leave", second)
same((g.phase, list(g.m.winners.values())), ("end", [third]), "last one left wins")
g.do("leave", third)
same(g.phase, "end", "everybody left")
same("real" in py(M.viewFor(tie_left(), 1000))["tie"]["items"], False, "the others left: the real item is not told")

g = tie_game(3)
g.do("pickTie", turn(g), fakes[0] if g.m.tie.real != fakes[0] else fakes[1])
g.do("pickTie", turn(g), next(i for i in range(1, 10) if i != g.m.tie.real and not g.m.tie.revealed[i]))
first, last = g.m.tie.tied[1], turn(g)
g.do("leave", last)
same(turn(g), first, "turn goes round when the last one leaves")
same(g.do("pickTie", first, g.m.tie.real), "win", "wins")
same(g.view(first)["winners"], [first], "winner of the tie")
same(g.view(first)["tie"]["items"][g.m.tie.real - 1], "real", "the found item is shown")

# Everybody leaves at random moments ----------------------------------------------
for n in range(4, 11):
    for seed in range(12):
        g = Game(n, seed)
        for _ in range(400):
            if g.phase == "end":
                break
            r = g.rng.random()
            if r < 0.06:
                g.do("leave", g.rng.choice(g.here))
            elif g.phase == "think" and r < 0.6:
                g.answer(g.rng.choice(g.tellers))
            elif g.phase == "reveal" and r < 0.7:
                g.do("reveal", g.guesser, g.rng.choice(g.tellers))
            else:
                g.wait()
        same(g.phase, "end", "ends with leavers")
print(f"match: {checks} checks, all good")

# The server script against a fake Roblox -------------------------------------------
# This does not replace a test in Studio.
fake = lua.execute(r'''
local rules, matchModule, layout, source, questionList = ...
local F = { now = 0, sent = {}, waitingFilters = {}, filterMode = "ok", warnings = 0 }

local function signal()
	local s = { list = {} }
	function s:Connect(f) table.insert(self.list, f) end
	function s:Fire(...)
		for _, f in ipairs(self.list) do
			local thread = coroutine.create(f)
			local ok, problem = coroutine.resume(thread, ...)
			assert(ok, problem)
			if coroutine.status(thread) ~= "dead" then table.insert(F.waitingFilters, thread) end
		end
	end
	return s
end

local players = { PlayerAdded = signal(), PlayerRemoving = signal(), list = {} }
function players:GetPlayers() return { table.unpack(self.list) } end
local storage = { Shared = { RoundRules = rules, Match = matchModule, Layout = layout } }
local text = {}
function text:FilterStringAsync(value, userId, context)
	assert(type(value) == "string" and type(userId) == "number" and context == "PublicChat")
	coroutine.yield()
	if F.filterMode == "error" then error("filter is down") end
	return { GetNonChatStringForBroadcastAsync = function()
		if F.filterMode == "secret" then return (string.gsub(value, "[Ss][Ee][Cc][Rr][Ee][Tt]", "######")) end
		if F.filterMode == "hash" then return (string.gsub(value, "%S", "#")) end
		return (string.gsub(value, "rude", "####"))
	end }
end
local services = { Players = players, ReplicatedStorage = storage, TextService = text,
	RunService = { IsStudio = function() return false end },
	-- a real server may not even look at the test players
	ServerStorage = setmetatable({ Questions = questionList }, { __index = function(_, key) error(key) end }) }

F.asked = {}
local realNew = matchModule.new
local countingMatch = setmetatable({ new = function(options)
	local take = options.nextQuestion
	options.nextQuestion = function()
		local question = take()
		table.insert(F.asked, question.id)
		return question
	end
	return realNew(options)
end }, { __index = matchModule })
storage.Shared.Match = countingMatch

local remotes = {}
F.remotes = remotes
F.scenes = {}
local stage = { start = function() end, step = function() end }
function stage.begin(_, bots) assert(#bots == 0) end
function stage.finish() F.scenes = {} end
function stage.show(scene) -- also when the museum breaks, the match goes on
	for key in pairs(scene) do assert(key ~= "real" and key ~= "round") end
	table.insert(F.scenes, scene.phase)
	error("museum broken")
end
local siblings = setmetatable({ Stage = stage, ChatGuard = { start = function(f) F.isInRound = f end } },
	{ __index = function(_, key) error(key) end })
local env = setmetatable({
	script = { Parent = siblings },
	game = { GetService = function(_, name) return assert(services[name], name) end },
	require = function(module) return module end,
	os = { clock = function() return F.now end },
	Random = { new = function() return { NextInteger = function(_, a, b) return math.random(a, b) end } end },
	Enum = { TextFilterContext = { PublicChat = "PublicChat" } },
	warn = function() F.warnings = F.warnings + 1 end,
	table = setmetatable({ find = function(list, value)
		for i, item in ipairs(list) do if item == value then return i end end
	end }, { __index = table }),
	task = { wait = function() coroutine.yield() end },
	Instance = { new = function(class)
		local object = { ClassName = class, OnServerEvent = signal() }
		function object:FireClient(player, ...)
			table.insert(F.sent, { player = player, remote = self.Name, args = { ... } })
		end
		return setmetatable({}, { __index = object, __newindex = function(self, key, value)
			object[key] = value
			if key == "Name" and class == "RemoteEvent" then remotes[value] = self end
		end })
	end },
}, { __index = _G })

local main = coroutine.create(assert(load(source, "MatchServer", "t", env)))
function F.tick(seconds)
	F.now = F.now + seconds
	local ok, problem = coroutine.resume(main)
	assert(ok, problem)
end
function F.join(id)
	local player = { UserId = id, DisplayName = "Name " .. id, Parent = players }
	table.insert(players.list, player)
	players.PlayerAdded:Fire(player)
	return player
end
function F.quit(player)
	players.PlayerRemoving:Fire(player)
	player.Parent = nil
	for i, p in ipairs(players.list) do if p == player then table.remove(players.list, i) break end end
end
function F.fire(name, player, ...) remotes[name].OnServerEvent:Fire(player, ...) end
function F.finishFilters()
	local list = F.waitingFilters
	F.waitingFilters = {}
	for _, thread in ipairs(list) do
		local ok, problem = coroutine.resume(thread)
		assert(ok, problem)
	end
end
return F
''', R, M, LAYOUT, (ROOT / "src/server/MatchServer.server.lua").read_text(encoding="utf-8"), questions())

def last(player, remote="State"):
    found = None
    for s in fake.sent.values():
        if s.player.UserId == player.UserId and s.remote == remote:
            found = s
    return found and (py(s_args(found)))

def s_args(s):
    return s.args[1] if s.remote == "State" else lua.table_from([s.args[1], s.args[2]])

def notice(player):
    return list(last(player, "AnswerResult"))

fake.tick(0)
same(sorted(fake.remotes.keys()), ["AnswerResult", "DonePresenting", "JoinLobby", "PickTieItem", "Reveal", "State", "Stop", "SubmitAnswer"], "remotes")
people = {i: fake.join(i) for i in (11, 22, 33)}
fake.tick(60)
same((last(people[11])["phase"], last(people[11])["waiting"]), ("lobby", 3), "3 players wait")
for i in (44, 55):
    people[i] = fake.join(i)
fake.tick(0.2)
same("secondsLeft" in last(people[44]), True, "countdown")
fake.tick(11)
v = last(people[11])
same((v["phase"], len(v["players"])), ("question", 5), "match started")
same(sorted(p["name"] for p in v["players"]), [f"Name {i}" for i in (11, 22, 33, 44, 55)], "names")
same("bot" in str(v) or "testPlayers" in str([py(s_args(s)) for s in fake.sent.values()]), False, "no test players on a real server")
same([fake.isInRound(i) for i in (11, 66, -1000001)], [True, False, False], "chat closed in a round")
late = fake.join(66)
same((last(late)["phase"], last(late)["matchRunning"]), ("lobby", True), "late player waits")
fake.tick(7)

def by_role(role):
    return [p for p in people.values() if last(p).get("role") == role]
truth, guesser, liars = by_role("truth")[0], by_role("guesser")[0], by_role("liar")
same("realAnswer" in last(guesser), False, "guesser gets no answer")

fake.fire("SubmitAnswer", late, "hello")
fake.fire("SubmitAnswer", guesser, "hello")
same(notice(guesser), [False, "not a teller"], "guesser refused")
same(len(fake.waitingFilters), 0, "refused before the filter")
one = liars[0]
fake.filterMode = "error"
fake.fire("SubmitAnswer", one, "rude thing")
fake.fire("SubmitAnswer", one, "rude thing")
same(len(fake.waitingFilters), 1, "one filter call at a time")
fake.finishFilters()
same(notice(one), [False, "type again"], "filter error")
fake.fire("SubmitAnswer", one, "rude thing")
same(notice(one), [False, "too fast"], "rate limit")
fake.tick(1.1)
fake.filterMode = "hash"
fake.fire("SubmitAnswer", one, "rude thing"); fake.finishFilters()
same(notice(one), [False, "type again"], "all hashed")
fake.tick(1.1)
fake.filterMode = "ok"
fake.fire("SubmitAnswer", one, "rude thing"); fake.finishFilters()
same(last(one, "AnswerResult")[0], True, "accepted")
same([p["answer"] for p in last(one)["players"] if "answer" in p], ["#### thing"], "filtered text")
fake.filterMode = "secret"
fake.fire("SubmitAnswer", truth, last(truth)["realAnswer"]); fake.finishFilters()
same(notice(truth), [False, "type again"], "right answer, but the filter hides a part")
fake.tick(1.1)
fake.filterMode = "ok"
fake.fire("SubmitAnswer", truth, last(truth)["realAnswer"]); fake.finishFilters()
same(last(truth, "AnswerResult")[0], True, "truth accepted")

# the phase ends, and a player leaves, while the filter is busy
fake.fire("SubmitAnswer", liars[1], "too late")
fake.fire("SubmitAnswer", liars[2], "bye")
fake.quit(liars[2])
fake.tick(16)
fake.finishFilters()
same(notice(liars[1]), [False, "not now"], "phase checked again after the filter")
same("too late" in str(last(guesser)) or "bye" in str(last(guesser)), False, "late text never shown")
same(len(last(guesser)["players"]), 4, "leaver is out")
for _ in range(3):
    fake.tick(16)
same(last(guesser)["phase"], "reveal", "reveal")
for bad in (None, "x", True, lua.table(), float("nan"), 999):
    fake.fire("Reveal", guesser, bad); fake.tick(0.3)
fake.fire("Reveal", one, truth.UserId)
fake.fire("Stop", one)
same(last(guesser)["phase"], "reveal", "junk does nothing")
fake.fire("Reveal", guesser, one.UserId)
fake.fire("Reveal", guesser, liars[1].UserId)  # too fast: dropped
same(sum(p.get("revealed") == "fake" for p in last(guesser)["players"]), 1, "one reveal")
fake.fire("Stop", guesser)
same(last(guesser)["phase"], "reveal", "no stop while the hammer swings")
fake.tick(2.5)
fake.fire("Stop", guesser)
same(last(guesser)["phase"], "score", "stopped")
texts = [str(py(s_args(s))) for s in fake.sent.values()]
same(any("rude" in t for t in texts), False, "unfiltered text was never sent")
for p in (guesser, one):
    fake.quit(p)
same(last(truth)["phase"], "end", "too few players")
fake.tick(0.2); fake.tick(11)
same((last(truth)["phase"], last(late)["waiting"]), ("lobby", 3), "back to the lobby")
fake.join(77); fake.tick(0.2); fake.tick(11)
same(last(late)["phase"], "question", "next match with the player who waited")
# a whole match without input through the server loop
for _ in range(400):
    fake.tick(31)
    if last(late)["phase"] == "end":
        break
same(last(late)["phase"], "end", "second match ends")
same(len(set(fake.asked.values())), len(fake.asked), "no question twice in two matches")
fake.tick(0.2); fake.tick(11)
same(last(late), {"phase": "away"}, "away after doing nothing")
fake.tick(0.2); fake.tick(60)
same(last(late)["phase"], "away", "no match with players who are away")
fake.fire("JoinLobby", late); fake.fire("JoinLobby", late); fake.tick(1); fake.fire("JoinLobby", late)
same((last(late)["phase"], last(late)["waiting"]), ("lobby", 1), "back in the lobby, once")
print(f"with the fake server: {checks} checks, all good")
