-- Simple shapes that stand in for the final art. One function for each thing, so the art can
-- replace them one by one. Each returns an Instance that is not parented yet.
-- Colours, sizes and places follow STYLE.md. Nothing here may hint at who is real.
local StandIns = {}

local rgb, vector, at, turn = Color3.fromRGB, Vector3.new, CFrame.new, CFrame.Angles
local RIGHT_ANGLE = math.pi / 2

local MARBLE_DARK, MARBLE_PALE = rgb(34, 52, 58), rgb(205, 196, 174)
local STONE = { rgb(92, 101, 107), rgb(84, 93, 100), rgb(99, 107, 111) }
local PLASTER, CEILING, PETROL = rgb(27, 72, 90), rgb(16, 40, 52), rgb(20, 82, 88)
local WALNUT, WALNUT_DARK = rgb(92, 52, 32), rgb(58, 32, 22)
local GOLD, BRONZE, IRON, STEEL = rgb(212, 160, 62), rgb(122, 82, 46), rgb(44, 48, 54), rgb(150, 160, 168)
local GLOW, LAMP_LIGHT, KEY_LIGHT = rgb(255, 214, 158), rgb(255, 201, 138), rgb(255, 226, 186)
local MOON, CRATER, NIGHT = rgb(206, 217, 226), rgb(168, 183, 197), rgb(10, 18, 34)

local Material = Enum.Material

local function part(parent, name, size, place, color, material)
	local new = Instance.new("Part")
	new.Name = name
	new.Size = size
	new.CFrame = place
	new.Color = color
	new.Material = material
	new.Anchored = true
	new.CanTouch = false
	new.TopSurface = Enum.SurfaceType.Smooth
	new.BottomSurface = Enum.SurfaceType.Smooth
	new.Parent = parent
	return new
end

local function cylinder(parent, name, height, width, place, color, material)
	local new = part(parent, name, vector(height, width, width), place * turn(0, 0, RIGHT_ANGLE), color, material)
	new.Shape = Enum.PartType.Cylinder
	return new
end

local function ball(parent, name, width, place, color, material)
	local new = part(parent, name, vector(width, width, width), place, color, material)
	new.Shape = Enum.PartType.Ball
	return new
end

local function weld(from, to)
	local new = Instance.new("Weld")
	new.Part0, new.Part1 = from, to
	new.C0 = from.CFrame:ToObjectSpace(to.CFrame)
	new.Parent = to
end

local function light(parent, class, color, brightness, range, angle)
	local new = Instance.new(class)
	new.Name = "Light"
	new.Color = color
	new.Brightness = brightness
	new.Range = range
	new.Shadows = false
	if angle then
		new.Angle = angle
		new.Face = Enum.NormalId.Front
	end
	new.Parent = parent
	return new
end

-- Hall -------------------------------------------------------------------------
-- Inside: x -17 to 17, z -12 (back) to 22, ceiling at 18. Same places as the final hall.

local STONE_TOP, CEILING_AT, WALL = 8, 18, 1.5
local WINDOW = { left = 3.5, right = 11.5, bottom = 3.5, top = 15 }
local DOOR = { from = 8, to = 18, top = 12 }

-- Walls as a frame: x along the wall, y up, -z into the room. z = 0 is the inside of the stone.
local LEFT_WALL = at(-17, 0, 0) * turn(0, -RIGHT_ANGLE, 0) -- x here = z of the world
local RIGHT_WALL = at(17, 0, 0) * turn(0, RIGHT_ANGLE, 0) -- x here = -z of the world
local BACK_WALL = at(0, 0, -12) * turn(0, math.pi, 0) -- x here = -x of the world
local FRONT_WALL = at(0, 0, 22)

