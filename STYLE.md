# Style: Smash the Fake

**One line:** a grand old museum at night. Everything in it is built from mini bricks, and one hammer waits in the lamplight.
**The mix, never break it:** floor and walls look like a photograph (strong relief, no studs). **All objects** are mini bricks
that stand directly on that real floor. Tough and finely made, never cute. Own designs only.

## In a thumbnail
1. A **giant moon** with craters behind a tall dark window.
2. One **brick treasure** in warm light on a black-and-cream marble floor, deep blue walls behind it.
3. The **big steel hammer** with gold bands. When a fake breaks: a few big, clear pieces (lip, handle, belly) and **white plaster inside**.

## Surfaces (names in `art/materials.py`)
| Place | Material | What makes it real |
|---|---|---|
| Floor | `floor_dark` + `floor_pale`, checkerboard, slabs of 2.5 studs | veins, worn joints, chips, dull walking paths |
| Wall, low 8 studs | `wall_stone` | cut blocks in rows of different height, deep joints; every wall shows another part of the picture |
| Wall, high | `wall_plaster`, deep petrol blue | trowel marks, cracks, flakes, water stains |
| Moon, night sky, painting | `moon` `night_sky` and the picture | drawn once, the moon hangs at one fixed place, a third of it in shadow, dark sky round its edge |

Leave **large calm places** of bare stone and plaster and let light graze over them. They make the brick objects stand out.
Walnut, brass, iron and so on are not surfaces in the game. They are only the source of the brick sheets.

## Bricks (made by `kit.Bricks`)
- Box bricks and flat plates, 1 to 4 cells long, crisp edges. The stud is a **low square with a thin dark line**, on the sides too.
- Cell: **0.5** columns, doors, windows. **0.25** treasures, hammer, curator, stands. **0.125** faces and ornaments.
- One clear colour per brick, 4 to 6 shades mixed. Dark low and inside, light on top edges.
- Shape: steps, rims, overhangs, some loose edge bricks. Never a smooth ball, never a plain pile of blocks.
- You must know the treasure when it is all black. Then add bands and feet, then small ornaments. Leave calm places.
- A few plain bricks without a stud and some that stand out a little keep columns and frames from looking like wallpaper.
- Every brick touches its neighbour (gap under 0.03), only flying pieces are free.

## Colours (strong and clear, few at a time)
- Room, 70 %: petrol blue, black-green and cream marble, grey stone. `SLATE` `MARBLE`
- Wood and metal, 20 %: `WALNUT` `GOLD` `BRONZE` `IRON`
- Treasure, 10 %: one strong colour + one metal. `LAPIS` `AMETHYST` `IVORY` `CLAY` `OCHRE`
- `RED` is for cloth and small stones. `NAVY` and `SKIN` for the inspector. Darker than you think: `NAVY` is light only on top edges. The curator is an owl: brown feathers, clear green coat, cream waistcoat (own sheet `curator_bricks`). The ring vase has its own sheet too (`vase_bricks`). `LEAF` for plants. `GLOW` for lamp glass only.

## Light
- **Key:** warm spot #FFE2BA on each treasure, high from the front left. The brightest place.
- **Moon:** the one directional light of the scene (Roblox `Lighting`), cool #8DBCEB, through the real hole of the tall window. The hall is a closed room, so it enters only there.
- **Lamps:** warm #FFC98A, brick glass that glows, light bloom. **Rim:** weak cool light from behind.
- The wall behind the smash stays dark. The burst has a tight warm key and a cool edge from the window.
- **Every Roblox light ends at 60 studs.** Range, brightness and angle of each light are in `SmashTheFake_Corner.json`. The brightness is only a first value: tune it in Studio.
- **Phones:** only the moon and `SmashKey` throw shadows, 10 local lights stay on. `corner.py final phone` makes the picture with only these.
- The hall is dark blue, never black. The way to walk stays easy to see.

## Sizes (studs, real proportions)
Player 5.5. Stand 3 high. Treasure 2 to 4. Hammer about 5 to 6 long. Door 5 x 12. Column 3 to 4 wide. Wall 18. Hall 34 x 34.

## Room to play
- The guesser stands on the round floor inlay. The five stands are **one half circle of 14.5 studs** round him, all facing him.
- Beside each stand is an **empty place of 4 x 4 studs** for its player. The curator is behind the half circle.
- From the door to the guesser the way is **at least 8 studs wide**. `corner.py check` tests this.

## Fake and real
**Before the reveal nothing may hint at it.** Same quality, light, shine, sound and number of bricks for every treasure.
No pink, no mint, no star, no crack on a treasure, a stand or a sign. Every stand has the same kind of name plate, the fake too.

| After the reveal | Colour | Shape |
|---|---|---|
| **Fake** | **white plaster** inside, `PINK` light and sign | bursts into pieces, **zigzag crack** sign |
| **Real** | `MINT` light and sign | stays whole, **five-point star** sign |

Always colour **and** shape, because some children do not see the colour difference.

**Names and files:** no mesh, sheet, tag or attribute that a player's device can read says "fake" or "real". Stands are `Stand_1` to `Stand_5`,
treasures `Treasure_Ram`, `_King`, `_RingVase`, `_Egg`, `_StagVase`. The broken pieces are in their own file `SmashTheFake_Reveal_SERVER_ONLY.fbx`.
Keep it in ServerStorage and copy it to the players only after the reveal.

## Limits
Things that stand in more than one place (stands, lanterns, columns, plants) are one mesh with copies. Bricks of one wall and one sheet are one mesh.
Two sides never lie in the same plane, or they flicker: `corner.py check` tests this, loose bricks, holes in the room and squeezed pictures.
Maps at most 1024 x 1024: colour, normal, roughness, metalness, and one emissive mask for lamp glass. Similar sheets share normal maps. One mesh 19,600 triangles, prop 10,000, hero 17,000, corner 180,000.
Roblox floors do not mirror things, so our pictures do not show mirrors.

*The inspector in the pictures is a stand-in for the player's own avatar. He is not in the FBX.*

*Not checked yet: everything was judged in Blender pictures only, not in Roblox Studio.*
