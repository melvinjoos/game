-- Simple stand-ins for the art in art/. Each function makes one thing and returns it without a parent.
-- To use the real art later: change only the function of that thing.
-- The foot is at (0, 0, 0) and the front looks to -Z.
local ClientStandIns = {}

local GOLD = Color3.fromRGB(205, 152, 52)
local DARK_GOLD = Color3.fromRGB(143, 98, 34)
local BRONZE = Color3.fromRGB(139, 88, 45)
local DARK_BRONZE = Color3.fromRGB(88, 54, 30)
local PURPLE = Color3.fromRGB(96, 48, 138)
local DARK_PURPLE = Color3.fromRGB(62, 31, 94)
local IVORY = Color3.fromRGB(222, 206, 172)
local GREY_BEARD = Color3.fromRGB(150, 138, 122)
local BLACK = Color3.fromRGB(30, 25, 27)
local ORANGE = Color3.fromRGB(196, 84, 30)
local BLUE = Color3.fromRGB(32, 78, 158)
local DARK_BLUE = Color3.fromRGB(20, 46, 100)
local GREEN = Color3.fromRGB(36, 104, 72)
local DARK_GREEN = Color3.fromRGB(20, 62, 46)
local WALNUT = Color3.fromRGB(74, 42, 28)
local PLASTER = Color3.fromRGB(240, 235, 224)
local STONE = Color3.fromRGB(62, 78, 84)
-- Only for the reveal
local FAKE_PINK = Color3.fromRGB(255, 130, 166)
local REAL_MINT = Color3.fromRGB(86, 222, 178)

local METAL = Enum.Material.Metal
local GLAZE = Enum.Material.SmoothPlastic
local MARBLE = Enum.Material.Marble

local function newModel(name)
	local model = Instance.new("Model")
	model.Name = name
	-- An invisible foot, so that the pivot is always in the same place.
	local foot = Instance.new("Part")
	foot.Name = "Foot"
	foot.Size = Vector3.new(0.1, 0.1, 0.1)
	foot.CFrame = CFrame.new(0, 0, 0)
	foot.Transparency = 1
	foot.Anchored = true
	foot.CanCollide = false
	foot.CanTouch = false
	foot.CanQuery = false
	foot.CastShadow = false
	foot.Parent = model
	model.PrimaryPart = foot
	return model
end

local function add(parent, size, place, color, material, class)
	local part = Instance.new(class or "Part")
	part.Size = size
	part.CFrame = typeof(place) == "CFrame" and place or CFrame.new(place)
	part.Color = color
	part.Material = material
	part.Anchored = true
	part.CanCollide = false
	part.CanTouch = false
	part.TopSurface = Enum.SurfaceType.Smooth
	part.BottomSurface = Enum.SurfaceType.Smooth
	part.Parent = parent
	return part
end

local function block(model, x, y, z, width, height, depth, color, material, turn)
	local place = CFrame.new(x, y, z)
	if turn then
		place = place * CFrame.Angles(0, 0, math.rad(turn))
	end
	return add(model, Vector3.new(width, height, depth), place, color, material)
end

-- A round layer with steps, made from three boxes. The tops differ a little, so nothing flickers.
local function layer(model, foot, height, width, color, material)
	local y = foot + height / 2
	add(model, Vector3.new(width, height, width * 0.5), Vector3.new(0, y, 0), color, material)
	add(model, Vector3.new(width * 0.5, height - 0.03, width), Vector3.new(0, y, 0), color, material)
	add(model, Vector3.new(width * 0.8, height - 0.06, width * 0.8), Vector3.new(0, y, 0), color, material)
end

-- layers: { height, width, color, material } from the foot up. Returns the height of the top.
local function layers(model, list)
	local foot = 0
	for _, item in ipairs(list) do
		layer(model, foot, item[1], item[2], item[3], item[4])
		foot = foot + item[1]
	end
	return foot
end

-- Treasures ------------------------------------------------------------------------

local treasures = {}