local function floor(parent)
	part(parent, "FloorJoints", vector(33.9, 0.41, 33.9), at(0, -0.245, 5), IRON, Material.Slate)
	local slabs = Instance.new("Folder")
	slabs.Name = "FloorSlabs"
	for column = 1, 13 do
		for row = 1, 13 do
			local pale = (column + row) % 2 == 0
			part(slabs, "Slab", vector(2.46, 0.4, 2.46), at((column - 7) * 2.5, -0.2, 5 + (row - 7) * 2.5),
				pale and MARBLE_PALE or MARBLE_DARK, Material.Marble)
		end
	end
	for side = -1, 1, 2 do
		part(slabs, "Edge", vector(0.71, 0.4, 34), at(side * 16.645, -0.2, 5), MARBLE_DARK, Material.Marble)
		part(slabs, "Edge", vector(32.54, 0.4, 0.71), at(0, -0.2, 5 + side * 16.645), MARBLE_DARK, Material.Marble)
	end
	slabs.Parent = parent
	-- Round inlay where the inspector stands
	for index, ring in ipairs({ { 6.4, GOLD, Material.Metal }, { 6, PETROL, Material.Marble }, { 3.4, GOLD, Material.Metal }, { 3.1, MARBLE_PALE, Material.Marble } }) do
		local height = 0.1 + index * 0.03
		local disc = cylinder(parent, "Inlay", height, ring[1], at(0, index * 0.012 - height / 2, 10), ring[2], ring[3])
		disc.CanCollide = false
	end
end

-- Cut blocks in three rows. A block sinks in a little less or more than the next one.
local function stoneWall(parent, frame, from, to, top)
	part(parent, "StoneJoints", vector(to - from, top, WALL - 0.35), frame * at((from + to) / 2, top / 2, (WALL + 0.35) / 2), IRON, Material.Slate)
	local rows, bottom, count = { 2.9, 2.4, 2.7 }, 0, 0
	for row, height in ipairs(rows) do
		height = math.min(height, top - bottom)
		if height <= 0 then
			return
		end
		local blocks = math.max(1, math.floor((to - from) / 4.4 + 0.5))
		local width = (to - from) / blocks
		local edge = from
		local shift = row % 2 == 0 and blocks > 1 and width / 2 or 0
		for block = 1, blocks + (shift > 0 and 1 or 0) do
			local nextEdge = math.min(to, from + block * width - shift)
			count = count + 1
			local depth = 0.02 + 0.05 * ((count + row) % 3)
			part(parent, "Stone", vector(nextEdge - edge - 0.04, height - 0.04, 0.6 - depth),
				frame * at((edge + nextEdge) / 2, bottom + height / 2, (0.6 + depth) / 2), STONE[count % 3 + 1], Material.Slate)
			edge = nextEdge
		end
		bottom = bottom + height
	end
end

local function plasterWall(parent, frame, from, to, bottom, top)
	part(parent, "Plaster", vector(to - from, top - bottom, WALL - 0.25), frame * at((from + to) / 2, (bottom + top) / 2, (WALL + 0.25) / 2),
		PLASTER, Material.Plaster)
end

-- Low skirting and the rail between stone and plaster
local function rails(parent, frame, from, to, withRail)
	local middle, width = (from + to) / 2, to - from
	part(parent, "Skirting", vector(width, 0.6, 0.3), frame * at(middle, 0.3, 0), PETROL, Material.Marble)
	if withRail then
		part(parent, "Rail", vector(width, 0.3, 0.6), frame * at(middle, STONE_TOP, 0.12), WALNUT, Material.Wood)
		part(parent, "RailGold", vector(width, 0.1, 0.5), frame * at(middle, STONE_TOP + 0.2, 0.12), GOLD, Material.Metal)
	end
end

