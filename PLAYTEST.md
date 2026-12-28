# First playable test: the contract

The owner opens the place file in Roblox Studio, presses **Play** alone, and plays a whole match with 5 test players.
Two builders work from this page at the same time. If code and this page differ, this page wins.
**"New"** = the server does not have it yet; the server builder adds it exactly as written here.
Rules of the game: `RULES.md`. Look: `STYLE.md`. No publishing, no DataStore, no purchases, no asset ids.

## 1. Who owns which file

| Server builder | Client builder |
|---|---|
| `src/shared/Layout.lua` (copy section 5, **do this first**) | `src/client/Main.client.lua` (remotes, start-up; replaces the placeholder) |
| `src/shared/Match.lua` (only the changes in section 4) | `src/client/ViewLogic.lua` (pure, no Roblox calls) |
| `src/server/MatchServer.server.lua` | `src/client/Hud.lua`, `Panels.lua` (screens) |
| `src/server/Bots.lua` (pure, no Roblox calls) | `src/client/Shots.lua` (camera) |
| `src/server/Stage.lua` (seats, hammer, test figures) | `src/client/Swing.lua` (arm, burst, signs, sounds) |
| `src/server/ChatGuard.lua` | `src/client/ClientStandIns.lua` (treasures and so on) |
| `src/server/ServerStandIns.lua` (hall, stands, hammer, figure) | `tests/test_client.py` |
| `src/serverstorage/BotAnswers.lua` (replaces the placeholder) | |
| `tests/test_match.py`, `tests/test_bots.py` | |

Nobody edits: `RoundRules.lua`, `Questions.lua`, `RULES.md`, `STYLE.md`, `art/`, `Place1.rbxlx`, `default.project.json`, this page.
In the game: `ReplicatedStorage.Shared`, `ServerScriptService.Server`, `ServerStorage.Questions` / `.BotAnswers`,
`StarterPlayerScripts.Client`. Server modules are siblings: `require(script.Parent.Bots)`; same on the client.

## 2. Remotes

All are `RemoteEvent`s in `ReplicatedStorage.Remotes`. The server makes the folder at run time: use `WaitForChild`.
No remote is added.

| Name | Way | Arguments | Notes |
|---|---|---|---|
| `State` | to client | one table, the view | Sent at each change, not each second. The same phase can come again. |
| `AnswerResult` | to client | `ok` (boolean), `reason` (text or nil) | Only after `SubmitAnswer`. |
| `SubmitAnswer` | to server | `text` | At most 1 per second. The text filter can take a moment. |
| `DonePresenting` | to server | none | Only the presenter, in `present`. |
| `Reveal` | to server | teller id (number) | Only the inspector, in `reveal`. Refused for 2.5 s after the last smash. |
| `Stop` | to server | none | Only the inspector, in `reveal`. Refused for 2.5 s after the last smash. |
| `PickTieItem` | to server | 1 to 9 | Only the player whose turn it is, in `tie`. Refused for 2.5 s after the last pick. |
| `JoinLobby` | to server | none | "I am here": the client sends it once, right after it connects `State`, and again with **I am back**. |

- The other remotes accept 1 message per 0.2 s. A refused message gets **no reply**. A second answer while the filter is
  busy, or an answer from somebody outside the match, gets no reply either.
- So the client never waits for a reply for ever: a pressed button locks, and unlocks at the next `State`, at `AnswerResult`,
  or after 1 second (`SubmitAnswer`: 6 seconds).
- The first `JoinLobby` of a waiting player: the server sends `lobby` again, because the seconds of the first message are old after loading.
  In Studio the countdown starts at the full 10 s again, so loading takes no time away from "How to play". A real server does not wait longer.
- The client sends wishes only. It never decides, counts points or guesses who is real.

`AnswerResult` reasons and the words on the screen:

| Reason | Words |
|---|---|
| `too fast` | Wait a moment. |
| `must have the real answer` | Use the real answer. |
| `must be made up` | That is the real one! Make up a fake. |
| `type again`, `not text` | Try other words. |
| `only plain letters` | Use normal letters. |
| `empty` | Type an answer. |
| `too long` | Make it shorter. |
| `already answered` | You are ready! |
| `not now`, `not a teller`, anything else | (nothing) |

## 3. The view

Lists only, because remotes break number keys. A field that is not named for a phase is nil. Unknown fields: ignore.

**Outside a match**

