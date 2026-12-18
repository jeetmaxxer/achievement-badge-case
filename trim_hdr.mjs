// Re-encode a Radiance .hdr with the low k bits of each mantissa rounded off.
// usage: node trim_hdr.mjs in.hdr out.hdr k [flat]   (k = mantissa bits to round off; web/studio.hdr uses 3)
import fs from 'node:fs';
import zlib from 'node:zlib';
const [, , inp, out, kStr, mode] = process.argv;
const k = +kStr, flat = mode === 'flat';
const buf = fs.readFileSync(inp);
let p = 0, header = '';
for (;;) { const e = buf.indexOf(10, p); const line = buf.toString('latin1', p, e); header += line + '\n'; p = e + 1; if (/^[-+][XY] /.test(line)) break; }
const [, H, W] = header.match(/-Y (\d+) \+X (\d+)/).map(Number);
const px = new Uint8Array(W * H * 4);
for (let y = 0; y < H; y++) {
  if (buf[p] === 2 && buf[p + 1] === 2 && ((buf[p + 2] << 8) | buf[p + 3]) === W) {
    p += 4;
    for (let c = 0; c < 4; c++) {
      let x = 0;
      while (x < W) {
        let n = buf[p++];
        if (n > 128) { n -= 128; const v = buf[p++]; while (n--) px[(y * W + x++) * 4 + c] = v; }
        else while (n--) px[(y * W + x++) * 4 + c] = buf[p++];
      }
    }
  } else { buf.copy(Buffer.from(px.buffer), y * W * 4, p, p + W * 4); p += W * 4; }
}
// quantize: decode to float, round mantissas to multiples of 2^k, re-pack
const q = 1 << k, f = new Float32Array(3);
let maxErr = 0;
for (let i = 0; i < W * H; i++) {
  const o = i * 4, e = px[o + 3];
  if (!e || !k) continue;
  let m = [px[o], px[o + 1], px[o + 2]].map(v => Math.min(255, Math.round(v / q) * q));
  let E = e;
  if (Math.max(...m) < 128 && Math.max(px[o], px[o + 1], px[o + 2]) >= 128) { /* rounded down below normal: fine, still valid */ }
  for (let c = 0; c < 3; c++) { const a = px[o + c], b = m[c]; const ref = Math.max(px[o], px[o + 1], px[o + 2]) || 1; maxErr = Math.max(maxErr, Math.abs(a - b) / ref); px[o + c] = b; }
  px[o + 3] = E;
}
const parts = [Buffer.from(header, 'latin1')];
for (let y = 0; y < H; y++) {
  if (flat) { parts.push(Buffer.from(px.buffer, y * W * 4, W * 4)); continue; }
  parts.push(Buffer.from([2, 2, W >> 8, W & 255]));
  for (let c = 0; c < 4; c++) {
    const row = new Uint8Array(W); for (let x = 0; x < W; x++) row[x] = px[(y * W + x) * 4 + c];
    const enc = []; let x = 0;
    while (x < W) {
      let r = 1; while (x + r < W && r < 127 && row[x + r] === row[x]) r++;
      if (r >= 4) { enc.push(128 + r, row[x]); x += r; continue; }
      let s = x, n = 0;
      while (x < W && n < 128) { let rr = 1; while (x + rr < W && rr < 4 && row[x + rr] === row[x]) rr++; if (rr >= 4) break; x++; n++; }
      enc.push(n, ...row.subarray(s, s + n));
    }
    parts.push(Buffer.from(enc));
  }
}
const outBuf = Buffer.concat(parts);
fs.writeFileSync(out, outBuf);
const gz = zlib.gzipSync(outBuf, { level: 9 }).length, br = zlib.brotliCompressSync(outBuf).length;
console.log(JSON.stringify({ k, flat, W, H, raw: outBuf.length, gz, br, maxRelErr: +maxErr.toFixed(4) }));
