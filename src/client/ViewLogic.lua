-- What is on the screen: a view of the server goes in, a plain description comes out.
-- No Roblox calls, so it can be tested on a PC. It only knows what the server sent.
local ViewLogic = {}

ViewLogic.MAX_LETTERS = 80
ViewLogic.HUD_SHARE = 0.036 -- of the screen, for everything that is always visible
ViewLogic.PILL_HEIGHT = 40
ViewLogic.HELP_SIZE = 44
ViewLogic.SWING_SECONDS = 2.5
ViewLogic.HIT_SECONDS = 0.85
ViewLogic.HINT_SECONDS = 5 -- the clock gets the hint colour

local IN_ROUND = { question = true, think = true, present = true, reveal = true }

-- Sizes ------------------------------------------------------------------------

-- Roblox text sizes are the height of a whole line. The letters are about 0.8 of that,
-- so 15 is the smallest one that is still 12 px in the usual way of counting.
function ViewLogic.sizes(width, height)
	local phone = math.min(width, height) < 500
	local margin = phone and 8 or 16
	return {
		phone = phone,
		margin = margin,
		panelWidth = math.min(560, width - 2 * margin),
		smallPanelWidth = math.min(phone and 340 or 420, width - 2 * margin),
		dockWidth = math.min(560, math.floor(width * 0.6)), -- stays out of the corners for the thumbs
		padding = phone and 9 or 16,
		gap = phone and 5 or 8,
		button = phone and 44 or 48,
		bigButton = 52,
		text = phone and { least = 15, small = 15, body = 18, title = 20, question = 20, answer = 22, button = 18 }
			or { least = 15, small = 18, body = 22, title = 26, question = 27, answer = 32, button = 21 },
	}
end

-- Width of the pill. With the help button beside it, both together keep to the same share.
function ViewLogic.pillWidth(width, height, withHelp)
	local area = ViewLogic.HUD_SHARE * width * height
	if withHelp then
		area = area - ViewLogic.HELP_SIZE * ViewLogic.HELP_SIZE
	end
	return math.min(360, math.floor(area / ViewLogic.PILL_HEIGHT))
end

-- Players ----------------------------------------------------------------------

function ViewLogic.player(view, id)
	for _, entry in ipairs(view.players or {}) do
		if entry.id == id then
			return entry
		end
	end
	return nil
end

-- names: [id] = name of everybody seen in this match, also of players who left.
local function nameOf(view, id, names)
	local entry = ViewLogic.player(view, id)
	return entry and entry.name or names and names[id] or "A player"
end

local function pointsText(count)
	return count == 1 and "1 point" or count .. " points"
end

function ViewLogic.inRound(phase)
	return IN_ROUND[phase] == true
end

function ViewLogic.inMatch(phase)
	return IN_ROUND[phase] == true or phase == "score" or phase == "tie"
end

-- The stands ---------------------------------------------------------------------

-- Tellers the inspector can still choose, from the lowest stand to the highest.
function ViewLogic.choices(view)
	local list = {}
	for _, entry in ipairs(view.players or {}) do
		if entry.stand and entry.id ~= view.guesser and not entry.revealed then
			table.insert(list, entry)
		end
	end
	table.sort(list, function(a, b)
		return a.stand < b.stand
	end)
	return list
end

