-- Draws the panels that ViewLogic describes. The same key = the same panel: only its words change,
-- so the text box keeps its focus and its text.
local GuiService = game:GetService("GuiService")
local TweenService = game:GetService("TweenService")
local UserInputService = game:GetService("UserInputService")
local Workspace = game:GetService("Workspace")

local Ui = require(script.Parent:WaitForChild("Ui"))
local ViewLogic = require(script.Parent:WaitForChild("ViewLogic"))

local Panels = {}

local gui, act, onType
local shown = {} -- [place] = { key, frame, set(description), buttons = { [action] = button }, focus }
local locked = false
local ring -- shows which button the gamepad is on

local STYLE_FONTS = { small = "body", body = "body", title = "title", question = "title", answer = "title" }
local TONES = { text = "text", soft = "soft", hint = "hint" }

local function sizes()
	local screen = Workspace.CurrentCamera.ViewportSize
	return ViewLogic.sizes(screen.X, screen.Y)
end

function Panels.start(playerGui, onAction, onText)
	act, onType = onAction, onText
	gui = Ui.make("ScreenGui", {
		Name = "Panels",
		ResetOnSpawn = false,
		ScreenInsets = Enum.ScreenInsets.CoreUISafeInsets,
		DisplayOrder = 4,
		ZIndexBehavior = Enum.ZIndexBehavior.Sibling,
		Parent = playerGui,
	})
	ring = Ui.make("Frame", {
		Name = "Ring",
		BackgroundTransparency = 1,
		Position = UDim2.fromOffset(-5, -5),
		Size = UDim2.new(1, 10, 1, 10),
		Ui.corner(13),
		Ui.stroke(Ui.color.text, 0, 3),
	})
end

-- Parts of a panel ------------------------------------------------------------------

local function paintButton(button, description)
	local off = description.off or (locked and not description.free)
	button.Active = not off
	button.AutoButtonColor = not off
	button.Selectable = not off
	button.BackgroundTransparency = off and 0.45 or 0
	button.TextTransparency = off and 0.35 or 0
end

local FREE = { previous = true, next = true, closeHelp = true } -- need no answer of the server

local function newButton(panel, description, width, height, textSize)
	description.free = FREE[description.action]
	local button = Ui.make("TextButton", {
		Name = description.action .. (description.number or ""),
		Size = UDim2.fromOffset(width, height),
		BackgroundColor3 = description.main and Ui.color.main or Ui.color.second,
		FontFace = Ui.font.strong,
		TextSize = textSize,
		TextColor3 = description.main and Ui.color.mainText or Ui.color.text,
		Text = description.text,
		SelectionImageObject = ring,
		Ui.corner(9),
		Ui.stroke(description.main and Ui.color.hint or Ui.color.brass, description.main and 0.4 or 0.55),
	})
	local record = { button = button, description = description }
	function record.set(new)
		new.free = record.description.free
		record.description = new
		button.Text = new.text
		paintButton(button, new)
	end
	paintButton(button, description)
	button.Activated:Connect(function()
		local now = record.description
		if not now.off and (now.free or not locked) then
			act(now.action, now.number)
		end
	end)
	panel.buttons[description.action .. (description.number or "")] = record
	return record
end

local function textWidth(text, size)
	return math.ceil(utf8.len(text) * size * 0.54) + 26
end

local makers = {}

function makers.text(_, block, size)
	local label = Ui.text(block.text, size.text[block.style], Ui.font[STYLE_FONTS[block.style]], Ui.color[TONES[block.tone]])
	label.AutomaticSize = Enum.AutomaticSize.Y
	label.Size = UDim2.new(1, 0, 0, 0)
	label.TextWrapped = true
	return label, function(new)
		label.Text = new.text
		label.TextColor3 = Ui.color[TONES[new.tone]]
	end
end

