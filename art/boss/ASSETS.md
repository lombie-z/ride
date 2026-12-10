# The final boss: approved fight, sizes, assets

The targets are the user's images in `art/reference`: `concept-boss-plan` (layout), `-arena`, `-ride`, `-alarm-run`, `-armoury`, `-stage2`, `-reliquary-ride`, `-reliquary-sheet`, `-spider`. Match their shapes and materials. Don't invent a different design. Palette, which overrules the green in the older images: cold blue arc and stained-glass light, warm candlelight on him, red alarm points. Green stays on the rider's own bike. No real brands. The scene is drawn at 1/7 resolution, so bold shapes and strong lighting beat fine detail.

## The approved fight (don't add to it or change it)

1. Plaza: alarms. About 30 s at full speed down a tight spiral, gates slamming, floor traps. The boost sparks and misfires: no ghost look, a very short jump forward.
2. Armoury: a brief halt. Fire gun in the right hand, taser in the left, held.
3. Burst on to the ring: holy-tech, cold blue arc light, heavenly and terrifying.
4. Stage one: chase the shrine round the rings. Pointer-follow gets you behind him; it splits at ramps to choose a level. From behind, the rhythm game shoots fire. When he goes to the altar the camera turns in and a memory puzzle fires the taser. Until his armour breaks: he falls to a wreck on L2.
5. Stage two: a perfect copy of the rider and bike, same size, faster, on the walls too, more level changes.
6. Stage three: eyes break out of him as long spider legs. L1 and L3 fall; only L2 is left. A rhythm circle is pinned to each leg, on an eye at a joint. Each hit breaks the leg there and he limps worse. Legs gone, he's down low enough to ram with the desert's slingshot, spammed.
7. End: stop at the shrine's wreck, step off and walk towards it; cut to black, then credits through the visor, with a tiny headlight far above: the next rider. No climbing in, no cables. Lose: restart that phase.

## Fixed sizes (metres, Blender z up; `art/boss/road.py` is the source, this is its summary)

- Ring axis at (8891.45, 65.28), core's frame. Local z 0 is L1's deck, at z -342.4 in that frame. Travel anticlockwise from above, theta 0 at +X.
- Levels: L1 R 140 z 0, L2 R 178 z 30, L3 R 216 z 60. Two lanes each, 11.8 wide (kit.ROAD_W), lane centres at R +/- 5.9. Deck 23.6 wide, 2.5 deep. Rails at the deck's edge, 1.1 high.
- The slot between two decks is 14.4 wide, open to the pit's floor. No deck is over another. Each deck stands on two rows of piers, 3.4 square, every 15 degrees, from the floor.
- Server walls (`riser_bay`): from L1 up to L2 at r 165.6, L2 up to L3 at r 203.6.
- Ramps: 10, one way, at the plan's five places (35, 145, 218, 270, 322 degrees), each over 46 degrees of arc. 11.8 wide, rails at +/- 6.1. Up12 and down21 run 139 m, peak 27.5 degrees. Up23 and down32 run 168 m, peak 22.7. In the slot while they climb.
- Pit's rim r 122 (244 across), floor z -40. Wall's road-side face r 232 (464 across), niches back to r 252, buttresses out to r 285 (570 across outside). Dome springs z 120, crown z 190, oculus r 28. 64 wall bays, 5.625 degrees each, 60 high: statue, servers, window, servers, 16 times. Statues 48 high including the plinth, 14 wide.
- Altar: tip z 160, base r 48 from the pit's floor to z 0, body r 22, helix r 27. Eight gantries at z 0: four 11.8 wide at 0, 90, 180, 270 (the shrine rides these, 0.9 m to spare each side), four 4.6 wide at the diagonals. Nothing passes over a gantry.
- Alarm run: the leap off the bridge's kerb, 8 m wide service road at the stairs' slope, then spiral R 48 turning left, 3 laps, 24 m a lap, deck 11.8, void r 42 inside. Tunnel 16 wide, 11 high. Armoury front 30 wide, 32 long, 17 high; shutter opening 20 wide, 6 high; back 24 wide, 38 long, 9 high; throat 106 long to the wall.
- Portal: bays 43, 44, 45, the road crosses the wall at 17 degrees. L3's shelf before it stands after the fall: the next rider's headlight comes out there.
- Shrine: 10 wide, 8 long, 22 tall with spire. Halo r 4.4 at z 19.5. Niche opening 4.6 wide, 6.5 high, floor 8 up, at his back. Thin rider seated, head at 12. He fits one lane with 12.7 m to pass on the other.
- Spider: body 10 up, 40 span, 8 legs. Knees up to 20. Tips on L2's deck edges or down on the outriggers, 8 past each edge and 8 under.
- Wreck: L2 outer lane, centred at theta 92, about 30 long, niche floor about 6 up.