function treasures.Treasure_Ram(model)
	layers(model, {
		{ 0.25, 1.9, WALNUT, Enum.Material.Wood },
		{ 0.14, 1.6, GOLD, METAL },
		{ 0.4, 1.25, DARK_BRONZE, METAL },
		{ 0.45, 1.0, BRONZE, METAL },
	})
	block(model, 0, 1.75, -0.1, 1.1, 1.1, 1.15, BRONZE, METAL) -- head
	block(model, 0, 2.42, 0, 0.86, 0.3, 0.9, DARK_BRONZE, METAL)
	block(model, 0, 1.6, -0.85, 0.72, 0.7, 0.5, BRONZE, METAL) -- nose
	block(model, 0, 1.45, -1.16, 0.56, 0.42, 0.16, DARK_BRONZE, METAL)
	for side = -1, 1, 2 do
		block(model, side * 0.57, 1.95, -0.42, 0.08, 0.2, 0.22, GOLD, METAL) -- eye
		-- The horn: a square curl in seven steps
		local curl = {
			{ 0.62, 2.55, 0.5, 0.42 }, { 0.98, 2.62, 0.5, 0.48 }, { 1.24, 2.3, 0.44, 0.5 }, { 1.3, 1.86, 0.4, 0.5 },
			{ 1.2, 1.44, 0.44, 0.42 }, { 0.9, 1.24, 0.38, 0.34 }, { 0.78, 1.5, 0.26, 0.28 },
		}
		for index, step in ipairs(curl) do
			block(model, side * step[1], step[2], 0.02 * index, step[3], step[4], 0.62 - index * 0.04,
				index % 2 == 0 and DARK_GOLD or GOLD, METAL)
		end
	end
end

function treasures.Treasure_King(model)
	layers(model, {
		{ 0.25, 1.7, STONE, MARBLE },
		{ 0.12, 1.45, GOLD, METAL },
	})
	block(model, 0, 0.72, 0, 2.3, 0.7, 1.25, PURPLE, Enum.Material.Fabric) -- robe
	block(model, 0, 1.12, 0, 1.7, 0.3, 1.1, DARK_PURPLE, Enum.Material.Fabric)
	block(model, 0, 0.78, -0.66, 0.36, 0.52, 0.12, GOLD, METAL)
	block(model, 0, 1.75, 0, 1.12, 1.1, 1.05, IVORY, MARBLE) -- head
	block(model, 0, 1.38, -0.42, 1.2, 0.56, 0.5, GREY_BEARD, MARBLE) -- beard
	block(model, 0, 1.08, -0.46, 0.7, 0.34, 0.36, GREY_BEARD, MARBLE)
	block(model, 0, 1.8, -0.58, 0.2, 0.34, 0.2, IVORY, MARBLE) -- nose
	for side = -1, 1, 2 do
		block(model, side * 0.28, 1.95, -0.53, 0.2, 0.15, 0.08, BLACK, GLAZE)
		block(model, side * 0.6, 1.62, 0.05, 0.16, 0.95, 0.86, GREY_BEARD, MARBLE)
	end
	block(model, 0, 2.38, 0, 1.36, 0.24, 1.28, GOLD, METAL) -- crown
	for step = -2, 2 do
		local height = step % 2 == 0 and 0.62 or 0.4
		block(model, step * 0.3, 2.48 + height / 2, -0.55, 0.2, height, 0.14, step % 2 == 0 and GOLD or DARK_GOLD, METAL)
		block(model, step * 0.3, 2.48 + height / 2, 0.55, 0.2, height, 0.14, GOLD, METAL)
	end
	block(model, 0, 2.38, -0.66, 0.24, 0.17, 0.08, PURPLE, GLAZE)
end

function treasures.Treasure_RingVase(model)
	layers(model, {
		{ 0.18, 1.2, BLACK, GLAZE },
		{ 0.16, 0.85, ORANGE, GLAZE },
		{ 0.3, 1.35, BLACK, GLAZE },
		{ 0.3, 1.85, ORANGE, GLAZE },
		{ 0.22, 2.05, BLACK, GLAZE },
		{ 0.34, 2.02, ORANGE, GLAZE },
		{ 0.18, 1.7, BLACK, GLAZE },
		{ 0.24, 1.25, ORANGE, GLAZE },
		{ 0.5, 0.78, BLACK, GLAZE },
		{ 0.14, 1.05, ORANGE, GLAZE },
		{ 0.14, 1.25, BLACK, GLAZE },
	})
	for side = -1, 1, 2 do -- two square rings as handles
		block(model, side * 0.86, 2.34, 0, 0.7, 0.18, 0.26, BLACK, GLAZE)
		block(model, side * 1.2, 1.98, 0, 0.18, 0.74, 0.24, BLACK, GLAZE)
		block(model, side * 1.02, 1.66, 0, 0.42, 0.16, 0.22, BLACK, GLAZE)
	end
	for step = -2, 2 do -- pattern on the belly
		block(model, step * 0.2, 1.33, -1.01, 0.11, 0.18, 0.07, BLACK, GLAZE)
	end
