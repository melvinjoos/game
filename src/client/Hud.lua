-- The small things: the pill at the top, the help button and the names over the heads.
local Players = game:GetService("Players")
local GuiService = game:GetService("GuiService")
local Workspace = game:GetService("Workspace")

local Ui = require(script.Parent:WaitForChild("Ui"))
local ViewLogic = require(script.Parent:WaitForChild("ViewLogic"))

local Hud = {}
Hud.belowTopbar = false -- true when the pill had to go under the top bar

local topGui, safeGui, pill, help, words
local labels = {} -- [id] = { gui, name }
local nameHome

function Hud.start(playerGui, onHelp)
	topGui = Ui.make("ScreenGui", {
		Name = "HudTop",
		ResetOnSpawn = false,
		ScreenInsets = Enum.ScreenInsets.TopbarSafeInsets, -- the free part of the top bar
		DisplayOrder = 5,
		Parent = playerGui,
	})
	safeGui = Ui.make("ScreenGui", {
		Name = "HudSafe",
		ResetOnSpawn = false,
		ScreenInsets = Enum.ScreenInsets.CoreUISafeInsets,
		DisplayOrder = 5,
		Parent = playerGui,
	})
	nameHome = playerGui

	words = {
		word = Ui.text("", 18, Ui.font.strong, Ui.color.text),
		clock = Ui.text("", 18, Ui.font.strong, Ui.color.hint),
		points = Ui.text("", 18, Ui.font.body, Ui.color.soft),
	}
	for index, name in ipairs({ "word", "clock", "line", "points" }) do
		if name == "line" then
			words.line = Ui.make("Frame", { Size = UDim2.fromOffset(1, 18), BackgroundColor3 = Ui.color.brass })
		else
			words[name].AutomaticSize = Enum.AutomaticSize.X
			words[name].Size = UDim2.new(0, 0, 1, 0)
		end
		words[name].Name = name
		words[name].LayoutOrder = index
	end
	local row = Ui.list("row", 8)
	row.HorizontalAlignment = Enum.HorizontalAlignment.Center
	pill = Ui.make("Frame", {
		Name = "Pill",
		AnchorPoint = Vector2.new(0.5, 0.5),
		BackgroundColor3 = Ui.color.panel,
		BackgroundTransparency = Ui.PANEL_TRANSPARENCY,
		Visible = false,
		row,
		Ui.corner(20),
		Ui.stroke(Ui.color.brass, 0.35),
		words.word,
		words.clock,
		words.line,
		words.points,
		Parent = topGui,
	})

	help = Ui.make("TextButton", {
		Name = "Help",
		AnchorPoint = Vector2.new(1, 0),
		Position = UDim2.new(1, -8, 0, 4),
		Size = UDim2.fromOffset(ViewLogic.HELP_SIZE, ViewLogic.HELP_SIZE),
		BackgroundColor3 = Ui.color.second,
		FontFace = Ui.font.strong,
		Text = "?",
		TextSize = 26,
		TextColor3 = Ui.color.text,
		Visible = false,
		Ui.corner(22),
		Ui.stroke(Ui.color.brass, 0.35),
		Parent = safeGui,
	})
	help.Activated:Connect(onHelp)
end

-- Puts the pill in the top bar, or just under it when the free part is too small.
local function placePill(phase)
	local screen = Workspace.CurrentCamera.ViewportSize
	local small = phase == "lobby" or phase == "away" or phase == "end"
	local width = ViewLogic.pillWidth(screen.X, screen.Y, small)
	local free = topGui.AbsoluteSize
	Hud.belowTopbar = free.X < width + 8 or free.Y < ViewLogic.PILL_HEIGHT
	pill.Size = UDim2.fromOffset(width, ViewLogic.PILL_HEIGHT)
	if Hud.belowTopbar then
		pill.Parent = safeGui
		pill.Position = UDim2.new(0.5, 0, 0, 4 + ViewLogic.PILL_HEIGHT / 2)
	else
		-- The middle of the screen when that part is free, else as near as it can be.
		local left = topGui.AbsolutePosition.X
		local half = width / 2 + 4
		local x = math.max(half, math.min(free.X - half, screen.X / 2 - left))
		pill.Parent = topGui
		pill.Position = UDim2.new(0, x, 0.5, 0)
	end
end

-- description: from ViewLogic.pill
function Hud.setPill(description, phase)
	placePill(phase)
	pill.Visible = true
	words.word.Text = description.word
	words.clock.Text = description.clock or ""
	words.clock.Visible = description.clock ~= nil
	words.clock.TextColor3 = description.hint and Ui.color.hint or Ui.color.text
	words.points.Text = description.points or ""
	words.points.Visible = description.points ~= nil
	words.line.Visible = description.points ~= nil
end

function Hud.setHelp(visible)
	help.Visible = visible
end

-- The figure of a player of the match: a real character or a test figure.
function Hud.actor(id)
	local player = Players:GetPlayerByUserId(id)
	if player then
		return player.Character
	end
	local museum = Workspace:FindFirstChild("Museum")
	local bots = museum and museum:FindFirstChild("Bots")
	return bots and bots:FindFirstChild(tostring(id))
end

local function newLabel()
	local name = Ui.text("", 16, Ui.font.strong, Ui.color.text)
	name.AutomaticSize = Enum.AutomaticSize.X
	name.Size = UDim2.new(0, 0, 1, 0)
	local gui = Ui.make("BillboardGui", {
		Name = "Name",
		Size = UDim2.fromOffset(160, 24),
		StudsOffsetWorldSpace = Vector3.new(0, 1.5, 0),
		AlwaysOnTop = true,
		LightInfluence = 0,
		ResetOnSpawn = false,
		Ui.make("Frame", {
			AnchorPoint = Vector2.new(0.5, 0.5),
			Position = UDim2.fromScale(0.5, 0.5),
			Size = UDim2.new(0, 0, 1, 0),
			AutomaticSize = Enum.AutomaticSize.X,
			BackgroundColor3 = Ui.color.panel,
			BackgroundTransparency = 0.15,
			Ui.corner(6),
			Ui.pad(7, 0),
			name,
		}),
		Parent = nameHome,
	})
	return { gui = gui, name = name }
end

-- list: from ViewLogic.labels. Call it again now and then: a character can come late.
function Hud.setLabels(list)
	local here = {}
	for _, item in ipairs(list) do
		here[item.id] = true
		local label = labels[item.id]
		if not label then
			label = newLabel()
			labels[item.id] = label
		end
		local actor = Hud.actor(item.id)
		label.name.Text = item.name or ""
		label.gui.Adornee = actor and actor:FindFirstChild("Head") or nil
		label.gui.Enabled = label.gui.Adornee ~= nil
	end
	for id, label in pairs(labels) do
		if not here[id] then
			label.gui:Destroy()
			labels[id] = nil
		end
	end
end

-- Height of the Roblox top bar.
function Hud.topbarHeight()
	local inset = GuiService:GetGuiInset()
	return inset.Y
end

return Hud
