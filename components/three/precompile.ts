import { type Camera, type Object3D, type Scene, type WebGLRenderer, WebGLRenderTarget } from 'three';

let linear: WebGLRenderTarget | null = null;

type Program = { getUniforms: () => unknown };
const linked = new WeakSet<Program>();

/** The programs the renderer holds that haven't been linked yet (by link() below). */
export const unlinked = (gl: WebGLRenderer) => ((gl.info as unknown as { programs?: Program[] }).programs ?? []).filter((p) => !linked.has(p));

/**
 * Makes sure a program is linked now: three links lazily, on the first draw, and that waits for the whole compile (on a
 * first visit, with the browser's shader cache cold, 50 to 200 ms a program), so a draw that meets several new ones in a
 * frame stalls for all of them at once.
 */
export function link(program: Program) {
  if (linked.has(program)) return;
  linked.add(program);
  program.getUniforms();
}

/** Links what's new, one program to a turn of the event loop, so frames can run between: a stall a program long, not a frame's worth. */
async function linkNew(gl: WebGLRenderer) {
  for (let p = unlinked(gl)[0]; p; p = unlinked(gl)[0]) {
    link(p);
    await new Promise((resolve) => setTimeout(resolve, 0));
  }
}

/**
 * Compiles an object's programs ahead of drawing it, in the background, against `scene`'s lights: as it'll be drawn,
 * into the post's linear buffer (components/three/effects.tsx). (Compiled for the canvas's sRGB instead, every one was
 * compiled again on first sight, stalling that frame: 100 to 300 ms as a bike's morph began.) Resolves once they're
 * linked as well (see link()).
 */
export function precompile(gl: WebGLRenderer, object: Object3D, camera: Camera, scene: Scene) {
  linear ??= new WebGLRenderTarget(1, 1);
  const before = gl.getRenderTarget();
  gl.setRenderTarget(linear);
  const done = gl.compileAsync(object, camera, scene);
  gl.setRenderTarget(before);
  return done.then(async (compiled) => {
    await linkNew(gl);
    return compiled;
  });
}
