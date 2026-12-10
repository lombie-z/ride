import { type Camera, HalfFloatType, type InstancedMesh, type Mesh, type Object3D, type Scene, type WebGLRenderer, WebGLRenderTarget } from 'three';
import { doors } from '@/lib/doors';
import { ride } from '@/lib/ride';

/** Whether what the press first draws (the hands, the lens blurring out, the speed blur coming in) is drawn once behind the loading screen (components/three/journey-canvas.tsx). */
export const REHEARSE_PRESS = true;

let linear: WebGLRenderTarget | null = null;

/**
 * The warm draws' pace: one no sooner than this after the last (ms), only once frames have run clean this long (ms), and only this many seconds into the ride (past the
 * get-on's own stalls). (A program's two draws, one into each kind of buffer, are two turns: together in one they were a frame of a quarter of a second, apart they're
 * half that each.) Stood at a plaza or a door, where a short frame isn't seen, they come as fast as `still`.
 */
const WARM = { apart: 750, calm: 300, after: 10, still: 150 };

/**
 * Runs `work` with every light in the world counted, as it'll be on the ride (the bike's headlight and lamp hang in a group that's
 * hidden until then). A program's key holds how many lights of each kind there are, so one made or drawn without them is another
 * program from the one the ride draws with, and that one is made, cold, on the first frame it's seen: 18 of the chrome city's,
 * a second and a half's stall as it was placed.
 */
export function withLights<T>(world: Object3D, work: () => T): T {
  const shown: Object3D[] = [];
  world.traverse((o) => {
    if (!(o as { isLight?: boolean }).isLight) return;
    for (let a: Object3D | null = o; a; a = a.parent) {
      if (!a.visible) {
        a.visible = true;
        shown.push(a);
      }
    }
  });
  try {
    return work();
  } finally {
    for (const a of shown) a.visible = false;
  }
}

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
 * linked as well (see link()). With `ahead`, what's loaded on the ride (a city, a bike), its programs are then drawn once, a
 * program at a time (see warmAhead()): 'mirror' if a road's mirror will show it too.
 */
export function precompile(gl: WebGLRenderer, object: Object3D, camera: Camera, scene: Scene, ahead: false | 'view' | 'mirror' = false) {
  linear ??= new WebGLRenderTarget(1, 1);
  const before = gl.getRenderTarget();
  gl.setRenderTarget(linear);
  const done = withLights(scene, () => gl.compileAsync(object, camera, scene));
  gl.setRenderTarget(before);
  return done.then(async (compiled) => {
    await linkNew(gl);
    // (Not waited for: the draws below go on in the background, a program at a time.)
    if (ahead)
      warmAhead(gl, scene, camera, object, ahead === 'mirror').catch((error) => {
        warmed.failed++;
        if (process.env.NODE_ENV === 'development') console.warn('warm draw failed', error);
      });
    return compiled;
  });
}

