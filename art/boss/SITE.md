# The boss: what the site needs

Built by `art/boss/road.py` (roads, graph, checks), `art/boss/blockout.py` (grey, by ASSETS.md's names), to `art/out/boss-blockout.glb`, `art/out/boss-road.json`. Stills and sheet: `blockout.py -- stills all`, then `python3 art/boss/sheet.py`. Nothing on the site or in `public/` has been touched. Estimates are one agent's working days, and assume the assets exist or stand in grey. About 21 days in all.

## The ring model: one line, re-laid as you go (3 days)

`ride.drive.s` stays the one odometer. Speed, blur, sound, zones and the camera keep reading it. The fight's truth is a graph position, `(arc, s)`, with `s` along that arc:

- `L1.in` to `L3.out` are closed lanes, `s = r * theta`, so `theta` compares anyone with anyone across lanes.
- Ramps are one-way arcs between lanes, sampled every 2 m. Walls and gantries are boss-only arcs.
- A split lists a level's way off at that place, `show` (fork appears, 6 s short) and `decide` (locked, 2 s short). Otherwise you stay on your level.

`lay(arc, s, length, choices)` turns the graph ahead into plain samples. So the core's `leg.in` Path gets the run spliced in as the sections were, and then a rolling extension: the next 400 m of ring, always. Choosing a ramp rewrites from the split on. `pathAt`, `groundAt`, `rollAt`, `surfaceAt` and everything else that reads the leg need no change, and the road end stays ahead, so the ride never 'arrives'. Port `lay` to `lib/ring.ts`, read `boss-road.json`. `road.py check()` proves a lay across a ramp is one line at 2 m steps. Preallocate 60 km of samples, or slide a window.

A lane change happens only at a split, eased over the approach, since ramps leave from fixed lanes: L1 up from outer, L3 down from inner, L2 down from inner and up from outer.

## The run-in (2 days)

`run` in `boss-road.json` is RoadPath's format. `s0` 10924.51, the spliced core's road at the bike's spot. It reads `art/out/city5.glb` and `road.json` when built, so it moves with the core. It needs:

- A trigger at the plaza: today the ride ends there. Alarm after a beat, on the press that rides on. The bike's at 0 m/s and `ACCEL` 7 gives only 21 m/s at the kerb, so an alarm kick is needed to hold the 26 m/s the leap's worked out for.
- `SECTION_TABLE` row: cruise 38, no ghost, bend limiter off (R 48 here). `surface` 3 over the leap (`air`, 46 m), sticking to the ground elsewhere as the sections do.
- The kerb plate, then the leap. It leaves the bridge between the piers without changing `chamber.py`. If the user would rather have a hatch or a gap in the kerb, that's a small chamber change.
- Swap in the mist, at `chamber_drops_at`, 4 m under the pit's floor: drop the core's chamber, show the run.
- Events by `s`: 5 gates and 5 traps, scrubbed as stair's moving pieces. The line already weaves to thread them.
- Boost: on the spiral, sparks and a jump of about 10 m along `s`, then a short lockout. No ghost look.
- Armoury stop as a door in `lib/doors.ts`' table, no game: halt at `stop.s`, 14 m short of the shutter, weapons, shutter rises, exit shutter blows on the burst.

## The spiral's three laps

`art/boss/run_plan.py` is what differs lap by lap, by piece k (S-1 whole, S-2 the power failing, S-3 wrecked). `blockout.py` builds dim and dark variants of the deck, wall and rail from the baked meshes (same atlas), and merges all the dressing into one mesh a material (`City5.spiral_dress`), so it's a draw call a material. Steam, sparks, the air by `u` and the stairwell's moving pieces go to `public/models/boss/run_dress.json`, played by `components/three/run-dress.tsx`. Don't put any of it in RunMoving: boss-run.tsx finds the gates and traps there by where they stand.

## Camera (1 day)

- On a circle the altar's always exactly 90 degrees left. `concept-boss-ride` can't be true at the sections' framing (fov 82: 57 degrees either side). The stills `d`, `e1..3` use a look into the bend of 42 and fov 90, with the bike's body taking 62% of that as a slide, so the dash stays in the shot. Ease in over the ring's first seconds. Pointer can bias it.
- Taser: ease the look to 90, fov 76, pitch up 4, keep riding.
- Lanes roll the camera only 7 degrees (`roll` in the data). At the tunnel's 25 the altar's out of frame all fight. The bike's own lean can go further than the camera's.
- RIDER_PITCH eases to 3 on the ring, 8 on the run, 6 for the spider.

## Fight, stage one and two (5 days)

- Boss's AI on the graph: own `(arc, s)`, speed from `SPEED`. Stay ahead of the player by a band, keep to a lane, take a ramp at splits, leave L1 by a gantry for an altar moment. To get there from L2 or L3 he goes down the ramps first. He pivots on his tracks to take a gantry, the only 90 degree turn on the graph.
- All of him's in frame from 32 m back. His niche's figure is 45 px tall at 720p from 40 m, 6 blocks at pixel 7. So the visor must be bright, and the fire range should hold him about 20 to 45.
- Pointer-follow (`lib/trace.ts`) adds speed up to `chase` 72, fork at a split: two or three branches, the pointer's side at `decide` picks the ramp.
- Fire: rhythm game, `brand` look (`components/rhythm-looks/brand.ts`), only from behind (same lane or next, `theta` gap small). Taser: `lib/memory.ts`, in the inward view. Armour as a shared bar. Phase restart below.
- Stage one's last armour falls only when he reaches L2 at `wreck.theta`: his last run goes there. It stands in L2's outer lane from then on, so stage two's restart and the ending know where it is.
- Stage two swaps the boss to `bike5.glb` plus `rider_copy`. `copy` 58 m/s, `wall.L1..3` arcs: hop from a lane in 1.2 s, roll -90, deck-plus-9, boss only. More level changes: lower the AI's stay chance. If the user means the player rides walls too, that's more work; it isn't in this model.

## Held weapons (2 days)

`hands.glb` has no rig: two fixed meshes gripped on the projector, in camera space, parented to the camera by `components/three/holomap.tsx`. So `boss_hands.glb` follows the same contract with new gripped meshes and the weapons as children: `weapon_fire` right, `weapon_taser` left. Pose: raised on the halt and when firing, else on the bars. Flame and arc points are nodes for FX.

## Phase three (5 days)

- Collapse, 14 s: `collapse_order(theta)` gives each L1 and L3 deck segment a delay, running both ways from the player's back. Move each instance by `setMatrixAt`: tip about its edge, fall, hide, with chunks and dust. Then show group `Ruin`, hide `RingL1`, `RingL3`, `Risers`, `Ramps`, `Gantries`. Restart goes straight to the ruin.
- If the player's on L1 or L3: `way_to_survivor` gives the next ramp, forced, the fall behind them. At most 15.8 s at cruise. L2 survives because it's the only one with a drop on both sides, as `concept-boss-spider`, and every ramp joins it.
- Spider's movement on L2: walks `theta`, across the lanes. Each leg is independent: own IK chain, own foot plan, its plants on deck edges and outriggers from `phase3.legs`. No shared skeleton or walk cycle.
- The limp comes from what's left. Body height and speed by legs left: `phase3.limp` (10 m and 100% at 8 legs, down to 1.2 m and 8% at none). Tilt: fit a plane to the planted feet, so it sags to the missing side. Step timing: each foot lifts when it's stretched, so gaps make it uneven, without being scripted. Stumps twitch on noise.
- Attached circles: each is pinned to a leg's `target` node. Every frame, read the node's world position, `project(camera)`, and use that for the circle's centre and for its radius (2.4 m at its distance). That's not a screen-space path. Change `lib/rhythm.ts` `Circle`'s `x`, `y` to be set each frame by a `follow`. Hit test: the pointer against the projected centre, radius clamped to at least 22 CSS px for touch, on the beat as now. Eye at the centre (the atlas's staring pose). On a hit: break the leg at that node, drop what's below it, swap in `spider_stump`.
- Hold him about 24 to 45 m ahead while circles are up, at about 24 m/s, the camera looking `SPIDER_LOOK` (4 degrees) into the bend. `road.py spider_view` checks: all 8 targets on screen for 24 to 70 m, both lanes, with sway. At 24 m a circle's about 27 to 55 px radius at 720p. Light one or two at a time: from behind they're close together (`j-circles.png`).
- Eyes at higher resolution: instanced quads, atlas baked at load from `flesh.ts`. Draw after the pixel pass (`components/three/effects.tsx`) at native resolution, depth-tested against the scene's. That pipeline step is the risky part: 1 day of the 5.
- The ram: legs gone, he's at 1.2 m, body within reach (the bike's 2.4 tall). Feature switches to slingshot (`feature` override, `drive.pull`, `drive.release`). Rams work on the arc: the line carries you, so straights aren't needed. R 178 puts him only 10 degrees off at 60 m. His body is 6 wide, the lanes 5.9 off centre: he drags toward your lane at 3 m/s. Hit: `launch` above a threshold and contact on `theta`. Cut your speed, fling him 30 m on. About 6 rams.
- This ending fits the layout. One thing to watch: the ride then goes on to the wreck, up to one lap, 25 s at cruise. Have a slow, quiet coast, or fling him the right way.

