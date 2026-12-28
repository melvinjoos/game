-- One blow of the hammer: arm, burst, dust, sign and sounds. Only shows what the server already decided.
local Debris = game:GetService("Debris")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local SoundService = game:GetService("SoundService")

local Layout = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Layout"))
local ClientStandIns = require(script.Parent:WaitForChild("ClientStandIns"))
local Props = require(script.Parent:WaitForChild("Props"))
local Shots = require(script.Parent:WaitForChild("Shots"))
local ViewLogic = require(script.Parent:WaitForChild("ViewLogic"))

local Swing = {}

-- Files that come with Roblox (names seen in the list of Studio 0.751).
local SOUNDS = {
	smash = { "rbxasset://sounds/impact_explosion_03.mp3", 0.35 },
	bounce = { "rbxasset://sounds/action_jump_land.mp3", 0.6 },
	button = { "rbxasset://sounds/volume_slider.ogg", 0.2 },
}
local made = {}

function Swing.sound(name)
	local sound = made[name]
	if not sound then
		sound = Instance.new("Sound")
		sound.Name = name
		sound.SoundId = SOUNDS[name][1]
		sound.Volume = SOUNDS[name][2]
		sound.Parent = SoundService
		made[name] = sound
	end
	sound:Play()
end

-- The arm ------------------------------------------------------------------------

local function findJoint(actor)
	local arm, torso = actor:FindFirstChild("RightUpperArm"), actor:FindFirstChild("Torso")
	local joint = arm and arm:FindFirstChild("RightShoulder") or torso and torso:FindFirstChild("Right Shoulder")
	if joint and (joint:IsA("Motor6D") or joint:IsA("AnimationConstraint")) then
		return joint
	end
	return nil
end

-- How the joint itself is turned in its first part. R6, R15 and the hammer all differ.
local function turnOf(joint)
	local base = joint:IsA("Motor6D") and joint.C0 or joint.Attachment0 and joint.Attachment0.CFrame or CFrame.new()
	return base - base.Position
end

local function setPose(shoulder, grip, seconds, news)
	local row = news.item and math.ceil(news.item / 3)
	local arm, hammer, inwards = ViewLogic.swingPose(seconds, news.result, row)
	local armTurn = CFrame.Angles(math.rad(arm), 0, 0)
	if shoulder and shoulder.Parent then
		local turn = turnOf(shoulder)
		shoulder.Transform = turn:Inverse() * armTurn * turn
	else
		armTurn = CFrame.new()
	end
	if grip and grip.Parent then
		-- The hammer points the same way whatever the arm does.
		local goal = CFrame.Angles(0, math.rad(inwards), 0) * CFrame.Angles(math.rad(hammer), 0, 0)
		grip.Transform = turnOf(grip):Inverse() * armTurn:Inverse() * goal
	end
end

-- The burst ------------------------------------------------------------------------

local function dust(place, small)
	for _ = 1, 9 do
		local ball = ClientStandIns.dust()
		local side = Vector3.new(math.random() - 0.5, math.random() * 0.7, math.random() - 0.5)
		local start = place.Position + Vector3.new(0, small and 0.6 or 1.4, 0) + side
		local size = (small and 0.5 or 1) * (0.7 + math.random() * 0.8)
		ball.Parent = Props.folder()
		task.spawn(function()
			local begun = os.clock()
			local life = 0.7 + math.random() * 0.5
			while os.clock() - begun < life do
				local part = (os.clock() - begun) / life
				local grow = size * (0.5 + 1.8 * math.sqrt(part))
				ball.Size = Vector3.new(grow, grow, grow)
				ball.Position = start + side * (4 * math.sqrt(part))
				ball.Transparency = 0.5 + 0.5 * part
				RunService.Heartbeat:Wait()
			end
			ball:Destroy()
		end)
	end
end

local function flash(place, color)
	local holder = Instance.new("Part")
	holder.Name = "Flash"
	holder.Anchored = true
	holder.CanCollide = false
	holder.CanQuery = false
	holder.Transparency = 1
	holder.Size = Vector3.new(0.2, 0.2, 0.2)
	holder.Position = place.Position + Vector3.new(0, 2, 0)
	local light = Instance.new("PointLight")
	light.Color = color
	light.Range = 14
	light.Brightness = 3
	light.Parent = holder
	holder.Parent = Props.folder()
	Debris:AddItem(holder, 0.4)
end