/** How the warm draws are going: a tally for checking they ran (`window.__warm` in dev). */
export const warmed = { queued: 0, drawn: 0, failed: 0 };
let slowAt = 0;
let lastWarm = 0;
let watching = false;
/** Notes when a frame last ran long, so the warm draws wait for calm. */
function watch() {
  if (watching || typeof window === 'undefined') return;
  watching = true;
  let last = performance.now();
  const tick = (t: number) => {
    if (t - last > 50) slowAt = t;
    last = t;
    requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
}
const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

let small: WebGLRenderTarget | null = null;
let multi: WebGLRenderTarget | null = null;
const renderable = (o: Object3D) => {
  const m = o as unknown as { isMesh?: boolean; isPoints?: boolean; isLine?: boolean; isSprite?: boolean };
  return m.isMesh || m.isPoints || m.isLine || m.isSprite;
};

/**
 * Draws one mesh, nothing else in the world, into two tiny buffers: the kind the post draws the world into, and the 4x multisampled
 * kind the street's mirror draws into (components/three/wet-road.tsx). A program's first draw into each is a stall on a cold shader
 * cache (100 to 350 ms, the GPU process finishing its compile; the mirror's first sight of the chrome city, 1.4 s), and after one
 * it's free, so it's paid here, one program at a time and well before the city shows, not where it first appears. Shown whatever
 * its own logic says, culling off, an instanced mesh as one instance.
 */
export function warmDraw(gl: WebGLRenderer, world: Scene, camera: Camera, mesh: Mesh, which: 0 | 1) {
  small ??= new WebGLRenderTarget(8, 8, { type: HalfFloatType });
  multi ??= new WebGLRenderTarget(8, 8, { type: HalfFloatType, samples: 4 });
  const undo: (() => void)[] = [];
  const flip = (o: Object3D, visible: boolean) => {
    if (o.visible === visible) return;
    const was = o.visible;
    o.visible = visible;
    undo.push(() => {
      o.visible = was;
    });
  };
  world.traverse((o) => {
    if (!renderable(o)) return;
    if (o !== mesh) return flip(o, false);
    const culled = mesh.frustumCulled;
    mesh.frustumCulled = false;
    undo.push(() => {
      mesh.frustumCulled = culled;
    });
    for (let a: Object3D | null = o; a; a = a.parent) flip(a, true);
    const many = o as InstancedMesh;
    if (many.isInstancedMesh && many.count === 0) {
      many.count = 1;
      undo.push(() => {
        many.count = 0;
      });
    }
  });
  const before = gl.getRenderTarget();
  const { needsUpdate, autoUpdate } = gl.shadowMap;
  gl.shadowMap.needsUpdate = false;
  gl.shadowMap.autoUpdate = false;
  try {
    withLights(world, () => {
      gl.setRenderTarget(which ? multi : small);
      gl.render(world, camera);
    });
  } finally {
    gl.setRenderTarget(before);
    gl.shadowMap.needsUpdate = needsUpdate;
    gl.shadowMap.autoUpdate = autoUpdate;
    for (const u of undo) u();
  }
}

/** The meshes under an object, one for each program (the first draw of a program is what stalls; a mesh of its own layout after it is cheap). */
function kindsOf(gl: WebGLRenderer, root: Object3D) {
  const seen = new Set<string>();
  const meshes: Mesh[] = [];
  root.traverse((o) => {
    const m = o as Mesh;
    if (!m.isMesh || m.type === 'Reflector' || !m.material || Array.isArray(m.material)) return;
    const program = (gl.properties.get(m.material) as { currentProgram?: { id: number } }).currentProgram;
    const kind = program ? `p${program.id}` : `${m.material.uuid}|${(m as InstancedMesh).isInstancedMesh ? 'i' : ''}`;
    if (seen.has(kind)) return;
    seen.add(kind);
    meshes.push(m);
  });
  return meshes;
}

/**
 * Draws each kind of mesh under an object once (see warmDraw), a program at a time, while the ride's going smoothly: into the view's kind of buffer first, all of them,
 * then (`mirrored`: what a city's road mirror will show, the chrome city's and the core's) into the mirror's. (The hive's and the desert's have no mirror: drawn into
 * its kind of buffer all the same, each of theirs was a tenth of a second for nothing, eleven in the first half minute of the desert.)
 */
async function warmAhead(gl: WebGLRenderer, world: Scene, camera: Camera, root: Object3D, mirrored: boolean) {
  watch();
  const kinds = kindsOf(gl, root);
  const targets = mirrored ? ([0, 1] as const) : ([0] as const);
  warmed.queued += kinds.length * targets.length;
  if (process.env.NODE_ENV === 'development') (window as unknown as { __warm?: unknown }).__warm = warmed;
  for (const which of targets) {
    for (const mesh of kinds) {
      for (;;) {
        const now = performance.now();
        const still = ride.transition.arrived || doors.current !== null;
        const due = still ? now - lastWarm >= WARM.still : now - lastWarm >= WARM.apart && now - slowAt >= WARM.calm;
        if (!document.hidden && ride.mounted && ride.drive.time >= WARM.after && due) break;
        await sleep(50);
      }
      if (!mesh.parent) continue;
      warmDraw(gl, world, camera, mesh, which);
      warmed.drawn++;
      lastWarm = performance.now();
    }
  }
}
