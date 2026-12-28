-- A small fake Roblox for the tests on a PC: instances, places, players, time. Used by test_server_*.py.
-- It is strict: an unknown class, property or enum is an error, as in Roblox. It has no physics:
-- PivotTo moves the parts of a model, and nothing else moves. It does not replace a test in Studio.
local F = { now = 0, sent = {}, warnings = {}, filterMode = "ok", studio = true }

-- Values -----------------------------------------------------------------------------

local V = {}
local function vec(x, y, z)
	return setmetatable({ X = x or 0, Y = y or 0, Z = z or 0 }, V)
end
V.__index = function(v, key)
	if key == "Magnitude" then return math.sqrt(v.X ^ 2 + v.Y ^ 2 + v.Z ^ 2) end
	if key == "Unit" then return v / v.Magnitude end
	return rawget(V, key)
end
V.__add = function(a, b) return vec(a.X + b.X, a.Y + b.Y, a.Z + b.Z) end
V.__sub = function(a, b) return vec(a.X - b.X, a.Y - b.Y, a.Z - b.Z) end
V.__mul = function(a, b) if type(a) == "number" then a, b = b, a end return vec(a.X * b, a.Y * b, a.Z * b) end
V.__div = function(a, b) return vec(a.X / b, a.Y / b, a.Z / b) end
function V.Dot(a, b) return a.X * b.X + a.Y * b.Y + a.Z * b.Z end
function V.Cross(a, b) return vec(a.Y * b.Z - a.Z * b.Y, a.Z * b.X - a.X * b.Z, a.X * b.Y - a.Y * b.X) end
F.Vector3 = { new = vec, zero = vec() }

local C = {}
-- r: 9 numbers, row by row
local function frame(p, r) return setmetatable({ Position = p, r = r }, C) end
local function rotate(r, v)
	return vec(r[1] * v.X + r[2] * v.Y + r[3] * v.Z, r[4] * v.X + r[5] * v.Y + r[6] * v.Z, r[7] * v.X + r[8] * v.Y + r[9] * v.Z)
end
C.__index = function(c, key)
	local r = c.r
	if key == "LookVector" then return vec(-r[3], -r[6], -r[9]) end
	if key == "UpVector" then return vec(r[2], r[5], r[8]) end
	if key == "RightVector" then return vec(r[1], r[4], r[7]) end
	return rawget(C, key)
end
C.__mul = function(a, b)
	if getmetatable(b) == V then return rotate(a.r, b) + a.Position end
	local out = {}
	for row = 0, 2 do for col = 1, 3 do
		out[row * 3 + col] = a.r[row * 3 + 1] * b.r[col] + a.r[row * 3 + 2] * b.r[3 + col] + a.r[row * 3 + 3] * b.r[6 + col]
	end end
	return frame(rotate(a.r, b.Position) + a.Position, out)
end
function C:Inverse()
	local r = self.r
	local t = { r[1], r[4], r[7], r[2], r[5], r[8], r[3], r[6], r[9] }
	return frame(rotate(t, self.Position) * -1, t)