local function walls(parent)
	-- Side walls stand between the back and the front wall, so no two sides lie in one plane.
	stoneWall(parent, LEFT_WALL, -12, DOOR.from, STONE_TOP)
	stoneWall(parent, LEFT_WALL, DOOR.to, 22, STONE_TOP)
	plasterWall(parent, LEFT_WALL, -12, DOOR.from, STONE_TOP, CEILING_AT)
	plasterWall(parent, LEFT_WALL, DOOR.to, 22, STONE_TOP, CEILING_AT)
	plasterWall(parent, LEFT_WALL, DOOR.from, DOOR.to, DOOR.top, CEILING_AT)
	rails(parent, LEFT_WALL, -11.8, DOOR.from - 0.6, true)
	rails(parent, LEFT_WALL, DOOR.to + 0.6, 21.8, true)

	stoneWall(parent, RIGHT_WALL, -22, 12, STONE_TOP)
	plasterWall(parent, RIGHT_WALL, -22, 12, STONE_TOP, CEILING_AT)
	rails(parent, RIGHT_WALL, -21.8, 11.8, true)

	stoneWall(parent, FRONT_WALL, -18.5, 18.5, STONE_TOP)
	plasterWall(parent, FRONT_WALL, -18.5, 18.5, STONE_TOP, CEILING_AT)
	rails(parent, FRONT_WALL, -17, 17, true)

	local left, right = -WINDOW.right, -WINDOW.left -- seen along the back wall
	stoneWall(parent, BACK_WALL, -18.5, left, STONE_TOP)
	stoneWall(parent, BACK_WALL, left, right, WINDOW.bottom)
	stoneWall(parent, BACK_WALL, right, 18.5, STONE_TOP)
	plasterWall(parent, BACK_WALL, -18.5, left, STONE_TOP, CEILING_AT)
	plasterWall(parent, BACK_WALL, right, 18.5, STONE_TOP, CEILING_AT)
	plasterWall(parent, BACK_WALL, left, right, WINDOW.top, CEILING_AT)
	rails(parent, BACK_WALL, -17, left - 0.7, true)
	rails(parent, BACK_WALL, left - 0.7, right + 0.7, false)
	rails(parent, BACK_WALL, right + 0.7, 17, true)
end

local function ceiling(parent)
	part(parent, "Ceiling", vector(37, 1, 37), at(0, CEILING_AT + 0.5, 5), CEILING, Material.Plaster)
	for beam = 1, 4 do
		part(parent, "Beam", vector(34.2, 0.9, 1), at(0, CEILING_AT - 0.45, -14.6 + beam * 7.6), WALNUT_DARK, Material.Wood)
	end
end

local function windowAndMoon(parent)
	local middle, width = (WINDOW.left + WINDOW.right) / 2, WINDOW.right - WINDOW.left
	local height = WINDOW.top - WINDOW.bottom
	local z = -12
	for side = -1, 1, 2 do
		part(parent, "WindowFrame", vector(0.7, height + 0.3, 2.1), at(middle + side * (width / 2 + 0.3), WINDOW.bottom + height / 2, z - 0.75), MARBLE_PALE, Material.Limestone)
		-- Steps that make the top look like an arch
		part(parent, "WindowStep", vector(1.56, 0.86, 1.2), at(middle + side * (width / 2 - 0.72), WINDOW.top - 0.4, z - 0.8), MARBLE_PALE, Material.Limestone)
		part(parent, "WindowStep", vector(0.7, 1.7, 1), at(middle + side * (width / 2 - 0.32), WINDOW.top - 0.85, z - 0.8), MARBLE_PALE, Material.Limestone)
		part(parent, "WindowBar", vector(0.2, height, 0.3), at(middle + side * 1.33, WINDOW.bottom + height / 2, z - 0.8), IRON, Material.Metal)
	end
	part(parent, "WindowTop", vector(width + 1.9, 0.7, 2.3), at(middle, WINDOW.top + 0.3, z - 0.78), MARBLE_PALE, Material.Limestone)
	part(parent, "WindowSill", vector(width + 2.1, 0.5, 2.6), at(middle, WINDOW.bottom - 0.2, z - 0.7), MARBLE_PALE, Material.Limestone)
	for bar = 1, 3 do
		part(parent, "WindowBar", vector(width, 0.2, 0.26), at(middle, WINDOW.bottom + bar * 2.8, z - 0.8), IRON, Material.Metal)
	end
	local glass = part(parent, "WindowGlass", vector(width + 0.04, height + 0.04, 0.1), at(middle, WINDOW.bottom + height / 2, z - 0.8), rgb(120, 170, 200), Material.Glass)
	glass.Transparency = 0.85
	glass.CastShadow = false

	-- Placed so that it hangs in the window, seen from the overview camera and from the inspector
	local centre = vector(30, 18.5, -102)
	ball(parent, "Moon", 28, at(centre), MOON, Material.Neon).CastShadow = false
	local toRoom = CFrame.lookAt(centre, vector(0, 9, 20))
	for _, crater in ipairs({ { 4, 5, 5.5 }, { -5, 2, 4 }, { 1, -6, 6.5 }, { -3, 8.5, 3 }, { 8, -2.5, 3.6 }, { -7.5, -5, 3.4 }, { 0, 1, 2.4 } }) do
		local x, y, size = crater[1], crater[2], crater[3]
		local deep = math.sqrt(14 * 14 - x * x - y * y)
		-- A flat ball that looks out of the moon by a hair
		local spot = ball(parent, "Crater", size, toRoom * at(x, y, -deep + size * 0.42), CRATER, Material.Neon)
		spot.CastShadow = false
	end