| `phase` | Fields |
|---|---|
| `lobby` | `waiting` (number), `needed` (4), `matchRunning` (boolean), `secondsLeft` (nil when there is no countdown), `testPlayers` (true when test players will fill up; **new**) |
| `away` | none |

**In every phase of a match:** `phase`, `you` (your id), `round`, `secondsLeft` (when sent; the client counts down itself with
`os.clock()`), and `players`, a list of everybody who is still here, always in the same order:

| Field of a player | When |
|---|---|
| `id`, `total` | always |
| `name` (text), `bot` (true or nil), `stand` (1 to 9; nil for the inspector) | always, **new** |
| `answered` | question to score; in `think` only for yourself, because who is ready first is a hint |
| `presented` | question to score |
| `answer` | your own at once, that of others once `presented`; nil = typed nothing |
| `revealed` = `"fake"` or `"real"` | after a smash; in `score` for all tellers |
| `points` | `score`, but not when the round was cancelled |

In `tie` and `end`, `stand` is the one of the last round.

**From question to score also:** `guesser` (id), `role` (`"guesser"`, `"truth"`, `"liar"`: only your own), `question`, `roundsLeft`, and
`smashed` (**new**): a list, oldest first, of `{ id, stand, result = "fake" | "real" }`. A smashed player who left stays in this list.

| Phase | Seconds | Extra |
|---|---|---|
| `question` | 6 | |
| `think` | 15 | `realAnswer` for tellers, never for the inspector. `ready` (number, for everybody): how many have answered. Ends early when all have. A new answer is still taken in the first second after 0, the filter gets 2. |
| `present` | 15; 3 for a teller without an answer | `presenter` (id), `realAnswer` for tellers |
| `reveal` | 30 for each choice | `realAnswer` for tellers |
| `score` | 10 (**new**, was 8) | `realAnswer` for all, `ending`: `stopped`, `real_early`, `real_last`, `guesser_left`, `truth_left` |
| `tie` | 12 for each pick | `tie = { turn = id, tied = {ids}, items = {9 x "hidden" | "fake"} }` |
| `end` | 10 (no `secondsLeft`) | `winners` (ids), `endReason`: `finished`, `not_enough_players`; `tie` when there was a tie-break (**new**) |

**`tie` in `end` (new):** same table without `turn`. The item that won is `"real"`. If the tie-break ended because the others left,
no item is `"real"`: the server does not tell.

**Stories in one form.** The server stores each answer with a capital at the start and without `.`, `,` or `!` at the end, truth and lies alike:
the real answer is filled in tidily, and a quickly typed fake would stand out.

**Secrets.** Before the smash or the score, nothing that any device can read may say who is real: no field, name, attribute, folder,
light, sound, order, or time. The inspector never gets `realAnswer` before `score`. `src/client` and `src/shared` hold no question,
answer or test answer. The server prints none of them.

## 4. Small server changes

In `Match.lua` (pure, tested with lupa; existing checks stay, extend them for the new fields):
1. `match.stands[id]`: set in `startRound` from `Layout.STAND_ORDER` in the order of `round.tellers`. It never changes during the round,
   also when somebody leaves. It comes in through `options.standOrder` (default 1 to 9), so `Match.lua` requires nothing.
2. `match.smashed`: emptied in `startRound`; `Match.reveal` adds `{ id, stand, result }`. `viewFor` gives a fresh copy.
3. `viewFor` in `end` gives `tie` as above.
4. `SECONDS.score = 10`, because the last swing takes 2.5 of them.
5. `options.first` (an id or nil): this player is put first in the queue. It is for the test alone, so the owner holds the hammer in round 1.

In `MatchServer.server.lua`:
6. Adds `name` and `bot` to each player of the view. Real name = `player.DisplayName`.
7. `TEST = RunService:IsStudio()`. **Only then** test players exist (section 8). A real server never makes them.
8. The text filter. The rule stays: when it fails, nobody sees the text. One exception, **only when `TEST` and there is exactly 1 player
   in `Players`, or all their ids are below 0 (local test server)**, so nobody else can ever see it: when the call itself *throws*, use the typed text and `warn` once. Reason: `FilterStringAsync` can throw for a place that was never
   published and for the players of a local test server; the owner could then never answer. A text that is filtered to #### still gives
   "type again". On a real server a throw is always "type again".
9. When the last **real** player of a match leaves, close the match at once and remove the test players.
10. Tells `Stage` about each change of phase, guesser, turn or smash, **before** it sends `State`. A `Stage` error must not stop the match:
    `pcall` and `warn`.
