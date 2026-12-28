-- Connects Match.lua to Roblox: lobby, remotes, text filter. All rules are in Match.lua.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ServerStorage = game:GetService("ServerStorage")
local TextService = game:GetService("TextService")
local RunService = game:GetService("RunService")

local RoundRules = require(ReplicatedStorage.Shared.RoundRules)
local Match = require(ReplicatedStorage.Shared.Match)
local Layout = require(ReplicatedStorage.Shared.Layout)
local Stage = require(script.Parent.Stage)
local ChatGuard = require(script.Parent.ChatGuard)
local allQuestions = require(ServerStorage.Questions)

-- Test players exist only in Roblox Studio, never on a real server.
local TEST = RunService:IsStudio()
local Bots = TEST and require(script.Parent.Bots) or nil
local BotAnswers = TEST and require(ServerStorage.BotAnswers) or nil

local LOBBY_SECONDS = 10 -- so more players can join after the fourth
local END_SECONDS = 10
local MESSAGE_GAP = 0.2 -- seconds between two messages of one kind
local ANSWER_GAP = 1

local random = Random.new()
local waiting = {} -- players in the lobby, first come first served
local match = nil
local playing = {} -- [userId] = player, for the match that is going on
local sentVersion = -1
local lobbyStart = nil -- when the countdown ends
local endAt = nil -- when the end screen closes
local ready = {} -- [player] = true when the client has said that it is there
local lastMessage = {} -- [player] = { [remote name] = time }
local filtering = {} -- [player] = true while an answer is in the filter
local names = {} -- [id] = name to show, for the match that is going on
local bots = {} -- the test players of this match: { id, answer, situation, at }
local botRound = 0 -- round for which the test players have their answers

-- Remotes --------------------------------------------------------------------

local folder = Instance.new("Folder")
folder.Name = "Remotes"

local function newRemote(name)
	local remote = Instance.new("RemoteEvent")
	remote.Name = name
	remote.Parent = folder
	return remote
end

-- Server to client
local stateRemote = newRemote("State") -- the view of this player; phase can also be "lobby" or "away"
local noticeRemote = newRemote("AnswerResult") -- ok (boolean), reason (text)
-- Client to server
local answerRemote = newRemote("SubmitAnswer") -- text
local doneRemote = newRemote("DonePresenting")
local revealRemote = newRemote("Reveal") -- user id
local stopRemote = newRemote("Stop")
local tieRemote = newRemote("PickTieItem") -- 1 to 9
local joinRemote = newRemote("JoinLobby") -- "I am here": once when the client is ready, and again after being away

-- Sending --------------------------------------------------------------------

-- only: a list of players, or nil for everybody who waits.
local function sendLobby(only)
	for _, player in ipairs(only or waiting) do
		stateRemote:FireClient(player, {
			phase = "lobby",
			waiting = #waiting,
			needed = RoundRules.MIN_PLAYERS,
			matchRunning = match ~= nil,
			testPlayers = TEST and #waiting < Bots.PLAYERS or nil,
			secondsLeft = lobbyStart and math.max(0, lobbyStart - os.clock()) or nil,
		})
	end
end

-- A mistake in the museum must not stop the match.
local function tellStage(action, ...)
	local ok, problem = pcall(Stage[action], ...)
	if not ok then
		warn("Stage." .. action .. ": " .. tostring(problem))
	end
end