end

local function door(parent)
	local middle, width = (DOOR.from + DOOR.to) / 2, DOOR.to - DOOR.from
	for side = -1, 1, 2 do
		part(parent, "DoorFrame", vector(0.8, DOOR.top + 0.1, 1.9), LEFT_WALL * at(middle + side * (width / 2 + 0.2), DOOR.top / 2, 0.5), WALNUT_DARK, Material.Wood)
		local leaf = middle + side * width / 4
		part(parent, "DoorLeaf", vector(width / 2 - 0.05, DOOR.top, 0.5), LEFT_WALL * at(leaf, DOOR.top / 2, 0.9), WALNUT, Material.Wood)
		for _, y in ipairs({ 2, 6.2, 10.2 }) do
			part(parent, "DoorBand", vector(width / 2 - 0.7, 0.35, 0.2), LEFT_WALL * at(leaf, y, 0.62), BRONZE, Material.Metal)
		end
		part(parent, "DoorHandle", vector(0.25, 1.4, 0.4), LEFT_WALL * at(middle + side * 0.6, 5, 0.5), GOLD, Material.Metal)
	end
	part(parent, "DoorSill", vector(width, 0.5, 1.7), LEFT_WALL * at(middle, -0.22, 0.75), PETROL, Material.Marble)
	part(parent, "DoorTop", vector(width + 2, 0.9, 2.1), LEFT_WALL * at(middle, DOOR.top + 0.35, 0.5), WALNUT_DARK, Material.Wood)
end

local function column(parent, x, z)
	local place = at(x, 0, z)
	part(parent, "ColumnFoot", vector(3.6, 0.9, 3.6), place * at(0, 0.45, 0), PETROL, Material.Marble)
	part(parent, "ColumnFoot", vector(3.1, 0.5, 3.1), place * at(0, 1.1, 0), GOLD, Material.Metal)
	cylinder(parent, "Column", 14.2, 2.6, place * at(0, 8.4, 0), MARBLE_PALE, Material.Marble)
	cylinder(parent, "ColumnBand", 0.5, 2.9, place * at(0, 13.5, 0), GOLD, Material.Metal)
	part(parent, "ColumnTop", vector(3.1, 0.7, 3.1), place * at(0, 15.8, 0), GOLD, Material.Metal)
	part(parent, "ColumnTop", vector(3.6, 0.95, 3.6), place * at(0, 16.6, 0), MARBLE_PALE, Material.Limestone)
end

local function painting(parent)
	local place = BACK_WALL * at(8.75, 12.4, 0)
	part(parent, "Painting", vector(7, 4.2, 0.2), place * at(0, 0, 0.12), rgb(196, 132, 74), Material.Fabric)
	part(parent, "PaintingHill", vector(6.98, 1.9, 0.2), place * at(0, -1.1, 0.08), rgb(52, 84, 92), Material.Fabric)
	part(parent, "PaintingField", vector(6.96, 1.1, 0.2), place * at(0, -1.6, 0.04), rgb(38, 60, 44), Material.Fabric)
	for side = -1, 1, 2 do
		part(parent, "PaintingFrame", vector(0.6, 5.4, 0.5), place * at(side * 3.7, 0, 0), GOLD, Material.Metal)
		part(parent, "PaintingFrame", vector(6.8, 0.6, 0.46), place * at(0, side * 2.4, 0), GOLD, Material.Metal)
	end