**As built (stage three, 2026-11-06):** numbers in `lib/boss-three.ts`. The collapse goes by the words above, 0 s behind the rider: `road.py collapse_order`'s formula has it the other way round (14 s at the player). Pieces are found by geometry centre through instance matrix (most stand at the ring's axis, rotated). The eyes can't be in the same pipeline: the main canvas's whole buffer is the 1/7 scene. They're a second WebGL canvas right over it, with his real meshes, L2's deck and a wedge for the bars drawn to its depth. A missed circle's leg stabs the road ahead of you, a quarter of `fight.hull`; a break gives a quarter back. The ride holds him 25 m ahead (44 on a tall screen, at fov 100, or the outer legs can't be reached), and the pace is 24, not road.py's 30.

## Ending (1 day)

Stop on L2's inner lane, `wreck.stop_s`, 16 m short. Step off: the camera leaves the bike. If the user agrees: climb, cables, visor. The headlight's a small emissive at the portal's shelf, which stands after the fall. Credits overlay as DOM. It's across the pit and up, so 'far above' is about 30 m up and up to 400 m off. To be truly far above, it would need to be at the oculus.

## Phases and restarts (1 day)

`boss.phase` and a table: stage one restarts on L3 at the join; stage two at the wreck; stage three at the ruin, spider 40 m on, all legs back. Each sets the scene's groups, the `(arc, s)`, re-lays the line. `ride.drive.s` isn't rewound, the line's just re-laid. So nothing else resets.