-- step 0: keep this stand, or take the first one that is free. 1 and -1: next and previous.
function ViewLogic.chooseStand(view, current, step)
	local list = ViewLogic.choices(view)
	if #list == 0 then
		return nil
	end
	for index, entry in ipairs(list) do
		if entry.stand == current then
			return list[(index - 1 + step) % #list + 1].stand
		elseif current and entry.stand > current then
			-- the old one is gone: this is the one after it
			return step < 0 and list[(index - 2) % #list + 1].stand or entry.stand
		end
	end
	return step < 0 and list[#list].stand or list[1].stand
end

function ViewLogic.atStand(view, stand)
	for _, entry in ipairs(view.players or {}) do
		if stand and entry.stand == stand and entry.id ~= view.guesser then
			return entry
		end
	end
	return nil
end

-- News --------------------------------------------------------------------------

-- Compares two views. Returns the smashes that this client has not shown yet, oldest first.
-- live = false: we came in later, show only the result and no swing.
function ViewLogic.news(before, view)
	local list = {}
	if view.smashed then
		local sameRound = before ~= nil and before.round == view.round and before.smashed ~= nil
		for index = (sameRound and #before.smashed or 0) + 1, #view.smashed do
			local item = view.smashed[index]
			table.insert(list, {
				stand = item.stand,
				id = item.id,
				result = item.result,
				by = view.guesser,
				live = sameRound or (before ~= nil and #view.smashed == 1),
			})
		end
	elseif view.tie then
		local old = before and before.tie
		for item, state in ipairs(view.tie.items) do
			if state ~= "hidden" and not (old and old.items[item] == state) then
				table.insert(list, {
					item = item,
					result = state,
					by = old and old.turn or nil,
					live = old ~= nil and old.turn ~= nil,
				})
			end
		end
	end
	return list
end

-- The swing ----------------------------------------------------------------------

-- Turns in degrees round the line from shoulder to shoulder, at `t` seconds.
-- arm: 0 hangs down, 90 points to the front. hammer: 0 points up, -90 points to the front.
-- inwards: the hand is beside the body, so the hammer turns to the middle for the hit.
local REST, HIGH, HIT, BOUNCE = { 0, -30, 0 }, { 165, 35, 0 }, { 25, -68, 23 }, { 70, -5, 10 }
local SHELF_HITS = { { 110, -62, 26 }, { 40, -64, 26 }, { 25, -92, 23 } } -- the shelf of the tie-break, top row first

local function between(a, b, part)
	part = math.max(0, math.min(1, part))
	return a[1] + (b[1] - a[1]) * part, a[2] + (b[2] - a[2]) * part, a[3] + (b[3] - a[3]) * part
end

-- Returns arm, hammer, inwards. `result` changes nothing before the hit. row: 1 to 3 on the shelf, nil at a stand.
function ViewLogic.swingPose(t, result, row)
	local hit = SHELF_HITS[row] or HIT
	if t < 0.35 then
		local part = t / 0.35
		return between(REST, HIGH, part * part * (3 - 2 * part))
	elseif t < 0.7 then
		return HIGH[1], HIGH[2], HIGH[3]
	elseif t < ViewLogic.HIT_SECONDS then
		local part = (t - 0.7) / 0.15
		return between(HIGH, hit, part * part)
	end
	local after = t - ViewLogic.HIT_SECONDS
	if result == "real" then
		if after < 0.18 then
			local part = after / 0.18
			return between(hit, BOUNCE, part * (2 - part))
		end
		return between(BOUNCE, REST, (after - 0.5) / 0.6)
	end
	return between(hit, REST, (after - 0.6) / 0.6)
end

-- Typing ------------------------------------------------------------------------

local REASONS = {
	["too fast"] = "Wait a moment.",
	["must have the real answer"] = "Use the real answer.",
	["must be made up"] = "That is the real one! Make up a fake.",
	["type again"] = "Try other words.",
	["not text"] = "Try other words.",
	["only plain letters"] = "Use normal letters.",
	["empty"] = "Type an answer.",
	["too long"] = "Make it shorter.",
	["already answered"] = "You are ready!",
}

function ViewLogic.reasonWords(reason)
	return REASONS[reason]
end

-- At most 80 letters. Broken text is cut to what is still good.
function ViewLogic.limitText(text)
	local count, badByte = utf8.len(text)
	if not count then
		text = string.sub(text, 1, badByte - 1)
		count = utf8.len(text)
	end
	if count > ViewLogic.MAX_LETTERS then
		text = string.sub(text, 1, utf8.offset(text, ViewLogic.MAX_LETTERS + 1) - 1)
	end
	return text
end

-- Should the text go to the server by itself now? In the last second, when the player stops typing,
-- or at the very end. Only a text that the player changed: the box of the truth teller is filled in
-- already, and if that went by itself, a player without a story would always be a liar.
-- typing: { text, touched, typedAt, refused = the last text that was refused, waiting, sentAt }
function ViewLogic.autoSend(view, typing, secondsLeft, now)
	if view.phase ~= "think" or not secondsLeft or secondsLeft > 1.2 or not typing.touched then
		return false
	elseif secondsLeft > 0.15 and now - typing.typedAt < 0.4 then
		return false -- still typing
	end
	local me = ViewLogic.player(view, view.you)
	return view.role ~= "guesser"
		and me ~= nil
		and not me.answered
		and not typing.waiting
		and string.find(typing.text or "", "%S") ~= nil
		and typing.text ~= typing.refused
		and (typing.sentAt == nil or now - typing.sentAt >= 1.05) -- the server takes 1 per second
end

-- Camera ------------------------------------------------------------------------

-- How far to look up, in studs, so that the people move down out of the panel.
-- covered: part of the screen height under the panel, from the top.
-- middle: how far below the point of the shot the people are.
function ViewLogic.lookUp(covered, fieldOfView, distance, middle)
	local half = math.tan(math.rad(fieldOfView / 2)) * distance
	return math.max(0, covered * half - middle)
end

-- Screens ------------------------------------------------------------------------

local PHASE_WORDS = {
	lobby = "Waiting",
	away = "Away",
	question = "Read",
	think = "Write",
	present = "Story",
	reveal = "Smash!",
	score = "Points",
	tie = "Tie!",
	["end"] = "The end",
}

local function line(style, text, tone)
	return { kind = "text", style = style, text = text or "", tone = tone or "text" }
end

local function button(action, text, main)
	return { action = action, text = text, main = main == true }
end

-- The answer of a player, big. Long ones a little smaller.
local function story(entry, mine)
	local answer = entry.answer
	if not answer then
		return line("answer", mine and "You have no story." or entry.name .. " has no story.")
	end
	return line((utf8.len(answer) or 0) > 50 and "title" or "answer", "“" .. answer .. "”")
end

local function countReady(view)
	return (view.ready or 0) .. " of " .. #view.players - 1
end

local HOW_TO_PLAY = {
	key = "help",
	focus = "closeHelp",
	blocks = {
		line("title", "How to play"),
		line("body", "1.  One player has the hammer."),
		line("body", "2.  Only one story is true."),
		line("body", "3.  Smash the fakes, not the real one!"),
	},
	side = button("closeHelp", "OK", true),
}

local screens = {}

function screens.lobby(view, state)
	if state.helpOpen then
		return { top = HOW_TO_PLAY }
	elseif not state.messageOpen then
		return {}
	end
	return { top = {
		key = "lobby",
		small = true,
		blocks = { line("body", ViewLogic.lobbyMessage(view)) },
	} }
end

function screens.away()
	return { top = {
		key = "away",
		small = true,
		focus = "join",
		blocks = { line("title", "Are you there?") },
		side = button("join", "I am back", true),
	} }
end

function screens.question(view)
	return { top = {
		key = "question" .. view.round,
		blocks = {
			line("question", view.question),
			line("body", view.role == "guesser" and "You have the hammer!" or "Get ready.", "hint"),
		},
	} }
end

function screens.think(view, state)
	local me = ViewLogic.player(view, view.you)
	if view.role == "guesser" then
		return { top = {
			key = "wait" .. view.round,
			blocks = {
				line("question", view.question),
				line("body", "They write their stories. " .. countReady(view), "soft"),
			},
		} }
	elseif me and me.answered then
		return { top = {
			key = "ready" .. view.round,
			small = true,
			blocks = {
				line("title", "Ready! " .. countReady(view)),
				line("body", "“" .. (me.answer or "") .. "”", "soft"),
			},
		} }
	end
	local truth = view.role == "truth"
	local send = button("send", state.waiting and "..." or "Send", true)
	send.off = state.timeUp == true
	local hint = truth and "Press Send. Act like it is a fake!" or "Make up a FAKE."
	return { top = {
		key = "write" .. view.round,
		focus = truth and "send" or "input", -- the box of the truth teller is filled in already
		blocks = {
			line("small", view.question, "soft"),
			line("title", truth and "You tell the TRUTH." or "Real answer: " .. (view.realAnswer or "")),
			{
				kind = "input",
				text = state.text or "",
				hint = truth and "The real answer" or "Type your fake here",
				off = state.timeUp == true,
				button = send,
			},
			line("body", state.timeUp and "Time is up!" or state.message or hint, "hint"),
		},
	} }
end

function screens.present(view)
	local entry = ViewLogic.player(view, view.presenter)
	if not entry then
		return {}
	end
	local mine = entry.id == view.you
	local panel = {
		key = "present" .. view.round .. ":" .. entry.id,
		blocks = {
			line("body", mine and entry.answer and "All read your story now." or entry.name, "hint"),
			story(entry, mine),
			line("small", view.question, "soft"),
		},
	}
	if mine then
		panel.focus = "done"
		panel.side = button("done", "Done", true)
	end
	return { top = panel }
end

function screens.reveal(view, state)
	if view.role ~= "guesser" then
		local own = view.role == "truth" and "You tell the truth." or "You made up a fake."
		return { top = {
			key = "watch" .. view.round,
			small = true,
			blocks = { line("body", nameOf(view, view.guesser, state.names) .. " picks a treasure..."), line("small", own, "soft") },
		} }
	end
	local entry = ViewLogic.atStand(view, state.chosen)
	if not entry then
		return {}
	end
	local found = 0
	for _, item in ipairs(view.smashed or {}) do
		found = found + (item.result == "fake" and 1 or 0)
	end
	local many = #ViewLogic.choices(view) > 1
	local previous, next = button("previous", "<"), button("next", ">")
	previous.off, next.off = not many, not many
	local buttons = { previous, button("smash", "Smash", true), next }
	if found > 0 then -- stopping with nothing is only a mistake
		local stop = button("stop", "Stop: keep " .. pointsText(found))
		stop.apart = true
		table.insert(buttons, stop)
	end
	return {
		top = {
			key = "choose" .. view.round,
			blocks = {
				line("body", entry.name, "hint"),
				story(entry),
				line("small", view.question, "soft"),
			},
		},
		dock = {
			key = "dock" .. view.round .. ":" .. #buttons,
			focus = "smash",
			buttons = buttons,
		},
	}
end

local ENDINGS = {
	stopped = function(view, names)
		return view.guesser == view.you and "You stop." or nameOf(view, view.guesser, names) .. " stops."
	end,
	real_early = "Oh no! That was real.",
	real_last = "All fakes found!",
	guesser_left = "The inspector left. No points.",
	truth_left = "A player left. We play this turn again.",
}

function screens.score(view, state)
	local ending = ENDINGS[view.ending] or ""
	local rows = {}
	for _, entry in ipairs(view.players) do
		table.insert(rows, {
			name = entry.name,
			mark = entry.id == view.guesser and "hammer" or entry.revealed,
			plus = entry.points and "+" .. entry.points or "",
			total = tostring(entry.total),
			you = entry.id == view.you,
		})
	end
	local blocks = {
		line("title", type(ending) == "function" and ending(view, state.names) or ending),
		line("body", "Real answer: " .. (view.realAnswer or ""), "hint"),
		{ kind = "rows", rows = rows },
	}
	if #rows <= 8 then -- with more there is no room for it on a phone
		local more = (view.roundsLeft or 0) > 0
		table.insert(blocks, line("small", more and "Next: round " .. view.round + 1 or "That was the last round.", "soft"))
	end
	-- the number of rows: the list is made again when somebody leaves
	return { top = { key = "score" .. view.round .. ":" .. #rows, blocks = blocks } }
end

function screens.tie(view, state)
	local mine = view.tie.turn == view.you
	if not mine then
		return { top = {
			key = "tieWatch",
			small = true,
			blocks = { line("title", "It is a tie!"), line("body", nameOf(view, view.tie.turn, state.names) .. " picks...", "soft") },
		} }
	end
	local items = {}
	for item, state in ipairs(view.tie.items) do
		items[item] = { number = item, off = state ~= "hidden" }
	end
	return {
		top = { key = "tie", small = true, blocks = { line("title", "Find the real one!") } },
		pad = { key = "pad", items = items },
	}
end

screens["end"] = function(view, state)
	local mine, names, won = false, {}, {}
	for _, id in ipairs(view.winners or {}) do
		won[id] = true
		mine = mine or id == view.you
		table.insert(names, nameOf(view, id, state.names))
	end
	local words
	if #names == 0 then
		words = "The match is over."
	elseif #names == 1 then
		words = mine and "You win!" or names[1] .. " wins!"
	else
		words = table.concat(names, ", ", 1, #names - 1) .. " and " .. names[#names] .. " win!"
	end
	local order = {}
	for index, entry in ipairs(view.players) do
		order[index] = { entry = entry, index = index }
	end
	table.sort(order, function(a, b)
		if a.entry.total ~= b.entry.total then
			return a.entry.total > b.entry.total
		elseif won[a.entry.id] ~= won[b.entry.id] then
			return won[a.entry.id] == true -- the winner of the tie-break
		end
		return a.index < b.index
	end)
	local rows, place = {}, 0
	for index, item in ipairs(order) do
		local above = order[index - 1]
		if not above or item.entry.total ~= above.entry.total or won[item.entry.id] ~= won[above.entry.id] then
			place = index
		end
		rows[index] = {
			name = place .. ".  " .. item.entry.name,
			plus = "",
			total = tostring(item.entry.total),
			you = item.entry.id == view.you,
		}
	end
	local blocks = { line("title", words) }
	if view.endReason == "not_enough_players" then
		table.insert(blocks, line("body", "Some players went away. We need 4 to play.", "soft"))
	end
	table.insert(blocks, { kind = "rows", rows = rows })
	if #rows <= 8 then
		table.insert(blocks, line("small", "Next match soon.", "soft"))
	end
	return { top = { key = "end:" .. #rows, blocks = blocks } }
end

function ViewLogic.lobbyMessage(view)
	if view.matchRunning then
		return "A match is on. You are next."
	elseif view.testPlayers then
		return "Test players join you."
	elseif view.secondsLeft or (view.waiting or 0) >= (view.needed or 4) then
		return "The match starts soon."
	end
	return "We need " .. (view.needed or 4) .. " players."
end

-- The pill at the top. secondsLeft: a whole number or nil.
function ViewLogic.pill(view, secondsLeft, swinging)
	local phase = view.phase
	local word = PHASE_WORDS[phase] or ""
	if swinging then
		return { word = swinging == "tie" and "Tie!" or "Smash!", hint = false }
	elseif phase == "lobby" then
		if secondsLeft and not view.matchRunning then
			return { word = "Start in", clock = tostring(secondsLeft), hint = false }
		end
		return { word = word .. " " .. (view.waiting or 0) .. " of " .. (view.needed or 4), hint = false }
	end
	local me = view.players and ViewLogic.player(view, view.you)
	return {
		word = word,
		clock = secondsLeft and tostring(secondsLeft) or nil,
		points = me and pointsText(me.total) or nil,
		hint = secondsLeft ~= nil and secondsLeft <= ViewLogic.HINT_SECONDS and phase ~= "score",
	}
end

-- Which camera shot belongs to this view.
function ViewLogic.shot(view, state)
	local phase = view.phase
	if phase == "tie" then
		return { kind = "tie" }
	elseif not ViewLogic.inMatch(phase) then
		return { kind = "free" }
	elseif phase == "present" then
		local entry = ViewLogic.player(view, view.presenter)
		if entry and entry.stand then
			return { kind = "stand", stand = entry.stand }
		end
	elseif phase == "reveal" and view.role == "guesser" and ViewLogic.atStand(view, state.chosen) then
		return { kind = "stand", stand = state.chosen }
	end
	return { kind = "overview" }
end

-- state: { chosen, text, message, waiting, timeUp, names, helpOpen, messageOpen }
-- Returns { top, dock, pad, shot, chat, freeToMove, helpButton }. top, dock and pad are nil when there is nothing to show.
function ViewLogic.screen(view, state)
	local make = screens[view.phase]
	local screen = make and make(view, state) or {}
	screen.shot = ViewLogic.shot(view, state)
	-- In a round a teller could type the answer there. And the chat window lies over our panels, top left.
	screen.chat = not ViewLogic.inRound(view.phase) and not screen.top and not screen.pad
	screen.freeToMove = not ViewLogic.inMatch(view.phase)
	screen.helpButton = view.phase == "lobby" and not state.helpOpen
	return screen
end

-- The word after a hit. All players see it.
function ViewLogic.hitWords(result, inTie)
	if result == "real" then
		return "REAL!"
	end
	return inTie and "FAKE!" or "FAKE! +1"
end

-- Labels over the heads. Nothing here says who is real, or who was ready first.
-- phone: no names in the score there, because they would cover the signs. The panel has the names.
function ViewLogic.labels(view, phone)
	local list = {}
	if ViewLogic.inMatch(view.phase) and not (phone and view.phase == "score") then
		for _, entry in ipairs(view.players) do
			table.insert(list, { id = entry.id, name = entry.name })
		end
	end
	return list
end

return ViewLogic