end

local function wallLamp(parent, number, place)
	local lamp = Instance.new("Model")
	lamp.Name = "WallLamp_" .. number
	part(lamp, "Plate", vector(0.7, 1.6, 0.2), place * at(0, 0, 0.18), BRONZE, Material.Metal)
	part(lamp, "Arm", vector(0.2, 0.2, 1), place * at(0, -0.4, -0.4), BRONZE, Material.Metal)
	part(lamp, "Foot", vector(0.7, 0.15, 0.7), place * at(0, -0.25, -0.9), GOLD, Material.Metal)
	local glass = part(lamp, "Glass", vector(0.5, 0.9, 0.5), place * at(0, 0.25, -0.9), GLOW, Material.Neon)
	part(lamp, "Roof", vector(0.8, 0.2, 0.8), place * at(0, 0.8, -0.9), GOLD, Material.Metal)
	light(glass, "PointLight", LAMP_LIGHT, 1.3, 18)
	lamp.Parent = parent
end

local function middleLamp(parent)
	local place = at(0, 0, 10)
	cylinder(parent, "LampChain", 2.2, 0.15, place * at(0, 16.9, 0), IRON, Material.Metal)
	cylinder(parent, "LampRing", 0.35, 3.4, place * at(0, 15.7, 0), BRONZE, Material.Metal)
	cylinder(parent, "LampCrown", 0.5, 1.4, place * at(0, 16, 0), GOLD, Material.Metal)
	local glass = ball(parent, "LampGlass", 1.5, place * at(0, 15.1, 0), GLOW, Material.Neon)
	glass.CastShadow = false
	light(glass, "PointLight", LAMP_LIGHT, 1.6, 26)
end

-- Floor, walls, ceiling, window with moon, door, columns and lamps. The wall lamps are the Models
-- WallLamp_1 to WallLamp_4, each with a Light in its Glass.
function StandIns.hall()
	local hall = Instance.new("Folder")
	hall.Name = "Hall"
	floor(hall)
	walls(hall)
	ceiling(hall)
	windowAndMoon(hall)
	door(hall)
	column(hall, 14.8, -9.8)
	column(hall, -14.8, -9.8)
	painting(hall)
	middleLamp(hall)
	wallLamp(hall, 1, LEFT_WALL * at(2, 10.3, 0))
	wallLamp(hall, 2, RIGHT_WALL * at(-2, 10.3, 0))
	wallLamp(hall, 3, FRONT_WALL * at(-9.5, 10.3, 0))
	wallLamp(hall, 4, FRONT_WALL * at(9.5, 10.3, 0))
	return hall
end

-- Stand ------------------------------------------------------------------------

-- All stands are exactly alike, the name plate too. Pivot = middle of the foot, the front looks to -z.
function StandIns.stand(number)
	local stand = Instance.new("Model")
	stand.Name = "Stand_" .. number
	local foot = part(stand, "Foot", vector(3.2, 0.4, 3.2), at(0, 0.2, 0), PETROL, Material.Marble)
	part(stand, "Step", vector(2.9, 0.25, 2.9), at(0, 0.525, 0), WALNUT_DARK, Material.Wood)
	part(stand, "Body", vector(2.5, 1.7, 2.5), at(0, 1.5, 0), WALNUT, Material.Wood)
	for x = -1, 1, 2 do
		for z = -1, 1, 2 do
			part(stand, "Corner", vector(0.4, 1.74, 0.4), at(x * 1.18, 1.5, z * 1.18), WALNUT_DARK, Material.Wood)
		end
	end
	part(stand, "Band", vector(2.9, 0.2, 2.9), at(0, 2.45, 0), GOLD, Material.Metal)
	part(stand, "Top", vector(3.2, 0.45, 3.2), at(0, 2.775, 0), MARBLE_PALE, Material.Marble)
	part(stand, "PlateFrame", vector(1.7, 0.8, 0.14), at(0, 1.55, -1.28), GOLD, Material.Metal)
	part(stand, "Plate", vector(1.45, 0.55, 0.1), at(0, 1.55, -1.33), BRONZE, Material.Metal)
	stand.PrimaryPart = foot
	foot.PivotOffset = at(0, -0.2, 0)
	return stand
