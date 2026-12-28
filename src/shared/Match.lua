-- One whole match as a state machine. No Roblox calls, so it can be tested on a PC.
-- Only the server may run this. Clients get nothing but the result of viewFor.
--
-- Phases: question > think > present > reveal > score > (next guesser) > tie > end
local Match = {}

Match.SECONDS = {
	question = 6,
	think = 15,
	present = 15, -- for each teller
	silent = 3, -- instead of present, for a teller without an answer
	reveal = 30, -- for each choice of the guesser
	score = 10, -- the last swing of the hammer takes 2.5 of them
	tie = 12, -- for each pick
}
-- Extra time for answers that were sent on time but are still in the text filter.
-- Players see 0 seconds left during it.
Match.GRACE_SECONDS = 2
-- New answers are still taken in the first part of it, so typing can go on until 0.
Match.LATE_SECONDS = 1
-- One blow of the hammer on the screens. No other smash, stop or pick in that time,
-- or the devices of the others would run behind.
Match.SWING_SECONDS = 2.5
Match.MAX_ANSWER_LENGTH = 80
Match.MISSED_LIMIT = 2 -- turns missed in a row before a player counts as away

local function removeFrom(list, value)
	for index, item in ipairs(list) do
		if item == value then
			table.remove(list, index)
			return index
		end
	end
	return nil
end

local function contains(list, value)
	for _, item in ipairs(list) do
		if item == value then
			return true
		end
	end
	return false
end

local function shuffled(list, random)
	local copy = {}
	for index, item in ipairs(list) do
		copy[index] = item
	end
	for index = #copy, 2, -1 do
		local other = random(index)
		copy[index], copy[other] = copy[other], copy[index]
	end
	return copy
end

-- Text -----------------------------------------------------------------------

-- Lists of { first, last } code points.
local INVISIBLE = {
	{ 0xAD, 0xAD }, { 0x34F, 0x34F }, { 0x61C, 0x61C }, { 0x115F, 0x1160 }, { 0x180B, 0x180F },
	{ 0x200B, 0x200F }, { 0x202A, 0x202E }, { 0x2060, 0x206F }, { 0x2800, 0x2800 }, { 0x3164, 0x3164 },
	{ 0xFE00, 0xFE0F }, { 0xFEFF, 0xFEFF }, { 0xFFA0, 0xFFA0 }, { 0xE0000, 0xE0FFF },
}
local SPACES = {
	{ 0x85, 0x85 }, { 0xA0, 0xA0 }, { 0x1680, 0x1680 }, { 0x2000, 0x200A },
	{ 0x2028, 0x2029 }, { 0x202F, 0x202F }, { 0x205F, 0x205F }, { 0x3000, 0x3000 },
}
-- Letters that can look like a-z: phonetic, Greek, Cyrillic, Armenian, Cherokee, circled, wide, maths.
local LOOKALIKES = {
	{ 0x250, 0x2AF }, { 0x370, 0x58F }, { 0x13A0, 0x13FF }, { 0x1D00, 0x1DBF }, { 0x1F00, 0x1FFF },
	{ 0x24B6, 0x24E9 }, { 0xFF01, 0xFF5E }, { 0x1D400, 0x1D7FF },
}
local APOSTROPHES = { { 0xB4, 0xB4 }, { 0x2BC, 0x2BC }, { 0x2018, 0x2019 }, { 0x201B, 0x201B }, { 0x2032, 0x2032 } }
-- Quotes, dashes, dots, arrows and emoji.
local SYMBOLS = { { 0xA1, 0xA9 }, { 0xAB, 0xB1 }, { 0xB6, 0xB8 }, { 0xBB, 0xBB }, { 0xBF, 0xBF }, { 0x2010, 0x2BFF }, { 0x1F000, 0x1FAFF } }

local function inRanges(code, ranges)
	for _, range in ipairs(ranges) do
		if code >= range[1] and code <= range[2] then
			return true
		end
	end
	return false
end

-- Replaces each character of the ranges. Looks only at characters outside ASCII.
local function replaceRanges(text, ranges, new)
	return (string.gsub(text, "[\xC2-\xF4][\x80-\xBF]+", function(character)
		return inRanges(utf8.codepoint(character), ranges) and new or nil
	end))
end

