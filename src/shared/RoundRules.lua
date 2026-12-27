-- The rules of one match. No Roblox calls here, so it can be tested on a PC.
-- Only the server may run this: `real` (who tells the truth) must never be sent
-- to the guesser before that player is revealed.
local RoundRules = {}

RoundRules.MIN_PLAYERS = 4
RoundRules.MAX_PLAYERS = 10
RoundRules.THINK_SECONDS = 15
RoundRules.TIE_ITEMS = 9

-- 4 or 5 players: everybody guesses twice. 6 to 10: once.
function RoundRules.turnsPerPlayer(count)
	assert(count >= RoundRules.MIN_PLAYERS and count <= RoundRules.MAX_PLAYERS, "4 to 10 players")
	return count <= 5 and 2 or 1
end

-- players: list of ids. random(n) returns a whole number from 1 to n.
function RoundRules.newRound(players, guesser, random)
	local round = { guesser = guesser, tellers = {}, revealed = {}, fakesFound = 0, over = false }
	for _, id in ipairs(players) do
		if id ~= guesser then
			table.insert(round.tellers, id)
		end
	end
	assert(#round.tellers == #players - 1, "the guesser must be one of the players")
	round.real = round.tellers[random(#round.tellers)]
	return round
end

local function isTeller(round, id)
	for _, teller in ipairs(round.tellers) do
		if teller == id then
			return true
		end
	end
	return false
end

-- Returns "fake", "real_early" or "real_last"; or nil and a reason when not allowed.
function RoundRules.reveal(round, by, target)
	if round.over then
		return nil, "round is over"
	elseif by ~= round.guesser then
		return nil, "not the guesser"
	elseif not isTeller(round, target) then
		return nil, "not a teller"
	elseif round.revealed[target] then
		return nil, "already revealed"
	end
	round.revealed[target] = true
	if target ~= round.real then
		round.fakesFound = round.fakesFound + 1
		return "fake"
	end
	round.over = true
	round.ending = round.fakesFound == #round.tellers - 1 and "real_last" or "real_early"
	return round.ending
end

function RoundRules.stop(round, by)
	if round.over then
		return nil, "round is over"
	elseif by ~= round.guesser then
		return nil, "not the guesser"
	end
	round.over = true
	round.ending = "stopped"
	return "stopped"
end

-- Points of a finished round, by player id.
function RoundRules.score(round)
	assert(round.over, "round is still going")
	local points = {}
	if round.ending == "real_early" then
		points[round.guesser] = 0
	elseif round.ending == "real_last" then
		points[round.guesser] = round.fakesFound + 1
	else
		points[round.guesser] = round.fakesFound
	end
	for _, id in ipairs(round.tellers) do
		if id == round.real then
			-- 1 point for each fake still standing. Found last or not at all: 0.
			points[id] = round.revealed[id] and #round.tellers - 1 - round.fakesFound or 0
		else
			points[id] = round.revealed[id] and 0 or 1
		end
	end
	return points
end

-- All players with the highest total. More than one means a tie-break.
function RoundRules.leaders(players, totals)
	local best, list = -math.huge, {}
	for _, id in ipairs(players) do
		local total = totals[id] or 0
		if total > best then
			best, list = total, { id }
		elseif total == best then
			table.insert(list, id)
		end
	end
	return list
end

-- Tie-break: 9 items, one is real. Tied players reveal in turn; the real one wins.
function RoundRules.newTie(tied, random)
	return { tied = tied, turn = 1, real = random(RoundRules.TIE_ITEMS), revealed = {} }
end

-- Returns "fake" or "win"; or nil and a reason when not allowed.
function RoundRules.revealTie(tie, by, item)
	if tie.winner then
		return nil, "tie is over"
	elseif by ~= tie.tied[tie.turn] then
		return nil, "not your turn"
	elseif type(item) ~= "number" or item % 1 ~= 0 or item < 1 or item > RoundRules.TIE_ITEMS then
		return nil, "no such item"
	elseif tie.revealed[item] then
		return nil, "already revealed"
	end
	tie.revealed[item] = true
	if item == tie.real then
		tie.winner = by
		return "win"
	end
	tie.turn = tie.turn % #tie.tied + 1
	return "fake"
end

return RoundRules