end

-- The warm spot for one stand: the same for each, high from the front left. Same pivot as the stand.
function StandIns.standLamp(number)
	local model = Instance.new("Model")
	model.Name = "StandLamp_" .. number
	local head = vector(-1.4, 15.4, -3.4)
	local place = CFrame.lookAt(head, vector(0, 4.4, 0))
	local pivot = part(model, "Pivot", vector(0.2, 0.2, 0.2), at(0, 17.9, 0), IRON, Material.Metal)
	pivot.Transparency = 1
	pivot.CanCollide = false
	pivot.PivotOffset = at(0, -17.9, 0)
	cylinder(model, "Rod", 2.4, 0.14, at(head.X, 16.8, head.Z), IRON, Material.Metal)
	part(model, "Shade", vector(0.9, 0.9, 1.1), place * at(0, 0, 0.3), BRONZE, Material.Metal)
	part(model, "Rim", vector(1.05, 1.05, 0.15), place * at(0, 0, -0.3), GOLD, Material.Metal)
	local glass = part(model, "Glass", vector(0.8, 0.8, 0.1), place * at(0, 0, -0.36), GLOW, Material.Neon)
	light(glass, "SpotLight", KEY_LIGHT, 5, 24, 48)
	model.PrimaryPart = pivot
	return model
end

-- Hammer -----------------------------------------------------------------------

-- 5.5 long. The middle of Handle is the grip, the head is up (+y) and strikes to the front (-z).
-- The parts are welded to Handle, light, and touch nothing.
function StandIns.hammer()
	local hammer = Instance.new("Model")
	hammer.Name = "Hammer"
	local handle = part(hammer, "Handle", vector(0.5, 1.5, 0.5), at(0, 0, 0), WALNUT_DARK, Material.Leather)
	hammer.PrimaryPart = handle
	part(hammer, "Knob", vector(0.62, 0.25, 0.62), at(0, -0.825, 0), GOLD, Material.Metal)
	part(hammer, "Shaft", vector(0.38, 2.5, 0.38), at(0, 1.9, 0), WALNUT, Material.Wood)
	part(hammer, "Collar", vector(0.7, 0.3, 0.7), at(0, 2.95, 0), GOLD, Material.Metal)
	part(hammer, "Head", vector(1.35, 1.4, 1.5), at(0, 3.8, 0), STEEL, Material.Metal)
	for side = -1, 1, 2 do
		part(hammer, "HeadBand", vector(1.5, 1.5, 0.25), at(0, 3.8, side * 0.62), GOLD, Material.Metal)
		part(hammer, "HeadFace", vector(1.45, 1.45, 0.6), at(0, 3.8, side * 1.04), STEEL, Material.Metal)
		part(hammer, "HeadEye", vector(0.12, 0.6, 0.6), at(side * 0.7, 3.8, 0), rgb(32, 78, 160), Material.Metal)
	end
	for _, piece in ipairs(hammer:GetChildren()) do
		piece.Anchored = false
		piece.Massless = true
		piece.CanCollide = false
		piece.CanQuery = false
		if piece ~= handle then
			weld(handle, piece)
		end
	end
	return hammer
end

-- Test figure --------------------------------------------------------------------

