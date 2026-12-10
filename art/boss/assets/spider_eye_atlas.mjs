// The spider's eyes: the hive's own (components/rhythm-looks/flesh.ts, its real stare() and over(), not a copy), run in plain node and laid out in a sheet of 16 poses.
// Writes art/out/assets/spider_eye_atlas.png and .json, art/renders/assets/spider_eye_atlas.png (the same, on grey, twice the size).
// node art/boss/assets/spider_eye_atlas.mjs [cell]    (spider_eye_atlas.py calls this.) Node 22.13+: uses its own type stripping.
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { stripTypeScriptTypes } from 'node:module';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { deflateSync } from 'node:zlib';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..', '..', '..');
const CELL = Number(process.argv[2] ?? 128);
const GRID = 4;
// The eye's half-width in the cell, in the sheet's pixels. It's corners tear on past this, so there's room round it. (Flesh's WIDE: an eye's half-width is 1.62 of its r.)
const SIZE = Math.round(CELL * 0.345);
const WIDE = 1.62;

// A tiny stand-in for the canvas the looks draw to: Layer only needs createImageData, putImageData and to be drawn on to another.
function fakeCanvas() {
  return {
    width: 0,
    height: 0,
    getContext() {
      const c = this;
      return {
        createImageData: (w, h) => ({ data: new Uint8ClampedArray(w * h * 4), width: w, height: h }),
        putImageData(img) {
          c.pixels = img.data;
        },
      };
    },
  };
}
globalThis.document = { createElement: fakeCanvas };

// flesh.ts and shared.ts, types stripped, into a temporary folder so they can import each other.
const tmp = mkdtempSync(join(tmpdir(), 'spider-eye-'));
const read = (f) => stripTypeScriptTypes(readFileSync(join(ROOT, 'components', 'rhythm-looks', f), 'utf8'));
writeFileSync(join(tmp, 'shared.mjs'), read('shared.ts'));
writeFileSync(join(tmp, 'flesh.mjs'), read('flesh.ts').replace("from './shared'", "from './shared.mjs'"));
const { flesh } = await import(pathToFileURL(join(tmp, 'flesh.mjs')).href);
rmSync(tmp, { recursive: true, force: true });

const W = CELL;
const H = CELL;
const X = CELL / 2;
const Y = CELL / 2;
const r = SIZE / WIDE;
const u = r / 19;
// (A frame for the look: no run on, only what's asked of it.)
const frame = (extra) => ({
  w: W,
  h: H,
  unit: 1,
  r,
  u,
  dt: 0,
  now: 3.2,
  beat: 0.35,
  active: false,
  teaching: false,
  slow: 1,
  burn: 0,
  landed: 0,
  gloom: 0,
  fade: 1,
  run: 0,
  points: [],
  closed: false,
  drawn: [],
  circles: [],
  bursts: [],
  pointer: null,
  label() {},
  ...extra,
});
// A canvas for one draw: Layer writes its pixels here as it flushes.
function capture(draw) {
  const out = new Uint8ClampedArray(W * H * 4);
  const g = {
    drawImage(c) {
      // (Over what's there: a look can flush more than once.)
      for (let i = 0; i < out.length; i += 4) {
        if (c.pixels[i + 3]) {
          out[i] = c.pixels[i];
          out[i + 1] = c.pixels[i + 1];
          out[i + 2] = c.pixels[i + 2];
          out[i + 3] = 255;
        }
      }
    },
  };
  draw(g);
  return out;
}
const stare = (open, lx, ly, seed) => capture((g) => flesh.stare(g, frame(), [{ x: X, y: Y, size: SIZE, tilt: 0, open, lookX: X + lx, lookY: Y + ly, seed }]));
const burst = (kind, age, number = 666) =>
  capture((g) => {
    flesh.over(g, frame({ bursts: [{ x: 0.5, y: 0.5, age, kind, number }], now: 3.2 + age }));
    // (What was flung goes with this draw: dropped, so the next pose starts clean.)
    flesh.over(g, frame({ dt: 99, now: 3.2 + age }));
  });