11. `ChatGuard.start(isInRound)` (section 9). `isInRound(userId)` is true for a real player in the match during `question` to `reveal`.

## 5. World

1 stud = 1 unit, floor top at y = 0. Same places as the Blender hall (Blender x, y = Roblox x, -z), so the final art fits later.
Hall inside: x -17 to 17, z -12 (back, with the window and moon) to 22, ceiling 18. Door in the left wall, z 8 to 18.
The guesser stands at (0, 10) and looks to the back.
Stands 1 to 5 are the half circle of `STYLE.md`, left to right. Stands 6 to 9 are only for 7 to 10 players and are made only then.

`src/shared/Layout.lua`, copy exactly (plain numbers, so it runs in lupa too):

```lua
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
```

**Names in `Workspace.Museum` (Folder, made by the server at start, parented when complete):**
- `Hall` (Folder): floor, walls, ceiling, door, moon, lamps.
- `Stands` (Folder): `Stand_1` ... each a Model, 3 high, about 3 x 3, all exactly alike, name plate too, no treasure on it.
- `Bots` (Folder): test figures; the name of each Model is `tostring(id)`.

**Made by each client in `Workspace.LocalProps` (Folder):** whole treasures (`Treasure_Ram` ... on the stands in use), pieces, signs,
`TieShelf` and `TieItem_1` to `TieItem_9`. The server has no treasure objects, so there is nothing to spy on.
Which treasure stands where never changes and says nothing.

**Stand-ins: one function each, so the art can replace them one by one.** Anchored parts, real materials, no meshes, no decals.

| Module | Functions |
|---|---|
| `ServerStandIns` | `hall()`, `stand(number)`, `hammer()`, `figure(number)`: each returns an Instance, not parented |
| `ClientStandIns` | `treasure(name)`, `pieces(name)`, `sign(result)`, `tieShelf()`, `tieItem(item)`: same |

Treasures 2 to 4 high, each with its own clear shape and colour (ram bronze, king gold and purple, vase orange and black, egg blue and gold,
stag vase green). Pivot = middle of the foot. No pink, mint, star or crack on them.
Hall: checkerboard marble (slabs of 2.5; big calm areas may be larger), slate stone up to 8, petrol plaster above, a few columns, tall window with the pale moon.
At most 10 local lights, range at most 60: one warm spot on **each** stand in use, all the same, one lamp over the inspector, and wall lamps with what is left.
Two faces never in one plane (flicker). Lighting is in `default.project.json`; keep the walking way easy to see.

## 6. Who stands where, and the hammer (server: `Stage`)

- From `question` to `tie` every player of the match has `HumanoidRootPart.Anchored = true` and is placed with `Character:PivotTo`,
  feet on the floor, looking at the inspector's place (the inspector looks to the back, or at the stand).
  `Humanoid.DisplayDistanceType = None`; the client shows its own names.
- Each round: tellers on `Layout.seat(stand)`, inspector on `Layout.INSPECTOR`.
- Smash: inspector to `Layout.smashSpot(stand)`, looking at the stand. Stays there until the next smash or round.
- `tie`: player on turn on `Layout.TIE_PLAYER`, looking at `Layout.TIE_CENTRE`. Others back on their last seat, somebody without one on `Layout.SIDE`.
- After a pick in the tie-break the picker goes to `Layout.tieSpot(item)`, looks at that vase and stays there **with the hammer** for 2.5 s, also after the winning pick. Only then come the next turn or `end`.
  The `State` for the clients goes out at once.
- `end`: hammer away, everybody free to walk, names back.
- A character that dies or loads late: `CharacterAdded` puts it in its place again and gives the hammer again if needed.
- People who wait walk freely in the hall. In this test there are none.

**The hammer** is a Model `Hammer` inside the holder's character, 5.5 long, steel head with gold bands. It is **not** a `Tool`: no backpack, no dropping, no
picking up. Its parts are `Massless`, no collide, not anchored, welded to `Handle` (PrimaryPart). A `Motor6D` named `HammerGrip` in the hand joins the hand
(`Part0`: `RightHand`, else `Right Arm`) to `Handle` (`Part1`).
Grip: the head points **up and a little forward** when the arm hangs down. Holder: `guesser` from question to score, `turn` in the tie. The server destroys the old one before it
makes a new one: never two.

## 7. From button to smash

