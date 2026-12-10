import { AdditiveBlending, CanvasTexture, Color, DoubleSide, NormalBlending, ShaderMaterial, type Texture, Vector2, Vector4 } from 'three';

// The map's looks (components/three/holomap.tsx): a slab of smoked black glass with its readouts, and on it the land in
// wireframe, the road and the markers, all in the zone's one phosphor. Seen through the pixel look, so nothing fine.

/** What they all share: the time, and how open the map is. */
export const holoShared = { uTime: { value: 0 }, uOpen: { value: 0 }, uThreat: { value: 0 } };

/** The alarm's red (the marker past the core, the red line growing toward the core, the interference creeping in). */
export const ALERT = '#ff2238';

const NOISE = /* glsl */ `
  float hash(float n) { return fract(sin(n) * 43758.5453); }
  float hash2(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }`;

/**
 * The slab: near-black (it has to hold over a blown-out sunset, as light added over one can't), cut to an uneven shape
 * with a notch over the projector. It powers on like a tube, from a white line; tears now and then, more when pointed at.
 */
export function panelMaterial(aspect: number) {
  return new ShaderMaterial({
    uniforms: {
      ...holoShared,
      uMap: { value: null as Texture | null },
      uAccent: { value: new Color() },
      uHover: { value: 0 },
      uAspect: { value: aspect },
      uAlert: { value: new Color(ALERT) },
      // (The way on's chip, in the panel's own 0 to 1: where it is, its colour, and whether it's pointed at.)
      uChip: { value: new Vector4(0.389, 0.085, 0.694, 0.208) },
      uChipInk: { value: new Color() },
      uChipHover: { value: 0 },
    },
    vertexShader: /* glsl */ `
      varying vec2 vUv;
      void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
    fragmentShader: /* glsl */ `
      uniform sampler2D uMap;
      uniform vec3 uAccent, uAlert, uChipInk;
      uniform vec4 uChip;
      uniform float uTime, uOpen, uHover, uAspect, uThreat, uChipHover;
      varying vec2 vUv;
      ${NOISE}
      float cut(vec2 p, vec2 h, vec2 corner, float size) {
        return (dot(p, corner) - (dot(h, abs(corner)) - size)) * 0.7071;
      }
      void main() {
        // The tears: now and then a few bands of it slide sideways.
        float slot = floor(uTime * 7.0);
        float tearing = step(0.9 - 0.4 * uHover, hash(slot));
        float band = floor(vUv.y * 14.0);
        float tear = tearing * step(0.62, hash(band + slot)) * (hash(band * 3.1 + slot) - 0.5) * 0.07;
        // What's ahead, creeping in from the far corner (top right) as the places go by: its bands tear sideways, red blocks
        // flicker, the edge goes red. A slow beat, not a buzz.
        float diag = vUv.x * 0.75 + vUv.y * 0.55;
        float far = clamp((diag - (1.28 - 0.62 * uThreat)) / 0.22, 0.0, 1.0) * step(0.001, uThreat);
        float slow = floor(uTime * 5.0);
        float farBand = floor(vUv.y * 24.0);
        float farTear = step(0.6, hash(farBand + slow * 1.3)) * (hash(farBand * 3.7 + slow) - 0.5) * 0.06 * far;
        vec2 uv = vUv + vec2(tear + farTear, 0.0);
        float split = 0.003 + 0.007 * uHover + 0.02 * tearing;

        // Its outline: the corners cut unevenly, a notch over the projector.
        vec2 p = (vUv - 0.5) * vec2(uAspect, 1.0);
        vec2 h = vec2(uAspect, 1.0) * 0.5;
        float d = max(abs(p.x) - h.x, abs(p.y) - h.y);
        d = max(d, cut(p, h, vec2(1.0, 1.0), 0.17));
        d = max(d, cut(p, h, vec2(-1.0, -1.0), 0.17));
        d = max(d, cut(p, h, vec2(-1.0, 1.0), 0.05));
        d = max(d, cut(p, h, vec2(1.0, -1.0), 0.05));
        d = max(d, -max(abs(p.x) - 0.1, abs(p.y + h.y) - 0.035));
        if (d > 0.0) discard;
        float rim = 1.0 - smoothstep(0.0, 0.016, -d);
        vec3 rimInk = mix(uAccent, uAlert, clamp(far * 1.3, 0.0, 1.0) * (0.35 + 0.65 * uThreat));
        // (At the last, the whole frame throbs.)
        rimInk = mix(rimInk, uAlert, smoothstep(0.9, 1.0, uThreat) * (0.35 + 0.35 * sin(uTime * 3.0)));
        float inner = (1.0 - smoothstep(0.0, 0.01, abs(d + 0.03))) * 0.3;

        vec4 c = texture2D(uMap, uv);
        vec3 ink = vec3(texture2D(uMap, uv + vec2(split, 0.0)).r, c.g, texture2D(uMap, uv - vec2(split, 0.0)).b) * c.a;

        // A column of data rolling up its right edge.
        float data = 0.0;
        if (vUv.x > 0.885 && vUv.x < 0.965 && vUv.y > 0.17 && vUv.y < 0.72) {
          float row = floor(vUv.y * 40.0 - uTime * 3.0);
          float len = 0.25 + 0.75 * hash(row);
          data = step((vUv.x - 0.885) / 0.08, len) * step(0.3, fract(vUv.y * 40.0 - uTime * 3.0)) * step(0.25, hash(row * 1.7));
        }

        float scan = 0.82 + 0.18 * sin(vUv.y * 170.0 - uTime * 10.0);
        float flicker = 0.93 + 0.07 * hash(floor(uTime * 24.0));
        vec3 glass = vec3(0.004, 0.006, 0.007) + uAccent * 0.012 * (1.0 - vUv.y);
        // The way on's chip: breathing at rest (there's no hover on a touch screen), with a glint running along it, filled when pointed at.
        vec2 cp = (vUv - uChip.xy) / (uChip.zw - uChip.xy);
        float inChip = step(0.0, cp.x) * step(cp.x, 1.0) * step(0.0, cp.y) * step(cp.y, 1.0);
        float glint = smoothstep(0.12, 0.0, abs(fract(uTime * 0.5) * 1.5 - 0.25 - cp.x));
        float chip = inChip * (0.22 + 0.07 * sin(uTime * 2.4) + 0.2 * glint + 0.6 * uChipHover);
        // The interference itself: red blocks and thin red lines, only in its corner.
        float blocks = step(0.94 - 0.05 * uThreat, hash2(floor(vec2(vUv.x * 54.0, vUv.y * 40.0)) + slow)) * far;
        float lines = step(0.5, fract(vUv.y * 70.0 - uTime * 1.5)) * far * 0.14 * uThreat;
        vec3 light = ink * 1.5 * scan + rimInk * (rim * 1.8 + inner) + uAccent * data * 0.75 * scan + uChipInk * chip * scan + uAlert * (blocks * 1.1 + lines);
        // Coming on: a white-hot line, cooling as it opens.
        float hot = 1.0 - smoothstep(0.1, 0.6, uOpen);
        vec3 col = glass + (light * flicker) + vec3(1.0) * hot * 3.0;
        gl_FragColor = vec4(col, 0.985);
        #include <colorspace_fragment>
      }`,
    transparent: true,
    blending: NormalBlending,
    depthWrite: false,
    depthTest: false,
    side: DoubleSide,
    toneMapped: false,
    fog: false,
  });
}

/** The land: a wire grid over its height, its contours brighter, a sweep rolling over it. */
export function terrainMaterial() {
  return new ShaderMaterial({
    uniforms: { ...holoShared, uAccent: { value: new Color() }, uAlert: { value: new Color(ALERT) } },
    vertexShader: /* glsl */ `
      varying vec2 vUv;
      varying float vHeight;
      void main() {
        vUv = uv;
        vHeight = position.y;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }`,
    fragmentShader: /* glsl */ `
      uniform vec3 uAccent, uAlert;
      uniform float uTime, uThreat;
      varying vec2 vUv;
      varying float vHeight;
      float hash2(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
      float wire(float v) { return 1.0 - min(abs(fract(v - 0.5) - 0.5) / fwidth(v), 1.0); }
      void main() {
        vec2 cells = vUv * vec2(16.0, 11.0);
        float grid = max(wire(cells.x), wire(cells.y));
        float contour = wire(vHeight * 170.0);
        vec2 e = min(vUv, 1.0 - vUv);
        float fade = smoothstep(0.0, 0.09, min(e.x, e.y));
        float high = smoothstep(-0.02, 0.022, vHeight);
        float sweep = smoothstep(0.86, 1.0, fract(vUv.y + uTime * 0.16));
        vec3 col = uAccent * (grid * (0.14 + 0.3 * high) + contour * (0.32 + 0.75 * high) + sweep * grid * 0.9);
        // The far corner, where the way ends, going red: a wash that spreads over the land as the places go by, its grid
        // tearing, flecks of static.
        float d = length((vUv - vec2(0.97, 0.95)) * vec2(1.0, 1.25));
        float wash = (1.0 - smoothstep(0.1 * uThreat, 0.14 + 0.7 * uThreat, d)) * step(0.001, uThreat);
        float slow = floor(uTime * 5.0);
        float flecks = step(0.975, hash2(floor(vUv * vec2(70.0, 50.0)) + slow)) * wash;
        vec3 red = uAlert * (grid * 0.5 + contour * 0.85 + sweep * grid * 0.6) + uAlert * flecks * 1.6;
        col = mix(col, red, wash * (0.35 + 0.65 * uThreat));
        gl_FragColor = vec4(col * fade, 1.0);
        #include <colorspace_fragment>
      }`,
    transparent: true,
    blending: AdditiveBlending,
    depthWrite: false,
    depthTest: false,
    side: DoubleSide,
    toneMapped: false,
    fog: false,
  });
}

/** The road: solid up to where you are, running dashes on to the next place, nothing past it (it's unknown). */
export function roadMaterial() {
  return new ShaderMaterial({
    uniforms: { ...holoShared, uAccent: { value: new Color() }, uHere: { value: 0 }, uNext: { value: 0 } },
    vertexShader: /* glsl */ `
      varying float vAlong;
      void main() { vAlong = uv.x; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
    fragmentShader: /* glsl */ `
      uniform vec3 uAccent;
      uniform float uTime, uHere, uNext;
      varying float vAlong;
      void main() {
        // (The whole course, so where you are on it reads: past the next place, faint beads.)
        if (vAlong > uNext) {
          if (step(0.5, fract(vAlong * 60.0)) < 0.5) discard;
          gl_FragColor = vec4(uAccent * 0.4, 1.0);
          #include <colorspace_fragment>
          return;
        }
        float on = vAlong <= uHere ? 1.0 : step(0.5, fract(vAlong * 34.0 - uTime * 1.6));
        if (on < 0.5) discard;
        float gone = vAlong <= uHere ? 1.0 : 1.0 - 0.5 * (vAlong - uHere) / max(uNext - uHere, 0.001);
        gl_FragColor = vec4(mix(uAccent, vec3(1.0), 0.25) * 1.7 * gone, 1.0);
        #include <colorspace_fragment>
      }`,
    transparent: true,
    blending: AdditiveBlending,
    depthWrite: false,
    depthTest: false,
    side: DoubleSide,
    toneMapped: false,
    fog: false,
  });
}

/**
 * The road past the core, to the sealed place: a red line, growing from its far end back toward the core as the places go by
 * (its length is how near it's got: uThreat), running beads while it's short and all there, throbbing, at the last.
 * (u along it, 0 at the core, 1 at the far end.)
 */
export function bossRoadMaterial() {
  return new ShaderMaterial({
    uniforms: { ...holoShared, uAlert: { value: new Color(ALERT) } },
    vertexShader: /* glsl */ `
      varying float vAlong;
      void main() { vAlong = uv.x; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
    fragmentShader: /* glsl */ `
      uniform vec3 uAlert;
      uniform float uTime, uThreat;
      varying float vAlong;
      float hash(float n) { return fract(sin(n) * 43758.5453); }
      void main() {
        float grown = 0.14 + 0.86 * uThreat * uThreat;
        if (vAlong < 1.0 - grown) discard;
        // (Its head, where it's grown to, flickers.)
        float head = 1.0 - smoothstep(0.0, 0.06, vAlong - (1.0 - grown));
        float full = smoothstep(0.95, 1.0, uThreat);
        float beads = mix(step(0.5, fract(vAlong * 30.0 + uTime * 1.8)), 1.0, full);
        float throb = mix(1.0, 0.65 + 0.35 * sin(uTime * 3.0), full);
        float cut = step(0.18, hash(floor(uTime * 9.0) + floor(vAlong * 12.0))) ;
        if (beads * mix(cut, 1.0, 1.0 - head) < 0.5) discard;
        gl_FragColor = vec4(uAlert * 1.8 * throb, 1.0);
        #include <colorspace_fragment>
      }`,
    transparent: true,
    blending: AdditiveBlending,
    depthWrite: false,
    depthTest: false,
    side: DoubleSide,
    toneMapped: false,
    fog: false,
  });
}

function labelTexture(text: string) {
  const canvas = document.createElement('canvas');
  canvas.width = 256;
  canvas.height = 64;
  const g = canvas.getContext('2d') as CanvasRenderingContext2D;
  g.font = 'bold 40px ui-monospace, Menlo, monospace';
  g.textAlign = 'center';
  g.textBaseline = 'middle';
  g.fillStyle = '#fff';
  g.fillText(text, 128, 34);
  return new CanvasTexture(canvas);
}

/** The sealed place's label: its number, half there, the rest struck out. */
function redactedLabel() {
  const canvas = document.createElement('canvas');
  canvas.width = 256;
  canvas.height = 64;
  const g = canvas.getContext('2d') as CanvasRenderingContext2D;
  g.font = 'bold 40px ui-monospace, Menlo, monospace';
  g.textAlign = 'left';
  g.textBaseline = 'middle';
  g.fillStyle = '#fff';
  g.fillText('06//', 40, 34);
  g.fillRect(150, 18, 66, 32);
  return new CanvasTexture(canvas);
}

/** The place ahead's number, for its marker (once for each). */
export function numberTexture(n: number) {
  return labelTexture(String(n).padStart(2, '0'));
}

/** What a marker is: a place passed, where you are, the next place (its number, locking on when pointed at), the sealed place past the core. */
export const MARKER = { passed: 0, here: 1, ahead: 2, sealed: 3 } as const;

/** A marker, always facing the eye: `size` is its half width and height, in the camera's units. */
export function markerMaterial(kind: number, size: [number, number]) {
  return new ShaderMaterial({
    uniforms: {
      uTime: holoShared.uTime,
      uAccent: { value: new Color() },
      uAlert: { value: new Color('#ff2238') },
      uHover: { value: 0 },
      uKind: { value: kind },
      uSize: { value: new Vector2(...size) },
      uThreat: holoShared.uThreat,
      uNoSignal: { value: kind === MARKER.sealed ? redactedLabel() : kind === MARKER.ahead ? numberTexture(2) : null },
      uLocked: { value: kind >= MARKER.ahead ? labelTexture('LOCKED') : null },
    },
    vertexShader: /* glsl */ `
      uniform vec2 uSize;
      varying vec2 vP;
      void main() {
        vP = position.xy;
        vec4 c = modelViewMatrix * vec4(0.0, 0.0, 0.0, 1.0);
        c.xy += position.xy * uSize;
        gl_Position = projectionMatrix * c;
      }`,
    fragmentShader: /* glsl */ `
      uniform vec3 uAccent, uAlert;
      uniform vec2 uSize;
      uniform float uTime, uHover, uKind, uThreat;
      uniform sampler2D uNoSignal, uLocked;
      varying vec2 vP;
      ${NOISE}
      // The corners of a square turned by a, as brackets.
      float brackets(vec2 p, float a, float r, float w, float len) {
        float c = cos(a), s = sin(a);
        vec2 q = abs(mat2(c, -s, s, c) * p);
        float edge = max(q.x, q.y);
        float ring = step(r - w, edge) * step(edge, r);
        return ring * step(r - len, min(q.x, q.y));
      }
      void main() {
        vec3 col = vec3(0.0);
        float a = 0.0;
        float k = abs(vP.x) + abs(vP.y);
        if (uKind < 0.5) {
          // A place passed: a diamond (bracketed, and brighter, pointed at).
          float d = step(k, 0.42) * (0.55 + 0.45 * step(0.26, k));
          float lock = brackets(vP, uTime * 1.2, 1.0, 0.16, 0.45) * uHover;
          col = uAccent * (d * (1.4 + 2.0 * uHover) + lock * 2.6);
          a = max(d, lock);
        } else if (uKind < 1.5) {
          // Where you are: a reticle, its brackets slowly turning about a hot diamond, a pulse going out.
          float d = step(k, 0.2);
          float b = brackets(vP, uTime * 0.5, 0.9, 0.2, 0.5);
          float cross = step(min(abs(vP.x), abs(vP.y)), 0.035) * step(0.3, max(abs(vP.x), abs(vP.y))) * step(max(abs(vP.x), abs(vP.y)), 0.56);
          float t = fract(uTime * 0.7);
          float pulse = step(abs(length(vP) - t), 0.05) * (1.0 - t);
          col = uAccent * (b * 2.2 + cross * 1.4 + pulse * 1.0) + mix(uAccent, vec3(1.0), 0.6) * d * 3.0;
          // (On a dark disc, to read over the land.)
          a = max(max(d, b), max(max(cross, pulse), step(length(vP), 0.72) * 0.8));
        } else if (uKind < 2.5) {
          // The next place: its number in brackets in its own colour, breathing (it reads as the way on without a hover);
          // pointed at, it locks: the brackets close in and fill.
          vec2 q = abs(vP);
          float breathe = 1.0 - 0.05 * sin(uTime * 3.0) * (1.0 - uHover) - 0.08 * uHover;
          vec2 qb = q / breathe;
          float edge = step(0.84, max(qb.x, qb.y)) * step(max(qb.x, qb.y), 1.0);
          float corners = edge * step(0.5, min(qb.x, qb.y));
          vec2 luv = vec2(vP.x * 0.5 + 0.5, vP.y * 1.15 + 0.5);
          float inside = step(abs(vP.y), 0.42);
          float label = inside * mix(texture2D(uNoSignal, luv).a, texture2D(uLocked, luv).a, step(0.5, uHover));
          float fill = (0.06 + 0.5 * uHover) * (1.0 - label);
          col = vec3(0.005) + uAccent * (corners * 2.4 + fill * 1.2) + mix(uAccent, vec3(1.0), 0.55) * label * 3.0 * (1.0 - 0.0 * uHover);
          a = 0.92;
        } else {
          // The sealed place, past the core: static in the alarm's red that gets louder with each map; its label (half there)
          // only when it's near enough to matter; pointed at (only at the core, where it's all there is), it locks.
          vec2 cell = floor((vP + 1.0) * vec2(uSize.x / uSize.y, 1.0) * 7.0);
          float n = hash2(cell + floor(uTime * (6.0 + 8.0 * uThreat)));
          float rain = step(0.86, fract(cell.y * 0.13 + uTime * (0.5 + hash(cell.x) * 1.4) + hash(cell.x * 3.7)));
          vec3 ink = uAlert;
          vec2 q = abs(vP);
          float frame = step(0.88, max(q.x, q.y));
          vec2 luv = vec2(vP.x * 0.5 + 0.5, vP.y * 1.15 + 0.5);
          float inside = step(abs(vP.y), 0.42) * step(0.55, uThreat);
          float label = inside * mix(texture2D(uNoSignal, luv).a, texture2D(uLocked, luv).a, step(0.5, uHover));
          float loud = 0.25 + 0.75 * uThreat;
          col = vec3(0.005) + ink * ((n * 0.32 + rain * 0.6) * loud * (1.0 - inside * 0.85) * (1.0 - 0.6 * uHover) + frame * (0.8 + 1.4 * uThreat)) + mix(ink, vec3(1.0), 0.5) * label * 3.0;
          a = 0.92;
        }
        if (a <= 0.0) discard;
        gl_FragColor = vec4(col, a);
        #include <colorspace_fragment>
      }`,
    transparent: true,
    blending: NormalBlending,
    depthWrite: false,
    depthTest: false,
    side: DoubleSide,
    toneMapped: false,
    fog: false,
  });
}