## The contract (the core's, plus the two below)

As `art/core/ASSETS.md`: one script per asset at `art/boss/assets/<name>.py`, copied from `art/core/assets/_template.py`, using `art/core/assets/_common.py`, exports `art/out/assets/<name>.glb` and stills to `art/renders/assets/<name>.png` and `-px7.png`. Blender headless from scripts only, never the MCP. Origin and axes as the row says, true size. Touch only your own assets. Don't commit. `BOSS_ASSETS=1 blender --background --factory-startup --python art/boss/blockout.py` places whatever's landed, by name.

**What counts, in order.** Right beats detailed. Silhouette and proportion; how it reads at pixel 7, in motion, from the rider's seat; how close it is to the user's image; how it feels. Triangle count comes last. The budgets are a ceiling, not a target: don't spend them unless it shows at pixel 7 or in the shot it's seen in. A piece well under budget that reads right is finished.

**Review.** Each asset is reviewed by a second agent against the user's image, at full resolution and pixel 7, before it counts as done. They judge the four things above first, and send a piece back for being wrong, not for being low-detail. Put a still from the rider's distance beside the reference, not only the close turntable.

**Heroes** (marked H): a turnaround and an approval still go to the user before the piece is placed. No placing on a hope.

**Materials.** Own materials are allowed here, named `City5Boss...`. Bake detail with Cycles into textures per asset where it helps: AO, curvature wear, wet roughness. Default 512 for anything repeated; 1024 for heroes; 2048 only if the turnaround shows the need. Share `_mats.py`'s where they fit. Normal and roughness maps are reasonable: `kit.material` doesn't wire them, so the surfaces group adds `art/boss/assets/_bossmats.py` with a `material(name, base, normal, orm, emission)` on a Principled node, which glTF exports as is and three reads without site code. Leave `art/core/kit.py` alone. Keep the site's name endings (`Led`, `Red`, `Panel`, `Screen`, `Code`) only where the behaviour's wanted. Light is still painted: emission, baked light, no lamps at runtime.

**Phones.** Each asset over 500 tris also exports a lighter version, `art/out/assets/<name>.lite.glb`, about 60% of its triangles with the same silhouette, for a phone total of about 300k drawn. The user asked for this. Stage two: only the boss rides the walls, not the player. The camera looks 42 degrees into the bend at fov 90, approved.

## Budget: what it comes to

The ceilings if everything's spent, all drawn:

| | Tris |
|---|---|
| Arena, static | 835k |
| Shrine, its rider, bike, hands and weapons | 166k |
| Stage one in total | 1.0M |
| Stage three: arena less L1, L3, ramps, risers, gantries, plus ruin, wreck and spider | about 790k |
| Alarm run and armoury, its own load | 225k, plus 90k of bike and hands |

Three's `InstancedMesh` culls per batch, so the publish step should split ring pieces into 8 sectors. Then about 45% is in view: roughly 500k drawn on the ring. About 120 draw calls.

Frame time, estimated, not measured: nothing's built. On this Mac (M4 Max): 2 to 4 ms for the geometry at 500k, on top of today's post, since at 1/7 the fragment cost hardly moves. All 1.0M unculled would be about 5 ms. On a phone (A16 class): about 12 to 18 ms at 500k plus 3 to 5 ms CPU in draw calls, so about 30 fps. Mid Android about half that. For phones, a site flag should swap heroes and statues to a 40% LOD for about 300k drawn: about 8 to 10 ms. Check with the real flood section as the yardstick (480k drawn, 1427 objects): measure it on both, then the first statue row, before more are spent. Downloads: arena glb under 30 MB with textures, as KTX2 where a set's over 512.

