-- The museum on the server: who stands where, who holds the hammer, and the test figures.
-- It gets places and turns only. It never knows who is real.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local Layout = require(ReplicatedStorage.Shared.Layout)
local StandIns = require(script.Parent.ServerStandIns)

local Stage = {}

local MAX_LIGHTS = 10 -- also a phone can show this many
local USUAL_STANDS = 5 -- stands 6 to 9 are made only when they are needed
local WALL_LAMPS = 4
local GRIP_TILT = math.rad(-30) -- the hammer leans forward out of a hand that hangs down

local museum, hall, standFolder, botFolder
local stands = {} -- [number] = { stand, lamp }
local people = {} -- [id] = { player } or { figure }, for the match that is going on
local scene = nil -- see Stage.show; nil when everybody may walk
local nextScene, nextAt = nil, 0 -- waits until the pick of the tie-break is played
local hammer, grip = nil, nil

local function place3(place, y)
	return Vector3.new(place[1], y, place[2])
end

-- Stands and lights --------------------------------------------------------------

local function setStands(used)
	local lit, wanted = 0, {}
	for number = 1, USUAL_STANDS do
		wanted[number] = true
	end
	for number in pairs(used) do
		wanted[number] = true
	end
	for number, pair in pairs(stands) do
		if not wanted[number] then
			pair.stand:Destroy()
			pair.lamp:Destroy()
			stands[number] = nil
		end
	end
	for number in pairs(wanted) do
		if not stands[number] then
			local foot, inspector = place3(Layout.stand(number), 0), place3(Layout.INSPECTOR, 0)
			local pair = { stand = StandIns.stand(number), lamp = StandIns.standLamp(number) }
			pair.stand:PivotTo(CFrame.lookAt(foot, inspector))
			pair.lamp:PivotTo(CFrame.lookAt(foot, inspector))
			pair.stand.Parent = standFolder
			pair.lamp.Parent = hall
			stands[number] = pair
		end
		local on = used[number] == true
		stands[number].lamp:FindFirstChildWhichIsA("SpotLight", true).Enabled = on
		lit = lit + (on and 1 or 0)
	end
	for number = 1, WALL_LAMPS do
		local lamp = hall:FindFirstChild("WallLamp_" .. number)
		if lamp then -- one light is the lamp over the inspector
			lamp:FindFirstChildWhichIsA("Light", true).Enabled = lit + 1 + number <= MAX_LIGHTS
		end
	end
end

local function lobbyStands()
	local used = {}
	for number = 1, USUAL_STANDS do
		used[number] = true
	end
	setStands(used)
end

-- People -----------------------------------------------------------------------

local function characterOf(person)
	return person.figure or person.player.Character
end

-- Middle of HumanoidRootPart above the floor when the feet stand on it, for R15, R6 and the figures.
local function rootHeight(character, root)
	local humanoid = character:FindFirstChildOfClass("Humanoid")
	local leg = character:FindFirstChild("Right Leg")
	return root.Size.Y / 2 + (leg and leg.Size.Y or 0) + (humanoid and humanoid.HipHeight or 0)
end

-- Returns the place of this player and the place to look at, both { x, z }.
local function spotOf(id)
	if scene.phase == "tie" then
		if id == scene.turn then
			if scene.picked then
				local x, _, z = Layout.tieItem(scene.picked)
				return Layout.tieSpot(scene.picked), { x, z }
			end
			return Layout.TIE_PLAYER, Layout.TIE_CENTRE
		end
	elseif id == scene.guesser then
		if scene.smashStand then
			return Layout.smashSpot(scene.smashStand), Layout.stand(scene.smashStand)
		end
		return Layout.INSPECTOR, { Layout.INSPECTOR[1], Layout.INSPECTOR[2] - 10 }
	end
	local stand = scene.stands[id]
	return stand and Layout.seat(stand) or Layout.SIDE, Layout.INSPECTOR
end

-- Holds one player still at the right place. Moves nothing that is already good, so it can be
-- called often: that also catches a character that loads late, comes back, or was moved away.
local function hold(id, person)
	local character = characterOf(person)
	local root = character and character.Parent and character:FindFirstChild("HumanoidRootPart")
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	if not root or (person.player and (not humanoid or humanoid.Health <= 0)) then
		return
	end
	if humanoid and person.held ~= character then
		person.held = character
		person.nameStyle = humanoid.DisplayDistanceType
		humanoid.DisplayDistanceType = Enum.HumanoidDisplayDistanceType.None
		humanoid.Sit = false
	end
	if not root.Anchored then
		root.Anchored = true
		root.AssemblyLinearVelocity = Vector3.zero
		root.AssemblyAngularVelocity = Vector3.zero
	end
	local spot, lookAt = spotOf(id)
	local height = rootHeight(character, root)
	local goal = CFrame.lookAt(place3(spot, height), place3(lookAt, height))
	if (root.Position - goal.Position).Magnitude > 0.1 or root.CFrame.LookVector:Dot(goal.LookVector) < 0.999 then
		character:PivotTo(goal * root.CFrame:ToObjectSpace(character:GetPivot()))
	end