1. The inspector picks a stand and presses **Smash** → `Reveal(id)`.
2. The server decides (`Match.reveal`), `Stage` moves the inspector, then every player of the match gets `State` with one more entry in `smashed`.
3. The client compares the number of entries with what it has played **in this round** (new `round` = 0). It plays each new one once, one after another.
   It does this for every player, also the one who pressed. It never plays a smash before the server's answer.
4. If a client sees `smashed` entries for the first time in the middle of a round, it shows the result without the swing.
5. Wait up to 0.5 s until the inspector stands within 3 studs of the smash spot, then play in any case:

| Seconds | What everybody sees |
|---|---|
| 0.00 to 0.35 | camera goes to `smashShot`; arm goes up |
| 0.35 to 0.70 | hammer high, a short stop |
| 0.70 to 0.85 | fast down |
| 0.85 **fake** | treasure bursts: 8 to 14 pieces of its colours with white plaster inside, white dust, short shake (0.15 s, none with `GuiService.ReducedMotionEnabled`), sound, **pink zigzag** sign "FAKE" |
| 0.85 **real** | the hammer bounces back, the treasure stays whole, **mint five-point star** sign "REAL" |
| to 2.50 | hold, arm goes down |

Before 0.85 nothing differs between fake and real. The result words and the `score` panel wait until the swing is over; buttons are locked in that time.
Pieces fade after 4 s; the sign stays until the next round. In `score`, treasures that were not smashed stay whole and get the right sign, without a swing.

**Arm.** Only on the clients: `RunService.PreSimulation` sets the `Transform` of the right shoulder joint after the Animator. Joint: `RightShoulder` in `RightUpperArm`
or `Right Shoulder` in `Torso`; it can be a `Motor6D` or an `AnimationConstraint`, both have `Transform`. If no joint is found, turn `HammerGrip.Transform` alone.
Never wait for a joint for ever, and always disconnect afterwards.
**Sounds** (files seen in the content list of Studio 0.751; not heard): smash `rbxasset://sounds/impact_explosion_03.mp3` (volume 0.35), bounce `rbxasset://sounds/action_jump_land.mp3`,
button `rbxasset://sounds/volume_slider.ogg` (quiet). No others.

## 8. Test players (Studio only)

- Countdown 10 s as soon as 1 real player waits; `testPlayers = true`. At the start they fill up to **6** players: 5 stands, one turn each, about 8 minutes.
  With 6 or more real players there are none. `first` = the real player who waited longest.
- Ids: **-1000001 to -1000005**. Real ids are above 0 and the players of Studio's local test server are -1, -2 and so on. No other code may look at the sign.
  Names: Test Ada, Test Ben, Test Cleo, Test Dan, Test Eva. They are never in `Players` and never put in `waiting`, `playing`, or a remote.
- Figure: `ServerStandIns.figure`, a simple robot of blocks with R6 names (`HumanoidRootPart` anchored, `Torso`, `Head`, arms, legs) and real `Motor6D` joints
  (`Right Shoulder` in `Torso`), 5.5 high. So the hammer and the swing work as with a player. No Humanoid. Made at the start of a match, removed at its end.
- **No cheating.** `Bots.lua` gets only `Match.viewFor(match, botId)`, a random function, and the made-up answers of this question. It never gets `match`.

`Bots.wish(view, fakeAnswer, random)` returns nil or `{ action, value }`; `Bots.delay(view, random)` returns seconds. `random(n)` gives 1 to n.

| Phase | Wish | Delay (the same for truth and liar) |
|---|---|---|
| `think`, not answered | `answer`: truth = `view.realAnswer`, liar = `fakeAnswer` | 3 to 9 |
| `present`, own turn | `done` | 4 to 5 |
| `reveal`, inspector | `reveal` a random stand that is not revealed; after 2 fakes 1 in 3 times `stop` | 6 to 8 (the swing is over) |
| `tie`, own turn | `tie` a random hidden item | 4 to 5 (the swing is over) |

- The server draws one delay per bot for each new situation (phase, round, presenter, number of smashes, turn and hidden items), and then calls the same functions
  as for a real player: `Match.submitAnswer`, `donePresenting`, `reveal`, `stop`, `pickTie`. A refused wish: do nothing, the clock goes on.
- `BotAnswers.lua`: `return { q001 = { "Balls", "Stars", "Rings", "Hearts" }, ... }`: for **every** question id exactly 4 made-up answers.
  Written by us, safe for children, wrong, believable, same style and length as the real one. Each round they are shuffled and every liar gets another one.
  Test: 4 for each question, all different, `cleanText` accepts them, `submitAnswer` does not see the real answer in them.