local function flyPieces(folder, place, small)
	local pieces = {}
	local power = small and 0.6 or 1
	for _, piece in ipairs(folder:GetChildren()) do
		piece:PivotTo(place * piece:GetPivot())
		if piece.Name == "Piece" then
			local out = piece:GetPivot().Position - place.Position
			local flat = Vector3.new(out.X, 0, out.Z)
			flat = flat.Magnitude > 0.01 and flat.Unit or Vector3.new(1, 0, 0)
			table.insert(pieces, {
				model = piece,
				at = piece:GetPivot(),
				speed = (flat * (3 + math.random() * 4) + Vector3.new(0, 5 + math.random() * 6, 0)) * power,
				spin = Vector3.new(math.random() - 0.5, math.random() - 0.5, math.random() - 0.5) * 14,
			})
		end
	end
	Props.keep(folder)
	task.spawn(function()
		local begun = os.clock()
		while os.clock() - begun < 4.5 do
			local delta = math.min(0.05, RunService.Heartbeat:Wait())
			for _, piece in ipairs(pieces) do
				if piece.speed and piece.model.Parent then
					piece.speed = piece.speed - Vector3.new(0, 26 * delta, 0)
					local position = piece.at.Position + piece.speed * delta
					local turn = CFrame.Angles(piece.spin.X * delta, piece.spin.Y * delta, piece.spin.Z * delta)
					if position.Y < 0.25 then
						position = Vector3.new(position.X, 0.25, position.Z)
						if piece.speed.Magnitude < 4 then
							piece.speed = nil
						else -- a small jump on the floor
							piece.speed = Vector3.new(piece.speed.X * 0.45, -piece.speed.Y * 0.28, piece.speed.Z * 0.45)
							piece.spin = piece.spin * 0.4
						end
					end
					piece.at = CFrame.new(position) * turn * (piece.at - piece.at.Position)
					piece.model:PivotTo(piece.at)
				end
			end
			local fade = os.clock() - begun - 4
			if fade > 0 then
				for _, piece in ipairs(pieces) do
					for _, part in ipairs(piece.model:GetChildren()) do
						if part.Name ~= "Foot" then
							part.Transparency = math.min(1, fade * 2)
						end
					end
				end
			end
		end
		for _, piece in ipairs(pieces) do
			piece.model:Destroy()
		end
	end)
end

-- One swing ------------------------------------------------------------------------

local function waitForActor(actor, spot)
	local begun = os.clock()
	while os.clock() - begun < 0.5 do
		local root = actor and actor:FindFirstChild("HumanoidRootPart")
		if root then
			local x, z = root.Position.X - spot[1], root.Position.Z - spot[2]
			if x * x + z * z <= 9 then
				return
			end
		end
		RunService.Heartbeat:Wait()
	end
end

-- news: one item of ViewLogic.news. onHit(): called at the moment of the result. Waits until it is over.
function Swing.play(news, actor, onHit)
	if news.stand then
		waitForActor(actor, Layout.smashSpot(news.stand))
		Shots.set({ kind = "smash", stand = news.stand })
	else
		waitForActor(actor, Layout.tieSpot(news.item))
		Shots.set({ kind = "tie" }) -- the number buttons are away: the shelf in the middle
	end
	local target = Props.target(news)
	local shoulder = actor and findJoint(actor)
	local grip = actor and actor:FindFirstChild("HammerGrip", true)
	if grip and not grip:IsA("Motor6D") then
		grip = nil
	end
	-- Nothing before the hit depends on the result.
	local begun = os.clock()
	local connection = RunService.PreSimulation:Connect(function()
		setPose(shoulder, grip, os.clock() - begun, news)
	end)
	task.wait(ViewLogic.HIT_SECONDS)

	local ok, problem = pcall(function()
		if news.result == "fake" then
			Swing.sound("smash")
			flash(target.place, Color3.fromRGB(255, 130, 166))
			flyPieces(ClientStandIns.pieces(target.pieces), target.place, target.small)
			dust(target.place, target.small)
			Shots.shake()
		else
			Swing.sound("bounce")
			flash(target.place, Color3.fromRGB(86, 222, 178))
		end
		Props.result(news)
		onHit()
	end)
	if not ok then
		warn("Swing: " .. tostring(problem))
	end

	task.wait(ViewLogic.SWING_SECONDS - ViewLogic.HIT_SECONDS)
	connection:Disconnect()
	if shoulder and shoulder.Parent then
		shoulder.Transform = CFrame.new()
	end
	if grip and grip.Parent then
		grip.Transform = CFrame.new()
	end
end

return Swing
