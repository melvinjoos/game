-- The camera. Places come from Layout. During a round it is fixed, outside a match it is the normal one.
local GuiService = game:GetService("GuiService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")

local Layout = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Layout"))
local ViewLogic = require(script.Parent:WaitForChild("ViewLogic"))

local Shots = {}

local MOVE_SECONDS = 0.6
local NORMAL_FOV = 70
local MIN_ZOOM = 6 -- no first person: that locks the mouse, and nobody would see the own arm with the hammer
local TIE_SHIFT = 3.2 -- studs to the left, so that the shelf is beside the number buttons

local current = { kind = "free" }
local from, fromFov, startedAt
local lift = 0 -- smooth
local shakeUntil = 0
local covered = function()
	return 0
end

local function vector(place)
	return Vector3.new(place[1], place[2], place[3])
end

-- Returns the CFrame and the field of view of a shot. part: how much of the screen height the panel covers.
function Shots.place(shot, part)
	local kind = shot.kind
	local eye, target, fov, up
	if kind == "stand" or kind == "smash" then
		local a, b = Layout[kind .. "Shot"](shot.stand)
		eye, target, fov = vector(a), vector(b), Layout.SHOT_FOV[kind]
		-- people and treasures are 0 to 6 high, a sign 5 to 9
		up = kind == "smash" and 0.9 or ViewLogic.lookUp(part, fov, (target - eye).Magnitude, 0.8)
	elseif kind == "tie" then
		local a, b = Layout.tieShot()
		eye, target, fov = vector(a), vector(b), Layout.SHOT_FOV.tie
		up = ViewLogic.lookUp(part, fov, (target - eye).Magnitude, -0.6)
		if shot.beside then
			eye = eye - Vector3.new(TIE_SHIFT, 0, 0)
			target = target - Vector3.new(TIE_SHIFT, 0, 0)
		end
	else
		local a, b = Layout.overviewShot()
		eye, target, fov = vector(a), vector(b), Layout.SHOT_FOV.overview
		up = ViewLogic.lookUp(part, fov, (target - eye).Magnitude, 1)
	end
	return eye, target, fov, up
end

-- The camera script of Roblox hides the own character when the camera is close to it, also at a wall.
-- It stops when our camera starts, and then the character would stay hidden.
local function showOwnCharacter()
	local character = Players.LocalPlayer.Character
	for _, part in ipairs(character and character:GetDescendants() or {}) do
		if part:IsA("BasePart") or part:IsA("Decal") then
			part.LocalTransparencyModifier = 0
		end
	end
end

local function step(delta)
	local camera = Workspace.CurrentCamera
	if current.kind == "free" or not camera then
		return
	end
	if camera.CameraType ~= Enum.CameraType.Scriptable then
		camera.CameraType = Enum.CameraType.Scriptable
		showOwnCharacter()
	end
	local eye, target, fov, up = Shots.place(current, covered())
	lift = lift + (up - lift) * math.min(1, delta * 8)
	local goal = CFrame.lookAt(eye, target + Vector3.new(0, lift, 0))
	local part = GuiService.ReducedMotionEnabled and 1 or math.min(1, (os.clock() - startedAt) / MOVE_SECONDS)
	if part < 1 then
		part = part * part * (3 - 2 * part)
		goal = from:Lerp(goal, part)
		fov = fromFov + (fov - fromFov) * part
	end
	local left = shakeUntil - os.clock()
	if left > 0 then
		local size = left * 1.6
		goal = goal * CFrame.new((math.random() - 0.5) * size, (math.random() - 0.5) * size, 0)
	end
	camera.CFrame = goal
	camera.FieldOfView = fov
end

-- getCovered(): part of the screen height under the top panel.
function Shots.start(getCovered)
	covered = getCovered
	Players.LocalPlayer.CameraMinZoomDistance = MIN_ZOOM
	RunService:BindToRenderStep("MatchCamera", Enum.RenderPriority.Camera.Value + 1, step)
end

local function same(a, b)
	return a.kind == b.kind and a.stand == b.stand and a.beside == b.beside
end

function Shots.set(shot)
	local camera = Workspace.CurrentCamera
	if shot.kind == "free" then
		-- Always, also when it was free before: the character can be new.
		current = shot
		camera.CameraType = Enum.CameraType.Custom
		camera.FieldOfView = NORMAL_FOV
		local character = Players.LocalPlayer.Character
		local humanoid = character and character:FindFirstChildOfClass("Humanoid")
		if humanoid then
			camera.CameraSubject = humanoid
		end
	elseif not same(shot, current) then
		if current.kind == "free" then
			lift = 0
		end
		from, fromFov, startedAt = camera.CFrame, camera.FieldOfView, os.clock()
		current = shot
	end
end

function Shots.shake()
	if not GuiService.ReducedMotionEnabled then
		shakeUntil = os.clock() + 0.15
	end
end

return Shots
