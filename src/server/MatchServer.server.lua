-- Connects Match.lua to Roblox: lobby, remotes, text filter. All rules are in Match.lua.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ServerStorage = game:GetService("ServerStorage")
local TextService = game:GetService("TextService")

local RoundRules = require(ReplicatedStorage.Shared.RoundRules)
local Match = require(ReplicatedStorage.Shared.Match)
local allQuestions = require(ServerStorage.Questions)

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
local lastMessage = {} -- [player] = { [remote name] = time }
local filtering = {} -- [player] = true while an answer is in the filter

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
local joinRemote = newRemote("JoinLobby") -- "I am back", for a player who was away

-- Sending --------------------------------------------------------------------

local function sendLobby()
	for _, player in ipairs(waiting) do
		stateRemote:FireClient(player, {
			phase = "lobby",
			waiting = #waiting,
			needed = RoundRules.MIN_PLAYERS,
			matchRunning = match ~= nil,
			secondsLeft = lobbyStart and math.max(0, lobbyStart - os.clock()) or nil,
		})
	end
end

local function sendMatch()
	if match and match.version ~= sentVersion then
		sentVersion = match.version
		for userId, player in pairs(playing) do
			local view = Match.viewFor(match, userId)
			if view then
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
	local ids = {}
	playing = {}
	while #waiting > 0 and #ids < RoundRules.MAX_PLAYERS do
		local player = table.remove(waiting, 1)
		table.insert(ids, player.UserId)
		playing[player.UserId] = player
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
	})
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
	playing = {}
	sendLobby()
end

local function updateLobby()
	if #waiting < RoundRules.MIN_PLAYERS then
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

local function update()
	if not match then
		updateLobby()
		return
	end
	Match.step(match)
	sendMatch()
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
	lastMessage[player] = nil
	filtering[player] = nil
	local index = table.find(waiting, player)
	if index then
		table.remove(waiting, index)
		sendLobby()
	elseif playing[player.UserId] == player then
		playing[player.UserId] = nil
		if match then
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

-- Returns text that is safe to show, or nil.
local function filterText(player, text)
	local ok, result = pcall(function()
		local filtered = TextService:FilterStringAsync(text, player.UserId, Enum.TextFilterContext.PublicChat)
		return filtered:GetNonChatStringForBroadcastAsync()
	end)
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
	if player.Parent == Players and not tooFast(player, "join", MESSAGE_GAP) then
		addPlayer(player)
	end
end)

-- Start ------------------------------------------------------------------------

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
