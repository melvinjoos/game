"""Checks the question list on a PC: pip install lupa; python tests/test_questions.py"""
import re
from pathlib import Path
from lupa import LuaRuntime

path = Path(__file__).parent.parent / "src/serverstorage/Questions.lua"
rows = [dict(q.items()) for q in LuaRuntime().execute(path.read_text(encoding="utf-8")).values()]

def plain(text):  # small letters and digits only, without a/an/the
    words = re.findall(r"[a-z0-9]+", text.lower().replace("'", ""))
    return " ".join(w for w in words if w not in ("a", "an", "the"))

assert len(rows) == 100, f"want 100 questions, got {len(rows)}"
for q in rows:
    assert set(q) == {"id", "question", "answer", "category"}, q
    for key, value in q.items():
        assert isinstance(value, str) and value and value == value.strip(), (key, q)
    assert q["question"].endswith("?"), q
    assert len(q["question"]) <= 140, q
    assert len(q["answer"]) <= 40, q
    assert 1 <= len(q["answer"].split()) <= 6, q
    assert plain(q["answer"]), q
    assert f" {plain(q['answer'])} " not in f" {plain(q['question'])} ", q
    assert q["answer"].lower() not in q["question"].lower(), q

assert len({q["id"] for q in rows}) == 100, "double id"
removed = {"q007", "q024", "q032", "q036", "q037", "q060", "q078", "q083"}
assert not removed & {q["id"] for q in rows}, "a removed id is used again"
# These two subjects are on sample cards of the board game, so they must stay out.
for q in rows:
    text = plain(q["question"])
    assert not ("egypt" in text and " cat" in text), q
    assert not ("mayor" in text and "alaska" in text), q
assert len({plain(q["question"]) for q in rows}) == 100, "double question"
categories = {q["category"] for q in rows}
assert len(categories) >= 8, categories
print(f"{len(rows)} questions in {len(categories)} categories, all good")
