# Boss surfaces: sources

Made by `build-boss-tex.py` from 1k maps, kept out of the repo. Each set is `<set>.jpg` (sRGB colour), `_n.jpg` (OpenGL normal), `_orm.jpg` (occlusion, roughness, metal), 512 x 512, 4 m to an image, tiling. `stained_glass` is colour only.

Licences checked 2026-11-05. Poly Haven: all CC0 (https://polyhaven.com/license). ambientCG: all CC0 1.0 (https://docs.ambientcg.com/license/). No attribution required; the generated parts are ours and also CC0.

This covers the twelve sets below. The other files in this folder (`altar_*_light`, `weapon_fire`, and so on) are other groups' bakes.

## wet_asphalt
- asphalt_track, Dimitrios Savva, https://polyhaven.com/a/asphalt_track: the base, colour, normal, roughness and AO, repeated 2 x 2.
- Asphalt025C, ambientCG, https://ambientcg.com/view?id=Asphalt025C: high-passed, blotches; its roughness and normal break up the wet.
- Generated: the broad film of water.

## wet_plate
- metal_plate_02, Rob Tuytel, https://polyhaven.com/a/metal_plate_02: the base and seams, at twice its real size so the plates hold at pixel 7.
- MetalPlates013, ambientCG, https://ambientcg.com/view?id=MetalPlates013: mask, the rust runs; its normal, faintly.
- Generated: the water, the runs' lengthening.

## tread_plate
- DiamondPlate008C, ambientCG, https://ambientcg.com/view?id=DiamondPlate008C: the base.
- MetalPlates013, as above: mask, rust runs.
- Generated: the water.

## barrier_concrete
- concrete_wall_007, Dario Barresi, Rico Cilliers and Charlotte Baglioni, https://polyhaven.com/a/concrete_wall_007: the base.
- concrete_floor_worn_001, Dimitrios Savva and Rico Cilliers, https://polyhaven.com/a/concrete_floor_worn_001: high-passed, grain; normal.
- dirty_concrete, Rob Tuytel, https://polyhaven.com/a/dirty_concrete: darkening only.
- Generated: the water marks.

## hazard_worn
No CC0 hazard paint fitted: PaintedMetal016 (ambientCG) has stripes, but too thin and mostly gone. So the stripes are generated, four to the tile, amber and black. The wear is found.
- PaintedMetal012, ambientCG, https://ambientcg.com/view?id=PaintedMetal012: the chips, and normal.
- rusty_metal_04, Amal Kumar, https://polyhaven.com/a/rusty_metal_04: mask, more chips.
- rust_coarse_01, Dimitrios Savva and Rico Cilliers, https://polyhaven.com/a/rust_coarse_01: the metal under the paint.
- dirty_concrete, as above: grime. MetalPlates013, as above: runs.

## gothic_stone
- stone_block_wall, Amal Kumar, https://polyhaven.com/a/stone_block_wall: all of it, at about twice its real size. Taken to a cold grey, its pale joints darkened by its own AO.
- Generated: the water marks.

## dark_stone
- castle_wall_slates, Rob Tuytel, https://polyhaven.com/a/castle_wall_slates: all of it, near black.
- Generated: the water marks.

## saint_stone
- plaster_grey_04, Rob Tuytel, https://polyhaven.com/a/plaster_grey_04: the base, no coursing.
- sandstone_cracks, Rob Tuytel, https://polyhaven.com/a/sandstone_cracks: high-passed, fine cracks; normal; AO.
- Generated: the water marks.

## cast_iron
No cast iron as such on either site. Built from two rust maps, taken nearly black.
- rust_coarse_01, as above: the pits, normal, AO.
- rusty_metal_04, as above: flaking, where the rust sits, normal.
- Generated: where it's rubbed bare.

## worn_plate
- rusty_metal_03, Amal Kumar, https://polyhaven.com/a/rusty_metal_03: the base, its yellow taken down to a dull brown-gold.
- MetalPlates013, as above: mask, dark runs; normal, faintly.
- Generated: bare patches.

## candle_wax
No CC0 candle wax on either site (both searched for wax and candle). Generated: the curtains, 70 drips and their normal. Only the fine grain is found: plaster_grey_04, as above.

## stained_glass
Generated: the leaded cells and colours. plaster_grey_04, as above: high-passed, each pane's faint unevenness.