## Loading (1 day)

Each its own glb, in the core's frame, as `core-sections.tsx`: `boss-run` (Run, Armoury) and `boss-arena` (everything else). Hold two at most. Load the run during the hall. Show at the mist. Load the arena during the run, it's the big one. Show when the exit shutter blows, drop the run 200 m on. The run and arena don't overlap (spiral clears the shell by 7.8 m). The arena and the chamber overlap in plan, never in height at that radius, and they're never both shown. `lib/sections.ts`' pattern extends.

**As built (site foundation, 2026-11-06):** the run is shown from the alarm, not the mist: its kerb plate and service road are in it and ridden from the bridge, so only the chamber's dropped at `chamber_drops_at`. The first press that rides on is the map's next place, as in every other zone (a block of static past the core). A start link past the plaza doesn't load the core's city: the road before the run is empty samples nothing reads. Each file's readied a few ms a frame, geometry included: a renderer can't upload a buffer except by drawing it, so each mesh is drawn once as a single triangle into a 1 px target. The exit shutter holds the ride 14 m short till the arena's ready. A lane change for a ramp off the other lane is eased over whatever's left of the approach, at least 40 m, ending 8 m short of the ramp. The cold light is only `lib/look.ts`'s: no point light at the altar, since adding a light mid-ride recompiles every material.

Look: `lib/look.ts` needs a section look for the run (red, near fog) and the ring (cold blue, far 1500, fog 60 to 700), and `lib/music.ts` its cues, once the score exists.

**The taser (the user, 2026-11-05):** when he's at the altar, it's lightning from wherever you are: from the taser in your left hand, across the pit, to him. It's a long-range strike, so it works from any level and lane, at the moment the memory puzzle's won. It isn't a touch weapon, and you don't go to him. Use `fx/arc-strike` along a jagged path recomputed each frame, with arcs jumping to the gantries and altar on the way.

