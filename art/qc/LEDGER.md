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
