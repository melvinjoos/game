-- What a test player wants to do. No Roblox calls, so it can be tested on a PC.
-- No cheating: this file only gets the view of that one player (Match.viewFor), a random
-- function and one made-up answer. The server does the wish through the same checks as for a real player.
local Bots = {}

Bots.PLAYERS = 6 -- a match in Studio is filled up to this number
-- Ids that no real player can have: real ids are above 0, Studio's local test server uses -1, -2 and so on.
Bots.LIST = {
	{ id = -1000001, name = "Test Ada" },
	{ id = -1000002, name = "Test Ben" },
	{ id = -1000003, name = "Test Cleo" },
	{ id = -1000004, name = "Test Dan" },
	{ id = -1000005, name = "Test Eva" },
}

-- Seconds { least, most } before a test player acts. The same for the truth teller and the liars.
local DELAY = {
	think = { 3, 9 },
	present = { 4, 5 },
	reveal = { 6, 8 }, -- the swing of the last smash is over by then
	tie = { 4, 5 },
}

local function hiddenItems(view)
	local hidden = {}
	for item, state in ipairs(view.tie.items) do
		if state == "hidden" then
			table.insert(hidden, item)
		end
	end
	return hidden
end

-- Changes each time there is something new to do. One delay is drawn for each situation.
function Bots.situation(view)
	local tie = view.tie
	return table.concat({
		view.phase,
		view.round,
		view.presenter or 0,
		view.smashed and #view.smashed or 0,
		tie and tie.turn or 0,
		tie and #hiddenItems(view) or 0,
	}, " ")
end

function Bots.delay(view, random)
	local range = DELAY[view.phase]
	if not range then
		return 0
	end
	return range[1] + (range[2] - range[1]) * (random(101) - 1) / 100
end

local wishes = {}

function wishes.think(view, fakeAnswer)
	if view.role == "guesser" then
		return nil
	end
	for _, player in ipairs(view.players) do
		if player.id == view.you and player.answered then
			return nil
		end
	end
	local text = fakeAnswer
	if view.role == "truth" then
		text = view.realAnswer
	end
	return text and { "answer", text } or nil
end

function wishes.present(view)
	return view.presenter == view.you and { "done" } or nil
end

function wishes.reveal(view, _, random)
	if view.role ~= "guesser" then
		return nil
	elseif #view.smashed >= 2 and random(3) == 1 then
		return { "stop" }
	end
	local open = {}
	for _, player in ipairs(view.players) do
		if player.id ~= view.guesser and not player.revealed then
			table.insert(open, player.id)
		end
	end
	return #open > 0 and { "reveal", open[random(#open)] } or { "stop" }
end

function wishes.tie(view, _, random)
	if view.tie.turn ~= view.you then
		return nil
	end
	local hidden = hiddenItems(view)
	return { "tie", hidden[random(#hidden)] }
end

-- Returns nil or { action, value }. random(n) gives a whole number from 1 to n.
function Bots.wish(view, fakeAnswer, random)
	local wish = wishes[view.phase]
	return wish and wish(view, fakeAnswer, random)
end

return Bots