## Assets

Instance counts are the blockout's (`art/out/boss-asset-counts.json`). Ring pieces have their origin on the ring's axis, at their own deck's z, spanning angle 0 upward from +X, so they're turned into place. + H is hero.

| Group | Name | What, and size | Origin | Tris (ceiling) | n |
|---|---|---|---|---|---|
| Ring road | ring_deck_L1, _L2, _L3 | 7.5 degrees of deck, 23.6 wide, wet, lane line and worn tyre lines, drains, as `-ride` | axis, deck top | 400 | 48 each |
| | ring_barrier_L1_in, _L1_out, _L2_in, _L2_out, _L3_in, _L3_out | 3.75 degrees of edge: hazard-painted concrete, rail, a red post lamp at one end, as `-reliquary-ride`. One asset per edge, or one scaled along the arc if it holds | axis, deck top | 240 | 469 total |
| | ring_pier_L1, _L2, _L3 | 3.4 square pier: 37.5, 67.5, 97.5 high, tall gothic grey, as `-spider` | base centre | 300 | 48 each |
| | ring_outrigger_L2 | Radial beam under L2, 8 past each edge: what legs plant on | axis, deck top | 200 | 48 |
| | pit_rim | 7.5 degrees of lit shelf, r 122 to 128, and the pit's wall to the floor | axis, L1's top | 300 | 48 |
| | riser_bay_L12, _L23 | 7.5 degrees of server wall, 30 high, racks with cold-blue LEDs, as `-arena` | axis, lower deck top | 900 | 48 each |
| | ramp_up12, ramp_up23, ramp_down21, ramp_down32 | The whole ramp, the plan's yellow kerbs, truss under. Built from `road.ramp_samples`. Peak slope reads like the images' | axis, L1's top | 4000 | 3, 2, 2, 3 |
| Wall | wall_bay_statue H | Niche, hooded saint on a plinth, a helix of cold arc light in her hands. 48 tall, 14 wide, as `-ride`'s right | axis, L3's top | 12000 | 15 |
| | wall_bay_window H | Lancet of stained glass, 15 x 45, saints in it, blue and white, as `-reliquary-ride`. Emissive | axis, L3's top | 2500 | 16 |
| | wall_bay_servers | Three organ-pipe rack stacks 48 high, cold LEDs | axis, L3's top | 2500 | 30 |
| | wall_portal | Three bays: where the run comes through. Stays in phase three | axis, L3's top | 8000 | 1 |
| | wall_under | The wall below L3, down to the floor, and L3's shelf | axis, floor | 200 | 48 |
| | wall_buttress | Outside fin, seen only through broken glass | axis, z 25 | 300 | 15 |
| Dome | dome_rib | One rib, wall to oculus, ogive section | axis, z 0 | 900 | 24 |
| | dome_web_15 | 15 degrees of vault between ribs, tracery and tiers of glass | axis, z 0 | 1500 | 24 |
| | dome_oculus H | The rose window and its ring, the arc light's source, as `-arena`'s top | centre, its base | 8000 | 1 |
| Altar | altar_base H | Gothic buttressed foot, r 48, pit's floor to z 16, gantry heads, stair, saints, as `-ride` | axis, z 0 | 20000 | 1 |
| | altar_body H | The reactor's body, z 16 to 100, glowing cold, tracery | axis, z 0 | 30000 | 1 |
| | altar_helix | The ramp round it, two turns, lit edge. Nobody rides it | axis, z 0 | 6000 | 1 |
| | altar_spire H | Pinnacles to the tip at z 160 | axis, z 0 | 14000 | 1 |
| | gantry_wide | r 122 to 46, 11.8 wide, thin deck, truss, a pier, lamps on its rails | axis, z 0, along +X | 3000 | 4 |
| | gantry_thin | The same, 4.6 wide | axis, z 0, along +X | 1000 | 4 |
| | pit_floor | Disc r 234, wet black, mist cards | axis, floor | 2500 | 1 |
| Alarm spiral | spiral_deck_10 | 10 degrees at R 48, falling 0.67, wet plate, tread seams, as `-alarm-run` | helix axis, its top at angle 0 | 300 | 115 |
| | spiral_rail_in_10 | Hazard kerb and rail, void side | same | 200 | 115 |
| | spiral_wall_10 | Outer wall, a lap high, riveted, cables | same | 600 | 113 |
| | spiral_lid, spiral_floor | Shaft's top and foot | helix axis | 400 | 1 each |
| | alarm_kerb_plate | Steel plate dropping over the bridge's kerb, 10 wide, 9 long, 1.4 at its lip, hazard. Animated, 0.4 s | built in place | 300 | 1 |
| | alarm_service_road | 8 wide, from the kerb to the spiral, the pit's mist round it | built in place | 1000 | 1 |
| | alarm_gate_slam H | Two hydraulic leaves, 12 high, a 5 m gap off-centre, hazard feet, sparks point, as `-alarm-run`. Animated, scrubbed by `s` | road centre, +Y left | 4000 | 5 |
| | alarm_floor_trap | Plate lifting, hinged at its far edge, grate under. Scrubbed by `s` | road centre | 1200 | 5 |
| | alarm_stencil | "S-1" to "S-3" and chevrons, as stencil_levels | back centre | 40 each | 6 |
| | run_tunnel_12 | Service tunnel, 12 long, 16 wide, 11 high, riveted, pipes | floor, near end | 800 | 14 |
| | Reused from art/core | light_beacon_red, light_red_strip, pipe_cluster_12, pipe_big_12, cable_tray_12, cable_bundle_12, junction_box | as there | as there | about 33 beacons, 30 runs |
| Armoury | armoury_front_shell | Bay, wet floor, way in, wall round the shutter, as `-armoury` | door, floor centre, +X in | 6000 | 1 |
| | armoury_back_shell | Back room with strip lights, as seen under the shutter | near end, floor | 3000 | 1 |
| | armoury_shutter | Roller, 20 wide, ribbed, hazard along its foot. Stands half raised, bottom 6 up. Animated, up, 1 s | foot centre | 1500 | 1 |
| | armoury_exit_shutter | The one blown out: stands shut, flies on the burst | foot centre | 1200 | 1 |
| | armoury_lockers | Row of 8, 2.4 wide, 5.6 tall, hazard band | end, wall side | 3000 | 1 |
| | armoury_cages | Mesh cages with helmets, vests, 20 long | end, wall side | 2500 | 1 |
| | armoury_racks | Rifles in racks, 34 long | end, wall side | 2500 | 2 |
| | armoury_bench, armoury_crates | Bench 7 long; crates in a stack | base | 800, 600 | 1, 2 |
| Held | weapon_fire H | The fire gun, tank and hose, pilot flame point, as `-armoury` right. Camera space | grip | 8000 | 1 |
| | weapon_taser H | Forked taser, arc point between its tines, as `-armoury` left. Camera space | grip | 6000 | 1 |
| | boss_hands H | Gloved hands gripped on them, in `build-hands.py`'s way (`hands.glb` is two fixed meshes round the projector, no rig), raised and lowered as a whole, and on the bars | camera space, `Hands` root | 20000 | 1 |
| Boss | reliquary H | Shrine tower on one big wheel and two tracks: candles, saints, relief panels, cables, lamps, red beacons, as `-reliquary-sheet`. 10 x 8 x 22. Niche at his back must read from behind at 34 m: dark recess, thin pale figure, bright red visor bar | road under his middle, +X forward | 60000 | 1 |
| | rider_thin H | The thin figure, seated, cable-rooted, red visor, posable head. Is it 2 m or 3.6 m? (see report) | seat | 12000 | 1 |
| | reliquary_halo | Ring r 4.4 with stalks, arc points for the FX | ring centre | 800 | 1 |
| | reliquary_wreck H | Shrine fallen on L2's outer lane: split, panels strewn over 30 m, as `-stage2`'s left. Niche whole, floor 6 up, cables hanging. Leaves the inner lane clear | road under its middle | 40000 | 1 |
| | rider_copy H | The rider in black, to sit `bike5.glb` for stage two, as `-stage2` | seat | 15000 | 1 |
| Spider | spider_body H | Torn bike and rider on a mass of sinew, dripping, as `-spider`. 6 x 5 at 8.5 to 13.5, rider's head at 14.6 | body centre | 15000 | 1 |
| | spider_leg_front, _mid_a, _mid_b, _back | One leg: chain of nodes hip, knee, target, ankle, tip, each a separate rigid segment, so each is IK'd and broken alone, with no shared skeleton. Target node is an eye socket at the joint. Mirror for the other side. Base flesh only; the eyes are sprites | hip | 3000 | 2 each |
| | spider_stump | Torn end, for after a break | joint | 400 | 8 |
| | spider_eye_atlas | The hive's corner eye (`components/rhythm-looks/flesh.ts` `staringEye`) baked at load into an atlas of 16 poses, instanced quads along the legs, drawn at full resolution over the pixelated scene | n/a | 2 per eye, about 300 eyes | 1 |
| Collapse | ruin_L3_stub_a, _b, _c | L3's outer edge left on its brackets: 6, 11, 3 m deep, broken inner edge, torn rail | axis, L3's top | 600 | 34 total |
| | ruin_L1_fragment_a, _b | Deck pieces left on L1's piers, tilted, as `-spider`'s lower right | axis, L1's top | 800 | 17 total |
| | ruin_ramp_stub_in, _out | Where a ramp tore off L2's edge | axis, L2's top | 800 | 5 each |
| | ruin_debris_pile | Heap on the pit's floor, about 44 across | floor centre | 600 | 30 |
| | ruin_platform_a, _b | The broken platforms on the rider's right, as `-spider`'s: a slab of L3 come down to about the rider's level on kept piers, strut tree and spikes under it, rail and lamps along its far edge. a is 7.5 degrees on 2 piers, b 15 degrees (56 m) on 3. Top about z 40 to 44 | axis, L3's top | 800 | 5, 4 |
| | ruin_platform_pier | An L3 pier kept for the fall, snapped at z 32 (72 high), as ring_pier_L3 | base centre, +X outward | 300 | 22 |