function makers.input(panel, block, size)
	local sendWidth = size.phone and 92 or 120
	local box = Ui.make("TextBox", {
		Name = "Answer",
		Size = UDim2.new(1, -sendWidth - 8, 0, size.bigButton),
		BackgroundColor3 = Ui.color.field,
		FontFace = Ui.font.body,
		TextSize = size.text.body + 2,
		TextColor3 = Ui.color.text,
		PlaceholderText = block.hint,
		PlaceholderColor3 = Ui.color.soft,
		Text = block.text,
		TextXAlignment = Enum.TextXAlignment.Left,
		TextWrapped = true,
		ClearTextOnFocus = false,
		MultiLine = false,
		SelectionImageObject = ring,
		Ui.corner(9),
		Ui.pad(12, 2),
		Ui.stroke(Ui.color.brass, 0.2),
	})
	local send = newButton(panel, block.button, sendWidth, size.bigButton, size.text.button)
	send.button.LayoutOrder = 1
	-- A long answer gets smaller letters, so that all of it stays in the box.
	local function fit(text)
		box.TextSize = (utf8.len(text) or 0) > 36 and size.text.least or size.text.body + 2
	end
	fit(block.text)
	local function setOff(off)
		box.TextEditable = not off
		box.Selectable = not off
		if off then
			box:ReleaseFocus()
		end
	end
	setOff(block.off)
	box:GetPropertyChangedSignal("Text"):Connect(function()
		local text = ViewLogic.limitText(box.Text)
		fit(text)
		if text == box.Text then
			onType(text)
		else
			box.Text = text -- comes back here with the short text
		end
	end)
	box.FocusLost:Connect(function(enter)
		if enter then
			act("send")
		end
	end)
	panel.box = box
	return Ui.make("Frame", {
		BackgroundTransparency = 1,
		Size = UDim2.new(1, 0, 0, size.bigButton),
		Ui.list("row", 8),
		box,
		send.button,
	}), function(new)
		setOff(new.off)
		send.set(new.button)
	end
end

local WORDS = { fake = "FAKE", real = "REAL" }

local function newRow(row, textSize, height)
	local frame = Ui.make("Frame", {
		BackgroundColor3 = Ui.color.second,
		BackgroundTransparency = row.you and 0.45 or 1,
		Ui.corner(4),
	})
	local function cell(text, font, color, right, width, align)
		local label = Ui.text(text, textSize, font, color)
		label.AnchorPoint = Vector2.new(1, 0)
		label.Position = UDim2.new(1, -right, 0, 0)
		label.Size = UDim2.new(0, width, 1, 0)
		label.TextXAlignment = align
		label.Parent = frame
		return label
	end
	local wide = textSize * 4.9 -- "12 points"
	cell(row.total .. (row.total == "1" and " point" or " points"), Ui.font.body, Ui.color.text, 6, wide, Enum.TextXAlignment.Right)
	local right = 6 + wide + 4
	if row.plus ~= "" then
		cell(row.plus, Ui.font.strong, Ui.color.hint, right, textSize * 1.7, Enum.TextXAlignment.Right)
		right = right + textSize * 1.7 + 4
	end
	if row.mark then
		local color = row.mark == "hammer" and Ui.color.soft or Ui.color[row.mark]
		if WORDS[row.mark] then
			cell(WORDS[row.mark], Ui.font.strong, color, right, textSize * 2.7, Enum.TextXAlignment.Left)
		end
		right = right + textSize * 2.7 + 4
		local mark = Ui.mark(row.mark, textSize)
		mark.AnchorPoint = Vector2.new(1, 0.5)
		mark.Position = UDim2.new(1, -right, 0.5, 0)
		mark.Parent = frame
		right = right + textSize + 6
	end
	local name = Ui.text(row.name or "", textSize, row.you and Ui.font.strong or Ui.font.body, Ui.color.text)
	name.Position = UDim2.fromOffset(6, 0)
	name.Size = UDim2.new(1, -right - 6, 1, 0)
	name.TextXAlignment = Enum.TextXAlignment.Left
	name.TextTruncate = Enum.TextTruncate.AtEnd
	name.Parent = frame
	return frame, height
end

