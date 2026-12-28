"""Loads the server into the small fake Roblox (fake_roblox.lua). Used by the tests test_server_*.py."""
from pathlib import Path
from lupa import LuaRuntime, lua_type

ROOT = Path(__file__).parent.parent
SHARED = ("RoundRules", "Match", "Layout")
SERVER = ("Bots", "Stage", "ChatGuard", "ServerStandIns")
STORAGE = ("Questions", "BotAnswers")

def read(path):
    return (ROOT / path).read_text(encoding="utf-8")

class Server:
    def __init__(self, studio=True):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.fake = self.lua.execute(read("tests/fake_roblox.lua"))
        self.fake.studio = studio
        for folder, names in (("shared", SHARED), ("server", SERVER), ("serverstorage", STORAGE)):
            for name in names:
                self.fake.addModule(name, read(f"src/{folder}/{name}.lua"))
        self.fake.setShared(self.lua.table_from(SHARED))

    def start(self):
        self.fake.startServer(read("src/server/MatchServer.server.lua"))
        return self

    def module(self, name):
        store = self.fake.storage.Shared if name in SHARED else self.fake.siblings
        return self.fake.require(store[name])

    def tick(self, seconds=0.2, step=0.2):
        for _ in range(round(seconds / step)):
            self.fake.tick(step)

    def sent(self, player, remote="State"):
        return [[py(a) for a in s.args.values()] for s in self.fake.sent.values() if s.to == player.UserId and s.remote == remote]

    def view(self, player):
        return self.sent(player)[-1][0]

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

def is_same(a, b):
    """The same Lua object? (== is always False for two handles of it.)"""
    return repr(a) == repr(b)

def xyz(v):
    return (v.X, v.Y, v.Z)