const D = 100; // (Far off: it only sets the way it looks.)
const diag = D * Math.SQRT1_2;
// Named as the site asks for them. look_* turn the iris in the eye's own axes; seeds differ so the eyes aren't clones.
const POSES = [
  ['stare', () => stare(1, 0, 0, 0.13)],
  ['look_e', () => stare(1, D, 0, 0.27)],
  ['look_ne', () => stare(1, diag, -diag, 0.41)],
  ['look_n', () => stare(1, 0, -D, 0.59)],
  ['look_nw', () => stare(1, -diag, -diag, 0.71)],
  ['look_w', () => stare(1, -D, 0, 0.83)],
  ['look_sw', () => stare(1, -diag, diag, 0.97)],
  ['look_s', () => stare(1, 0, D, 0.05)],
  ['look_se', () => stare(1, diag, diag, 0.33)],
  ['half', () => stare(0.55, 0, 0, 0.47)],
  ['slit', () => stare(0.26, 0, 0, 0.65)],
  ['shut', () => stare(0.07, 0, 0, 0.77)],
  ['miss', () => burst('miss', 0.15)],
  ['burst_flash', () => burst('perfect', 0.04)],
  ['burst', () => burst('perfect', 0.2)],
  ['socket', () => burst('perfect', 0.5)],
];

const sheet = new Uint8ClampedArray(CELL * GRID * CELL * GRID * 4);
POSES.forEach(([, make], i) => {
  const px = make();
  const ox = (i % GRID) * CELL;
  const oy = Math.floor(i / GRID) * CELL;
  for (let y = 0; y < CELL; y++) {
    sheet.set(px.subarray(y * CELL * 4, (y + 1) * CELL * 4), ((y + oy) * CELL * GRID + ox) * 4);
  }
});

// PNG, by hand: no dependencies.
function crcTable() {
  const t = new Uint32Array(256);
  for (let n = 0; n < 256; n++) {
    let c = n;
    for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
    t[n] = c >>> 0;
  }
  return t;
}
const CRC = crcTable();
const crc = (buf) => {
  let c = 0xffffffff;
  for (const b of buf) c = CRC[(c ^ b) & 255] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
};
function png(data, w, h) {
  const chunk = (type, body) => {
    const t = Buffer.concat([Buffer.from(type), body]);
    const len = Buffer.alloc(4);
    len.writeUInt32BE(body.length);
    const sum = Buffer.alloc(4);
    sum.writeUInt32BE(crc(t));
    return Buffer.concat([len, t, sum]);
  };
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(w, 0);
  ihdr.writeUInt32BE(h, 4);
  ihdr[8] = 8;
  ihdr[9] = 6;
  const raw = Buffer.alloc((w * 4 + 1) * h);
  for (let y = 0; y < h; y++) {
    raw[y * (w * 4 + 1)] = 0;
    Buffer.from(data.buffer, data.byteOffset + y * w * 4, w * 4).copy(raw, y * (w * 4 + 1) + 1);
  }
  return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk('IHDR', ihdr), chunk('IDAT', deflateSync(raw, { level: 9 })), chunk('IEND', Buffer.alloc(0))]);
}

const SHEET = CELL * GRID;
const OUT = join(ROOT, 'art', 'out', 'assets');
const STILLS = join(ROOT, 'art', 'renders', 'assets');
mkdirSync(OUT, { recursive: true });
mkdirSync(STILLS, { recursive: true });
writeFileSync(join(OUT, 'spider_eye_atlas.png'), png(sheet, SHEET, SHEET));
writeFileSync(
  join(OUT, 'spider_eye_atlas.json'),
  `${JSON.stringify(
    {
      image: 'spider_eye_atlas.png',
      cell: CELL,
      grid: GRID,
      // Eye's half-width as a share of the cell: a quad for an eye of half-width s metres is s / halfWidth metres across, edge to edge.
      halfWidth: SIZE / CELL,
      poses: POSES.map(([name]) => name),
      source: 'components/rhythm-looks/flesh.ts stare(), over()',
    },
    null,
    1,
  )}\n`,
);
// The still: on the arena's blue, twice the size, hard pixels.
const zoom = 2;
const prev = new Uint8ClampedArray(SHEET * zoom * SHEET * zoom * 4);
for (let y = 0; y < SHEET * zoom; y++) {
  for (let x = 0; x < SHEET * zoom; x++) {
    const i = (Math.floor(y / zoom) * SHEET + Math.floor(x / zoom)) * 4;
    const o = (y * SHEET * zoom + x) * 4;
    const on = sheet[i + 3] > 0;
    prev[o] = on ? sheet[i] : 22;
    prev[o + 1] = on ? sheet[i + 1] : 32;
    prev[o + 2] = on ? sheet[i + 2] : 54;
    prev[o + 3] = 255;
  }
}
writeFileSync(join(STILLS, 'spider_eye_atlas.png'), png(prev, SHEET * zoom, SHEET * zoom));
console.log(`ASSET spider_eye_atlas: ${POSES.length} poses, ${SHEET} px, cell ${CELL}, eye half-width ${SIZE} px`);