Platform places, group `Ruin`, turned by theta from the table's axis. a at 30, 75, 120, 180, 315; b at 0, 150, 195, 285. Piers stand where L3's stood: (r 208, theta) and (r 224, theta + 7.5), and for b also (r 208, theta + 15), each turned by its own angle. They stand clear under any L3 stub: their highest point is z 43.6, the stubs' lowest about z 45.5. Everything is outside r 206.5: the spider plants at most at r 197.8 and at worst reaches 206.4. None at the wreck (it stands at 92 degrees and the ending looks past it) or by the portal (235 to 275, the next rider's headlight).

The proxies now in the blockout have these names: `reliquary`, `reliquary_wreck`, `boss_copy`, `spider_rig`, `spider_down`, `weapon_fire`, `weapon_taser`.

Found, not modelled (CC0 only; record each in a LICENSES.md):

| Group | What | Where |
|---|---|---|
| Surfaces | Wet asphalt and plate, gothic stone, worn cast iron, candle wax. 512 tiling. Plus `_bossmats.py` and the bakes' recipe | `art/boss/tex/` |
| FX | Flipbooks: blue arc crackle (halo, altar, taser), flame stream (fire gun), sparks, steam, dust burst, candle flame, drips of wax, blood sinew drips | `art/boss/fx/` |
| Sound found | Klaxon, gate slam, hydraulic hiss, plate trap, shutter roll, arc crackle, flame roar, ram impact, deck collapse, tracks grinding, leg snap. Ogg and m4a, trimmed | `art/audio/boss/` |
| Sound from the user | The score's bespoke, from their hardware, as the plan says: not a found row | `art/audio/PLAN.md` |

Groups fit one agent each: Ring road; Wall; Dome; Altar; Alarm spiral; Armoury; Held; Boss (reliquary first, alone, as it sets the look); Spider; Collapse; Surfaces and FX; Sound found.
