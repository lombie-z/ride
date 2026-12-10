import { ClampToEdgeWrapping, DataTexture, LinearFilter, RedFormat, UnsignedByteType, Vector4 } from 'three';

/**
 * How far in from the edge of a mirror's footprint its reflection is let in (0 at the edge, 1 at `feather` metres in),
 * rasterised once at build: a small texture the mirror's shader reads by position (wet-road.tsx). It's for the plaza,
 * where the floor to cover isn't a strip but a shape, with the road running into it: the road's own quads go in with the
 * floor's triangles, so where they meet there's no edge, only the footprint's outline.
 */
export type CoverMask = { texture: DataTexture; box: Vector4; min: [number, number]; max: [number, number] };

const FAR = 1e12;

/** Squared distance to the nearest 0 (Felzenszwalb & Huttenlocher), along one line. */
function line(f: Float32Array, n: number, d: Float32Array, v: Int32Array, z: Float32Array) {
  let k = 0;
  v[0] = 0;
  z[0] = -FAR;
  z[1] = FAR;
  for (let q = 1; q < n; q++) {
    let s = (f[q] + q * q - (f[v[k]] + v[k] * v[k])) / (2 * q - 2 * v[k]);
    while (s <= z[k]) {
      k--;
      s = (f[q] + q * q - (f[v[k]] + v[k] * v[k])) / (2 * q - 2 * v[k]);
    }
    k++;
    v[k] = q;
    z[k] = s;
    z[k + 1] = FAR;
  }
  k = 0;
  for (let q = 0; q < n; q++) {
    while (z[k + 1] < q) k++;
    d[q] = (q - v[k]) * (q - v[k]) + f[v[k]];
  }
}

/**
 * `tris`: flat x, y pairs, three to a triangle, in the mirror's plane; `within`: the box to cover (the floor's own bounds).
 * Whatever's covered where the box ends is taken to go on (a road leaving it isn't feathered at its edge).
 */
export function coverMask(tris: number[], within: { min: [number, number]; max: [number, number] }, feather: number, texel = 0.25): CoverMask {
  const pad = 2;
  const min: [number, number] = [within.min[0] - pad, within.min[1] - pad];
  const max: [number, number] = [within.max[0] + pad, within.max[1] + pad];
  const size = Math.max(max[0] - min[0], max[1] - min[1]);
  const t = Math.max(texel, size / 1024);
  const w = Math.ceil((max[0] - min[0]) / t);
  const h = Math.ceil((max[1] - min[1]) / t);
  const cover = new Uint8Array(w * h);
  for (let i = 0; i < tris.length; i += 6) {
    const ax = (tris[i] - min[0]) / t;
    const ay = (tris[i + 1] - min[1]) / t;
    const bx = (tris[i + 2] - min[0]) / t;
    const by = (tris[i + 3] - min[1]) / t;
    const cx = (tris[i + 4] - min[0]) / t;
    const cy = (tris[i + 5] - min[1]) / t;
    const x0 = Math.max(0, Math.floor(Math.min(ax, bx, cx)));
    const x1 = Math.min(w - 1, Math.ceil(Math.max(ax, bx, cx)));
    const y0 = Math.max(0, Math.floor(Math.min(ay, by, cy)));
    const y1 = Math.min(h - 1, Math.ceil(Math.max(ay, by, cy)));
    const area = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax);
    if (Math.abs(area) < 1e-9) continue;
    for (let y = y0; y <= y1; y++) {
      for (let x = x0; x <= x1; x++) {
        const px = x + 0.5;
        const py = y + 0.5;
        // (Barycentric, either winding: inside if all three have the area's sign.)
        const w0 = ((bx - px) * (cy - py) - (by - py) * (cx - px)) / area;
        const w1 = ((cx - px) * (ay - py) - (cy - py) * (ax - px)) / area;
        const w2 = 1 - w0 - w1;
        if (w0 >= -1e-6 && w1 >= -1e-6 && w2 >= -1e-6) cover[y * w + x] = 1;
      }
    }
  }
  // (Padded by the feather with the edge's own texels repeated: what's covered at the box's edge carries on past it.)
  const p = Math.ceil(feather / t) + 2;
  const W = w + 2 * p;
  const H = h + 2 * p;
  const grid = new Float32Array(W * H);
  for (let y = 0; y < H; y++) {
    const sy = Math.min(h - 1, Math.max(0, y - p));
    for (let x = 0; x < W; x++) grid[y * W + x] = cover[sy * w + Math.min(w - 1, Math.max(0, x - p))] ? FAR : 0;
  }
  const n = Math.max(W, H);
  const f = new Float32Array(n);
  const d = new Float32Array(n);
  const v = new Int32Array(n);
  const z = new Float32Array(n + 1);
  for (let x = 0; x < W; x++) {
    for (let y = 0; y < H; y++) f[y] = grid[y * W + x];
    line(f, H, d, v, z);
    for (let y = 0; y < H; y++) grid[y * W + x] = d[y];
  }
  for (let y = 0; y < H; y++) {
    for (let x = 0; x < W; x++) f[x] = grid[y * W + x];
    line(f, W, d, v, z);
    for (let x = 0; x < W; x++) grid[y * W + x] = d[x];
  }
  const data = new Uint8Array(w * h);
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      if (!cover[y * w + x]) continue;
      const metres = Math.max(0, Math.sqrt(grid[(y + p) * W + x + p]) - 0.5) * t;
      data[y * w + x] = Math.round(255 * Math.min(1, metres / feather));
    }
  }
  const texture = new DataTexture(data, w, h, RedFormat, UnsignedByteType);
  texture.minFilter = LinearFilter;
  texture.magFilter = LinearFilter;
  texture.wrapS = ClampToEdgeWrapping;
  texture.wrapT = ClampToEdgeWrapping;
  texture.needsUpdate = true;
  return { texture, box: new Vector4(min[0], min[1], 1 / (w * t), 1 / (h * t)), min, max: [min[0] + w * t, min[1] + h * t] };
}