end

function treasures.Treasure_Egg(model)
	for x = -1, 1, 2 do
		for z = -1, 1, 2 do
			block(model, x * 0.55, 0.22, z * 0.55, 0.26, 0.44, 0.26, GOLD, METAL) -- feet
			block(model, x * 0.62, 0.08, z * 0.62, 0.34, 0.15, 0.34, DARK_GOLD, METAL)
		end
	end
	local egg = Instance.new("Model")
	egg.Name = "Body"
	layers(egg, {
		{ 0.18, 1.0, DARK_BLUE, GLAZE },
		{ 0.24, 1.5, BLUE, GLAZE },
		{ 0.3, 1.85, BLUE, GLAZE },
		{ 0.2, 2.06, GOLD, METAL },
		{ 0.42, 1.94, BLUE, GLAZE },
		{ 0.36, 1.7, BLUE, GLAZE },
		{ 0.14, 1.56, GOLD, METAL },
		{ 0.3, 1.26, DARK_BLUE, GLAZE },
		{ 0.22, 0.82, BLUE, GLAZE },
		{ 0.16, 0.42, GOLD, METAL },
	})
	for _, part in ipairs(egg:GetChildren()) do
		part.CFrame = part.CFrame + Vector3.new(0, 0.38, 0)
		part.Parent = model
	end
	egg:Destroy()
	-- A small clock on the front
	block(model, 0, 1.68, -0.96, 0.9, 0.9, 0.12, GOLD, METAL)
	block(model, 0, 1.68, -1.01, 0.66, 0.66, 0.1, IVORY, GLAZE)
	block(model, 0, 1.78, -1.07, 0.07, 0.26, 0.05, BLACK, GLAZE)
	block(model, 0.09, 1.66, -1.08, 0.22, 0.07, 0.05, BLACK, GLAZE)
end

function treasures.Treasure_StagVase(model)
	layers(model, {
		{ 0.18, 1.25, DARK_GREEN, GLAZE },
		{ 0.1, 1.05, GOLD, METAL },
		{ 0.42, 1.2, GREEN, GLAZE },
		{ 0.46, 1.45, GREEN, GLAZE },
		{ 0.5, 1.68, GREEN, GLAZE },
		{ 0.14, 1.78, GOLD, METAL },
		{ 0.3, 1.5, DARK_GREEN, GLAZE },
		{ 0.34, 0.95, GREEN, GLAZE },
		{ 0.16, 1.3, DARK_GREEN, GLAZE },
	})
	-- A gold deer with big antlers on the front
	block(model, 0, 0.95, -0.76, 0.34, 0.5, 0.2, GOLD, METAL)
	block(model, 0, 0.72, -0.86, 0.24, 0.26, 0.2, DARK_GOLD, METAL)
	for side = -1, 1, 2 do
		block(model, side * 0.26, 1.3, -0.87, 0.12, 0.44, 0.12, GOLD, METAL, side * -28)
		block(model, side * 0.48, 1.62, -0.88, 0.12, 0.44, 0.12, GOLD, METAL, side * -10)
		block(model, side * 0.38, 1.36, -0.9, 0.36, 0.1, 0.1, GOLD, METAL, side * 20)
		block(model, side * 1.0, 2.0, 0, 0.5, 0.16, 0.24, GOLD, METAL) -- handles
		block(model, side * 1.18, 1.6, 0, 0.16, 0.72, 0.22, GOLD, METAL)
		block(model, side * 1.02, 1.24, 0, 0.42, 0.14, 0.2, GOLD, METAL)
	end
end

-- name: one of Layout.TREASURES
function ClientStandIns.treasure(name)
	local model = newModel(name)
	treasures[name](model)
	return model
end

-- Pieces ---------------------------------------------------------------------------