end
function C:ToObjectSpace(other) return self:Inverse() * other end
local CF = {}
function CF.new(x, y, z, ...)
	if getmetatable(x) == V then return frame(x, { 1, 0, 0, 0, 1, 0, 0, 0, 1 }) end
	local r = { ... }
	assert(#r == 0 or #r == 9, "CFrame.new")
	return frame(vec(x, y, z), #r == 9 and r or { 1, 0, 0, 0, 1, 0, 0, 0, 1 })
end
function CF.Angles(x, y, z)
	local cx, sx, cy, sy, cz, sz = math.cos(x), math.sin(x), math.cos(y), math.sin(y), math.cos(z), math.sin(z)
	local zero = vec()
	return frame(zero, { 1, 0, 0, 0, cx, -sx, 0, sx, cx }) * frame(zero, { cy, 0, sy, 0, 1, 0, -sy, 0, cy }) * frame(zero, { cz, -sz, 0, sz, cz, 0, 0, 0, 1 })
end
function CF.lookAt(from, to)
	local back = (from - to).Unit
	local right = V.Cross(vec(0, 1, 0), back).Unit
	local up = V.Cross(back, right)
	return frame(from, { right.X, up.X, back.X, right.Y, up.Y, back.Y, right.Z, up.Z, back.Z })
end
F.CFrame = CF
F.Color3 = { fromRGB = function(r, g, b)
	assert(r <= 255 and g <= 255 and b <= 255)
	return { R = r / 255, G = g / 255, B = b / 255 }
end }

local enums = {
	Material = "Slate Marble Metal Wood Plaster Limestone Glass Neon Fabric Leather SmoothPlastic",
	SurfaceType = "Smooth", PartType = "Cylinder Ball Block", NormalId = "Front",
	HumanoidDisplayDistanceType = "None Viewer", TextFilterContext = "PublicChat",
}
F.Enum = setmetatable({}, { __index = function(_, name)
	local items = assert(enums[name], "no enum " .. name)
	return setmetatable({}, { __index = function(_, item)
		assert((" " .. items .. " "):find(" " .. item .. " ", 1, true), "no enum item " .. name .. "." .. item)
		return name .. "." .. item
	end })
end })

-- Instances ----------------------------------------------------------------------------

local function run(f, ...)
	local thread = coroutine.create(f)
	local ok, problem = coroutine.resume(thread, ...)
	assert(ok, problem)
	return thread
end

local function signal()
	local s = { list = {} }
	function s:Connect(f) table.insert(self.list, f) end
	function s:Fire(...)
		for _, f in ipairs(self.list) do
			local thread = run(f, ...)
			if coroutine.status(thread) ~= "dead" then table.insert(F.filters, thread) end
		end
	end
	return s
end
F.filters = {}

local light = { Color = false, Brightness = 1, Range = 8, Shadows = false, Enabled = true }
local spot = { Angle = 90, Face = "NormalId.Front" }
for key, value in pairs(light) do spot[key] = value end
local classes = {
	Folder = {}, RemoteEvent = {}, TextChannel = { ShouldDeliverCallback = false }, DataModel = {}, Script = {}, ModuleScript = {},
	Model = { PrimaryPart = false },
	Part = { Size = vec(4, 1, 2), CFrame = CF.new(0, 0, 0), Color = false, Material = false, Anchored = false, CanTouch = true, CanCollide = true,
		CanQuery = true, CastShadow = true, Transparency = 0, Massless = false, TopSurface = false, BottomSurface = false, Shape = false,
		PivotOffset = CF.new(0, 0, 0), AssemblyLinearVelocity = vec(), AssemblyAngularVelocity = vec() },
	Weld = { Part0 = false, Part1 = false, C0 = CF.new(0, 0, 0), C1 = CF.new(0, 0, 0) },
	Motor6D = { Part0 = false, Part1 = false, C0 = CF.new(0, 0, 0), C1 = CF.new(0, 0, 0) },
	PointLight = light, SpotLight = spot,
	Humanoid = { HipHeight = 0, Health = 100, DisplayDistanceType = "HumanoidDisplayDistanceType.Viewer", Sit = false },
	Player = { UserId = false, DisplayName = "", Character = false },
}
local isA = {
	Part = { BasePart = true }, PointLight = { Light = true }, SpotLight = { Light = true },
}
local methods = {}
local data = setmetatable({}, { __mode = "k" }) -- [object] = { class, name, parent, children, props }

local function child(object, name)
	for _, c in ipairs(data[object].children) do if data[c].name == name then return c end end
end
local meta = {
	__index = function(object, key)
		local d = data[object]
		if key == "Name" then return d.name elseif key == "Parent" then return d.parent elseif key == "ClassName" then return d.class end
		if methods[key] then return methods[key] end
		if d.class == "RemoteEvent" and (key == "OnServerEvent" or key == "FireClient") then return d.extra[key] end
		if d.class == "Part" and key == "Position" then return d.props.CFrame.Position end
		local default = classes[d.class][key]
		if default ~= nil then
			local value = d.props[key]
			if value == nil and default ~= false then return default end -- false: has no value yet
			return value
		end
		return child(object, key) or error(key .. " is not a valid member of " .. d.class .. " " .. d.name, 2)
	end,
	__newindex = function(object, key, value)
		local d = data[object]
		if key == "Name" then
			d.name = value
		elseif key == "Parent" then
			assert(value == nil or not d.destroyed, "the Parent of a destroyed object is locked")
			assert(value == nil or data[value], "bad Parent")
			if d.parent then
				local list = data[d.parent].children
				for i, c in ipairs(list) do if c == object then table.remove(list, i) break end end
			end
			d.parent = value
			if value then
				table.insert(data[value].children, object)
				local up = value
				while up do
					if data[up].added then data[up].added:Fire(object) end
					up = data[up].parent
				end
			end
		else
			assert(classes[d.class][key] ~= nil, key .. " is not a property of " .. d.class)
			d.props[key] = value
		end
	end,
}
function F.instance(class, name, parent)
	assert(classes[class], "unknown class " .. tostring(class))
	local object = setmetatable({}, meta)
	data[object] = { class = class, name = name or class, children = {}, props = {}, extra = {} }
	if class == "RemoteEvent" then
		data[object].extra.OnServerEvent = signal()
		data[object].extra.FireClient = function(self, player, ...)
			table.insert(F.sent, { to = player.UserId, remote = self.Name, args = { ... } })
		end
	end
	if parent then object.Parent = parent end
	return object
end
function methods:GetChildren() return { table.unpack(data[self].children) } end
function methods:GetDescendants()
	local out = {}
	local function add(o) for _, c in ipairs(data[o].children) do table.insert(out, c) add(c) end end
	add(self)
	return out
end
function methods:IsA(class) return data[self].class == class or (isA[data[self].class] or {})[class] == true end
function methods:FindFirstChild(name) return child(self, name) end
function methods:FindFirstChildOfClass(class)
	for _, c in ipairs(data[self].children) do if data[c].class == class then return c end end
end
function methods:FindFirstChildWhichIsA(class, deep)
	for _, c in ipairs(deep and self:GetDescendants() or self:GetChildren()) do if c:IsA(class) then return c end end
end
function methods:Destroy()
	for _, c in ipairs(self:GetChildren()) do c:Destroy() end
	self.Parent = nil
	data[self].destroyed = true
end
local function moveParts(model, by)
	for _, o in ipairs(model:GetDescendants()) do
		if data[o].class == "Part" then o.CFrame = by * o.CFrame end
	end
end
function methods:GetPivot()
	local main = data[self].class == "Model" and assert(self.PrimaryPart, "the fake needs a PrimaryPart") or self
	return main.CFrame * main.PivotOffset
end
function methods:PivotTo(goal) moveParts(self, goal * self:GetPivot():Inverse()) end
F.data = data

-- Services ---------------------------------------------------------------------------------

F.workspace = F.instance("DataModel", "Workspace")
F.storage = F.instance("DataModel", "ReplicatedStorage")
F.chat = F.instance("DataModel", "TextChatService")
data[F.chat].added = signal()
rawset(F.chat, "DescendantAdded", data[F.chat].added)
local players = F.instance("DataModel", "Players")
rawset(players, "PlayerAdded", signal())
rawset(players, "PlayerRemoving", signal())
rawset(players, "GetPlayers", function(self) return self:GetChildren() end)
local text = {}
function text:FilterStringAsync(value, userId)
	assert(type(value) == "string" and type(userId) == "number")
	coroutine.yield()
	if F.filterMode == "error" then error("filter is down") end
	return { GetNonChatStringForBroadcastAsync = function()
		return F.filterMode == "hash" and (string.gsub(value, "%S", "#")) or value
	end }
end
local modules = {} -- [module script] = value
local serverStorage = setmetatable({}, { __index = function(_, key)
	F.opened = F.opened or {}
	F.opened[key] = true
	return assert(modules[key], key)
end })
local services = { Players = players, ReplicatedStorage = F.storage, Workspace = F.workspace, TextService = text, TextChatService = F.chat,
	ServerStorage = serverStorage, RunService = { IsStudio = function() return F.studio end } }

local env
local loaded = {}
-- A module is a table { source = text } here; it runs once, with this fake Roblox.
function F.require(module)
	if loaded[module] == nil then
		loaded[module] = assert(load(module.source, module.name, "t", env))()
	end
	return loaded[module]
end
F.luaTable = setmetatable({ find = function(list, value)
	for i, item in ipairs(list) do if item == value then return i end end
end }, { __index = table })
F.siblings = setmetatable({}, { __index = function(_, key)
	F.opened = F.opened or {}
	F.opened[key] = true
	return assert(modules[key], key)
end })
env = setmetatable({
	game = { GetService = function(_, name) return assert(services[name], name) end },
	script = { Parent = F.siblings }, require = F.require, os = { clock = function() return F.now end },
	Random = { new = function() return { NextInteger = function(_, a, b) return math.random(a, b) end } end },
	Vector3 = F.Vector3, CFrame = CF, Color3 = F.Color3, Enum = F.Enum, table = F.luaTable,
	Instance = { new = function(class) return F.instance(class) end },
	warn = function(message) table.insert(F.warnings, message) end,
	task = { wait = function() coroutine.yield() end },
}, { __index = _G })
F.env = env

function F.storageModule(name) return F.require(assert(modules[name], name)) end
function F.addModule(name, source) modules[name] = { name = name, source = source } end
function F.setShared(names)
	local shared = {}
	for _, name in ipairs(names) do shared[name] = modules[name] end
	rawset(F.storage, "Shared", shared)
end
function F.startServer(source)
	F.main = coroutine.create(assert(load(source, "MatchServer", "t", env)))
	F.tick(0)
end
function F.tick(seconds)
	F.now = F.now + seconds
	local ok, problem = coroutine.resume(F.main)
	assert(ok, problem)
end

-- People -------------------------------------------------------------------------------------

-- kind: "R15" or "R6". The pivot of an R6 character is its head, as in older avatars.
function F.spawn(player, kind, size)
	local old = player.Character
	size = size or 1
	local character = F.instance("Model", player.DisplayName)
	local function limb(name, size, y, x)
		local p = F.instance("Part", name, character)
		p.Size = size
		p.CFrame = CF.new(-8 + (x or 0), y, 14)
		return p
	end
	local humanoid = F.instance("Humanoid", "Humanoid", character)
	local root
	if kind == "R6" then
		root = limb("HumanoidRootPart", vec(2, 2, 1), 3)
		limb("Right Leg", vec(1, 2, 1), 1)
		limb("Right Arm", vec(1, 2, 1), 3, 1.5)
		character.PrimaryPart = limb("Head", vec(2, 1, 1), 4.5)
	else
		root = limb("HumanoidRootPart", vec(2 * size, 2 * size, 1), 3 * size)
		humanoid.HipHeight = 2 * size
		limb("RightHand", vec(1, 0.3, 1), 2 * size, 1.5)
		character.PrimaryPart = root
	end
	player.Character = character
	if old then old:Destroy() end
	character.Parent = F.workspace
	return character
end
function F.join(id, kind)
	local player = F.instance("Player", "User" .. id)
	player.UserId, player.DisplayName = id, "Name " .. id
	player.Parent = players
	if kind then F.spawn(player, kind) end
	players.PlayerAdded:Fire(player)
	return player
end
function F.quit(player)
	players.PlayerRemoving:Fire(player)
	if player.Character then player.Character:Destroy() end
	player:Destroy()
end
function F.fire(name, player, ...) F.storage.Remotes[name].OnServerEvent:Fire(player, ...) end
function F.finishFilters()
	local list = F.filters
	F.filters = {}
	for _, thread in ipairs(list) do
		local ok, problem = coroutine.resume(thread)
		assert(ok, problem)
	end
end

return F
