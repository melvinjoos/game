"""Our real client and the real Stage in a small fake Roblox, with matches of the real Match.lua.
Used by test_client.py and ui_preview.py. It does not replace a test in Studio."""
import random as pyrandom
from pathlib import Path
from lupa import LuaRuntime, lua_type

ROOT = Path(__file__).parent.parent
ME = 11
NAMES = ["Test Ada", "Test Ben", "Test Cleo", "Test Dan", "Test Eva", "Mila", "Noah", "SuperLongPlayerName", "Yara"]
# width, height, room for the Roblox buttons left and right in the top bar, height of the top bar
SCREENS = {"667x375": (667, 375, 164, 60, 58), "844x390": (844, 390, 164, 60, 58), "1024x768": (1024, 768, 164, 60, 58),
           "1366x768": (1366, 768, 164, 60, 58), "1920x1080": (1920, 1080, 164, 60, 58)}


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def py(value):
    if lua_type(value) != "table":
        return value
    keys = list(value.keys())
    if all(isinstance(k, int) for k in keys):
        return [py(value[i]) for i in range(1, len(keys) + 1)]
    return {k: py(v) for k, v in value.items()}


class World:
    def __init__(self, count=6, seed=3, size="1366x768"):
        self.lua = lua = LuaRuntime(unpack_returned_tuples=True)
        self.F = F = lua.execute(read("tests/ui_preview_roblox.lua"))
        self.resize(size)
        shared = F.folder(F.services.ReplicatedStorage, "Shared")
        self.layout = F.require(F.module(shared, "Layout", read("src/shared/Layout.lua")))
        self.rules = lua.execute(read("src/shared/RoundRules.lua"))
        self.M = lua.execute(read("src/shared/Match.lua"))
        self.questions = lua.execute(read("src/serverstorage/Questions.lua"))
        self.bot_answers = py(lua.execute(read("src/serverstorage/BotAnswers.lua")))
        F.remotes("State AnswerResult SubmitAnswer DonePresenting Reveal Stop PickTieItem JoinLobby")
        # The server side: only the stage
        server = F.folder(F.services.ReplicatedStorage, "Server")
        stand_ins = F.module(server, "ServerStandIns", read("src/server/ServerStandIns.lua"))
        stage = F.module(server, "Stage", read("src/server/Stage.lua"))
        F.withScript(stage)
        self.stage = F.require(stage)
        self.stage.start()
        self.stand_ins = F.require(stand_ins)
        character = self.stand_ins.figure(5)
        character.Name = "Me"
        character.Parent = F.services.Workspace
        human = F.make("Humanoid")
        human.Health, human.HipHeight, human.Parent = 100, 0, character
        F.localPlayer.Character = character
        self.me_character = character
        # The client
        client = F.folder(F.services.ReplicatedStorage, "Client")
        for path in sorted((ROOT / "src/client").glob("*.lua")):
            if path.name != "Main.client.lua":
                F.module(client, path.stem, path.read_text(encoding="utf-8"))
        script = F.folder(client, "Main")
        F.withScript(script)
        self.logic = F.require(client.ViewLogic)
        F.main(read("src/client/Main.client.lua"), script)
        self.rng = pyrandom.Random(seed)
        self.count = count
        self.match = None
        self.version = -1
        self.views = []

    def resize(self, size):
        self.size = size
        self.F.resize(*SCREENS[size])

    def start(self, first=True):
        lua = self.lua
        self.ids = [ME] + [-1000001 - i for i in range(self.count - 1)]
        self.names = dict(zip(self.ids, ["Robin"] + NAMES))
        random = lambda n: self.rng.randint(1, int(n))
        self.match = self.M.new(lua.table_from(dict(
            rules=self.rules, clock=lambda: self.F.now, random=random, players=lua.table_from(self.ids),
            nextQuestion=self.M.newQuestionPool(self.questions, random), standOrder=self.layout.STAND_ORDER,
            first=ME if first else None)))
        self.stage.begin(lua.table_from({ME: self.F.localPlayer}), lua.table_from(self.ids[1:]))
        self.push()

    phase = property(lambda s: s.match.phase)
    guesser = property(lambda s: s.match.round.guesser)
    real = property(lambda s: s.match.round.real)
    tellers = property(lambda s: list(s.match.round.tellers.values()))

    def view(self, viewer=ME):
        view = self.M.viewFor(self.match, viewer)
        for entry in view.players.values():
            entry.name = self.names[entry.id]
            entry.bot = True if entry.id != ME else None
        return view

    def lobby(self, **fields):
        self.F.send("State", self.lua.table_from(dict(phase="lobby", waiting=1, needed=4, matchRunning=False, testPlayers=True) | fields))

    def push(self):
        m = self.match
        if m.version == self.version:
            return
        self.version = m.version
        smashed = list(m.smashed.values())
        swing = self.M.swingLeft(m)
        self.stage.show(self.lua.table_from(dict(
            phase=m.phase, players=m.players, stands=m.stands, guesser=m.round.guesser,
            smashStand=smashed[-1].stand if smashed and m.phase != "tie" else None,
            turn=m.tie.tied[m.tie.turn] if m.tie and m.phase == "tie" else None,
            picker=m.tiePicker if swing > 0 else None, item=m.tiePicked if swing > 0 else None, swingLeft=swing)))
        view = self.view()
        self.views.append(py(view))
        self.F.send("State", view)

    def do(self, name, *args):
        """For the test. Two smashes may come close together here, as over a slow line."""
        self.match.swingUntil = 0
        return self.wish(name, *args)

    def wish(self, name, *args):
        result = getattr(self.M, name)(self.match, *args)
        self.push()
        return result

    def run(self, seconds):
        """Moves the time in small steps, with the wishes of the client."""
        goal = self.F.now + seconds
        while self.F.now < goal - 1e-6:
            self.F.run(min(0.1, goal - self.F.now))
            self.wishes()
            if self.match:
                self.M.step(self.match)
                self.push()
                self.stage.step()

    def wishes(self):
        fired = [list(item.values()) for item in self.F.fired.values()]
        self.F.fired = self.lua.table()
        for name, *args in fired:
            if name == "SubmitAnswer":
                ok, reason = self.pair(self.M.checkAnswer(self.match, ME, args[0]))
                if ok:
                    ok, reason = self.pair(self.M.submitAnswer(self.match, ME, args[0]))
                self.push()
                self.F.send("AnswerResult", ok is True, reason)
            elif name in ("DonePresenting", "Reveal", "Stop", "PickTieItem"):
                self.wish({"DonePresenting": "donePresenting", "Reveal": "reveal", "Stop": "stop", "PickTieItem": "pickTie"}[name], ME, *args)
        self.last_fired = fired
        return fired

    @staticmethod
    def pair(result):
        return result if isinstance(result, tuple) else (result, None)

    def leave_question(self):
        self.run(self.match.deadline - self.F.now + 0.05)

    def answer(self, who):
        fakes = self.bot_answers[self.match.question.id]
        text = self.match.question.answer if who == self.real else fakes[self.tellers.index(who) % 4]
        return self.do("submitAnswer", who, text)

    def answers(self, skip=()):
        for who in self.tellers:
            if who not in skip:
                self.answer(who)

    def skip_presenting(self):
        while self.phase == "present":
            self.do("donePresenting", self.match.presenter)

    def next_round(self):
        self.run(self.match.deadline - self.F.now + 0.05)

    def until_role(self, role):
        """Goes to a round in which I do not guess, and gives me this role before anybody sees one."""
        assert role in ("truth", "liar")
        while self.guesser == ME:
            self.leave_question()
            self.answers()
            self.skip_presenting()
            self.do("stop", ME)
            self.next_round()
        self.match.round.real = ME if role == "truth" else next(t for t in self.tellers if t != ME)
        assert self.phase == "question" and self.view().role == role

    def click(self, name):
        button = self.F.find(name)
        assert button, f"no button {name}"
        assert button.Active is not False, f"{name} is off"
        button.Activated.Fire(button.Activated)
        self.run(0.1)
