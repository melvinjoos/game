-- Colours, fonts and small helpers for everything on the screen.
local Ui = {}

Ui.color = {
	panel = Color3.fromRGB(11, 39, 51), -- #0B2733
	field = Color3.fromRGB(5, 22, 30),
	text = Color3.fromRGB(248, 244, 233), -- #F8F4E9
	soft = Color3.fromRGB(197, 187, 166), -- #C5BBA6
	main = Color3.fromRGB(246, 190, 64), -- #F6BE40
	mainText = Color3.fromRGB(34, 12, 7), -- #220C07
	second = Color3.fromRGB(28, 90, 108), -- #1C5A6C
	hint = Color3.fromRGB(255, 208, 86), -- #FFD056
	brass = Color3.fromRGB(176, 134, 62),
	fake = Color3.fromRGB(255, 130, 166), -- #FF82A6, only after the reveal
	real = Color3.fromRGB(86, 222, 178), -- #56DEB2, only after the reveal
}
Ui.PANEL_TRANSPARENCY = 0.1

local SERIF = Font.fromEnum(Enum.Font.Merriweather).Family
local SANS = Font.fromEnum(Enum.Font.GothamMedium).Family
Ui.font = {
	title = Font.new(SERIF, Enum.FontWeight.Bold),
	body = Font.new(SANS, Enum.FontWeight.Medium),
	strong = Font.new(SANS, Enum.FontWeight.Bold),
}

-- Makes an instance. The number keys of `properties` are its children.
function Ui.make(class, properties)
	local object = Instance.new(class)
	local parent = properties.Parent
	if object:IsA("GuiObject") then
		object.BorderSizePixel = 0
	end
	for key, value in pairs(properties) do
		if type(key) == "string" and key ~= "Parent" then
			object[key] = value
		end
	end
	for _, child in ipairs(properties) do
		child.Parent = object
	end
	object.Parent = parent
	return object
end

function Ui.corner(radius)
	return Ui.make("UICorner", { CornerRadius = UDim.new(0, radius) })
end

function Ui.stroke(color, transparency, thickness)
	return Ui.make("UIStroke", {
		Color = color,
		Transparency = transparency,
		Thickness = thickness or 1,
		ApplyStrokeMode = Enum.ApplyStrokeMode.Border,
	})
end

function Ui.pad(x, y)
	return Ui.make("UIPadding", {
		PaddingLeft = UDim.new(0, x),
		PaddingRight = UDim.new(0, x),
		PaddingTop = UDim.new(0, y or x),
		PaddingBottom = UDim.new(0, y or x),
	})
end

function Ui.list(direction, gap, across)
	local row = direction == "row"
	return Ui.make("UIListLayout", {
		FillDirection = row and Enum.FillDirection.Horizontal or Enum.FillDirection.Vertical,
		HorizontalAlignment = row and Enum.HorizontalAlignment.Left or Enum.HorizontalAlignment.Center,
		VerticalAlignment = row and Enum.VerticalAlignment.Center or Enum.VerticalAlignment.Top,
		Padding = UDim.new(0, gap),
		SortOrder = Enum.SortOrder.LayoutOrder,
		Wraps = across == true,
	})
end

function Ui.text(text, size, font, color)
	return Ui.make("TextLabel", {
		BackgroundTransparency = 1,
		FontFace = font,
		TextSize = size,
		TextColor3 = color,
		Text = text,
	})
end

local function bar(parent, x, y, length, thickness, turn, color)
	Ui.make("Frame", {
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(x, y),
		Size = UDim2.fromScale(length, thickness),
		Rotation = turn,
		BackgroundColor3 = color,
		Parent = parent,
	})
end

-- A small drawn sign: "fake" = zigzag, "real" = star with five points, "hammer".
function Ui.mark(kind, size)
	local box = Ui.make("Frame", { Name = "Mark", BackgroundTransparency = 1, Size = UDim2.fromOffset(size, size) })
	if kind == "fake" then
		bar(box, 0.5, 0.21, 0.48, 0.2, 145, Ui.color.fake)
		bar(box, 0.5, 0.5, 0.5, 0.2, 35, Ui.color.fake)
		bar(box, 0.5, 0.79, 0.48, 0.2, 145, Ui.color.fake)
	elseif kind == "real" then
		for step = 0, 4 do -- five lines from point to point
			local angle = math.rad(step * 72)
			bar(box, 0.5 + math.sin(angle) * 0.13, 0.53 - math.cos(angle) * 0.13, 0.9, 0.15, step * 72, Ui.color.real)
		end
		bar(box, 0.5, 0.53, 0.3, 0.3, 0, Ui.color.real)
	else
		bar(box, 0.46, 0.62, 0.15, 0.74, 35, Ui.color.soft)
		bar(box, 0.66, 0.32, 0.62, 0.32, 35, Ui.color.brass)
	end
	return box
end

return Ui