function makers.rows(_, block, size)
	local two = #block.rows > (size.phone and 4 or 6)
	local textSize = two and size.text.least or size.text.small
	local height = textSize + (size.phone and 2 or 6)
	local columns = two and 2 or 1
	local frame = Ui.make("Frame", { BackgroundTransparency = 1 })
	local perColumn = math.ceil(#block.rows / columns)
	frame.Size = UDim2.new(1, 0, 0, perColumn * height)
	for index, row in ipairs(block.rows) do
		local column = math.floor((index - 1) / perColumn)
		local item = newRow(row, textSize, height)
		item.Position = UDim2.new(column / columns, column * 6, 0, (index - 1) % perColumn * height)
		item.Size = UDim2.new(1 / columns, two and -6 or 0, 0, height)
		item.Parent = frame
	end
	-- The rows of one list never change. With another number of rows the key of the panel is new.
	return frame, function() end
end

-- Panels --------------------------------------------------------------------------

local function newFrame(name, width)
	return Ui.make("Frame", {
		Name = name,
		AnchorPoint = Vector2.new(0.5, 0),
		AutomaticSize = Enum.AutomaticSize.Y,
		Size = UDim2.fromOffset(width, 0),
		BackgroundColor3 = Ui.color.panel,
		BackgroundTransparency = Ui.PANEL_TRANSPARENCY,
		Active = true,
		Ui.corner(10),
		Ui.stroke(Ui.color.brass, 0.25),
	})
end

local function topOffset()
	return Panels.pillBelow and 4 + ViewLogic.PILL_HEIGHT + 6 or 4
end

local build = {}

function build.top(panel, description)
	local size = sizes()
	local width = description.small and size.smallPanelWidth or size.panelWidth
	local frame = newFrame("Top", width)
	frame.Position = UDim2.new(0.5, 0, 0, topOffset())
	Ui.pad(size.phone and 12 or 18, size.padding).Parent = frame
	local column = frame
	local side
	if description.side then
		local text = description.side.text
		local sideWidth = math.max(88, textWidth(text, size.text.button))
		side = newButton(panel, description.side, sideWidth, size.bigButton, size.text.button)
		side.button.LayoutOrder = 2
		Ui.list("row", 12).Parent = frame
		column = Ui.make("Frame", {
			BackgroundTransparency = 1,
			AutomaticSize = Enum.AutomaticSize.Y,
			Size = UDim2.new(1, -sideWidth - 12, 0, 0),
			Parent = frame,
		})
		side.button.Parent = frame
	end
	Ui.list("column", size.gap).Parent = column
	local setters = {}
	for index, block in ipairs(description.blocks) do
		local object, set = makers[block.kind](panel, block, size)
		object.LayoutOrder = index
		object.Parent = column
		setters[index] = set
	end
	panel.frame = frame
	function panel.set(new)
		for index, block in ipairs(new.blocks) do
			setters[index](block)
		end
		if side then
			side.set(new.side)
		end
	end
	function panel.typing(isTyping)
		-- The phone keyboard covers the lower half: leave out the question.
		if panel.box then
			for _, child in ipairs(column:GetChildren()) do
				if child:IsA("TextLabel") and child.LayoutOrder == 1 then
					child.Visible = not isTyping
				end
			end
		end
	end
end

function build.dock(panel, description)
	local size = sizes()
	local row = Ui.list("row", 8)
	row.HorizontalAlignment = Enum.HorizontalAlignment.Center
	local frame = Ui.make("Frame", {
		Name = "Dock",
		AnchorPoint = Vector2.new(0.5, 1),
		Position = UDim2.new(0.5, 0, 1, -size.margin),
		Size = UDim2.fromOffset(size.dockWidth, size.bigButton),
		BackgroundTransparency = 1,
		row,
	})
	local records = {}
	for index, item in ipairs(description.buttons) do
		local textSize = item.main and size.text.button + 2 or size.phone and 16 or size.text.button
		local width = size.button
		if item.main then
			width = size.phone and 96 or 150
		elseif item.apart then -- measured: these words are 0.42 of the text size for each letter
			width = math.ceil(utf8.len(item.text) * textSize * 0.46) + 26
		end
		local record = newButton(panel, item, width, size.bigButton, textSize)
		record.button.LayoutOrder = 2 * index
		record.button.Parent = frame
		records[index] = record
		if item.apart then -- so that nobody presses it by accident
			Ui.make("Frame", {
				Name = "Apart",
				BackgroundTransparency = 1,
				Size = UDim2.fromOffset(size.phone and 8 or 24, 1),
				LayoutOrder = 2 * index - 1,
				Parent = frame,
			})
		end
	end
	panel.frame = frame
	function panel.set(new)
		for index, item in ipairs(new.buttons) do
			records[index].set(item)
		end
	end
end

function build.pad(panel, description)
	local size = sizes()
	local step = size.button + 8
	local screen = Workspace.CurrentCamera.ViewportSize
	local frame = newFrame("Pad", 3 * step - 8 + 20)
	frame.AnchorPoint = Vector2.new(0, 0)
	-- Right of the corner for the thumb, under the title.
	frame.Position = UDim2.fromOffset(math.ceil(screen.X * 0.2), topOffset() + 2 * size.padding + size.text.title + 8)
	frame.AutomaticSize = Enum.AutomaticSize.None
	frame.Size = UDim2.fromOffset(3 * step - 8 + 20, 3 * step - 8 + 20)
	local records = {}
	for index, item in ipairs(description.items) do
		item.action, item.text = "pick", tostring(item.number)
		local record = newButton(panel, item, size.button, size.button, size.text.title)
		record.button.Position = UDim2.fromOffset(10 + (index - 1) % 3 * step, 10 + math.floor((index - 1) / 3) * step)
		record.button.Parent = frame
		records[index] = record
	end
	panel.frame = frame
	function panel.set(new)
		for index, item in ipairs(new.items) do
			item.action, item.text = "pick", tostring(item.number)
			records[index].set(item)
		end
	end
	-- the first number that is still free
	for _, item in ipairs(description.items) do
		if not item.off then
			panel.focus = "pick" .. item.number
			break
		end
	end
end

local function remove(place)
	local panel = shown[place]
	if panel then
		if panel.box then
			panel.box:ReleaseFocus()
		end
		if GuiService.SelectedObject and GuiService.SelectedObject:IsDescendantOf(panel.frame) then
			GuiService.SelectedObject = nil
		end
		panel.frame:Destroy()
		shown[place] = nil
	end
end

local function appear(frame)
	if GuiService.ReducedMotionEnabled then
		return
	end
	local scale = Ui.make("UIScale", { Scale = 0.95, Parent = frame })
	TweenService:Create(scale, TweenInfo.new(0.18, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), { Scale = 1 }):Play()
end

-- Puts the gamepad on the main button.
function Panels.focus()
	if UserInputService.PreferredInput ~= Enum.PreferredInput.Gamepad then
		return
	end
	for _, place in ipairs({ "dock", "pad", "top" }) do
		local panel = shown[place]
		if panel and panel.focus then
			local target = panel.focus == "input" and panel.box or (panel.buttons[panel.focus] or {}).button
			if target then
				GuiService.SelectedObject = target
				return
			end
		end
	end
end

-- screen: from ViewLogic.screen, or an empty table to hide everything.
function Panels.show(screen)
	local isNew = false
	for _, place in ipairs({ "top", "dock", "pad" }) do
		local description, panel = screen[place], shown[place]
		if not description then
			remove(place)
		elseif panel and panel.key == description.key then
			panel.set(description)
		else
			remove(place)
			panel = { key = description.key, buttons = {}, focus = description.focus }
			build[place](panel, description)
			panel.frame.Parent = gui
			shown[place] = panel
			appear(panel.frame)
			isNew = true
		end
	end
	if isNew then
		Panels.focus()
	end
end

-- Another screen size: draw everything again. The text stays, because it is in the description.
function Panels.redraw(screen)
	for _, place in ipairs({ "top", "dock", "pad" }) do
		remove(place)
	end
	Panels.show(screen)
end

function Panels.setLocked(isLocked)
	if locked == isLocked then
		return
	end
	locked = isLocked
	for _, panel in pairs(shown) do
		for _, record in pairs(panel.buttons) do
			paintButton(record.button, record.description)
		end
	end
end

function Panels.setTyping(isTyping)
	if shown.top and shown.top.typing then
		shown.top.typing(isTyping)
	end
end

function Panels.focusBox()
	if shown.top and shown.top.box then
		shown.top.box:CaptureFocus()
	end
end

-- Part of the screen height that the top panel covers, with the top bar.
function Panels.covered(topbarHeight)
	local panel = shown.top
	if not panel then
		return 0
	end
	local height = Workspace.CurrentCamera.ViewportSize.Y
	return math.min(0.6, (topbarHeight + topOffset() + panel.frame.AbsoluteSize.Y) / height)
end

-- The word after a hit, low in the picture so that the sign stays free. result nil: away with it.
function Panels.hit(words, result)
	local old = gui:FindFirstChild("Hit")
	if old then
		old:Destroy()
	end
	if not result then
		return
	end
	local size = sizes()
	local color = Ui.color[result]
	local label = Ui.text(words, size.phone and 32 or 48, Ui.font.title, color)
	label.AutomaticSize = Enum.AutomaticSize.XY
	label.LayoutOrder = 1
	local row = Ui.list("row", 12)
	local frame = Ui.make("Frame", {
		Name = "Hit",
		AnchorPoint = Vector2.new(0.5, 1),
		Position = UDim2.new(0.5, 0, 1, -size.margin - 4),
		AutomaticSize = Enum.AutomaticSize.XY,
		BackgroundColor3 = Ui.color.panel,
		BackgroundTransparency = Ui.PANEL_TRANSPARENCY,
		Ui.corner(10),
		Ui.stroke(color, 0.2, 2),
		Ui.pad(20, 8),
		row,
		Ui.mark(result, size.phone and 30 or 44),
		label,
		Parent = gui,
	})
	appear(frame)
end

return Panels