## As integrated (2026-11-06)

One bot, one page load, real input, from `?at=core`'s plaza to the landing, is how this was checked. What it changed or decided, over what's above:

- **The kerb plate** falls on the site now: 0.45 s into the alarm (components/three/boss-run.tsx `poseKerb`, the clip's curve from `alarm_kerb_plate.py`; the glb has it stood across the road and no animation, and nothing was playing it).
- **The alarm in the plaza** turns the grade red (lib/look.ts): the chamber's lit by its own green bake, so the look's lights alone only took it to olive.
- **The wreck:** `roundWreck` (lib/boss.ts) takes the rider off L2's outer lane in the collapse and stage three too, and in stage two him however he got on to it; the ending eases across rather than jumps.
- **Hands and weapons** stay through the coast and the quiet moment at the stop, and go as the camera leaves the bike (`handsGone`). On a screen narrower than 1.6 to 1 their raised and offered places close in with the view, or they're off it.
- **Losing has to be possible:** a still pointer used to count as coming for him and any fire run bought peace, so an idle player was never hunted. Now only a lock past 0.5 holds him off, a run with under two hits brings him back soon, and hull regen's halved (`HULL`). Idle loses stage one in about 4 minutes, stage two in about 1.5.
- **Stage three's length:** one hit a leg, as the approved fight has it. `afterBreak` 3.2 (from 1.5), two circles at once only at 3 legs or fewer (from 5), `rams` 12 (from 6), `ramFling` 44 (from 30). The bot takes 33 s over the legs and 15 over the rams, against 24 and 8 before.
- **The ending's coast** goes up to 42 m/s on the way round (`COAST`, from 34): the far side of the ring was 36 s of nothing.
- **Phones:** the ram's draw works from anywhere on the view as well as the rocket, and the page's touch-action stays off through the collapse and stage three, or the browser took the drag for a pan.
- **`STAGES` not tuned:** the bot's whole run is 9 min 46 s with some tasers lost (run-in 40 s, stage one 160, two 246, collapse 19, three 52, ending and credits 55), so a good first time's in the 8 to 12. If it feels long, the taser's memory rounds are the first thing to ease.
- **Frame spikes:** in the real flow from the plaza none past 40 ms but the press itself (about 120 ms, under the alarm's first flash, the bike at a stand): the 115 to 216 ms seen before were start links compiling everything at once. Nothing moved.

Added after the integrated run:
- The way off mid-fight is a button by the sound button (components/ride-button.tsx): two presses within 3 s, then `ride.request.back`.
- A broken leg's kept part swaps to a raw material (spider-rig.ts `flayed`); stumps are raw and at socket * 1.3.
- On the bike below aspect 0.8 the view widens and slides so the pill and rocket stay centred (journey-camera.tsx `portraitShift`); the map shrinks on tall screens.
- Stage two's armour costs went up (perfect 0.04, good 0.026, taser 0.26) and its last memory round eased: the bot's stage two is about 140 s, the whole press to landing about 8 min.

- The phone arena is thinned at publish (blockout.py `PHONE_THIN`): 293k drawn, down from 375k, by the walls, ruin and piers only.

- The lock point wanders close round him while he is in sight (`trace.centre`), and at a fork it is the pointer's, drawn cyan with YOU STEER (`trace.steer`); forks go after him unless steered.

## Stage two, redesigned after the second playtest (2026-11-06)

No chase and no forks: the rider's towed behind him (`tow`), and he keeps 13 m ahead, leading it down any ramp he takes. He hops on the walls only on wide views. Each round the liquid metal comes (lib/boss-metal.ts): held on, the taser's arc boils it and jumps to what's near, till it overheats; what reaches him becomes a shield. It comes clean, then three shots, 111 to 333 in silver (`silverBrand`): each takes one off the shield and makes it coarser, and the last knocks it off. With no shield up, they hit hard. A shield over 60% has him arc back at the rider, and so does a missed shot. Once, at 55% armour, he dashes to the altar for the memory taser and straight back. The first time, the ride all but stops for one bead, then a few, with one line each.