## 9. Chat

A teller knows the answer and can type it in the ordinary chat. So `ChatGuard` (server) sets `TextChannel.ShouldDeliverCallback` on **every** `TextChannel` in
`TextChatService` (also whisper and team): those that exist, and new ones through `DescendantAdded`.

- Returns `false` when the sender **or** the receiver is in a match that is in `question`, `think`, `present` or `reveal`. Else `true`.
  No `TextSource` = system message = `true`. The callback must not wait, and must always return a value: nil means "do not deliver".
- The Roblox docs say: only on the server, asked once for each receiver, and **the sender still sees the own message**. So the client also
  closes the chat in those phases: `StarterGui:SetCoreGuiEnabled(Chat, false)`.
- The chat window of Roblox is open at the start and lies top left, over our panels. So the client shows it only when no panel of ours is open:
  in `lobby`, after "How to play" and the short message are closed. In all other phases it is off (the server would deliver again from `score` on).
- Not covered: voice chat, party chat, and talking outside Roblox. Leave voice off in the game settings.

## 10. The screens (client)

**Always visible:** one pill with phase word, seconds and own points, e.g. "Smash! 24 | 3 points". Height 40, text 16, width `min(360, 0.036 * W * H / 40)`: under 4 % on
every screen (667 x 375 gives 225 wide). It sits in the middle of `GuiService.TopbarInset`, or just under the top bar when it does not fit. In `lobby`, `away` and `end` the pill is
`44 * 44` smaller in area, `(0.036 * W * H - 1936) / 40`, so pill and **?** button together stay under 4 % (**?** is there in `lobby` only). Nothing else is always visible:
`PlayerList` is always off (on a PC it lies over the **?** button); `Backpack` and `EmotesMenu` are off from `question` to `tie`.

**All other panels** are there only when needed. At most 560 wide and 35 % of the screen, never over the presenter or the treasure being smashed.
Buttons at least 44 high and wide (Smash and Send: 52), gap at least 8, text at least 14 (body 18, question 22; phone body 16, question 18).
Long text wraps; `TextScaled` only with a `UITextSizeConstraint` minimum of 14. Max 10 names in the score: two columns.
Keep free: the lower 45 % within 20 % of the left and right edge (thumbstick, jump). In a round the players cannot walk, so `GuiService.TouchControlsEnabled = false`
from `question` to `tie`, back on afterwards. Use the safe area (`ScreenInsets`). `ResetOnSpawn = false`.

| Colour | Use |
|---|---|
| `#0B2733`, 10 % see-through | panel |
| `#F8F4E9` / `#C5BBA6` | text / small text on the panel |
| `#F6BE40` with text `#220C07` | main button |
| `#1C5A6C` with text `#F8F4E9` | second button |
| `#FFD056` | hint, last 5 seconds |
| `#FF82A6` zigzag / `#56DEB2` star | FAKE / REAL, only after the reveal, always with the word |

**Input.** Touch and mouse: buttons; tapping a treasure in `reveal` also picks it. Gamepad: set `GuiService.SelectedObject` to the main button of each new panel when
`UserInputService.PreferredInput` is `Gamepad`, A presses, d-pad moves, LB / RB = previous / next stand, clear focus indicator. The main button is **Send** for the truth teller; a liar starts in the text box. Keyboard: Enter sends the answer, Q / E = previous / next.

**Camera.** `Scriptable` from `question` to `tie`, moves of 0.6 s (a cut with `ReducedMotionEnabled`). `Custom` in `lobby`, `away`, `end`. If the local character is new, set it again.
`CameraMinZoomDistance = 6`: no first person, which locks the mouse and hides the own character. When the fixed camera starts, the own character is made visible again.
**Names:** a small `BillboardGui` over each player in the match (name only; no sign of who is ready). Real character: `Players:GetPlayerByUserId(id)`; test player: `Museum.Bots[tostring(id)]`.
Before the reveal, all labels look alike.

