-- Where everything stands. Places are { x, z } in studs; the floor is at y = 0.
local Layout = {}

Layout.INSPECTOR = { 0, 10 } -- start of the inspector, middle of the round inlay
Layout.SIDE = { -6, 14 } -- for a player without a stand during the tie-break
Layout.TIE_PLAYER = { 5.5, 2.5 } -- whose turn it is in the tie-break
Layout.TIE_CENTRE = { 0, 1 }
Layout.STAND_TOP = 3 -- height of the top of a stand
Layout.STAND_ORDER = { 3, 2, 4, 1, 5, 6, 7, 8, 9 } -- 3 tellers use stands 3, 2 and 4
Layout.TREASURES = { "Treasure_Ram", "Treasure_King", "Treasure_RingVase", "Treasure_Egg", "Treasure_StagVase" }

local RADIUS, STEP = 14.5, 33.5

local function onArc(degrees)
	local angle = math.rad(degrees)
	return { RADIUS * math.sin(angle), 10 - RADIUS * math.cos(angle) }
end

local stands, seats = {}, {}
for number = 1, 5 do
	stands[number] = onArc((number - 3) * STEP)
	seats[number] = onArc((number - 2.5) * STEP)
end
stands[6], seats[6] = { 14.3, 12.6 }, { 13, 16.4 }
stands[7], seats[7] = { 8, 19.5 }, { 4.2, 19.5 }
stands[8], seats[8] = { 0, 19.5 }, { -3.8, 19.5 }
stands[9], seats[9] = { -8, 19.5 }, { -11.8, 19.5 }

local function towards(from, to)
	local x, z = to[1] - from[1], to[2] - from[2]
	local length = math.sqrt(x * x + z * z)
	return x / length, z / length, length
end

function Layout.stand(number)
	return stands[number]
end

-- Free place of 4 x 4 studs beside the stand, for its player.
function Layout.seat(number)
	return seats[number]
end

-- Where the inspector stands to smash this treasure.
function Layout.smashSpot(number)
	local stand = stands[number]
	local x, z = towards(Layout.INSPECTOR, stand)
	return { stand[1] - x * 4, stand[2] - z * 4 }
end

function Layout.treasure(number)
	return Layout.TREASURES[(number - 1) % #Layout.TREASURES + 1]
end

-- Tie-break item 1 to 9: three rows of steps, item 1 is left at the back. Returns x, y (its foot), z.
function Layout.tieItem(item)
	local row, column = math.floor((item - 1) / 3), (item - 1) % 3
	return (column - 1) * 3, 5 - row * 2, -0.5 + row * 1.5
end

-- Where a player stands to smash a vase of the tie-break, for the top, middle and bottom row.
-- Never between the camera and the vase.
local BESIDE_SHELF = { { 5.9, 2.8 }, { 5.9, 3.85 }, { 5.9, 5.35 } } -- for the left and right column
local BEFORE_SHELF = { { 1.6, 4.1 }, { 2.4, 4.26 }, { 2.4, 5.76 } } -- for the middle column

function Layout.tieSpot(item)
	local row, column = math.floor((item - 1) / 3) + 1, (item - 1) % 3
	local spot = (column == 1 and BEFORE_SHELF or BESIDE_SHELF)[row]
	return { column == 0 and -spot[1] or spot[1], spot[2] }
end

-- Camera shots. Each returns { x, y, z } of the camera and { x, y, z } to look at. Field of view: SHOT_FOV.
Layout.SHOT_FOV = { overview = 78, stand = 70, smash = 70, tie = 70 }

function Layout.overviewShot()
	return { 0, 9, 20.5 }, { 0, 3, -2 }
end

function Layout.standShot(number)
	local stand, seat = stands[number], seats[number]
	local middle = { (stand[1] + seat[1]) / 2, (stand[2] + seat[2]) / 2 }
	local x, z, length = towards(Layout.INSPECTOR, middle)
	local back = math.min(9, length - 3) -- stays in front of the inspector
	return { middle[1] - x * back, 6.5, middle[2] - z * back }, { middle[1], 4.2, middle[2] }
end

function Layout.smashShot(number)
	local stand = stands[number]
	local x, z = towards(Layout.INSPECTOR, stand)
	local sideX, sideZ = towards(stand, seats[number])
	return { stand[1] - x * 8 - sideX * 6, 7, stand[2] - z * 8 - sideZ * 6 }, { stand[1], 4.5, stand[2] }
end

function Layout.tieShot()
	return { 0, 6.5, 12 }, { 0, 3, 1 }
end

return Layout
