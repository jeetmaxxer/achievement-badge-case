// A clean, synthetic studio for the web viewer's lighting and reflections: soft rectangular
// light panels on a dark gradient, the way jewellery and watches are lit. Polished metal mirrors
// its surroundings, so a photographed room shows up in the badges as doorways, stands and
// ceiling rails; here every reflection is a smooth panel or a smooth gradient.
//
// usage: node make_studio.mjs [out.hdr] [width]      (default web/studio.hdr, 1024 x 512)
// then:  node trim_hdr.mjs web/studio.hdr web/studio.hdr 3
//
// Directions follow three.js equirect maps: azimuth 0 = +X, +90 = +Z (the viewer's camera side),
// -90 = -Z (behind the case), elevation +90 = up.
import fs from 'node:fs';

const out = process.argv[2] || new URL('web/studio.hdr', import.meta.url);
const W = +(process.argv[3] || 1024), H = W / 2, SS = 3;      // SS x SS samples per pixel
const rad = d => d * Math.PI / 180;
const dirOf = (az, el) => [Math.cos(rad(az)) * Math.cos(rad(el)), Math.sin(rad(el)), Math.sin(rad(az)) * Math.cos(rad(el))];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const norm = a => { const l = Math.hypot(...a); return a.map(v => v / l); };
const smooth = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };

// A flat rectangular softbox facing the centre: half-angles w, h (degrees), corner radius r
// (fraction of the shorter side), feather (degrees of soft edge), brightness from bottom to top.
function panel({az, el, w, h, r = 0.25, feather = 1.5, lum, top = lum, color = [1, 1, 1]}) {
  const c = dirOf(az, el);
  const side = cross([0, 1, 0], c);
  const u = Math.hypot(...side) < 1e-6 ? [1, 0, 0] : norm(side);  // panel right (any, for a panel overhead)
  const v = cross(c, u);                                         // panel up
  const hw = Math.tan(rad(w)), hh = Math.tan(rad(h)), rr = r * Math.min(hw, hh), fe = Math.tan(rad(feather));
  return d => {
    const k = dot(d, c);
    if (k <= 0) return null;
    const s = dot(d, u) / k, t = dot(d, v) / k;                  // position on the panel's plane
    const qx = Math.abs(s) - (hw - rr), qy = Math.abs(t) - (hh - rr);
    const sd = Math.hypot(Math.max(qx, 0), Math.max(qy, 0)) + Math.min(Math.max(qx, qy), 0) - rr;
    const a = 1 - smooth(-fe, fe, sd);
    if (a <= 0) return null;
    const g = smooth(-1, 1, t / hh);                             // bottom -> top
    const L = lum + (top - lum) * g;
    return [a, color.map(x => x * L)];
  };
}

const PANELS = [
  // behind the case, high: what the badges lying in the case mirror from the usual camera
  panel({az: -90, el: 34, w: 46, h: 20, lum: 0.1, top: 0.45, feather: 4}),
  // round the camera (it looks down at ~37 deg) - what the face of a badge held up to the viewer
  // mirrors: a dim panel below, a bright one above, and the soft line between them right at the
  // camera's height, so polished faces read as chrome (light above, dark below) instead of flat grey
  panel({az: 90, el: 19, w: 50, h: 19, lum: 0.05, top: 0.28, feather: 4, color: [1, 0.99, 0.97]}),
  panel({az: 90, el: 52, w: 48, h: 11, lum: 0.75, top: 1.2, feather: 5, color: [1, 0.99, 0.97]}),
  // key: a wide bank high above the camera, lights the case and catches the top bevels
  panel({az: 90, el: 70, w: 40, h: 9, lum: 3.6, feather: 1.2, color: [1, 0.98, 0.95]}),
  // two tall strips either side: the lines of light that run along the rims as a badge turns
  panel({az: 18, el: 28, w: 5, h: 32, r: 0.5, lum: 4, feather: 0.8, color: [0.96, 0.98, 1.04]}),
  panel({az: 162, el: 28, w: 5, h: 32, r: 0.5, lum: 4, feather: 0.8, color: [0.96, 0.98, 1.04]}),
  // overhead: a big soft top light for the case top and the cushion's sheen
  panel({az: 0, el: 90, w: 28, h: 28, r: 0.5, lum: 0.6, feather: 6}),
  // a pale table top in front: upright metal (the clasp, the hinges, the lower rims) mirrors the
  // floor, which would otherwise read as black holes
  panel({az: 90, el: -32, w: 60, h: 22, lum: 0.2, top: 0.12, feather: 10, color: [1, 0.98, 1.02]}),
  // low side fills, so the left and right rims never mirror pure black
  panel({az: -20, el: 6, w: 16, h: 10, lum: 0.6, feather: 6}),
  panel({az: -160, el: 6, w: 16, h: 10, lum: 0.6, feather: 6}),
];

function background(d) {                                         // dark studio: floor, walls, ceiling
  const y = d[1];
  const L = y < 0 ? 0.018 + 0.03 * smooth(-0.35, 0, y) : 0.048 + 0.05 * smooth(0, 0.9, y);
  return [L * 0.96, L * 0.96, L * 1.04];
}

const f = new Float32Array(W * H * 3);
for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
  const acc = [0, 0, 0];
  for (let j = 0; j < SS; j++) for (let i = 0; i < SS; i++) {
    const az = ((x + (i + 0.5) / SS) / W - 0.5) * 360, el = (0.5 - (y + (j + 0.5) / SS) / H) * 180;
    const d = dirOf(az, el);
    let col = background(d);
    for (const p of PANELS) {
      const hit = p(d);
      if (hit) { const [a, c] = hit; col = col.map((v, k) => v * (1 - a) + c[k] * a); }
    }
    for (let k = 0; k < 3; k++) acc[k] += col[k];
  }
  for (let k = 0; k < 3; k++) f[(y * W + x) * 3 + k] = acc[k] / (SS * SS);
}

// Radiance RGBE with per-channel run-length rows
const parts = [Buffer.from(`#?RADIANCE\n# kanto-case studio, make_studio.mjs\nFORMAT=32-bit_rle_rgbe\n\n-Y ${H} +X ${W}\n`, 'latin1')];
const row = [0, 1, 2, 3].map(() => new Uint8Array(W));
for (let y = 0; y < H; y++) {
  for (let x = 0; x < W; x++) {
    const i = (y * W + x) * 3, m = Math.max(f[i], f[i + 1], f[i + 2]);
    if (m < 1e-32) { for (const R of row) R[x] = 0; continue; }
    const e = Math.floor(Math.log2(m)) + 1, s = 256 / 2 ** e;
    for (let k = 0; k < 3; k++) row[k][x] = Math.min(255, Math.floor(f[i + k] * s));
    row[3][x] = e + 128;
  }
  parts.push(Buffer.from([2, 2, W >> 8, W & 255]));
  for (const R of row) {
    const enc = []; let x = 0;
    while (x < W) {
      let r = 1; while (x + r < W && r < 127 && R[x + r] === R[x]) r++;
      if (r >= 4) { enc.push(128 + r, R[x]); x += r; continue; }
      const s0 = x; let n = 0;
      while (x < W && n < 128) { let rr = 1; while (x + rr < W && rr < 4 && R[x + rr] === R[x]) rr++; if (rr >= 4) break; x++; n++; }
      enc.push(n, ...R.subarray(s0, s0 + n));
    }
    parts.push(Buffer.from(enc));
  }
}
fs.writeFileSync(out, Buffer.concat(parts));
console.log(JSON.stringify({out: String(out), W, H}));
