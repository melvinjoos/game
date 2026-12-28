-- A small fake Roblox for the tests and the preview pictures: only what our client and Stage use.
-- It does not replace Studio. Time is not real: F.run(seconds) moves it.
local F = { now = 1000, warnings = {}, fired = {}, viewport = { 1366, 768 }, topbar = { 164, 0, 1366 - 164, 58 }, reduced = false, abs = {}, core = { Chat = true, PlayerList = true, Backpack = true, EmotesMenu = true }, sets = {}, modules = {} }

-- Values -----------------------------------------------------------------------------
local types = setmetatable({}, { __mode = "k" })
local function typeof(value)
	return types[value] or type(value)
end
local function value(name, fields, meta)
	types[fields] = name
	return setmetatable(fields, meta)
end

local V3, CF = {}, {}
local vmeta = {}
local function v3(x, y, z)
	return value("Vector3", { X = x or 0, Y = y or 0, Z = z or 0 }, vmeta)
end
vmeta.__index = function(self, key)
	if key == "Magnitude" then
		return math.sqrt(self.X ^ 2 + self.Y ^ 2 + self.Z ^ 2)
	elseif key == "Unit" then
		return self / self.Magnitude
	end
	return V3[key]
end
vmeta.__add = function(a, b) return v3(a.X + b.X, a.Y + b.Y, a.Z + b.Z) end
vmeta.__sub = function(a, b) return v3(a.X - b.X, a.Y - b.Y, a.Z - b.Z) end
vmeta.__unm = function(a) return v3(-a.X, -a.Y, -a.Z) end
vmeta.__mul = function(a, b)
	if type(a) == "number" then a, b = b, a end
	if type(b) == "number" then return v3(a.X * b, a.Y * b, a.Z * b) end
	return v3(a.X * b.X, a.Y * b.Y, a.Z * b.Z)
end
vmeta.__div = function(a, b) return v3(a.X / b, a.Y / b, a.Z / b) end
function V3:Dot(b) return self.X * b.X + self.Y * b.Y + self.Z * b.Z end
function V3:Cross(b) return v3(self.Y * b.Z - self.Z * b.Y, self.Z * b.X - self.X * b.Z, self.X * b.Y - self.Y * b.X) end

local cmeta = {}
-- p, and the rows of the turn
local function cf(p, r)
	return value("CFrame", { p = p, r = r }, cmeta)
end
local SAME = { 1, 0, 0, 0, 1, 0, 0, 0, 1 }
local function turned(r, v)
	return v3(r[1] * v.X + r[2] * v.Y + r[3] * v.Z, r[4] * v.X + r[5] * v.Y + r[6] * v.Z, r[7] * v.X + r[8] * v.Y + r[9] * v.Z)
end
local function times(a, b)
	local out = {}
	for row = 0, 2 do
		for column = 1, 3 do
			out[row * 3 + column] = a[row * 3 + 1] * b[column] + a[row * 3 + 2] * b[column + 3] + a[row * 3 + 3] * b[column + 6]
		end
	end
	return out
end
cmeta.__index = function(self, key)
	local p, r = rawget(self, "p"), rawget(self, "r")
	if key == "Position" then return p
	elseif key == "X" or key == "Y" or key == "Z" then return p[key]
	elseif key == "LookVector" then return v3(-r[3], -r[6], -r[9])
	elseif key == "UpVector" then return v3(r[2], r[5], r[8])
	elseif key == "RightVector" then return v3(r[1], r[4], r[7]) end
	return CF[key]
end
cmeta.__mul = function(a, b)
	if typeof(b) == "Vector3" then return turned(a.r, b) + a.p end
	return cf(turned(a.r, b.p) + a.p, times(a.r, b.r))
end
cmeta.__add = function(a, b) return cf(a.p + b, a.r) end
cmeta.__sub = function(a, b) return cf(a.p - b, a.r) end
function CF:Inverse()
	local r = self.r
	local back = { r[1], r[4], r[7], r[2], r[5], r[8], r[3], r[6], r[9] }
	return cf(-turned(back, self.p), back)