-- The joint frames of a normal R6 character, so the arm swings the same way.
local JOINTS = {
	{ "RootJoint", "HumanoidRootPart", "Torso", at(0, 0, 0, -1, 0, 0, 0, 0, 1, 0, 1, 0), at(0, 0, 0, -1, 0, 0, 0, 0, 1, 0, 1, 0) },
	{ "Neck", "Torso", "Head", at(0, 1, 0, -1, 0, 0, 0, 0, 1, 0, 1, 0), at(0, -0.6, 0, -1, 0, 0, 0, 0, 1, 0, 1, 0) },
	{ "Right Shoulder", "Torso", "Right Arm", at(1, 0.5, 0, 0, 0, 1, 0, 1, 0, -1, 0, 0), at(-0.5, 0.5, 0, 0, 0, 1, 0, 1, 0, -1, 0, 0) },
	{ "Left Shoulder", "Torso", "Left Arm", at(-1, 0.5, 0, 0, 0, -1, 0, 1, 0, 1, 0, 0), at(0.5, 0.5, 0, 0, 0, -1, 0, 1, 0, 1, 0, 0) },
	{ "Right Hip", "Torso", "Right Leg", at(1, -1, 0, 0, 0, 1, 0, 1, 0, -1, 0, 0), at(0.5, 1, 0, 0, 0, 1, 0, 1, 0, -1, 0, 0) },
	{ "Left Hip", "Torso", "Left Leg", at(-1, -1, 0, 0, 0, -1, 0, 1, 0, 1, 0, 0), at(-0.5, 1, 0, 0, 0, -1, 0, 1, 0, 1, 0, 0) },
}
local COATS = { rgb(36, 96, 120), rgb(176, 112, 40), rgb(48, 74, 146), rgb(140, 66, 44), rgb(66, 104, 58) }

-- A simple robot of blocks with the names and joints of an R6 character. 5.5 high, looks to -z,
-- pivot = HumanoidRootPart. The number only picks the colour of the coat.
function StandIns.figure(number)
	local figure = Instance.new("Model")
	figure.Name = "Figure"
	local coat = COATS[(number - 1) % #COATS + 1]
	local root = part(figure, "HumanoidRootPart", vector(2, 2, 1), at(0, 3, 0), IRON, Material.Metal)
	root.Transparency = 1
	root.CanCollide = false
	figure.PrimaryPart = root

	local function limb(name, size, color, material)
		return part(figure, name, size, at(0, 3, 0), color, material)
	end
	limb("Torso", vector(2, 2, 1), coat, Material.Metal)
	limb("Head", vector(1.3, 1.2, 1.2), STEEL, Material.Metal)
	limb("Right Arm", vector(1, 2, 1), STEEL, Material.Metal)
	limb("Left Arm", vector(1, 2, 1), STEEL, Material.Metal)
	limb("Right Leg", vector(1, 2, 1), IRON, Material.Metal)
	limb("Left Leg", vector(1, 2, 1), IRON, Material.Metal)

	for _, joint in ipairs(JOINTS) do
		local motor = Instance.new("Motor6D")
		motor.Name = joint[1]
		motor.Part0, motor.Part1 = figure[joint[2]], figure[joint[3]]
		motor.C0, motor.C1 = joint[4], joint[5]
		motor.Part1.CFrame = motor.Part0.CFrame * motor.C0 * motor.C1:Inverse()
		motor.Part1.Anchored = false
		motor.Parent = motor.Part0
	end

	-- Small parts that sit tight on a limb
	local function trim(name, limbName, size, place, color, material)
		local limbPart = figure[limbName]
		local new = part(figure, name, size, limbPart.CFrame * place, color, material)
		new.Anchored = false
		new.CanCollide = false
		new.Massless = true
		weld(limbPart, new)
	end
	trim("Cap", "Head", vector(0.9, 0.3, 0.9), at(0, 0.75, 0), coat, Material.Metal)
	trim("Visor", "Head", vector(1.06, 0.5, 0.1), at(0, 0.1, -0.61), NIGHT, Material.SmoothPlastic)
	trim("Belt", "Torso", vector(2.06, 0.3, 1.06), at(0, -0.75, 0), GOLD, Material.Metal)
	trim("Badge", "Torso", vector(0.5, 0.5, 0.1), at(-0.5, 0.45, -0.51), GOLD, Material.Metal)
	for side = -1, 1, 2 do
		trim("Eye", "Head", vector(0.24, 0.24, 0.1), at(side * 0.26, 0.1, -0.64), GLOW, Material.Neon)
	end
	return figure
end

return StandIns