-- Lower case, no apostrophes, and other symbols become spaces.
local function plainText(text)
	text = replaceRanges(string.lower(text), APOSTROPHES, "'")
	text = string.gsub(text, "['`]", "")
	text = replaceRanges(text, SYMBOLS, " ")
	return (string.gsub(text, "[%p%s]+", " "))
end

-- Returns a tidy text, or nil and a reason. Also catches text that is only ####.
function Match.cleanText(text)
	if type(text) ~= "string" then
		return nil, "not text"
	elseif #text > Match.MAX_ANSWER_LENGTH * 4 then
		return nil, "too long"
	elseif not utf8.len(text) then
		return nil, "not text"
	end
	text = replaceRanges(text, INVISIBLE, "")
	text = replaceRanges(text, SPACES, " ")
	text = string.gsub(text, "[%c%s]+", " ")
	text = string.gsub(text, "^ ", "")
	text = string.gsub(text, " $", "")
	if replaceRanges(text, LOOKALIKES, "") ~= text then
		return nil, "only plain letters"
	elseif not string.find(plainText(text), "%S") then
		return nil, "empty"
	elseif utf8.len(text) > Match.MAX_ANSWER_LENGTH then
		return nil, "too long"
	end
	return text
end

local ARTICLES = { a = true, an = true, the = true }