local function sendMatch()
	if match and match.version ~= sentVersion then
		sentVersion = match.version
		local lastSmash = match.smashed[#match.smashed]
		local swingLeft = Match.swingLeft(match)
		tellStage("show", {
			phase = match.phase,
			players = match.players,
			stands = match.stands,
			guesser = match.round.guesser,
			smashStand = lastSmash and lastSmash.stand,
			turn = match.phase == "tie" and match.tie.tied[match.tie.turn] or nil,
			picker = swingLeft > 0 and match.tiePicker or nil,
			item = swingLeft > 0 and match.tiePicked or nil,
			swingLeft = swingLeft,
		})
		for userId, player in pairs(playing) do
			local view = Match.viewFor(match, userId)
			if view then
				for _, entry in ipairs(view.players) do
					entry.name = names[entry.id].text
					entry.bot = names[entry.id].bot
				end
				stateRemote:FireClient(player, view)
			end
		end
	end
end

-- Lobby and match --------------------------------------------------------------

local questions = {}
for _, item in ipairs(allQuestions) do
	if type(item.question) == "string" and Match.cleanText(item.answer) then
		table.insert(questions, item)
	else
		warn("Question skipped, its answer cannot be typed: " .. tostring(item.id))
	end
end

local function randomTo(count)
	return random:NextInteger(1, count)
end

-- One pool for all matches, so questions do not come back in the next match.
local nextQuestion = Match.newQuestionPool(questions, randomTo)

local function startMatch()
	local ids, botIds = {}, {}
	playing, names, bots, botRound = {}, {}, {}, 0
	while #waiting > 0 and #ids < RoundRules.MAX_PLAYERS do
		local player = table.remove(waiting, 1)
		table.insert(ids, player.UserId)
		playing[player.UserId] = player
		names[player.UserId] = { text = player.DisplayName }
	end
	local first = TEST and ids[1] or nil -- the owner gets the hammer in round 1
	for _, bot in ipairs(TEST and Bots.LIST or {}) do
		if #ids < Bots.PLAYERS then
			table.insert(ids, bot.id)
			table.insert(botIds, bot.id)
			table.insert(bots, { id = bot.id })
			names[bot.id] = { text = bot.name, bot = true }
		end
	end
	lobbyStart = nil
	endAt = nil
	sentVersion = -1
	match = Match.new({
		rules = RoundRules,
		clock = os.clock,
		random = randomTo,
		players = ids,
		nextQuestion = nextQuestion,
		standOrder = Layout.STAND_ORDER,
		first = first,
	})
	tellStage("begin", playing, botIds)
	sendMatch()
	sendLobby()
end

-- Players who were away do not go along to the next match. JoinLobby brings them back.
local function closeMatch()
	for userId, player in pairs(playing) do
		if Match.isAway(match, userId) then
			stateRemote:FireClient(player, { phase = "away" })
		else
			table.insert(waiting, player)
		end
	end
	match = nil
	playing, bots = {}, {}
	tellStage("finish")
	sendLobby()
end

local function updateLobby()
	if #waiting < (TEST and 1 or RoundRules.MIN_PLAYERS) then
		if lobbyStart then
			lobbyStart = nil
			sendLobby()
		end
	elseif not lobbyStart then
		lobbyStart = os.clock() + LOBBY_SECONDS
		sendLobby()
	elseif os.clock() >= lobbyStart then
		startMatch()
	end
end

-- Test players --------------------------------------------------------------------

-- The same functions as for the messages of a real player. A wish that is refused does nothing.
local botActions = {
	answer = function(id, text)
		if Match.checkAnswer(match, id, text) then
			Match.submitAnswer(match, id, text) -- our own text, so there is nothing to filter
		end
	end,
	done = function(id)
		Match.donePresenting(match, id)
	end,
	reveal = function(id, target)
		Match.reveal(match, id, target)
	end,
	stop = function(id)
		Match.stop(match, id)
	end,
	tie = function(id, item)
		Match.pickTie(match, id, item)
	end,
}

-- Every liar among them gets another made-up answer.
local function giveBotAnswers()
	botRound = match.roundNumber
	local answers = { table.unpack(BotAnswers[match.question.id] or {}) }
	for _, bot in ipairs(bots) do
		local isLiar = Match.viewFor(match, bot.id).role == "liar"
		bot.answer = isLiar and #answers > 0 and table.remove(answers, randomTo(#answers)) or nil
	end
end

local function stepBots()
	if #bots > 0 and botRound ~= match.roundNumber then
		giveBotAnswers()
	end
	for _, bot in ipairs(bots) do
		local view = Match.viewFor(match, bot.id)
		local situation = Bots.situation(view)
		if bot.situation ~= situation then
			bot.situation = situation
			bot.at = os.clock() + Bots.delay(view, randomTo)
		elseif bot.at and os.clock() >= bot.at then
			bot.at = nil -- one try for each situation
			local wish = Bots.wish(view, bot.answer, randomTo)
			if wish then
				botActions[wish[1]](bot.id, wish[2])
			end
		end
	end
end

local function update()
	if not match then
		updateLobby()
		return
	end
	Match.step(match)
	stepBots()
	sendMatch()
	tellStage("step")
	if match.phase == "end" then
		endAt = endAt or os.clock() + END_SECONDS
		if os.clock() >= endAt then
			closeMatch()
		end
	end
end

local function addPlayer(player)
	if playing[player.UserId] == player or table.find(waiting, player) then
		return
	end
	table.insert(waiting, player)
	sendLobby()
end

local function removePlayer(player)
	ready[player] = nil
	lastMessage[player] = nil
	filtering[player] = nil
	local index = table.find(waiting, player)
	if index then
		table.remove(waiting, index)
		sendLobby()
	elseif playing[player.UserId] == player then
		playing[player.UserId] = nil
		if match and next(playing) == nil then
			closeMatch() -- nobody is left to play for
		elseif match then
			Match.leave(match, player.UserId)
			sendMatch()
		end
	end
end

-- Messages from clients --------------------------------------------------------

local function tooFast(player, name, gap)
	local times = lastMessage[player]
	if not times then
		times = {}
		lastMessage[player] = times
	end
	local now = os.clock()
	if times[name] and now - times[name] < gap then
		return true
	end
	times[name] = now
	return false
end

local function mayAct(player)
	return match ~= nil and playing[player.UserId] == player
end

-- True when nobody else can ever see a text: Studio with one player, or Studio's own local test
-- server (its players have ids below 0).
local function isPrivateTest()
	if not TEST then
		return false
	end
	local list = Players:GetPlayers()
	for _, player in ipairs(list) do
		if player.UserId >= 0 and #list > 1 then
			return false
		end
	end
	return true
end

local warnedAboutFilter = false

-- Returns text that is safe to show, or nil.
local function filterText(player, text)
	local ok, result = pcall(function()
		local filtered = TextService:FilterStringAsync(text, player.UserId, Enum.TextFilterContext.PublicChat)
		return filtered:GetNonChatStringForBroadcastAsync()
	end)
	if not ok and isPrivateTest() then
		-- The filter can fail in a place that was never published. Without this nobody could answer there.
		if not warnedAboutFilter then
			warnedAboutFilter = true
			warn("The text filter does not work in this Studio test, so answers are not filtered here. A real server never does this.")
		end
		return Match.cleanText(text)
	end
	return ok and Match.cleanText(result) or nil -- nil too when it is only ####
end

answerRemote.OnServerEvent:Connect(function(player, text)
	if not mayAct(player) or filtering[player] then
		return
	elseif tooFast(player, "answer", ANSWER_GAP) then
		noticeRemote:FireClient(player, false, "too fast")
		return
	end
	local ok, reason = Match.checkAnswer(match, player.UserId, text)
	if not ok then
		noticeRemote:FireClient(player, false, reason)
		return
	end

	local sameMatch, sameRound = match, match.roundNumber
	filtering[player] = true
	local safeText = filterText(player, Match.cleanText(text)) -- this waits
	filtering[player] = nil
	if player.Parent ~= Players then
		return
	end

	-- Things may have changed while waiting. submitAnswer checks the phase again.
	if match ~= sameMatch or match.roundNumber ~= sameRound then
		ok, reason = nil, "not now"
	elseif not safeText then
		ok, reason = nil, "type again"
	else
		ok, reason = Match.submitAnswer(match, player.UserId, safeText)
		sendMatch()
	end
	noticeRemote:FireClient(player, ok == true, reason)
end)

doneRemote.OnServerEvent:Connect(function(player)
	if mayAct(player) and not tooFast(player, "done", MESSAGE_GAP) then
		Match.donePresenting(match, player.UserId)
		sendMatch()
	end
end)

revealRemote.OnServerEvent:Connect(function(player, target)
	if type(target) == "number" and mayAct(player) and not tooFast(player, "reveal", MESSAGE_GAP) then
		Match.reveal(match, player.UserId, target)
		sendMatch()
	end
end)

stopRemote.OnServerEvent:Connect(function(player)
	if mayAct(player) and not tooFast(player, "stop", MESSAGE_GAP) then
		Match.stop(match, player.UserId)
		sendMatch()
	end
end)

tieRemote.OnServerEvent:Connect(function(player, item)
	if type(item) == "number" and mayAct(player) and not tooFast(player, "tie", MESSAGE_GAP) then
		Match.pickTie(match, player.UserId, item)
		sendMatch()
	end
end)

joinRemote.OnServerEvent:Connect(function(player)
	if player.Parent ~= Players or tooFast(player, "join", MESSAGE_GAP) then
		return
	end
	local isFirst = not ready[player]
	ready[player] = true
	if not table.find(waiting, player) then
		addPlayer(player)
	elseif isFirst then
		-- The first message waited while the game loaded, so its seconds are old.
		if TEST and lobbyStart then
			lobbyStart = os.clock() + LOBBY_SECONDS -- loading takes no time away from "How to play"
			sendLobby()
		else
			sendLobby({ player })
		end
	end
end)

-- Start ------------------------------------------------------------------------

local CLOSED_CHAT = { question = true, think = true, present = true, reveal = true }

ChatGuard.start(function(userId)
	return match ~= nil and CLOSED_CHAT[match.phase] == true and playing[userId] ~= nil
end)
tellStage("start")
folder.Parent = ReplicatedStorage
Players.PlayerRemoving:Connect(removePlayer)
Players.PlayerAdded:Connect(addPlayer)
for _, player in ipairs(Players:GetPlayers()) do
	addPlayer(player)
end

while true do
	update()
	task.wait(0.2)
end
