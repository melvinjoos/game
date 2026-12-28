-- The treasures, signs and the shelf of the tie-break. Every client makes its own, so there is
-- nothing on the server to spy on. Which treasure stands where says nothing.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local Layout = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Layout"))
local ClientStandIns = require(script.Parent:WaitForChild("ClientStandIns"))

local Props = {}

local folder
local round = nil -- the round of the treasures that stand there now
local treasures = {} -- [stand] = model
local signs = {} -- [stand] = model
local shelf = nil
local items = {} -- [item] = model
local pointer = nil
local rests = {} -- pieces and other things of this round

function Props.start()
	folder = Instance.new("Folder")
	folder.Name = "LocalProps"
	folder.Parent = Workspace
end

local function clear(list)
	for key, object in pairs(list) do
		object:Destroy()
		list[key] = nil
	end
end

function Props.clear()
	clear(treasures)
	clear(signs)
	clear(items)
	clear(rests)
	if shelf then
		shelf:Destroy()
		shelf = nil
	end
	round = nil
end

-- The foot of the treasure on this stand. Its front (-Z) looks to the inspector.
function Props.standPlace(stand)
	local place, inspector = Layout.stand(stand), Layout.INSPECTOR
	local foot = Vector3.new(place[1], Layout.STAND_TOP, place[2])
	return CFrame.lookAt(foot, Vector3.new(inspector[1], Layout.STAND_TOP, inspector[2]))
end

function Props.itemPlace(item)
	local x, y, z = Layout.tieItem(item)
	return CFrame.new(x, y, z) * CFrame.Angles(0, math.pi, 0)
end

local function put(object, place)
	object:PivotTo(place)
	object.Parent = folder
	return object
end

-- Keeps something until the next round.
function Props.keep(object)
	object.Parent = folder
	table.insert(rests, object)
end

-- Sets up what belongs to this view. Shows no result.
function Props.prepare(view)
	if view.phase == "tie" then
		if not shelf then
			Props.clear()
			shelf = put(ClientStandIns.tieShelf(), CFrame.new(0, 0, 0))
			for item = 1, #view.tie.items do
				items[item] = put(ClientStandIns.tieItem(item), Props.itemPlace(item))
			end
		end
	elseif view.smashed then
		if round ~= view.round then
			Props.clear()
			round = view.round
			for _, entry in ipairs(view.players) do
				if entry.stand and entry.id ~= view.guesser then
					treasures[entry.stand] = put(ClientStandIns.treasure(Layout.treasure(entry.stand)), Props.standPlace(entry.stand))
				end
			end
		end
	elseif view.phase ~= "end" then
		Props.clear()
	end
end

local function where(news)
	return news.item and Props.itemPlace(news.item) or Props.standPlace(news.stand)
end

-- For the swing: where it is, and the names of what is needed.
function Props.target(news)
	return {
		place = where(news),
		pieces = news.item and "TieItem" or Layout.treasure(news.stand),
		small = news.item ~= nil,
	}
end

-- whole: the sign hangs over a whole treasure. Else it hangs where the broken one was.
local function placeSign(key, result, place, whole, isItem)
	local sign = ClientStandIns.sign(result)
	local up = whole and 4.7 or 2.9
	if isItem then
		sign:ScaleTo(0.6)
		up = whole and 2.5 or 1.1
	elseif key > 6 then
		-- These stands are right under the overview camera.
		sign:ScaleTo(0.6)
		up = whole and 4.1 or 2.9
	end
	signs[key] = put(sign, place * CFrame.new(0, up, 0))
end

-- What stays after a smash: the treasure is gone or whole, and there is a sign.
function Props.result(news)
	local key = news.item and "item" .. news.item or news.stand
	if signs[key] then
		return
	end
	if news.result == "fake" then
		local list = news.item and items or treasures
		local index = news.item or news.stand
		if list[index] then
			list[index]:Destroy()
			list[index] = nil
		end
	end
	placeSign(key, news.result, where(news), news.result == "real", news.item ~= nil)
end

-- In the score everybody may know it: the treasures that still stand get their sign.
function Props.showAll(view)
	for _, entry in ipairs(view.players) do
		if entry.stand and entry.revealed and not signs[entry.stand] then
			placeSign(entry.stand, entry.revealed, Props.standPlace(entry.stand), true, false)
		end
	end
end

-- The arrow over the treasure of this stand; nil: no arrow.
function Props.point(stand)
	if pointer and (not stand or not pointer.Parent) then
		pointer:Destroy()
		pointer = nil
	end
	if stand then
		pointer = pointer or ClientStandIns.pointer()
		put(pointer, Props.standPlace(stand) * CFrame.new(0, 3.5, 0))
	end
end

-- Which stand or item belongs to a part that was tapped.
function Props.find(part)
	for stand, model in pairs(treasures) do
		if part:IsDescendantOf(model) then
			return "stand", stand
		end
	end
	for item, model in pairs(items) do
		if part:IsDescendantOf(model) then
			return "item", item
		end
	end
	return nil
end

function Props.folder()
	return folder
end

return Props
