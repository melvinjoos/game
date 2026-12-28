"""Checks the test players and their made-up answers on a PC: pip install lupa; python tests/test_bots.py"""
import random as pyrandom
from collections import Counter
from pathlib import Path
from lupa import LuaRuntime

SRC = Path(__file__).parent.parent / "src"
lua = LuaRuntime(unpack_returned_tuples=True)
load = lambda name: lua.execute((SRC / name).read_text(encoding="utf-8"))
R, M, L, B = (load(n) for n in ("shared/RoundRules.lua", "shared/Match.lua", "shared/Layout.lua", "server/Bots.lua"))
QUESTIONS, ANSWERS = list(load("serverstorage/Questions.lua").values()), load("serverstorage/BotAnswers.lua")
checks = 0

def check(ok, what):
    global checks
    assert ok, what
    checks += 1

# Made-up answers ------------------------------------------------------------------
check(set(ANSWERS.keys()) == {q.id for q in QUESTIONS}, "answers for exactly the questions we have")
BAD = "blood die dead kill gun poo pee sex hate stupid ugly drug beer wine knife naked butt".split()
for q in QUESTIONS:
    fakes = list(ANSWERS[q.id].values())
    check(len(fakes) == 4 and len({f.lower() for f in fakes}) == 4, f"{q.id}: 4 different")
    for f in fakes:
        check(M.cleanText(f) == f and len(f) <= 40, f"{q.id}: {f} can be typed")
        check(f[0].isupper() == q.answer[0].isupper() and f[-1] not in ".!", f"{q.id}: {f} written like the real one")
        check(f.lower() not in q.question.lower() and not set(f.lower().split()) & set(BAD), f"{q.id}: {f}")
        words, real = len(f.split()), len(q.answer.split())
        check(abs(words - real) <= 3, f"{q.id}: {f} is as long as {q.answer}")

ids = [b.id for b in B.LIST.values()]
check(len(set(ids)) == 5 and all(i <= -1000001 for i in ids) and len(ids) == B.PLAYERS - 1, "ids no real player has")

# Whole matches with only test players ------------------------------------------------
class World:
    def __init__(self, seed, n=6):
        self.now, self.rng = 0.0, pyrandom.Random(seed)
        self.ids = (ids + [7])[:n]
        items = QUESTIONS[seed % 90:] + QUESTIONS[:seed % 90]
        self.m = M.new(lua.table_from(dict(
            rules=R, clock=lambda: self.now, random=self.random, players=lua.table_from(self.ids),
            nextQuestion=M.newQuestionPool(lua.table_from(items), self.random), standOrder=L.STAND_ORDER)))
    def random(self, n):
        return self.rng.randint(1, int(n))

DO = dict(done="donePresenting", reveal="reveal", stop="stop", tie="pickTie")
LIMITS = dict(think=(3, 9), present=(4, 5), reveal=(6, 8), tie=(4, 5))
endings, first_picks, refused, seen, ties = Counter(), Counter(), 0, set(), 0
for seed in range(60):
    w, plans = World(seed), {}
    for _ in range(20000):
        m = w.m
        if m.phase == "end":
            break
        M.step(m)
        for i in w.ids:
            if m.phase == "end":
                break
            view = M.viewFor(m, i)
            key = B.situation(view)
            if plans.get(i, (None,))[0] != key:
                delay = B.delay(view, w.random)
                low, high = LIMITS.get(m.phase, (0, 0))
                check(low <= delay <= high, f"delay in {m.phase}")
                plans[i] = [key, w.now + delay]
            elif plans[i][1] is not None and w.now >= plans[i][1]:
                plans[i][1] = None
                fakes = list(ANSWERS[m.question.id].values())
                wish = B.wish(view, fakes[ids.index(i) % 4] if i in ids else fakes[0], w.random)
                if wish is None:
                    continue
                action, value = wish[1], wish[2]
                phase = m.phase
                seen.add(action)
                if action == "answer":
                    check(value == (m.question.answer if i == m.round.real else value), "truth teller uses the real answer")
                    ok = M.checkAnswer(m, i, value)
                    check(ok is True, f"{m.question.id}: {value} is allowed: {ok}")
                    ok = M.submitAnswer(m, i, value)
                else:
                    if action == "reveal":
                        if not list(m.smashed.values()):
                            first_picks[value == m.round.real] += 1
                    if action == "stop":
                        check(len(list(m.smashed.values())) >= 2, "stops only after 2 fakes")
                    ok = getattr(M, DO[action])(m, i, *([] if value is None else [value]))
                    if m.phase == "score" and phase == "reveal":
                        endings[m.ending] += 1
                    ties += phase == "tie"
                check((ok[0] if isinstance(ok, tuple) else ok) not in (None, False), f"{action} is allowed")
        w.now += 0.25
    check(w.m.phase == "end" and w.m.endReason == "finished", f"match {seed} ends")
check(seen == {"answer", "done", "reveal", "stop", "tie"}, f"does everything: {seen}")
share = first_picks[True] / sum(first_picks.values())
check(0.12 < share < 0.28, f"guesses, does not know: first pick is real in {share:.0%} (1 of 5 = 20%)")
check(set(endings) == {"stopped", "real_early", "real_last"}, f"all endings: {endings}")

# A test inspector acts on nothing but the view, and the view does not change with who is real
for seed in range(20):
    w = World(seed)
    while w.m.phase != "reveal":
        w.now += 1
        M.step(w.m)
    results = set()
    for real in list(w.m.round.tellers.values()):
        w.m.round.real = real
        view = M.viewFor(w.m, w.m.round.guesser)
        rng = pyrandom.Random(seed)
        r = lambda n: rng.randint(1, int(n))
        results.add((B.situation(view), B.delay(view, r), *B.wish(view, None, r).values()))
    check(len(results) == 1, "a test inspector does not know who is real")
# Truth teller and liar draw their delay in the same way
w = World(1)
while w.m.phase != "think":
    w.now += 1
    M.step(w.m)
delays = set()
for t in list(w.m.round.tellers.values()):
    rng = pyrandom.Random(5)
    delays.add(B.delay(M.viewFor(w.m, t), lambda n: rng.randint(1, int(n))))
check(len(delays) == 1, "the same delay for the truth and a lie")
# None of the 400 has the real answer in it, and the real answer can always be used
w = World(3)
while w.m.phase != "think":
    w.now += 1
    M.step(w.m)
real = w.m.round.real
liar = next(t for t in w.m.round.tellers.values() if t != real)
for q in QUESTIONS:
    w.m.question = q
    check(M.checkAnswer(w.m, real, q.answer) is True, f"{q.id}: the real answer")
    for f in ANSWERS[q.id].values():
        check(M.checkAnswer(w.m, liar, f) is True, f"{q.id}: {f} says the real answer")
print(f"test players: {checks} checks, all good; endings {dict(endings)}, tie picks {ties}")