local PIECE_COLORS = {
	Treasure_Ram = { BRONZE, GOLD, DARK_BRONZE },
	Treasure_King = { PURPLE, IVORY, GOLD },
	Treasure_RingVase = { ORANGE, BLACK, ORANGE },
	Treasure_Egg = { BLUE, GOLD, DARK_BLUE },
	Treasure_StagVase = { GREEN, GOLD, DARK_GREEN },
	TieItem = { DARK_BLUE, IVORY, GOLD },
}

-- 12 loose pieces, coloured outside and white plaster inside. The model "Rest" stays on the stand.
function ClientStandIns.pieces(name)
	local small = name == "TieItem" and 0.55 or 1
	local colors = PIECE_COLORS[name]
	local folder = Instance.new("Folder")
	folder.Name = "Pieces"
	for index = 1, 12 do
		local row = (index - 1) % 3 -- 0 low, 1 middle, 2 high
		local angle = math.rad(index * 30 + row * 14)
		local piece = newModel("Piece")
		local width = (0.62 + 0.13 * (index % 4)) * small
		local height = (0.8 - 0.13 * (index % 3)) * small
		add(piece, Vector3.new(width, height, 0.2 * small), CFrame.new(0, 0, 0), colors[index % #colors + 1], GLAZE)
		add(piece, Vector3.new(width * 0.88, height * 0.86, 0.22 * small), CFrame.new(0.02, -0.03, 0.16 * small), PLASTER, Enum.Material.Plaster)
		add(piece, Vector3.new(width * 0.42, height * 0.4, 0.2 * small), CFrame.new(width * 0.3, height * 0.5, 0.04) * CFrame.Angles(0, 0, 0.5),
			colors[(index + 1) % #colors + 1], GLAZE)
		piece:PivotTo(CFrame.new(math.sin(angle) * 0.7 * small, (0.6 + row * 0.75) * small, -math.cos(angle) * 0.7 * small) * CFrame.Angles(0, -angle, 0))
		piece.Parent = folder
	end
	local rest = newModel("Rest")
	layer(rest, 0, 0.2 * small, 1.4 * small, colors[1], GLAZE)
	for index = 1, 6 do
		local angle = math.rad(index * 60)
		local height = (0.22 + 0.13 * (index % 3)) * small
		add(rest, Vector3.new(0.42 * small, height, 0.2 * small),
			CFrame.new(math.sin(angle) * 0.45 * small, 0.17 * small + height / 2, -math.cos(angle) * 0.45 * small) * CFrame.Angles(0, -angle, 0.12 * (index % 3 - 1)),
			PLASTER, Enum.Material.Plaster)
	end
	rest.Parent = folder
	return folder
end

-- One white ball of the dust.
function ClientStandIns.dust()
	local ball = add(nil, Vector3.new(1, 1, 1), Vector3.new(0, 0, 0), PLASTER, GLAZE)
	ball.Name = "Dust"
	ball.Shape = Enum.PartType.Ball
	ball.Transparency = 0.45
	ball.CastShadow = false
	ball.CanQuery = false
	return ball
end

-- Signs ----------------------------------------------------------------------------

-- A triangle standing in the X-Y plane: middle of its base line, its top, width of the base.
local function triangle(model, base, top, width, color)
	local up = top - base
	local height = up.Magnitude
	local turn = CFrame.fromMatrix(base + up / 2, up.Unit:Cross(Vector3.new(0, 0, 1)), up.Unit)
	for side = -1, 1, 2 do
		-- A wedge is high at its own +Z side, so that side goes to the middle line.
		local place = turn * CFrame.new(side * width / 4, 0, 0) * CFrame.Angles(0, side * -math.pi / 2, 0)
		add(model, Vector3.new(0.3, height, width / 2), place, color, Enum.Material.Neon, "WedgePart")
	end
end

local function word(model, text, color)
	local board = Instance.new("BillboardGui")
	board.Name = "Word"
	board.Size = UDim2.fromOffset(76, 26)
	board.StudsOffset = Vector3.new(0, -1.35, 0)
	board.Adornee = model.PrimaryPart
	board.LightInfluence = 0
	board.MaxDistance = 80
	local label = Instance.new("TextLabel")
	label.Size = UDim2.fromScale(1, 1)
	label.BackgroundColor3 = Color3.fromRGB(11, 39, 51)
	label.BackgroundTransparency = 0.1
	label.TextColor3 = color
	label.Font = Enum.Font.GothamBold
	label.TextSize = 20
	label.Text = text
	label.Parent = board
	local corner = Instance.new("UICorner")
	corner.CornerRadius = UDim.new(0, 6)
	corner.Parent = label
	board.Parent = model
end

-- result: "fake" = pink zigzag, "real" = mint star with five points. The pivot is the middle.
function ClientStandIns.sign(result)
	local model = newModel("Sign")
	if result == "real" then
		local outer, inner = 1.05, 0.46
		local function point(step, radius)
			local angle = math.rad(step * 36)
			return Vector3.new(math.sin(angle) * radius, math.cos(angle) * radius, 0)
		end
		local width = 2 * inner * math.sin(math.rad(36))
		for index = 0, 8, 2 do
			local middle = point(index, inner * math.cos(math.rad(36)))
			triangle(model, middle, point(index, outer), width, REAL_MINT)
			triangle(model, middle, Vector3.new(0, 0, 0), width, REAL_MINT)
		end
		word(model, "REAL", REAL_MINT)
	else
		local x, step = { 0.25, -0.3, 0.3, -0.25 }, 0.62
		for index = 1, 3 do
			local from = Vector3.new(x[index], (2 - index) * step + step / 2, 0)
			local to = Vector3.new(x[index + 1], (2 - index) * step - step / 2, 0)
			local along = to - from
			local place = CFrame.new((from + to) / 2 + Vector3.new(0, 0, index * 0.02)) * CFrame.Angles(0, 0, math.atan2(-along.X, along.Y))
			add(model, Vector3.new(0.3, along.Magnitude + 0.2, 0.3), place, FAKE_PINK, Enum.Material.Neon)
		end
		word(model, "FAKE", FAKE_PINK)
	end
	for _, part in ipairs(model:GetChildren()) do
		if part:IsA("BasePart") then
			part.CanQuery = false
			part.CastShadow = false
		end
	end
	return model
end

-- A small brass arrow that hangs over the treasure of the player who is shown. Its tip is the pivot.
function ClientStandIns.pointer()
	local model = newModel("Pointer")
	triangle(model, Vector3.new(0, 0.6, 0), Vector3.new(0, 0, 0), 0.8, Color3.fromRGB(255, 208, 86))
	for _, part in ipairs(model:GetChildren()) do
		part.CanQuery = false
		part.CastShadow = false
	end
	return model
end

-- Tie-break ------------------------------------------------------------------------

-- Three steps for Layout.tieItem: tops at 5, 3 and 1. Its pivot belongs at (0, 0, 0) of the hall.
function ClientStandIns.tieShelf()
	local model = newModel("TieShelf")
	for row = 0, 2 do
		local top, z = 5 - row * 2, -0.5 + row * 1.5
		block(model, 0, top / 2 - 0.1, z, 9 - row * 0.04, top - 0.2, 1.5, WALNUT, Enum.Material.Wood)
		block(model, 0, top - 0.1, z - 0.02, 9.3 - row * 0.04, 0.2, 1.6, IVORY, MARBLE)
		for column = 0, 2 do
			local plate = block(model, (column - 1) * 3, top - 0.58, z + 0.77, 1.1, 0.62, 0.08, GOLD, METAL)
			local gui = Instance.new("SurfaceGui")
			gui.Face = Enum.NormalId.Back -- the shelf looks to +Z, to the camera
			gui.CanvasSize = Vector2.new(110, 62)
			local label = Instance.new("TextLabel")
			label.Size = UDim2.fromScale(1, 1)
			label.BackgroundTransparency = 1
			label.TextColor3 = Color3.fromRGB(34, 12, 7)
			label.Font = Enum.Font.GothamBold
			label.TextSize = 56
			label.Text = tostring(row * 3 + column + 1)
			label.Parent = gui
			gui.Parent = plate
		end
	end
	return model
end

-- All nine look the same.
function ClientStandIns.tieItem(item)
	local model = newModel("TieItem_" .. item)
	layers(model, {
		{ 0.12, 0.66, GOLD, METAL },
		{ 0.24, 0.8, DARK_BLUE, GLAZE },
		{ 0.36, 1.05, DARK_BLUE, GLAZE },
		{ 0.1, 1.1, IVORY, GLAZE },
		{ 0.24, 0.9, DARK_BLUE, GLAZE },
		{ 0.24, 0.46, DARK_BLUE, GLAZE },
		{ 0.1, 0.7, GOLD, METAL },
	})
	return model
end

return ClientStandIns