-- Words without a last s, so koala and koalas are the same.
local function plainWords(text)
	local words = {}
	for word in string.gmatch(plainText(text), "%S+") do
		table.insert(words, #word > 2 and string.match(word, "^(.*)s$") or word)
	end
	return words
end

-- Do the words from `index` on spell the target? Spaces and articles do not count.
local function spells(words, index, target)
	if target == "" then
		return true
	end
	local word = words[index]
	if not word then
		return false
	elseif string.sub(target, 1, #word) == word and spells(words, index + 1, string.sub(target, #word + 1)) then
		return true
	end
	return ARTICLES[word] == true and spells(words, index + 1, target)
end

-- True when the text has the real answer in it, as whole words. "ko ala" and "koalas"
-- count as koala. It does not catch every spelling mistake.
local function saysRealAnswer(text, real)
	local realWords, kept = plainWords(real), {}
	for _, word in ipairs(realWords) do
		if not ARTICLES[word] then
			table.insert(kept, word)
		end
	end
	local target = table.concat(#kept > 0 and kept or realWords)
	local words = plainWords(text)
	for first = 1, #words do
		if spells(words, first, target) then
			return true
		end
	end
	return false
end

-- Returns a function that gives the next question. Keep one for the whole life of the
-- server. All questions are used before one returns, and never soon after its last time.
function Match.newQuestionPool(questions, random)
	assert(#questions > 0, "no questions")
	local order, index = shuffled(questions, random), 0
	return function()
		index = index + 1
		if index > #order then
			-- The half that was used longest ago goes first again.
			local halves = { {}, {} }
			for place, question in ipairs(order) do
				table.insert(halves[place <= #order / 2 and 1 or 2], question)
			end
			order, index = {}, 1
			for _, half in ipairs(halves) do
				for _, question in ipairs(shuffled(half, random)) do
					table.insert(order, question)
				end
			end
		end
		return order[index]
	end
end

-- The same form for every story: a capital at the start, and no full stop, comma or ! at the end.
-- The real answer is filled in tidily and most made-up ones are typed in a hurry: that would show.
local function sameForm(text)
	text = string.gsub(text, "[%.,!%s]+$", "")
	return (string.gsub(text, "^%l", string.upper))
end

-- Phases -------------------------------------------------------------------

local function enter(match, phase, seconds)
	seconds = seconds or Match.SECONDS[phase]
	match.phase = phase
	match.deadline = seconds and match.clock() + seconds or nil
	match.version = match.version + 1
end

local function finish(match, winners, reason)
	match.winners = winners
	match.endReason = reason
	enter(match, "end")
end

local function missedTurn(match, id)
	match.missed[id] = (match.missed[id] or 0) + 1
end

local function didSomething(match, id)
	match.missed[id] = 0
end

local function startRound(match)
	local guesser = table.remove(match.queue, 1)
	match.roundNumber = match.roundNumber + 1
	match.round = match.rules.newRound(match.players, guesser, match.random)
	match.question = match.nextQuestion()
	match.answers = {}
	match.presented = {}
	match.presenter = nil
	match.roundPoints = nil
	match.ending = nil
	match.smashed = {} -- oldest first
	match.stands = {} -- stays the same in this round, also when somebody leaves
	for index, id in ipairs(match.round.tellers) do
		match.stands[id] = match.standOrder and match.standOrder[index] or index
	end
	enter(match, "question")
end

local function afterRounds(match)
	local leaders = match.rules.leaders(match.players, match.totals)
	if #leaders <= 1 then
		finish(match, leaders, "finished")
	else
		match.tie = match.rules.newTie(shuffled(leaders, match.random), match.random)
		enter(match, "tie")
	end
end

local function nextPresenter(match)
	match.presenter = table.remove(match.toPresent, 1)
	if match.presenter == nil then
		enter(match, "reveal")
	else
		match.presented[match.presenter] = true
		enter(match, "present", not match.answers[match.presenter] and Match.SECONDS.silent or nil)
	end
end

local function startPresenting(match)
	for _, id in ipairs(match.round.tellers) do
		if not match.answers[id] then
			missedTurn(match, id)
		end
	end
	match.toPresent = shuffled(match.round.tellers, match.random)
	nextPresenter(match)
end

local function startPresentingWhenAllAnswered(match)
	for _, id in ipairs(match.round.tellers) do
		if not match.answers[id] then
			return
		end
	end
	startPresenting(match)
end

-- A teller without an answer gets no points. If that was the truth teller, the guesser
-- could not know, so revealing that player costs nothing.
local function scoreRound(match)
	local round = match.round
	local points = match.rules.score(round)
	for _, id in ipairs(round.tellers) do
		if not match.answers[id] then
			points[id] = 0
			if id == round.real and round.ending == "real_early" then
				points[round.guesser] = round.fakesFound
			end
		end
	end
	match.roundPoints = points
	match.ending = round.ending
	for _, id in ipairs(match.players) do
		match.totals[id] = match.totals[id] + (match.roundPoints[id] or 0)
	end
	enter(match, "score")
end

-- The round cannot go on: nobody gets points.
local function cancelRound(match, ending)
	match.round.over = true
	match.presenter = nil
	match.ending = ending
	enter(match, "score")
end

local function startSwing(match)
	match.swingUntil = match.clock() + Match.SWING_SECONDS
end

-- Seconds until the hammer is down again, 0 when nobody swings it.
function Match.swingLeft(match)
	return math.max(0, match.swingUntil - match.clock())
end

local function pickTieItem(match, by, item)
	local result, reason = match.rules.revealTie(match.tie, by, item)
	if result then
		match.tiePicker, match.tiePicked = by, item
		startSwing(match)
	end
	if result == "win" then
		finish(match, { by }, "finished")
	elseif result then
		enter(match, "tie")
	end
	return result, reason
end

local function randomTieItem(match)
	local hidden = {}
	for item = 1, match.rules.TIE_ITEMS do
		if not match.tie.revealed[item] then
			table.insert(hidden, item)
		end
	end
	return hidden[match.random(#hidden)]
end

-- What happens when the time of a phase is up.
local onTimeUp = {
	question = function(match)
		enter(match, "think")
		match.deadline = match.deadline + Match.GRACE_SECONDS
	end,
	think = startPresenting,
	present = nextPresenter,
	reveal = function(match)
		missedTurn(match, match.round.guesser)
		match.rules.stop(match.round, match.round.guesser)
		scoreRound(match)
	end,
	score = function(match)
		if #match.queue > 0 then
			startRound(match)
		else
			afterRounds(match)
		end
	end,
	tie = function(match)
		pickTieItem(match, match.tie.tied[match.tie.turn], randomTieItem(match))
	end,
}

-- Public ---------------------------------------------------------------------

-- options: rules, clock() in seconds, random(n) from 1 to n, players (ids),
-- nextQuestion() from Match.newQuestionPool, standOrder (which stands to use first; default 1, 2, 3...),
-- first (only for the test in Studio: this player guesses first)
function Match.new(options)
	local turns = options.rules.turnsPerPlayer(#options.players)
	local match = {
		rules = options.rules,
		clock = options.clock,
		random = options.random,
		players = shuffled(options.players, options.random),
		nextQuestion = options.nextQuestion,
		standOrder = options.standOrder,
		roundNumber = 0,
		totals = {},
		queue = {}, -- who guesses in the next rounds
		missed = {}, -- [id] = turns missed in a row
		swingUntil = -math.huge, -- see Match.swingLeft
		tiePicker = nil, -- who picked last in the tie-break
		tiePicked = nil, -- and which item
		version = 0, -- goes up with each change, so the server knows when to send
	}
	for _, id in ipairs(match.players) do
		match.totals[id] = 0
	end
	local order = { table.unpack(match.players) }
	if options.first and removeFrom(order, options.first) then
		table.insert(order, 1, options.first)
	end
	for _ = 1, turns do
		for _, id in ipairs(order) do
			table.insert(match.queue, id)
		end
	end
	startRound(match)
	return match
end

-- Call this often. Moves on when the time is up.
function Match.step(match)
	if match.deadline and match.clock() >= match.deadline then
		onTimeUp[match.phase](match)
		return true
	end
	return false
end

local function checkTurn(match, by)
	Match.step(match)
	if match.phase ~= "think" then
		return nil, "not now"
	elseif not contains(match.round.tellers, by) then
		return nil, "not a teller"
	elseif match.answers[by] then
		return nil, "already answered"
	end
	return true
end

local function checkText(match, by, text)
	local clean, reason = Match.cleanText(text)
	if not clean then
		return nil, reason
	end
	local isTrue = saysRealAnswer(clean, match.question.answer)
	if by == match.round.real and not isTrue then
		return nil, "must have the real answer"
	elseif by ~= match.round.real and isTrue then
		return nil, "must be made up"
	end
	return true
end

-- First step, with the text as it was typed. Returns true, or nil and a reason.
-- The rest of the grace time is only for the filter.
function Match.checkAnswer(match, by, text)
	local ok, reason = checkTurn(match, by)
	if not ok then
		return nil, reason
	elseif match.clock() >= match.deadline - Match.GRACE_SECONDS + Match.LATE_SECONDS then
		return nil, "not now"
	end
	didSomething(match, by) -- a refused text is a try too
	return checkText(match, by, text)
end

-- Second step, after checkAnswer said yes. text must be filtered: everybody will see it.
function Match.submitAnswer(match, by, text)
	local ok, reason = checkTurn(match, by)
	if not ok then
		return nil, reason
	elseif not checkText(match, by, text) then
		return nil, "type again" -- the filter took out too much
	end
	match.answers[by] = sameForm(Match.cleanText(text))
	match.version = match.version + 1
	startPresentingWhenAllAnswered(match)
	return true
end

-- True for a player who missed the last turns. The lobby should not take them along.
function Match.isAway(match, id)
	return (match.missed[id] or 0) >= Match.MISSED_LIMIT
end

function Match.donePresenting(match, by)
	Match.step(match)
	if match.phase ~= "present" then
		return nil, "not now"
	elseif by ~= match.presenter then
		return nil, "not your turn"
	end
	didSomething(match, by)
	nextPresenter(match)
	return true
end

function Match.reveal(match, by, target)
	Match.step(match)
	if match.phase ~= "reveal" or Match.swingLeft(match) > 0 then
		return nil, "not now"
	end
	local result, reason = match.rules.reveal(match.round, by, target)
	if result then
		didSomething(match, by)
		startSwing(match)
		table.insert(match.smashed, {
			id = target,
			stand = match.stands[target],
			result = result == "fake" and "fake" or "real",
		})
	end
	if result == "fake" then
		enter(match, "reveal")
	elseif result then
		scoreRound(match)
	end
	return result, reason
end

function Match.stop(match, by)
	Match.step(match)
	if match.phase ~= "reveal" or Match.swingLeft(match) > 0 then
		return nil, "not now"
	end
	local result, reason = match.rules.stop(match.round, by)
	if result then
		didSomething(match, by)
		scoreRound(match)
	end
	return result, reason
end

function Match.pickTie(match, by, item)
	Match.step(match)
	if match.phase ~= "tie" or Match.swingLeft(match) > 0 then
		return nil, "not now"
	end
	local result, reason = pickTieItem(match, by, item)
	if result then
		didSomething(match, by)
	end
	return result, reason
end

local function leaveTie(match, id)
	local tie = match.tie
	local index = removeFrom(tie.tied, id)
	if not index then
		return
	elseif #tie.tied == 1 then
		tie.winner = tie.tied[1]
		finish(match, { tie.winner }, "finished")
	elseif index < tie.turn then
		tie.turn = tie.turn - 1
	elseif index == tie.turn then
		tie.turn = (index - 1) % #tie.tied + 1
		enter(match, "tie")
	end
end

local function leaveRound(match, id)
	local round = match.round
	if id == round.guesser then
		cancelRound(match, "guesser_left")
	elseif id == round.real then
		-- Not the guesser's fault: the same player guesses again with a new question.
		table.insert(match.queue, 1, round.guesser)
		cancelRound(match, "truth_left")
	elseif not round.revealed[id] then
		-- A liar who was already found stays in the round, so the guesser keeps that point.
		removeFrom(round.tellers, id)
		if match.phase == "think" then
			startPresentingWhenAllAnswered(match)
		elseif match.phase == "present" then
			removeFrom(match.toPresent, id)
			if match.presenter == id then
				nextPresenter(match)
			end
		end
	end
end

function Match.leave(match, id)
	Match.step(match)
	if not removeFrom(match.players, id) then
		return false
	end
	match.version = match.version + 1
	while removeFrom(match.queue, id) do
	end
	local allPlayed = match.phase == "score" and #match.queue == 0
	if match.phase == "end" then
		return true
	elseif match.phase == "tie" then
		leaveTie(match, id)
	elseif #match.players < match.rules.MIN_PLAYERS and not allPlayed then
		finish(match, match.rules.leaders(match.players, match.totals), "not_enough_players")
	elseif match.phase ~= "score" then
		leaveRound(match, id)
	end
	return true
end

-- The items of the tie-break. The real one is only told when a player found it.
local function tieView(match, withTurn)
	local tie = match.tie
	local view = { tied = {}, items = {} }
	if withTurn then
		view.turn = tie.tied[tie.turn]
	end
	for index, id in ipairs(tie.tied) do
		view.tied[index] = id
	end
	for item = 1, match.rules.TIE_ITEMS do
		view.items[item] = not tie.revealed[item] and "hidden" or item == tie.real and "real" or "fake"
	end
	return view
end

-- Everything one player may know, as a fresh table. Lists only, no tables with
-- ids as keys, because remotes break those.
function Match.viewFor(match, viewer)
	if not contains(match.players, viewer) then
		return nil
	end
	local phase, round = match.phase, match.round
	local inRound = phase ~= "tie" and phase ~= "end"
	local roundOver = phase == "score"
	local view = { phase = phase, you = viewer, round = match.roundNumber, players = {} }

	if match.deadline then
		local left = match.deadline - match.clock()
		if phase == "think" then
			left = left - Match.GRACE_SECONDS
		end
		view.secondsLeft = math.max(0, left)
	end

	local ready = match.answers[viewer] and 1 or 0
	for _, id in ipairs(match.players) do
		local entry = { id = id, total = match.totals[id], stand = match.stands[id] }
		if inRound then
			if phase ~= "think" or id == viewer then
				-- Who is ready first is a hint: the truth teller has nothing to invent.
				entry.answered = match.answers[id] ~= nil
			elseif match.answers[id] then
				ready = ready + 1
			end
			-- presented without an answer: that player typed nothing, liar or not
			entry.presented = match.presented[id] == true
			if id == viewer or entry.presented then
				entry.answer = match.answers[id]
			end
			if id ~= round.guesser and (roundOver or round.revealed[id]) then
				entry.revealed = id == round.real and "real" or "fake"
			end
			if roundOver and match.roundPoints then
				entry.points = match.roundPoints[id]
			end
		end
		table.insert(view.players, entry)
	end

	if inRound then
		view.roundsLeft = #match.queue
		view.ready = phase == "think" and ready or nil -- how many have answered, without names
		view.guesser = round.guesser
		view.presenter = match.presenter
		view.question = match.question.question
		view.role = viewer == round.guesser and "guesser" or viewer == round.real and "truth" or "liar"
		view.ending = match.ending
		view.smashed = {}
		for index, smash in ipairs(match.smashed) do
			view.smashed[index] = { id = smash.id, stand = smash.stand, result = smash.result }
		end
		if roundOver or (phase ~= "question" and viewer ~= round.guesser) then
			view.realAnswer = match.question.answer
		end
	elseif phase == "tie" then
		view.tie = tieView(match, true)
	else
		view.endReason = match.endReason
		view.tie = match.tie and tieView(match, false) or nil
		view.winners = {}
		for index, id in ipairs(match.winners) do
			view.winners[index] = id
		end
	end
	return view
end

return Match
