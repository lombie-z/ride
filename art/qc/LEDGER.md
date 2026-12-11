# Refinement ledger

The pass after `boss-v1` (2026-12-10). One line per issue: where it came from, whether it's been seen with my own eyes, and its state. Fixed items keep their line, with the commit.

States: open, fixed (commit), raised (the user's call: it changes feel or difficulty), not a bug.

## Stage two: input (code review, not yet reproduced)

- fixed (stuck-input commit; art/qc/input.py fails 6 checks on boss-v1, none now): Space's keyup is dropped unless the mode is `metal` (components/three/boss-fight.tsx key handler), so the taser fires by itself next round. Same for a right-click or ctrl-click (`e.button` ignored), and nothing clears `pointer.down`/`space` on blur, visibilitychange, `begin()`.
- fixed (same): Space in `tow` reaches the ride's own boost button; its keyup can then be swallowed by `metal`. And `pressRhythm()` in `startFire` returns silently when `ride.drive.pump > 0.25`: fire mode with nothing on screen.
- fixed (same): an arrow key held as the memory game opens sticks (keyup lost while `memory.open`).
- fixed (same): multi-touch: any pointerup releases the arc; x/y jump between fingers. `begin()` forces `live: true, touch: false` on a phone.

## Stage two: play

- fixed (same, not yet seen on screen): beads are "taken" at the view's middle while he's off screen (`metal.at.on` false): shield credit with nothing there.
- fixed (same, by guard; not reproduced): a zero-sized window makes NaN beads and a round that never ends.
- fixed (same; not reproduced): a restart leaks `apartFor` and `towTrim`: he teleports on the first frame after losing at the altar.
- fixed (same; not reproduced): `dashBack` can put him inside the wreck (L2.out within 34 m).

## Stage two: look (from my own sheets, 2026-11-06)

- fixed (4fc4770, 4c52bfe): "BREAK THE SHIELD"/"SHIELD OFF" sits under the first circle; "THE RIDER" shows twice at the start; the TASER label crowds the say line. Stage two has no lines of text now: a ghost pointer and a heat ring at the sight (the user's note, 2026-12-10).
- raised: the beads and the glass's edge are chrome city's warm sunset; the shield and arena are cold.
- open: the copy's green trail crosses the view on a phone.
- open: the hands vanish in one frame as the rider steps off (ending).

## Performance (estimated, to measure)

- open: `drawShield` reallocates its canvas and ImageData whenever his size changes by a pixel; per-pixel JS, up to ~150k px near.
- open: `bead()` one fillRect per pixel.

## Carried from the v1 report

- open: strong red pool at u 4610; blackout floor too dark?; big steam clouds on the spiral; white flash through a gate's gap; stairwell's moving pieces hard to see; taser bolt short at some angles; altar sight lines partly blocked; spiral draw calls up 27%.
- not a bug: `weapons-held-off-bike-state` is the bot catching one frame between `ending.stage` going to 'off' and the hands clearing. Fix the bot's check.

## Not yet covered

- WebKit; audio levels since the rebuild; the memory taser on touch; stage two by keyboard; every zone before the core.

## Cleanup (standards sweep of boss-v1, verified by grep; none changes behaviour)

- open: stage-two leftovers in lib/boss-fight.ts: the `fight.copy` branches in hunt/endHunt/afterFight (never true now), `foePlan.dash` (never above 0), `MERCURY` and the per-stage `trace.look`, `mode !== 'crash'` at the stage-two end, the `'AGAIN' : 'AGAIN'` ternary in boss-hud.ts. `STAGES.two`'s `pace`, `ramp`, `band[1]`, `fire[0]`, `breakBy`, `breakTo`, `last`, `huntAfter` are never read for stage two (needs the type split).
- open: FightEvents `leap` (never emitted), `fizz` (emitted, no handler), `struck` (handler is a no-op). `dash` and `hop` are live.
- open: never read: `bossScene.progress`, `lineLaid`, `THREE.ramDrag`, `bossHands.raisedR/raisedL/arcDir/arcTipL/arcTipR`, `dropped` in boss-fight.tsx, `Reliquary.debrisHome/seat/sparks`, `Held.holder`, `SpiderLeg.plan/yaw`, `SpiderEyes.count`. `metal.shield.taken` is read only by play.py.
- open: exports used only in-file: `HULL`, `COPY_SCALE`, `Foot`, `SpiderParts`, `FlipSheet`, `StageId`, `FoeState`, `Fork`.
- open: casts: `camera as unknown as Object3D` (boss-fight.tsx), `transmission` on a standard material (boss-foes.ts:329). `const here` in `dashBack` shadows the module's `here`. `BossCueWord` lacks 'BREAK' and 'TAKE'.
- open: leaks: spider-eyes.ts appends its canvas before the renderer's made (stays if that throws); async loads that finish after unmount are never disposed (boss-three.tsx worst: a canvas and a GL context; also boss-hands, boss-fight, boss-run, run-dress); `leavingTimer` in ride-button.tsx isn't cleared on unmount; `__bossRun`/`__three` dev handles are re-assigned every frame.
- open: wrong comments: boss-fight.ts "hop or leap", the copy's hunt, "Strikes per hunt"; CLAUDE.md's boss-fight line; art/boss/SITE.md lines on the copy's 58 m/s, idle losing stage two, 0.04/0.026 armour, the 3 m/s drag, the stage-two timing.

## From the baseline video, 0:00 to 3:40 (reviewer A; frames in out/review-a/)

- open, SURE: stage one's fire circles spawn at the view's top over the boss's name, HULL and "IN RANGE" (1:07, 1:10, 1:22, 2:20, 3:05). Stage two's 111 sits on "BREAK THE SHIELD", TASER and HULL (3:44).
- open, SURE: the distance tag ("054M L3") collides with "FOLLOW IT AGAIN" / "YOU STEER" (1:03, 1:40, 2:59).
- open, SURE: stage two's start: "THE FIRST RIDER" over an empty bar with "THE RIDER" under HULL, then both "THE RIDER".
- fixed (4c52bfe): stage two: he's a ~25 px speck, dark on a dark road. Now 8 m under a 56 degree view, pale.
- open, SURE: the fork panels: the lock's bracket and "AFTER HIM" land on the panels and each other (2:27).
- open, LIKELY: a lone orange bracket on empty road at 3:12 with the tag at the far edge.
- to check: the cue band's scramble holds unreadable for a second or more ("TAS+=", "/##/"); a stray green line left at 1:52.
- to check: the map's "NO SIGNAL" badge under the crosshair, then a garbled word at 0:14.
- to check: 0:19 to 0:20 on the spiral: near-black, then a flat olive slab fills the top half.
- raised (stage one is approved): he's off the view for 10 to 25 s at a time (1:46, 2:48) around the altar trips; the lock's letterbox comes and goes between chase and fire; the alarm run is 30 s of the same dim red; the fire finale and the taser hit blow out to white for a frame or so.
- not a bug: the grey band at the bottom of the video is the recorder (the window's shorter than the viewport). Fix the bot.

## From the baseline video, 3:27 to the end (reviewer B; frames in out/review-b/)

- open, SURE: stage two: his whole bike is about 25x20 px and nothing sets him apart from the road's red lamps, for 90 s. The concept (art/reference/concept-boss-stage2.webp) has him at a quarter of the view's height, pale, lit, with green glows.
- open, LIKELY: no beat for "a shield has formed" or "the shield broke"; "BREAK THE SHIELD" shows with no shield.
- open, SURE: the altar trip in stage two (4:29): the cue band cuts in over a hard camera cut; "HE GOES TO THE ALTAR" is clipped by the lock's ring; the band, ring and bars stack in the top 200 px.
- to check: the memory cue's half-width strip with "SIGILS" floating above it (4:35).
- to check, SURE per reviewer: stage three's ram: a giant "666" pinned top left and clipped by the edge, a second ghost of it beside it (5:48, 5:54).
- open, SURE: 6:13 to 6:44: about 30 s of riding an empty road after the ram before the ending.
- open, LIKELY: the ending: the step off doesn't read; a near-static dark pile for several seconds; then a hard cut to black.
- open, LIKELY: the credits: 9 to 12 px dim green text; panels blank between files; the SOUND panel changes height as it decodes; names still scrambled when a page flips; the last file sits 11 s.
- open, LIKELY: the credits' end: a collapse to black, a frame of grey noise, then the landing with a "NO SIGNAL" map popup.
- to check: the collapse (5:55 to 6:12): flat pink slabs and plain red spheres, a coarse wheel showing through, straight red bars off the top; glitch bands over the spider's body.
- open, MAYBE: the silver frame round the view pops in and out with the shots, no ramp.
- open, LIKELY: the tutorial's lines are small and brief; the heat bar is easy to miss; two hints share one line.
- raised: the beads read as cream pearls; cream corners at the view's edges look like a stray border.
- to check: stage three has no HUD but four unlabelled pips.

## Since (2026-12-10)

- not a bug: the runs whose browser closed mid-way (three of them) were killed by another Claude session's `pkill -f playwright_chromiumdev_profile` after its own screenshots (caught with a watcher; the pattern's in its transcript). The QC tools now use a profile folder of their own (art/qc/browser.py).
- to do (the user, 2026-12-10): the ghost pointer in place of the text prompts in the other interactive parts: the lock-on's "HOLD THE POINTER IN THE BRACKETS", the fork's "MOVE LEFT OR RIGHT TO CHOOSE", the circles' CLICK/TAP, the slingshot, the armoury's TAKE, the goal lines.
- to check: 404s on load (two; URLs not yet logged in a full run).
- fixed (e9b9c52): under the closer view his hop on to the wall took him out of it for seconds. He keeps to the lanes and ramps in stage two.
- fixed (bef39df): the tutorials' lines of text (surge, lock-on, circles, forks) and stage one's goal sentences: the ghost pointer and a level arrow by his tag instead.
- open: the run videos crop the page's bottom 88 px (the recorder's view is shorter than the viewport, whatever the window's size). Stills are whole.
- fixed: the cleanup list above, bar what's noted (merged from the cleanup branch: stage-two leftovers, unread fields, casts, the leave timer, the eyes' canvas, the docs). Kept: `MERCURY` (stage two's edge on the glass is drawn through `trace.look`), `bossHands.raisedR/L` (play.py reads them), `STAGES.two`'s unread fields (commented; the shared code's type wants them).
- fixed: the ending's coast was 35 s in the baseline run; a quick run in, then the same gentle stop: 22 s for 765 m.
- fixed: the shots' burnt marks jumped up over the bars when he dashed to the altar (they fell back to a sigil's place). They stay where they were.
- not a bug: `GL_INVALID_VALUE: glGetProgramiv: Program object expected` x130 on `?boss=three`: the same on boss-v1. To look at, low.
- not a bug: the 404 at load doesn't come back with the dev badge hidden; to confirm on a production build.
- not a bug: the phone run that stalled in stage two (armour 1.00 for nine minutes) was the dev server hot-reloading 161 times in the run: the cleanup agent's worktree, with a cloned node_modules, was inside the project folder. Removed. Guards added all the same: a first finger down clears a stale one; a round whose state's gone starts again.

## State at the push to main (367fff4, 2026-12-10)

- open, top: the phone-profile bot run stalls in stage two's shots (`two:fire` for nine minutes, armour never falling). Not yet known whether it's a real touch fault (the three circles stood round him not being tappable, or the run not starting) or the dev server's reloads (305 in that run, from files written under art/qc/out) taking lib/rhythm.ts's state. Desktop passes. Check first: `python3.14 art/qc/play.py --start '?boss=two' --touch --w 390 --h 844` with nothing else writing in the project.
- open: a production build in a scratch copy stopped with exit 1 on a Next.js security-advisory notice (it recommends `next upgrade`); whether Vercel's build passes wasn't known at the push.
- not done: the Safari-engine run, the earlier-zones review (recordings are in art/qc/out/tour-*, no report), the shield-formed beat, the bead palette question, the iOS long-press fix checked on a real phone.

## The zones before the boss (reviewer, from the tour recordings on boss-v1; frames in ../ride-qc-out/review-zones/)

- with LOAD: the landing on a phone: the loading still motionless for ~32 s, frame spikes of 20.9 s and 7.1 s; on desktop a blank cream frame, then two pale rectangles that don't match behind the planter; the words read "CROWING THE BIOME"; favicon.ico is a 404; the ticket's "SCROLL TO ENTER" over its struck line.
- with FLOOR: the core's plaza (s ~11924): a near-black mirror floor before the orb's platform, a white diagonal bar across it, the platform a dark slab.
- open, SURE: the map terminal on a phone is wider than the screen: its title cut ("/CHROME", the "02/" off the edge), its right edge clipped, the red NO SIGNAL box over the map (tour-*-phone/shots/*-map-full.png).
- open, LIKELY: green to chrome join (76 to 79 s of the green run): the right side blends over 3 s, the left canyon wall is swapped in one frame for a flat pink sky.
- open, LIKELY: chrome, a thin spire in the road's centre with chequered striping on the approach (38 to 40 s).
- open, LIKELY: "Ride on" on a phone logged off the left edge (x -30) in green and chrome, off the right in desert and hive; desktop Pause and Boost logged below the view in hive, chrome, desert. Not seen in a frame yet.
- to check: the core's entry is a 6 s still then a one-frame cut, with a 4.7 s hitch (may be the start link's own jump); core-b 68 to 100 s nearly black, camera on the floor at 72 to 78 s; the ghost boost shows no floor for 25 s; desert 7.3 s hitch at s 6453; 30 s waits at the core's doors while the memory game runs.
- raised: the surge's flares fill the view to flat colour (green 90 to 102 s, chrome 20 to 48 s); chrome 52 to 60 s and desert 64 to 94 s with nothing changing.
- best, leave alone: the green city's landing and the fall through the clouds; the hive's heart and eyes; the core's lab corridor.

## After playtest 3 (2026-12-10)

- fixed (ce2825a, merged): "the underground lab orb waiting area had no floor for a section": a hole 28 m long and 11 m wide in the bridge right at the bike's spot on the plaza (the road's deck can't run past the road's end; the chamber's floor grid started 30 m on). One floor grid added in art/core/chamber.py, city5.glb rebuilt (+236 bytes). Proved by a downward raycast sweep before and after. Not ridden again through the stair and tunnel; two hairline cracks in the hall's floor (u 8744, u 10870) left.
- fixed (wt-run, merged): "the area with doors closing on you didn't really feel like it was high risk (scripted)". Each gate now has a door that comes down in the gap on a clock; at cruise you're a fraction too slow, and the sputtering boost's 10 m lurch gets you under. Miss, and it clips you (35% speed, a rattle, a red flash, sparks) and lets you grind through: the run always completes. The first gate's slowed and shown by the ghost pressing the rocket. Numbers in GATE_BEATS (components/three/boss-run.tsx). A press up to 0.35 s early still counts (mine, not yet tested by a bot). Unsure: gates 3 and 5 for a person (windows about 0.45 to 0.5 s).
- fixed (wt-run, merged): "after picking up the weapons you phase through the table": the bench stood on the lane 34 m past the stop; it's dragged 7.5 m aside after the grab.
- fixed (wt-metal, merged): a beat as the shield comes clean (rim flash, a run round the rim, two rings thrown off, a sound), one for no shield (brackets and a ring closing on him), a stronger break; touch: circles stand further in from the edge, a tap reaches 1.9 radii, the first shot waits 0.45 s longer; `drawShield`'s pad grows in 64 px steps; the cue band's stray line (it only draws from 3 rows tall) and a quicker settle. The phone bot landed 3 of 3 at normal speed and 2 or 3 of 3 at 4x and 6x CPU throttle: the earlier bad phone run was load and the bot's own skill rolls, not the game.
- the user's pick: bead colours, `?beads=a|b|c` (a today's sunset, b cold chrome, c ferrofluid): ../ride-qc-out/passes/METAL-beads.png. Default unchanged.
- open: with a full shield his answering bolt and red flash land on the same frame as the shield's beat; the altar trip's memory game still opens over the camera cut (needs a guard on the taser mode's "closed means over"); keyboard play of a whole round not watched; the cue band not re-watched on `?boss=one`.
- fixed (wt-ui, merged): the map terminal on a phone was about 1.5 screens wide (only its land was fitted, and the camera's sideways shift carried on to the map): the whole panel's fitted to 0.9 of the view's width and re-centred, its buttons at least 44 px and in view (checked at 390x844, 360x800, 844x390, 1280x720). "NO SIGNAL" is the next place's marker, not an error. The ride's hit areas are clamped to the view. Green to chrome: the left wall now sinks over a further 330 m instead of at a hard edge. The chrome spire's chequer was its reflection in the low-res road mirror: its needles are kept out of the mirror.
- open: in the hive on desktop the pill and boost pod themselves dip below the view on slopes and in the portal fall (about 20% of frames, up to 64 px): the camera follows only half the bike's pitch (journey-camera.tsx). At 150 m before the green to chrome join the kerb, lamps and gantries swap in one tile. The other joins weren't checked. LOCKED on touch (no hover on a phone) not checked.
- fixed (wt-load, merged): "the start was suuuuper laggy". Cause: about 16 s of main-thread time in three's `onFirstUse` (cold shader links): `compileAsync` resolved at once, so one frame linked ~140 programs in 11 s. Now unused leftovers get no materials (141 to ~99 programs), programs are linked a few at a time behind the loader, and a camera tour behind the loader builds the scroll's variants. Cold, production builds: worst frozen frame 10.8 s to 3.3 s (desktop), 10.7 to 2.3 (phone, 4x throttle); first scroll 34 fps with 1 s stalls to 59 fps with one 117 ms frame; loader lifts at about 15 s cold either way. favicon added.
- the user's pick: loading screen `?loading=a|b|c` (1 oil, 2 ticket, 3 sweep; 3 is the default): ../ride-qc-out/passes/LOAD-options.png and -phone.png.
- open: riding still has 6 to 7 stalls of up to 0.5 s after the press: the next zone's programs (bike2, city2, hands, the ride's mirror) link on first use (zone-city.tsx, wet-road.tsx, holomap): link them in turns as precompile.ts now does, or before the press. Not checked: a real phone, WebKit, a warm production run. A stray empty folder `Developer/Personal.%F0%9F%91%A4` may exist somewhere under the scratchpad or home: safe to remove.
- done (wt-metal, merged): the user picked the chrome beads; stage two's beads and screen edge are cold chrome (chrome city keeps its sunset: the edge's palette is chosen at run time through `surgeLook`'s fraction, one line in effects.tsx). The shield climbs a ladder: coarse blocks, pixel chrome, then Paper Shaders' LiquidMetal (`@paper-design/shaders` 0.0.84, Apache-2.0, its own WebGL2 canvas masked to the sphere, pixel chrome as the fallback): three hits left is liquid, two chrome, one coarse; each shot steps it down. The altar's game opens 0.9 s after the cut; his answer to a full shield lands 0.5 s after the beat. Frame time at 4x throttle unchanged (16.7 ms median) on a shared machine.
- to check by eye: chrome city's surge unchanged (only argued from the shader's maths); the liquid on a phone "a little washed out"; the ladder in motion; a round by keyboard.
- done (wt-ui pass 2, merged): the map builds toward the boss: the whole course along its top, a red sealed place past the core ("06//" struck out) whose static, red line, interference and hatch marks grow from chrome to the core; the next place is a bracketed number (red static now means only the sealed place); one "ride on" chip at the panel's foot; the way back is gone; the exit button shows for the whole ride. `mapBack` is `mapGo` in lib/ride.ts.
- verified (int-desktop, before the map merge): full run from the core 444 s, no anomalies, no errors, steady 60 fps bar a 2.4 s stall at the plaza and 0.57 s on the run; input.py 14 of 14; chrome city's surge still warm.
- done (merged): the ticket is the loading screen (prints out of a slot as real progress, flies to its corner at hand-over; oil and sweep removed). Next 16.4.3 to 16.4.6 and cross-spawn pinned to ^7.1.1: `pnpm audit` clean, production build passes.
- verified before this merge (map included, ticket loader and upgrades not): full runs from the core on the phone profile (557 s) and the Safari engine (485 s), no anomalies or errors, 60 fps. Phone stage two took 188 s against 80 s on desktop (bot missed shot rounds on a busy machine): re-run `?boss=two --touch` on a quiet machine.
- NOT yet run on the merged build: play.py on desktop, phone, webkit; input.py. Worktrees, extra launch entries and servers still to clean up.
- verified on the final build (6adddde): input.py 14 of 14; full runs on desktop (456 s) and the Safari engine (422 s) clean. Vercel's deploy of it succeeded.
- found and fixed: the phone run was thrown out of the fight 27 s into stage two: a bead drifted under the way-off button in the corner and two presses on it left the ride (fin-phone, last frames of its video). Beads now keep out of that corner (lib/boss-metal.ts CORNER), only a tap counts on the button (a hold is playing), and leaving is a tap, then a tap on "GET OFF?" beside it; a second tap on the same spot takes it back. art/qc/exit.py checks all of it (8 of 8).
- open: stage two takes the touch bot about 187 s against 110 s by mouse (fin-phone-two): it lets a full shield form most rounds, so three shots only strip it. Hull never in danger. Bot skill or a slog on a phone: needs a person.
- fixed: in the hive the pill and boost pod sank below the view on its dives (21% of frames, up to 68 px, at 1280x720): the view follows half the bike's pitch. Now it gives as far as brings the lower of the two back in (journey-camera.tsx KEEP, at most 16 degrees): 2% of frames, 22 px at most, as a dive begins. Desert and the phone profile: never off.
- verified: after the way-off fix, two phone runs core to credits with no errors (fin2-phone 466 s, fin2-phone-b 838 s), input.py 14/14, exit.py 8/8.
- found (fin2-phone-b) and changed: stage two ran 7 min 17 s on the phone profile, with a death at his last 7% of armour that began the stage again. A whole shield and one shot missed, round after round: 2% of his armour for a fifth of the hull. Now a shot through the shield takes 0.028 (was 0.012), a miss 0.05 (0.07), his answer to a whole shield 0.1 (0.14, `SHOTS.answer`), and a restart after the altar's strike picks up from his armour as he left it (`kept`). The best case is as it was but for the shield's two hits. To verify: a low-skill phone run.
- fresh-eyes review of fin-desktop (a Sonnet reviewer, 25 items): taken up: the run's gates can't be seen (agent on wt-run); the FIRE and BREAK cue bands sat over their first circles (now below, over the road: cue-fire/sheet.png); the quiet after the kill before the wreck's in view (coast `within` 9 to 6). Looked at and left: credits text (16 px, readable at full size), the visor's shut and the wash back to the landing (designed), the 3 s of black (the armour going on, in sound). Not taken: stage one's HUD readouts, the spider's reveal, the rider's size at first sight (the owner called stage one perfect).
- verified (4c1160a): stage two after the softening, phone profile from `?boss=two`: 190 s at skill 0.65 and 114 s at the default, no deaths (was 187 to 437 s with one); full desktop run 456 s clean, stage two 94 s (was 110).
- verified (970f5af): the earlier zones recorded again on the final build, 9 stretches on desktop and 7 on the phone profile (ride-qc-out/fin-tour-*): no errors, no failed requests, 16.7 ms median and about 18.4 ms p95 in every one.
- fresh-eyes reviews of those (four Sonnet reviewers: landing/green/chrome, hive/desert, the core, the phone set). Taken up: the way-off button could hardly be seen over dark scenes (now 75%, was 55%) and was 4 px bigger than the sound button (both 44 px now; exit.py 8/8); on a phone the hive's first and fourth circles stood half off the view's side (centres now 20% of the width in under a finger, was 11%; scratch check: 111 at x 78 of 390). Looked at and left as designed: the hive's dark pools, each plaza's cut to the next bike, the fall through the towers, the memory lock's cue band (it's across the tiles only before a round). Bot or recording artefacts: the dwell at the landing, the ticket cut at the bottom (the sheets crop 12%), the loader over a ride (start links only).
- open, from those reviews, not taken: the green-to-chrome join swaps wall and kerb within a second (known); the desert is about 70 s of one view when barely boosted; the stairwell and the flooded tunnel are very dark and alike for 20 to 30 s at a time; a hive boost can carry the rider through two towers' falls a few seconds apart; on a phone the map's side readouts are too small to read and the ticket's small print is 5 to 6 px.
- the run's gates (a Sonnet agent on wt-run, three passes; merged 8409407): a rig per gate (components/three/run-gates.ts: a slot of dithered light through the gap, a beacon over the wall, chevrons on the road, the door's hazard face and a hot strip on its leading edge), the air clearing as one comes into play (`boss.crisp`), the view lifting to the door's edge as it passes and a shadow over the bars (`boss.shade`), a kick and a beat of dark on a clip, the light cut at the slam, the last gate's light failing. The white-out on a clip was the gates' own glow-mist, there before: it fades near the eye now. Measured over about 100 frames a capture within half a second of a gate: worst frame 6.7% of pixels over 0.8 luma and 0.26 mean (was 54% and 0.65), no jump over 0.14 between frames.
- verified (724393a): input.py 14/14, exit.py 8/8; play.py core to credits with no anomalies or errors on desktop (482 s, all five gates clean), the phone profile (501 s, all clean) and WebKit (454 s, all clean); a run from `?boss=run` pressing nothing clips all five and still reaches stage one; `pnpm build` passes.
- not verified: the squeeze at 60 fps in the hand (captures are about 20 fps); gate 4's slot is dim when lit; sound.
- the freezes at each zone change on a first visit (a Sonnet agent on wt-load, four rounds; merged ef7e87a). Two causes, found by turning parts off: a city's and a bike's programs were made ahead while the bike's two lamps hung in a hidden group, and a program's key holds the light count, so each was made again, cold, on the frame the city first drew (about 1.8 s); and the street's mirror draws into a 4x multisampled buffer, where each program's first draw is its own stall (about 1.4 s). Now (components/three/precompile.ts): made under the ride's lights, then each program drawn once into each kind of buffer, a draw every 750 ms from ten seconds into the ride and only after calm frames. Production build, cold shader cache, one run a profile, frames over 100 ms (worst): the join 4 (1283 ms) to 0 on desktop and 3 (1033) to 0 on the phone profile at 4x; the cruise before it 0 to 13 (150) and 0 to 2 (117), which is the cost, spread; a warm cache the same before and after (lift 2.8 s, one 117 ms frame); nothing in the scroll or landing either way.
- verified (dff0cac): tours of green, chrome, hive and desert on desktop and the phone profile with no errors and no failed warm draw (`WARM` in each log), worst frame 215 to 412 ms where the same tours had 0.7 to 2.2 s at the joins; the chrome tour on WebKit twice (a 2.3 s frame six seconds in the first time, 248 ms the second, 722 ms on the build before: its start, not this); input.py 14/14, exit.py 8/8; play.py core to credits with no anomalies or errors on desktop (428 s), the phone profile (458 s) and WebKit (443 s).
- not fixed: the stall at the press (433 to 900 ms cold) and the cold loader's 14 s. Not measured cold: the hive's and the desert's joins.
- the stall at the press (the same agent, wt-press; merged, owner's call to take the longer loader for it): behind the loading screen's tour, the street, its riders and the hands are compiled and each drawn once into the buffers they're really drawn into, then the lens blurring out and the speed blur coming in (`REHEARSE_PRESS`, components/three/precompile.ts and journey-canvas.tsx). Production build, cold shader cache, two runs a profile, frames over 100 ms in the 7 s after the press (worst): desktop 7 (450 ms) to 2 (200); phone profile at 4x 7 (417 to 433) to 3 (183). The cost: the cold loader 14.1 to 14.8 s to 15.5 to 16.3 s on desktop and 13.6 to 15.0 to 15.2 s on the phone profile, a warm one 2.8 to 3.1 s. Scroll and landing: nothing either way.
- the chrome city's road mirror was drawn into the street's reflection while it showed that same reflection (WebKit: `Feedback loop formed between Framebuffer and active Texture`, 16 in a green tour, at the join): now on the camera's own layer, as the side streets' mirror is. WebKit's join 462 ms to 150.
- verified (this commit): tours of the landing and green on desktop and the phone profile, chrome on desktop, green on WebKit with no errors; input.py 14/14, exit.py 8/8; play.py core to credits with no anomalies or errors on desktop (462 s), the phone profile (471 s) and WebKit (430 s). (The phone run sat at 33 ms a frame from the run to the credits with the machine's GPU shared; a rerun to stage two held 16.7.)
- still there: WebKit's own stall at the press (220 ms and 1003 ms in two runs); two or three frames of 180 to 200 ms after the press on a cold cache (the pixel look's change of resolution, the ride's and side streets' mirrors).
- the few dropped frames left (the owner: "just occasionally the app will drop a few frames. No massive pauses like previously"). A survey with nothing else on the machine and a warm cache, every tour on desktop: 20 frames over 40 ms in about 55,000 past each page's start, 11 of them one thing: a tenth of a second every 0.77 s through the first half minute of the desert. The warm draws went into both kinds of buffer for every city and bike, but only the chrome city's and the core's roads are mirrors: the hive's and the desert's draws into the mirror's kind were a stall each for nothing. Now only what a road's mirror shows is drawn into its kind, the view's kind first for everything, and stood at a plaza or a door the draws come every 150 ms, not 750. Hive tour 11 to 5 (two of them stood at the plaza), the desert's 834 ms on riding into the core to none, fewer draws queued (296 to 216, 220 to 178, 164 to 126) and the desert's and green's now all done before the tour ends.
- note for reading any of these numbers: the bots share the GPU with whatever else is running (one phone run sat at 30 fps beside other work), and the cold-cache measuring wipes the installed Chrome's Metal shader cache, so a play straight after one hitches where it otherwise wouldn't.
- the taser said nothing when it missed or was locked out (the owner: "sometimes it lightenings sometimes not?"). Held with nothing in reach it now fizzes inside the sight and spits a thin line from the hand that falls short; overheated, a gauge at the hand fills as it cools and a press shows a red cross; a ring when it's back. The ARC numbers are untouched. input.py 14/14; the bot's stage two 103 s desktop, 111 s phone (before: about 94, 114 to 190). Its sounds reuse existing files and nobody's heard them.
- the mirrored road met a matte floor at the orbs (the owner: "the glossy reflective road meets matt surface and it looks strange"). The road's mirror now fades at its edges and spreads over the chrome city's plaza and the core's bridge up to the stair, shaped by the floors' own faces: the same one reflection pass. The hive's left: no mirror there, and no hard edge found. Tours of chrome and core-c, desktop and phone: no errors, no failed warm draws; stills at both plazas with the pixel look on, desktop and phone, beside the old (passes/MIRROR-pair-m9-*). Not looked at: the chrome terrace's island, the core's fade just short of the stair.
- a recorder for melodies over the loops (art/audio/booth) and the owner's first twelve takes. Their WAVs stay on disk, as the stems do.
