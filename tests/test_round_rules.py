"""Checks the round rules on a PC: pip install lupa; python tests/test_round_rules.py"""
from pathlib import Path
from lupa import LuaRuntime

lua = LuaRuntime(unpack_returned_tuples=True)
R = lua.execute((Path(__file__).parent.parent / "src/shared/RoundRules.lua").read_text())
checks = 0

def same(got, want, what):
    global checks
    assert got == want, f"{what}: got {got!r}, want {want!r}"
    checks += 1

def ids(n):
    return lua.table_from([f"p{i}" for i in range(1, n + 1)])

def new(n=5):  # p1 guesses, p2 is real
    return R.newRound(ids(n), "p1", lambda count: 1)

def score(r):
    return dict(R.score(r).items())

for n in range(4, 11):
    same(R.turnsPerPlayer(n), 2 if n <= 5 else 1, f"turns with {n}")

r = new()
same(r.real, "p2", "real teller")
for p in ("p3", "p4", "p5"):
    same(R.reveal(r, "p1", p), "fake", p)
same(R.reveal(r, "p1", "p2"), "real_last", "real last")
same(score(r), dict(p1=4, p2=0, p3=0, p4=0, p5=0), "perfect round")

r = new()
R.reveal(r, "p1", "p3")
same(R.reveal(r, "p1", "p2"), "real_early", "real early")
same(score(r), dict(p1=0, p2=2, p3=0, p4=1, p5=1), "too early")

# Advanced points: the truth teller gets 1 for each fake still standing
for n in range(4, 11):
    fakes = n - 2
    for found in range(fakes + 1):
        r = new(n)
        for i in range(found):
            R.reveal(r, "p1", f"p{i + 3}")
        R.reveal(r, "p1", "p2")
        s = score(r)
        same(s["p2"], fakes - found, f"truth teller, {n} players, {found} found")
        same(s["p1"], found + 1 if found == fakes else 0, f"guesser, {n} players, {found} found")
        same(sum(s[f"p{i}"] for i in range(3, n + 1)), fakes - found, f"liars, {n} players")
        r = new(n)
        for i in range(found):
            R.reveal(r, "p1", f"p{i + 3}")
        R.stop(r, "p1")
        same((score(r)["p1"], score(r)["p2"]), (found, 0), f"stopped, {n} players, {found} found")

r = new()
R.reveal(r, "p1", "p3"); R.reveal(r, "p1", "p4")
same(R.stop(r, "p1"), "stopped", "stop")
same(score(r), dict(p1=2, p2=0, p3=0, p4=0, p5=1), "stopped round")
same(R.reveal(r, "p1", "p5")[0], None, "no reveal after the end")

r = new()
same(R.reveal(r, "p3", "p4")[0], None, "a teller cannot reveal")
same(R.stop(r, "p3")[0], None, "a teller cannot stop")
same(R.reveal(r, "p1", "p1")[0], None, "guesser is no target")
R.reveal(r, "p1", "p3")
same(R.reveal(r, "p1", "p3")[0], None, "not twice")

same(list(R.leaders(ids(4), lua.table_from(dict(p1=3, p2=5, p4=5))).values()), ["p2", "p4"], "tie found")
t = R.newTie(lua.table_from(["p2", "p4"]), lambda n: n)
same(R.revealTie(t, "p4", 1)[0], None, "wrong turn")
same(R.revealTie(t, "p2", 1), "fake", "tie fake")
same(R.revealTie(t, "p4", 1)[0], None, "same item")
same(R.revealTie(t, "p4", 10)[0], None, "no item 10")
same(R.revealTie(t, "p4", 9), "win", "tie won")
same(t.winner, "p4", "winner")
print(f"{checks} checks, all good")
