-- Start of the client: listens to the server, shows the screens and sends wishes. It decides nothing.
local GuiService = game:GetService("GuiService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local StarterGui = game:GetService("StarterGui")
local UserInputService = game:GetService("UserInputService")
local Workspace = game:GetService("Workspace")

local ViewLogic = require(script.Parent:WaitForChild("ViewLogic"))
local Hud = require(script.Parent:WaitForChild("Hud"))
local Panels = require(script.Parent:WaitForChild("Panels"))
local Props = require(script.Parent:WaitForChild("Props"))
local Shots = require(script.Parent:WaitForChild("Shots"))
local Swing = require(script.Parent:WaitForChild("Swing"))

local MESSAGE_SECONDS = 4 -- how long a short message in the lobby stays
local LOCK_SECONDS = 1 -- a pressed button waits this long for the server
local SEND_SECONDS = 6 -- the same for an answer: the text filter can be slow

local player = Players.LocalPlayer
local remotes -- the folder

local latest = nil -- the newest view of the server
local deadline = nil -- os.clock() when its time is up
local view = nil -- the view on the screen; older than `latest` while the hammer swings
local swinging = nil -- "round" or "tie" while the hammer swings
local lockedUntil = 0
local state = { helpOpen = false, messageOpen = false, names = {} } -- see ViewLogic.screen
local typing = { text = "", waiting = false, focused = false } -- see ViewLogic.autoSend
local typingRound = nil
local helpSeen = false
local lastMessage, messageUntil = nil, 0
local coreParts = {} -- [name of a part of Roblox itself] = { on = wanted, done = what it is now }

-- Drawing ----------------------------------------------------------------------------

local function secondsLeft()
	return deadline and math.max(0, deadline - os.clock()) or nil
end

-- The clock is at 0: the server still takes what is on its way, but typing is over.
local function isTimeUp()
	return view ~= nil and view.phase == "think" and secondsLeft() == 0
end

-- Can fail in the first moments of the game, so the clock below calls this again and again.
local function applyCore()
	for name, part in pairs(coreParts) do
		if part.done ~= part.on and pcall(StarterGui.SetCoreGuiEnabled, StarterGui, Enum.CoreGuiType[name], part.on) then
			part.done = part.on
		end
	end
end

local function setRoblox(screen)
	local wanted = {
		Chat = screen.chat,
		EmotesMenu = screen.freeToMove,
		Backpack = screen.freeToMove,
		PlayerList = false, -- it would lie over the help button; our panels have the names
	}
	for name, on in pairs(wanted) do
		coreParts[name] = coreParts[name] or {}
		coreParts[name].on = on
	end
	applyCore()
	GuiService.TouchControlsEnabled = screen.freeToMove
end

local function drawPill()
	if view then
		local left = secondsLeft()
		Hud.setPill(ViewLogic.pill(view, left and math.ceil(left), swinging), view.phase)
		Panels.pillBelow = Hud.belowTopbar
	end
end

local function describe()
	state.text = typing.text
	state.message = typing.message
	state.waiting = typing.waiting
	state.timeUp = isTimeUp()
	return ViewLogic.screen(view, state)
end

local function drawLabels()
	local screen = Workspace.CurrentCamera.ViewportSize
	Hud.setLabels(ViewLogic.labels(view, ViewLogic.sizes(screen.X, screen.Y).phone))
end

local function draw()
	if not view or swinging then
		return
	end
	local screen = describe()
	setRoblox(screen)
	drawPill()
	Panels.show(screen)
	Hud.setHelp(screen.helpButton)
	drawLabels()
	Props.point(screen.shot.kind == "stand" and screen.shot.stand or nil)
	screen.shot.beside = screen.pad ~= nil
	Shots.set(screen.shot)
end

local function startTyping(text)
	typing.text = text
	typing.waiting = false
	typing.focused = false
	typing.touched, typing.typedAt = false, nil
	typing.message, typing.sent, typing.sentAt, typing.refused = nil, nil, nil, nil
end

local function updateState(new)
	if new.phase == "think" and typingRound ~= new.round then
		typingRound = new.round
		startTyping(new.role == "truth" and new.realAnswer or "")
	elseif new.phase ~= "think" then
		typingRound = nil
		startTyping("")
	end
	if new.phase == "reveal" and new.role == "guesser" then
		state.chosen = ViewLogic.chooseStand(new, state.chosen, 0)
	else
		state.chosen = nil
	end
	if new.phase == "lobby" then
		if not helpSeen then
			helpSeen = true
			state.helpOpen = true
		end
		local message = ViewLogic.lobbyMessage(new)
		if message ~= lastMessage then
			lastMessage = message
			messageUntil = os.clock() + MESSAGE_SECONDS
			state.messageOpen = true
		end
	else
		state.helpOpen = false
		state.messageOpen = false
		lastMessage = nil
	end
end

local function playNews(news)
	local first = news[1]
	swinging = first.item and "tie" or "round"
	Panels.show({})
	Hud.setHelp(false)
	Props.point(nil)
	for _, item in ipairs(news) do
		drawPill()
		Swing.play(item, item.by and Hud.actor(item.by), function()
			Panels.hit(ViewLogic.hitWords(item.result, item.item ~= nil), item.result)
		end)
		Panels.hit(nil)
	end
	swinging = nil
end

-- Shows one new view of the server, with its new smashes first.
local function goTo(new)
	local live, old = {}, {}
	for _, item in ipairs(ViewLogic.news(view, new)) do
		table.insert(item.live and live or old, item)
	end
	Props.prepare(new)
	for _, item in ipairs(old) do
		Props.result(item)
	end
	if #live > 0 then
		-- Everything stays as it was, also the points, until the hammer is down.
		playNews(live)
	end
	view = new
	if new.phase == "score" then
		Props.showAll(new)
	end
	if new ~= latest then
		return -- a newer one came during the swing
	end
	updateState(new)
	draw()
	if new.phase == "think" and new.role == "liar" and not typing.focused
		and UserInputService.PreferredInput == Enum.PreferredInput.KeyboardAndMouse then
		typing.focused = true -- once in a round
		Panels.focusBox()
	end
end

local busy = false
local function catchUp()
	if busy then
		return
	end
	busy = true
	while view ~= latest do
		local new = latest
		local ok, problem = pcall(goTo, new)
		if not ok then
			-- A mistake in the picture must not stop the match on this device.
			warn("Screen: " .. tostring(problem))
			swinging = nil
			view = new
		end
	end
	busy = false
end

-- Wishes ------------------------------------------------------------------------------

local function lock()
	lockedUntil = os.clock() + LOCK_SECONDS
	Panels.setLocked(true)
end

local function sendAnswer()
	if typing.waiting or view.phase ~= "think" or not string.find(typing.text, "%S") then
		if view.phase == "think" and not typing.waiting then
			typing.message = ViewLogic.reasonWords("empty")
			draw()
		end
		return
	end
	typing.waiting = true
	typing.sent = typing.text
	typing.sentAt = os.clock()
	remotes.SubmitAnswer:FireServer(typing.text)
	draw()
end

local function choose(stand)
	if state.chosen ~= stand then
		state.chosen = stand
		draw()
	end
end

local actions = {
	send = sendAnswer,
	done = function()
		lock()
		remotes.DonePresenting:FireServer()
	end,
	smash = function()
		local entry = ViewLogic.atStand(view, state.chosen)
		if entry then
			lock()
			remotes.Reveal:FireServer(entry.id)
		end
	end,
	stop = function()
		lock()
		remotes.Stop:FireServer()
	end,
	pick = function(number)
		lock()
		remotes.PickTieItem:FireServer(number)
	end,
	join = function()
		lock()
		remotes.JoinLobby:FireServer()
	end,
	previous = function()
		choose(ViewLogic.chooseStand(view, state.chosen, -1))
	end,
	next = function()
		choose(ViewLogic.chooseStand(view, state.chosen, 1))
	end,
	closeHelp = function()
		state.helpOpen = false
		messageUntil = os.clock() + MESSAGE_SECONDS
		draw()
	end,
}

local function act(name, value)
	if view and not swinging then
		Swing.sound("button")
		actions[name](value)
	end
end

local function onType(text)
	if text ~= typing.text then
		typing.text = text
		typing.touched, typing.typedAt = true, os.clock()
		if typing.message then
			typing.message = nil
			draw()
		end
	end
end

-- Input beside the buttons ----------------------------------------------------------------

local function choosing()
	return view ~= nil and not swinging and view.phase == "reveal" and view.role == "guesser"
end

local STEP_KEYS = {
	[Enum.KeyCode.Q] = "previous",
	[Enum.KeyCode.ButtonL1] = "previous",
	[Enum.KeyCode.E] = "next",
	[Enum.KeyCode.ButtonR1] = "next",
}

-- A tap on a treasure chooses it. In the tie-break it takes that one.
local function tap(position)
	local ray = Workspace.CurrentCamera:ScreenPointToRay(position.X, position.Y)
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Include
	params.FilterDescendantsInstances = { Props.folder() }
	local hit = Workspace:Raycast(ray.Origin, ray.Direction * 80, params)
	local kind, number
	if hit then
		kind, number = Props.find(hit.Instance)
	end
	if kind == "stand" and choosing() then
		local entry = ViewLogic.atStand(view, number)
		if entry and not entry.revealed then
			choose(number)
		end
	elseif kind == "item" and view.phase == "tie" and view.tie.turn == view.you and os.clock() >= lockedUntil then
		act("pick", number)
	end
end

UserInputService.InputBegan:Connect(function(input, used)
	if used or not view or swinging then
		return
	end
	local step = STEP_KEYS[input.KeyCode]
	if step and choosing() then
		act(step)
	end
end)

-- For touch and mouse. Not called when a button was under it.
UserInputService.InputEnded:Connect(function(input, used)
	local kind = input.UserInputType
	if not used and view and not swinging and (kind == Enum.UserInputType.MouseButton1 or kind == Enum.UserInputType.Touch) then
		tap(input.Position)
	end
end)

UserInputService:GetPropertyChangedSignal("PreferredInput"):Connect(Panels.focus)

local function keyboardChanged()
	Panels.setTyping(UserInputService.OnScreenKeyboardVisible)
end
UserInputService:GetPropertyChangedSignal("OnScreenKeyboardVisible"):Connect(keyboardChanged)

-- Start ----------------------------------------------------------------------------------

local playerGui = player:WaitForChild("PlayerGui")
Props.start()
Hud.start(playerGui, function()
	state.helpOpen = true
	draw()
end)
Panels.start(playerGui, act, onType)
Shots.start(function()
	return Panels.covered(Hud.topbarHeight())
end)

player.CharacterAdded:Connect(function(character)
	character:WaitForChild("Humanoid", 5)
	draw()
end)

local function resized()
	if view and not swinging then
		drawPill()
		Panels.redraw(describe())
	end
end
Workspace.CurrentCamera:GetPropertyChangedSignal("ViewportSize"):Connect(resized)

remotes = ReplicatedStorage:WaitForChild("Remotes")
for _, name in ipairs({ "SubmitAnswer", "DonePresenting", "Reveal", "Stop", "PickTieItem", "JoinLobby" }) do
	remotes:WaitForChild(name)
end

remotes:WaitForChild("AnswerResult").OnClientEvent:Connect(function(ok, reason)
	typing.waiting = false
	if not ok then
		-- The text stays in the box.
		if reason ~= "too fast" then
			typing.refused = typing.sent
		end
		typing.message = ViewLogic.reasonWords(reason)
	end
	draw()
	if not ok and UserInputService.PreferredInput == Enum.PreferredInput.KeyboardAndMouse then
		Panels.focusBox()
	end
end)

remotes:WaitForChild("State").OnClientEvent:Connect(function(new)
	latest = new
	if not new.players then
		state.names = {}
	end
	for _, entry in ipairs(new.players or {}) do
		state.names[entry.id] = entry.name -- stays when the player leaves
	end
	deadline = new.secondsLeft and os.clock() + new.secondsLeft or nil
	lockedUntil = 0
	Panels.setLocked(false)
	catchUp()
end)
remotes.JoinLobby:FireServer() -- "I am here": the countdown began while the game was still loading

-- The clock, the automatic answer and everything that ends by itself.
while true do
	task.wait(0.1)
	local now = os.clock()
	applyCore()
	if lockedUntil > 0 and now >= lockedUntil then
		lockedUntil = 0
		Panels.setLocked(false)
	end
	if view and not swinging then
		local below = Panels.pillBelow
		drawPill()
		if Panels.pillBelow ~= below then
			resized() -- the panels move with the pill
		end
		if typing.waiting and now - typing.sentAt > SEND_SECONDS then
			typing.waiting = false
			draw()
		elseif view == latest and ViewLogic.autoSend(view, typing, secondsLeft(), now) then
			sendAnswer()
		end
		if isTimeUp() and not state.timeUp then
			draw()
		end
		if state.messageOpen and now >= messageUntil and not state.helpOpen then
			state.messageOpen = false
			draw()
		end
		if ViewLogic.inMatch(view.phase) then
			drawLabels() -- a character can come late
		end
	end
end