| Phase | Camera | On the screen |
|---|---|---|
| `lobby` | free | "Waiting: 2 of 4" or "Start in 8". With `testPlayers`: "Test players join you." With `matchRunning`: "A match is on. You are next." How to play (once). A small **?** button (44) opens it again. Short messages close after 4 seconds. |
| `question` | overview | The question, big. Below it: inspector "You have the hammer!", all others "Get ready." **Same for truth and liar**; the role comes in `think`. |
| `think`, truth | overview | "You tell the TRUTH." Box, already filled with `realAnswer`, **Send**. "Press Send. Act like it is a fake!" |
| `think`, liar | overview | "Real answer: ... Make up a FAKE." Empty box, **Send**. |
| `think`, sent | overview | "Ready! 3 of 5" |
| `think`, inspector | overview | Question, "They write their stories. 3 of 5" |
| `present` | `standShot` of the presenter | Name, answer big in quotes, question small. No answer: "Ben has no story." Presenter: "All read your story now." and **Done**. The game has no place to tell more: the chat is closed. |
| `reveal`, inspector | `standShot` of the chosen stand | Name and answer of the chosen one, **<** and **>**, **Smash** (big), **Stop: keep 2 points** (points = fakes in `smashed`; only there after the first fake, and further away than the other buttons). Starts at the lowest stand not yet revealed; skips revealed ones and players who left. |
| `reveal`, others | overview | "Ada picks a treasure..." Tellers also see their own role small. |
| after a smash | `smashShot` | "FAKE! +1", or "REAL!" |
| `score` | overview | See below. Real answer, points of this round, totals. "Next: round 3". |
| `tie` | `tieShot` | See section 11. |
| `end` | free | "Ada wins!" or "You win!"; two winners: "Ada and Ben win!"; none: "The match is over." Totals. "Next match soon." |
| `away` | free | "Are you there?" and **I am back** → `JoinLobby`. |

Typing: the panel is in the **upper half**, under the pill, so the phone keyboard does not cover it. Limit 80 characters (`utf8.len`). A new `State` in the same
round never empties the box or takes the focus away. When `think` ends, release the focus.
At 0 the box and **Send** are off: "Time is up!". A text goes by itself in the last 1.2 s when the player stopped typing for 0.4 s, else at the very end.
**Only a text that the player changed**: the filled box of the truth teller never goes by itself. Otherwise a player without a story would always be a liar.

`ending` in words: `stopped` "Ada stops." · `real_early` "Oh no! That was real." · `real_last` "All fakes found!" · `guesser_left` "The inspector left. No points." ·
`truth_left` "A player left. We play this turn again."

**How to play** (first lobby of this visit, **OK** closes it, the match does not wait for it):
1. One player has the hammer.
2. Only one story is true.
3. Smash the fakes, not the real one!

`ViewLogic.lua` is pure: which panel, which words, which stand is next, which smashes are new, HUD size. `tests/test_client.py` tests it with lupa for every phase and role.

## 11. Special cases

- **Tie-break.** The client builds the shelf with 9 equal vases, numbers 1 to 9. The player on turn sees "Find the real one!" and a pad of 3 x 3 buttons (at least 44, gap 8), same order as the shelf;
  used numbers are off. Others: "Ada picks...". The client compares `items`: a new `"fake"` = that vase bursts, a new `"real"` (in `end`) = star, swing by the player
  who had the turn before, with the shelf in the middle of the picture. Same swing times; the arm comes down higher or lower for each row. Then the winner panel. If time runs out, the server picks.
- **Not enough players** (`not_enough_players`): "Some players went away. We need 4 to play." and the winners.
- **Silent teller:** 0 points, the camera stays 3 seconds.
- **Away:** 2 missed turns in a row. The server sends `away` after the match, not in the middle of it. Alone in Studio no new match starts then, until **I am back**.
- **A player leaves:** the row in the points and the final list goes, but a winner who left is still named. The label goes, the treasure stays; the inspector cannot pick it any more. Inspector or truth teller gone: see `ending`.
- **Joined during a match:** `lobby` with `matchRunning`. Sees the hall, but no smashes, in this version.
- **State before the client is ready:** Roblox keeps remote messages until someone listens. Connect `State` once, after the modules are loaded, before anything that waits.

## 12. Done when

1. `python tests/test_match.py`, `test_round_rules.py`, `test_questions.py`, `test_bots.py`, `test_client.py` are all good.
2. `luau-analyze` finds no syntax error, and only unknown Roblox globals.
3. `rojo build` works, to the scratchpad only.
4. A test with the fake server: 1 real player + 5 test players play a whole match; with `IsStudio() == false` no test player ever appears.
5. A search in all views and in `src/client`, `src/shared` finds no secret.

**Only Studio can show:** the look, camera, arm swing, sounds, touch, gamepad, the text filter and the chat guard with 2 players (Studio: Test, local server). Say this honestly.
Not known until then: whether the text filter works in a place that was never published. Change 8 in section 4 covers it.