end
function CF:ToObjectSpace(other) return self:Inverse() * other end
local function fromAxes(p, x, y, z)
	return cf(p, { x.X, y.X, z.X, x.Y, y.Y, z.Y, x.Z, y.Z, z.Z })
end
function CF:Lerp(goal, part) -- good enough for a picture
	local function mix(name) return self[name] * (1 - part) + goal[name] * part end
	local look, up = mix("LookVector").Unit, mix("UpVector")
	local x = look:Cross(up).Unit
	return fromAxes(self.p * (1 - part) + goal.p * part, x, x:Cross(look), -look)
end
local CFrame = {
	new = function(x, y, z, ...)
		if typeof(x) == "Vector3" then return cf(x, SAME) end
		local r = { ... }
		return cf(v3(x, y, z), #r == 9 and r or SAME)
	end,
	Angles = function(x, y, z)
		local a, b = math.cos(x), math.sin(x)
		local c, d = math.cos(y), math.sin(y)
		local e, f = math.cos(z), math.sin(z)
		return cf(v3(), times(times({ 1, 0, 0, 0, a, -b, 0, b, a }, { c, 0, d, 0, 1, 0, -d, 0, c }), { e, -f, 0, f, e, 0, 0, 0, 1 }))
	end,
	lookAt = function(from, to)
		local look = (to - from).Unit
		local x = look:Cross(v3(0, 1, 0)).Unit
		return fromAxes(from, x, x:Cross(look), -look)
	end,
	fromMatrix = function(p, x, y, z)
		return fromAxes(p, x, y, z or x:Cross(y).Unit)
	end,
}
local Vector3 = { new = v3, zero = v3() }
local v2meta = { __add = function(a, b) return a end }
local Vector2 = { new = function(x, y) return value("Vector2", { X = x or 0, Y = y or 0 }, v2meta) end }
local UDim = { new = function(s, o) return value("UDim", { Scale = s, Offset = o }) end }
local function udim2(a, b, c, d)
	return value("UDim2", { X = UDim.new(a, b), Y = UDim.new(c, d) })
end
local UDim2 = {
	new = udim2,
	fromScale = function(x, y) return udim2(x, 0, y, 0) end,
	fromOffset = function(x, y) return udim2(0, x, 0, y) end,
}
local Color3 = { fromRGB = function(r, g, b) return value("Color3", { R = r / 255, G = g / 255, B = b / 255 }) end }
local Font = {
	new = function(family, weight) return value("Font", { Family = family, Weight = weight }) end,
	fromEnum = function(font) return value("Font", { Family = font.Name, Weight = "Regular" }) end,
}
local Enum = setmetatable({}, { __index = function(self, kind)
	local list = setmetatable({}, { __index = function(items, name)
		local item = value("EnumItem", { Name = name, Value = 200, Kind = kind })
		rawset(items, name, item)
		return item
	end })
	rawset(self, kind, list)
	return list
end })

-- Threads ---------------------------------------------------------------------------
local sleeping = {} -- { thread, wakeAt }
local function resume(thread, ...)
	local ok, problem = coroutine.resume(thread, ...)
	if not ok then
		error(debug.traceback(thread, tostring(problem)), 0)
	end
end
local task = {
	wait = function(seconds)
		local start = F.now
		table.insert(sleeping, { coroutine.running(), F.now + (seconds or 0.016) })
		coroutine.yield()
		return F.now - start
	end,
	spawn = function(run, ...)
		resume(coroutine.create(run), ...)
	end,
}
local function signal()
	local s = { list = {}, waiting = {} }
	function s:Connect(run)
		local connection = { run = run }
		function connection:Disconnect() self.run = nil end
		table.insert(s.list, connection)
		return connection
	end
	function s:Wait()
		table.insert(s.waiting, (coroutine.running()))
		return coroutine.yield()
	end
	function s:Fire(...)
		local waiting = s.waiting
		s.waiting = {}
		for _, connection in ipairs({ table.unpack(s.list) }) do
			if connection.run then
				resume(coroutine.create(connection.run), ...)
			end
		end
		for _, thread in ipairs(waiting) do
			resume(thread, ...)
		end
	end
	return s
end

-- Instances ----------------------------------------------------------------------------
local PARTS = { Part = true, WedgePart = true, SpawnLocation = true }
local DEFAULTS = {
	Part = { Transparency = 0, CastShadow = true, Anchored = false, CanCollide = true, Size = v3(4, 1, 2) },
	Motor6D = { C0 = CFrame.new(), C1 = CFrame.new(), Transform = CFrame.new() },
	Weld = { C0 = CFrame.new(), C1 = CFrame.new() },
	gui = { Visible = true, LayoutOrder = 0, Rotation = 0, BackgroundTransparency = 0, TextTransparency = 0, Position = udim2(0, 0, 0, 0), Size = udim2(0, 0, 0, 0), AnchorPoint = Vector2.new(0, 0) },
}
DEFAULTS.WedgePart = DEFAULTS.Part
for _, class in ipairs({ "Frame", "TextLabel", "TextButton", "TextBox" }) do
	DEFAULTS[class] = DEFAULTS.gui
end
local SIGNALS = { Activated = true, FocusLost = true, OnClientEvent = true, OnServerEvent = true, CharacterAdded = true, Changed = true }

local methods = {}
local imeta = {}
local function raw(object) return rawget(object, "_") end
local function newInstance(class)
	local object = value("Instance", { _ = { ClassName = class, Name = class, children = {}, changed = {} } }, imeta)
	return object
end
imeta.__index = function(self, key)
	local data = raw(self)
	if data[key] ~= nil then return data[key] end
	if methods[key] then return methods[key] end
	if SIGNALS[key] then
		data[key] = signal()
		return data[key]
	elseif key == "Position" and PARTS[data.ClassName] then
		return data.CFrame.Position
	elseif key == "AbsoluteSize" then
		if data.ClassName == "ScreenGui" then
			local bar = data.ScreenInsets.Name == "TopbarSafeInsets"
			return bar and Vector2.new(F.topbar[3], F.topbar[4]) or Vector2.new(F.viewport[1], F.viewport[2] - F.topbar[4])
		end
		local size = F.abs[data.Name] or { 100, 120 }
		return Vector2.new(size[1], size[2])
	elseif key == "AbsolutePosition" then
		return Vector2.new(data.ScreenInsets and data.ScreenInsets.Name == "TopbarSafeInsets" and F.topbar[1] or 0, 0)
	end
	local defaults = DEFAULTS[data.ClassName]
	if defaults and defaults[key] ~= nil then return defaults[key] end
	for _, child in ipairs(data.children) do
		if child.Name == key then return child end
	end
	return nil
end
imeta.__newindex = function(self, key, new)
	local data = raw(self)
	if key == "Parent" then
		assert(not data.destroyed or new == nil, "parent of a destroyed instance")
		if data.Parent then
			for index, child in ipairs(data.Parent.children) do
				if child == self then table.remove(data.Parent.children, index) break end
			end
		end
		data.Parent = new
		if new then table.insert(new.children, self) end
		return
	elseif key == "Position" and PARTS[data.ClassName] then
		data.CFrame = CFrame.new(new)
		return
	end
	local old = data[key]
	data[key] = new
	F.sets[data.ClassName .. "." .. key] = typeof(new) == "EnumItem" and "Enum." .. new.Kind .. "." .. new.Name or typeof(new)
	if old ~= new and data.changed[key] then
		data.changed[key]:Fire()
	end
end
function methods:GetChildren() return { table.unpack(self.children) } end
function methods:GetDescendants()
	local list = {}
	for _, child in ipairs(self.children) do
		table.insert(list, child)
		for _, deeper in ipairs(child:GetDescendants()) do table.insert(list, deeper) end
	end
	return list
end
function methods:FindFirstChild(name, deep)
	for _, child in ipairs(self.children) do
		if child.Name == name then return child end
	end
	if deep then
		for _, child in ipairs(self.children) do
			local found = child:FindFirstChild(name, true)
			if found then return found end
		end
	end
	return nil
end
function methods:WaitForChild(name) return assert(self:FindFirstChild(name), "WaitForChild " .. name) end
function methods:IsA(class)
	local own = self.ClassName
	return own == class or (class == "BasePart" and PARTS[own] == true)
		or (class == "GuiObject" and DEFAULTS[own] == DEFAULTS.gui)
		or (class == "Light" and (own == "PointLight" or own == "SpotLight"))
end
function methods:FindFirstChildOfClass(class)
	for _, child in ipairs(self.children) do
		if child.ClassName == class then return child end
	end
	return nil
end
function methods:FindFirstChildWhichIsA(class, deep)
	for _, child in ipairs(self.children) do
		if child:IsA(class) then return child end
		local found = deep and child:FindFirstChildWhichIsA(class, true)
		if found then return found end
	end
	return nil
end
function methods:IsDescendantOf(other)
	local up = self.Parent
	while up do
		if up == other then return true end
		up = up.Parent
	end
	return false
end
function methods:Destroy()
	self.Parent = nil
	raw(self).destroyed = true
	for _, child in ipairs(self:GetChildren()) do child:Destroy() end
end
function methods:GetPropertyChangedSignal(name)
	local data = raw(self)
	data.changed[name] = data.changed[name] or signal()
	return data.changed[name]
end
local function eachPart(object, run)
	for _, child in ipairs(object.children) do
		if PARTS[child.ClassName] then run(child) end
		eachPart(child, run)
	end
end
function methods:GetPivot()
	if PARTS[self.ClassName] then return self.CFrame * (self.PivotOffset or CFrame.new()) end
	return self.PrimaryPart:GetPivot()
end
function methods:PivotTo(place)
	local move = place * self:GetPivot():Inverse()
	eachPart(self, function(part) part.CFrame = move * part.CFrame end)
end
function methods:ScaleTo(scale)
	local pivot = self:GetPivot()
	eachPart(self, function(part)
		local own = pivot:ToObjectSpace(part.CFrame)
		part.CFrame = pivot * CFrame.new(own.Position * scale) * (own - own.Position)
		part.Size = part.Size * scale
	end)
end
function methods:FireServer(...) table.insert(F.fired, { self.Name, ... }) end
function methods:CaptureFocus() F.focus = self end
function methods:ReleaseFocus() if F.focus == self then F.focus = nil end end
function methods:Play() end
function methods:ScreenPointToRay() return { Origin = v3(), Direction = v3(0, 0, -1) } end
function methods:Raycast() return F.hit and { Instance = F.hit } or nil end

-- Services -----------------------------------------------------------------------------
local function service(name, properties)
	local object = newInstance(name)
	for key, item in pairs(properties or {}) do raw(object)[key] = item end
	return object
end
local camera = service("Camera", { ViewportSize = Vector2.new(1366, 768), CFrame = CFrame.lookAt(v3(-8, 9, 20.5), v3(0, 4, 0)), FieldOfView = 70 })
local playerGui = service("PlayerGui")
playerGui.Name = "PlayerGui"
local localPlayer = service("Player", { UserId = 11 })
playerGui.Parent = localPlayer
F.localPlayer = localPlayer
local renderSteps = {}
local run = service("RunService", { PreSimulation = signal(), Heartbeat = signal() })
function methods:BindToRenderStep(_, _, step) table.insert(renderSteps, step) end
local services = {
	Workspace = service("Workspace", { CurrentCamera = camera }),
	ReplicatedStorage = service("ReplicatedStorage"),
	StarterGui = service("StarterGui"),
	SoundService = service("SoundService"),
	Debris = service("Debris"),
	TweenService = service("TweenService"),
	RunService = run,
	UserInputService = service("UserInputService", { PreferredInput = Enum.PreferredInput.KeyboardAndMouse, InputBegan = signal(), InputEnded = signal(), OnScreenKeyboardVisible = false }),
	GuiService = service("GuiService", { TouchControlsEnabled = true, ReducedMotionEnabled = false }),
	Players = service("Players", { LocalPlayer = localPlayer }),
}
F.services = services
function methods:SetCoreGuiEnabled(kind, on) F.core[kind.Name] = on end
function methods:GetGuiInset() return Vector2.new(0, F.topbar[4]) end
function methods:GetPlayerByUserId(id) return id == localPlayer.UserId and localPlayer or nil end
function methods:AddItem(object, seconds)
	task.spawn(function() task.wait(seconds) object:Destroy() end)
end
function methods:Create(object, _, goal)
	for key, item in pairs(goal) do object[key] = item end
	return newInstance("Tween")
end

local env = setmetatable({
	game = { GetService = function(_, name) return assert(services[name], name) end },
	Vector3 = Vector3, Vector2 = Vector2, CFrame = CFrame, Color3 = Color3, UDim = UDim, UDim2 = UDim2, Font = Font, Enum = Enum,
	TweenInfo = { new = function() return {} end },
	RaycastParams = { new = function() return {} end },
	Instance = { new = newInstance },
	math = setmetatable({ atan2 = function(y, x) return math.atan(y, x) end }, { __index = math }), -- Luau still has it
	typeof = typeof,
	task = task,
	os = { clock = function() return F.now end },
	warn = function(text) table.insert(F.warnings, tostring(text)) end,
}, { __index = _G })
env.require = function(module)
	local data = raw(module)
	if not data.loaded then
		data.loaded = assert(load(data.source, "@" .. data.Name, "t", env))()
	end
	return data.loaded
end

-- For the tests --------------------------------------------------------------------------
function F.module(parent, name, source)
	local module = service("ModuleScript", { source = source })
	module.Name = name
	module.Parent = parent
	return module
end
function F.folder(parent, name)
	local folder = newInstance("Folder")
	folder.Name = name
	folder.Parent = parent
	return folder
end
function F.remotes(names)
	local folder = F.folder(services.ReplicatedStorage, "Remotes")
	for name in string.gmatch(names, "%a+") do
		local remote = newInstance("RemoteEvent")
		remote.Name = name
		remote.Parent = folder
	end
	F.remote = folder
end
function F.require(module) return env.require(module) end
function F.main(source, script)
	env.script = script
	task.spawn(assert(load(source, "@Main", "t", env)))
end
function F.withScript(script) env.script = script end
function F.send(name, ...) F.remote[name].OnClientEvent:Fire(...) end
function F.run(seconds, step)
	local goal = F.now + seconds
	step = step or 1 / 30
	while F.now < goal - 1e-6 do
		F.now = math.min(goal, F.now + step)
		local list = sleeping
		sleeping = {}
		for _, item in ipairs(list) do
			if item[2] <= F.now + 1e-9 then resume(item[1]) else table.insert(sleeping, item) end
		end
		run.PreSimulation:Fire(step)
		run.Heartbeat:Fire(step)
		for _, move in ipairs(renderSteps) do move(step) end
	end
end
function F.resize(width, height, left, right, bar)
	F.viewport = { width, height }
	F.topbar = { left, 0, width - left - right, bar }
	camera.ViewportSize = Vector2.new(width, height)
end
function F.isInstance(item) return typeof(item) == "Instance" end
F.typeof = typeof
F.make = newInstance

-- Welds and motors: the place of every loose part comes from the part it hangs on.
local function solve(root)
	local joints = {}
	local function find(object)
		for _, child in ipairs(object.children) do
			if child.ClassName == "Motor6D" or child.ClassName == "Weld" then table.insert(joints, child) end
			find(child)
		end
	end
	find(root)
	local byFirst = {}
	for _, joint in ipairs(joints) do
		byFirst[joint.Part0] = byFirst[joint.Part0] or {}
		table.insert(byFirst[joint.Part0], joint)
	end
	local function follow(part)
		for _, joint in ipairs(byFirst[part] or {}) do
			joint.Part1.CFrame = part.CFrame * joint.C0 * (joint.Transform or CFrame.new()) * joint.C1:Inverse()
			follow(joint.Part1)
		end
	end
	for part in pairs(byFirst) do
		if part.Name == "HumanoidRootPart" then follow(part) end
	end
end
function F.solve() solve(services.Workspace) end

-- Everything as plain tables for the pictures: parts, lights, camera and the screens.
function F.scene()
	F.solve()
	local out = { parts = {}, lights = {}, boards = {} }
	local function place(at) local p, r = at.p, at.r return { p.X, p.Y, p.Z, table.unpack(r) } end
	local function walk(object)
		for _, child in ipairs(object.children) do
			if PARTS[child.ClassName] and child.Transparency < 1 then
				table.insert(out.parts, { size = { child.Size.X, child.Size.Y, child.Size.Z }, at = place(child.CFrame),
					color = { child.Color.R, child.Color.G, child.Color.B }, material = child.Material and child.Material.Name or "Plastic",
					shape = child.ClassName == "WedgePart" and "Wedge" or child.Shape and child.Shape.Name or "Block",
					clear = child.Transparency, name = child.Name })
			elseif (child.ClassName == "PointLight" or child.ClassName == "SpotLight") and child.Enabled ~= false then
				table.insert(out.lights, { kind = child.ClassName, at = place(child.Parent.CFrame), color = { child.Color.R, child.Color.G, child.Color.B },
					brightness = child.Brightness, range = child.Range, angle = child.Angle })
			elseif child.ClassName == "BillboardGui" and child.Adornee then
				local offset = child.StudsOffset or child.StudsOffsetWorldSpace
				local p = child.Adornee.CFrame.Position + offset
				table.insert(out.boards, { gui = F.tree(child), at = { p.X, p.Y, p.Z }, ahead = child.AlwaysOnTop == true })
			end
			walk(child)
		end
	end
	walk(services.Workspace)
	for _, child in ipairs(playerGui.children) do
		if child.ClassName == "BillboardGui" and child.Adornee then
			local p = child.Adornee.CFrame.Position + child.StudsOffsetWorldSpace
			table.insert(out.boards, { gui = F.tree(child), at = { p.X, p.Y, p.Z }, ahead = true })
		end
	end
	local at, look = camera.CFrame, camera.CFrame.LookVector
	out.camera = { eye = { at.X, at.Y, at.Z }, look = { look.X, look.Y, look.Z }, fov = camera.FieldOfView }
	return out
end

local function plain(item)
	local kind = typeof(item)
	if kind == "EnumItem" then return item.Name
	elseif kind == "UDim2" then return { item.X.Scale, item.X.Offset, item.Y.Scale, item.Y.Offset }
	elseif kind == "UDim" then return { item.Scale, item.Offset }
	elseif kind == "Vector2" then return { item.X, item.Y }
	elseif kind == "Color3" then return { item.R, item.G, item.B }
	elseif kind == "Font" then return { family = plain(item.Family), weight = plain(item.Weight) }
	elseif kind == "string" or kind == "number" or kind == "boolean" then return item end
	return nil
end
function F.tree(object)
	local out = { children = {} }
	for key, item in pairs(raw(object)) do
		if key ~= "children" and key ~= "changed" and key ~= "Parent" then out[key] = plain(item) end
	end
	for key, item in pairs(DEFAULTS[object.ClassName] or {}) do
		if out[key] == nil then out[key] = plain(item) end
	end
	for index, child in ipairs(object.children) do out.children[index] = F.tree(child) end
	return out
end
function F.guis()
	local list = {}
	for _, child in ipairs(playerGui.children) do
		if child.ClassName == "ScreenGui" then table.insert(list, F.tree(child)) end
	end
	return list
end
function F.find(name)
	return playerGui:FindFirstChild(name, true)
end

return F