end

local function release(person)
	local character = person.held
	person.held = nil
	if not character or not character.Parent then
		return
	end
	local root, humanoid = character:FindFirstChild("HumanoidRootPart"), character:FindFirstChildOfClass("Humanoid")
	if root then
		root.Anchored = false
	end
	if humanoid then
		humanoid.DisplayDistanceType = person.nameStyle
	end
end

-- Hammer -----------------------------------------------------------------------

local function dropHammer()
	if grip then
		grip:Destroy()
	end
	if hammer then
		hammer:Destroy()
	end
	hammer, grip = nil, nil
end

local function holderId()
	if scene.phase == "tie" then
		return scene.turn
	end
	return scene.guesser
end

-- Never more than one hammer: the old one goes before a new one is made.
local function giveHammer()
	local person = people[holderId()]
	local character = person and characterOf(person)
	local hand = character and character.Parent and (character:FindFirstChild("RightHand") or character:FindFirstChild("Right Arm"))
	if hand and hammer and hammer.Parent == character and grip.Parent == hand then
		return
	end
	dropHammer()
	if not hand then
		return -- Stage.step tries again
	end
	local place = CFrame.new(0, -hand.Size.Y / 2, 0) * CFrame.Angles(GRIP_TILT, 0, 0)
	hammer = StandIns.hammer()
	hammer:PivotTo(hand.CFrame * place)
	grip = Instance.new("Motor6D")
	grip.Name = "HammerGrip"
	grip.Part0, grip.Part1 = hand, hammer.PrimaryPart
	grip.C0 = place
	hammer.Parent = character
	grip.Parent = hand
end

local function arrange()
	if scene then
		for id, person in pairs(people) do
			hold(id, person)
		end
		giveHammer()
	end
end

-- Public -----------------------------------------------------------------------

-- Builds the hall. Everything is in Workspace.Museum.
function Stage.start()
	museum, standFolder, botFolder = Instance.new("Folder"), Instance.new("Folder"), Instance.new("Folder")
	museum.Name, standFolder.Name, botFolder.Name = "Museum", "Stands", "Bots"
	hall = StandIns.hall()
	hall.Parent, standFolder.Parent, botFolder.Parent = museum, museum, museum
	lobbyStands()
	museum.Parent = Workspace
end

-- A match starts. players: [id] = player. botIds: list of the test players, for which figures are made.
function Stage.begin(players, botIds)
	Stage.finish()
	for id, player in pairs(players) do
		people[id] = { player = player }
	end
	for number, id in ipairs(botIds) do
		local figure = StandIns.figure(number)
		figure.Name = tostring(id)
		figure.Parent = botFolder
		people[id] = { figure = figure }
	end
end

local function apply(new)
	nextScene = nil
	if new.phase == "end" then
		scene = nil
		dropHammer()
		for _, person in pairs(people) do
			release(person)
		end
		return
	end
	scene = new
	local used = {}
	for _, number in pairs(new.stands) do
		used[number] = true
	end
	setStands(used)
	arrange()
end

-- new: phase, players (list of ids still here), stands ([id] = number), guesser (id),
-- smashStand (stand of the last smash of this round, or nil), turn (id, in the tie-break),
-- picker (id, only while the pick in the tie-break is played), item (1 to 9, what was picked) and swingLeft (seconds of that).
function Stage.show(new)
	local here = {}
	for _, id in ipairs(new.players) do
		here[id] = true
	end
	for id in pairs(people) do
		if not here[id] then
			people[id] = nil
		end
	end
	if new.picker and people[new.picker] then
		-- The picker stands before the vase with the hammer until everybody has seen the blow.
		apply({ phase = "tie", players = new.players, stands = new.stands, turn = new.picker, picked = new.item })
		nextScene, nextAt = new, os.clock() + new.swingLeft
	else
		apply(new)
	end
end

-- Call this often.
function Stage.step()
	if nextScene and os.clock() >= nextAt then
		apply(nextScene)
	else
		arrange()
	end
end

-- The match is over: figures away, everybody free.
function Stage.finish()
	scene, nextScene = nil, nil
	dropHammer()
	for _, person in pairs(people) do
		release(person)
	end
	people = {}
	for _, figure in ipairs(botFolder:GetChildren()) do
		figure:Destroy()
	end
	lobbyStands()
end

return Stage
