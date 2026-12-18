const fs = require('fs');
const [,, iconsPath, jsPath] = process.argv;
const I = JSON.parse(fs.readFileSync(iconsPath, 'utf8'));
function rdp(P, eps) {                       // closed loop: simplify, keeping points off a straight run
  const keep = new Array(P.length).fill(false);
  const rec = (a, b) => {
    let dmax = 0, k = -1;
    const [ax, ay] = P[a], [bx, by] = P[b], L = Math.hypot(bx - ax, by - ay) || 1e-9;
    for (let i = a + 1; i < b; i++) {
      const d = Math.abs((bx - ax) * (ay - P[i][1]) - (ax - P[i][0]) * (by - ay)) / L;
      if (d > dmax) { dmax = d; k = i; }
    }
    if (dmax > eps) { keep[k] = true; rec(a, k); rec(k, b); }
  };
  const m = P.length >> 1; keep[0] = keep[m] = true; rec(0, m);
  const Q = P.concat([P[0]]); keep.push(true);
  const rec2 = (a, b) => {
    let dmax = 0, k = -1;
    const [ax, ay] = Q[a], [bx, by] = Q[b], L = Math.hypot(bx - ax, by - ay) || 1e-9;
    for (let i = a + 1; i < b; i++) {
      const d = Math.abs((bx - ax) * (ay - Q[i][1]) - (ax - Q[i][0]) * (by - ay)) / L;
      if (d > dmax) { dmax = d; k = i; }
    }
    if (dmax > eps) { keep[k] = true; rec2(a, k); rec2(k, b); }
  };
  rec2(m, P.length);
  return P.filter((_, i) => keep[i]);
}
const lines = [];
for (const [t, loops] of Object.entries(I)) {
  const d = loops.map(L => {
    const P = rdp(L.map(([x, y]) => [12 + x * 11, 12 - y * 11]), 0.06);
    return 'M' + P.map(([x, y]) => `${+x.toFixed(2)} ${+y.toFixed(2)}`).join('L') + 'z';
  }).join('');
  lines.push(`  ${(t + ':').padEnd(11)}'<path fill-rule="evenodd" d="${d}"/>',`);
}
const block = `// the card's icons: the badges' own inlay outlines (generated from build_octagon_badges.py)\nconst ACH_ICON = {\n${lines.join('\n')}\n};\n`;
let js = fs.readFileSync(jsPath, 'utf8');
const a = js.indexOf("// the card's icons:"), b = js.indexOf("const HOW_TO = ");
if (a < 0 || b < 0) throw new Error('markers not found');
js = js.slice(0, a) + block + js.slice(b);
fs.writeFileSync(jsPath, js);
console.log('icon block bytes', block.length);
