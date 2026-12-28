# Handoff: get the museum into Roblox Studio

You are the chat on the owner's PC that can use Roblox Studio. Another chat, in the cloud, made this
repository and cannot reach Studio. Talk to the owner in short, simple English.

Read first: `RULES.md`, `STYLE.md`, `GAME_PLAN.md`. The look to match: `art/export/look_corner.png` and
`look_corner_close.png`.

## Who does what
| Cloud chat | You |
|---|---|
| everything in `src/`, `tests/`, `default.project.json`, `Place1.rbxlx`, and new models in `art/` | everything that needs Studio: importing, looking, light, pressing Play, pictures |

Do not edit the cloud chat's files. It is still changing them. Write what you find in `STUDIO_NOTES.md`.

## Rules that always count
- Use a **new, separate** place. Never open, change or write to one of the owner's existing games.
- Never publish the game, spend Robux, or change access or security settings. The owner does that.
- Importing uploads models and pictures to the owner's Roblox account. Ask the owner before the first import.

## Your first job
1. Make a new empty place in Studio and save it as a file on the PC.
2. Import **one** treasure first, as a test, and check its size, its pictures and its look.
3. Send the owner a picture. Only go on when it is right.
4. Import `art/export/SmashTheFake_Corner.fbx`. 1 unit must become 1 stud. Keep all names.
5. `art/export/SmashTheFake_Corner.json` lists for each mesh its place, pictures (in `art/textures/`), shadow and
   collision, and also all lamps, the sky and the moonbeams. Use it to make the SurfaceAppearance and Light objects.
   Positions in it are Blender X, Y, Z. In Roblox: X = X, Y = Z, Z = -Y.
6. Import `SmashTheFake_Reveal_SERVER_ONLY.fbx` into **ServerStorage** only. Players may not see it before the reveal,
   or cheaters know which treasure is fake.
7. Tune the light until it looks like the pictures. Nothing here was tried in Studio, so the brightness values are guesses.
   The left and right pictures of the sky may need swapping.
8. Save the finished museum as `Museum.rbxm`, and give the owner that file and pictures of it.

## Playing the game
`Place1.rbxlx` is now playable: open it in Studio and press Play. Alone, five test players join (only in Studio).
It has a simple museum made of parts, screens, the hammer and full matches. `PLAYTEST.md` says how everything should work.
It was tested outside Roblox only, never in Studio. Please:
1. Press Play and write down every red or orange line of the Output window, word for word.
2. Play one whole match. Check: typing and Send, the arrows and Smash, Stop, the hammer in the hand, the light, the sounds,
   and that no Roblox window lies over the screens.
3. Try the phone view too (Test tab, Device).
4. Write it in `STUDIO_NOTES.md` with pictures. Do not repair the scripts in Studio: the cloud chat repairs them in `src/`,
   or the repairs get lost at the next build.
