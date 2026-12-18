// Builds vercel-site/ for deployment:
// - bundles web/kanto-case.js with three.js r170 and the addons it uses into one minified file (one same-origin
//   request for all the code, instead of ~18 modules from jsdelivr in two rounds);
// - copies the model, in its two files (the closed case, then the inside: see tools/split_case.mjs), and the studio
//   light next to it;
// - names them all by their content (kanto-case.<hash>.js, ...) and points vercel-site/index.html at those names;
// - stores them brotli-compressed at full strength (vercel.json labels them "Content-Encoding: br"). Vercel's own
//   on-the-fly compression is lighter: the three files were 1.19 MB over the wire with it, 1.03 MB like this, and
//   Vercel passes a file that already says how it is encoded through untouched (checked on a preview: one layer,
//   the exact bytes).  Every browser takes brotli over https; vercel-site/ is for Vercel only (a plain local
//   server would hand out the compressed bytes without saying so).
// vercel.json serves hashed files as immutable for a year, so a returning visitor's browser uses its copy without
// asking the server; index.html itself still revalidates, so a new deploy shows at once (it names new files).
import { build } from 'esbuild';
import { createHash } from 'node:crypto';
import { brotliCompressSync, constants as Z } from 'node:zlib';
import { readFileSync, writeFileSync, readdirSync, rmSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('..', import.meta.url)), site = root + 'vercel-site/';
const hashed = (base, ext, bytes) => `${base}.${createHash('sha256').update(bytes).digest('hex').slice(0, 10)}.${ext}`;

const result = await build({
  entryPoints: [root + 'web/kanto-case.js'],
  bundle: true,
  write: false,
  nodePaths: [root + 'tools/node_modules'],      // the source lives in web/, its packages here
  format: 'esm',
  minify: true,
  target: 'es2022',
  legalComments: 'eof',
  logLevel: 'warning',
});
const files = {
  js: ['kanto-case', 'js', result.outputFiles[0].contents],
  shell: ['achievements_case.shell', 'glb', readFileSync(root + 'web/achievements_case.shell.glb')],
  inside: ['achievements_case.inside', 'glb', readFileSync(root + 'web/achievements_case.inside.glb')],
  hdr: ['studio', 'hdr', readFileSync(root + 'web/studio.hdr')],
};
// the last build's files go (hashed or not); the new ones are written under their content names
for (const f of readdirSync(site)) if (/^(kanto-case|achievements_case|studio)\b.*\.(js|glb|hdr)$/.test(f)) rmSync(site + f);
const names = {};
for (const [k, [base, ext, bytes]] of Object.entries(files)) {
  names[k] = hashed(base, ext, bytes);
  const br = brotliCompressSync(bytes, {params: {[Z.BROTLI_PARAM_QUALITY]: 11, [Z.BROTLI_PARAM_SIZE_HINT]: bytes.length}});
  writeFileSync(site + names[k], br);
  console.log(`vercel-site/${names[k]}: ${(bytes.length / 1024).toFixed(0)} KB, ${(br.length / 1024).toFixed(0)} KB brotli`);
}
// index.html: every reference to the files, in the preloads and the element's src / interior / light, gets the new name
let html = readFileSync(site + 'index.html', 'utf8');
html = html.replace(/kanto-case(\.[0-9a-f]{10})?\.js/g, names.js)
           .replace(/achievements_case\.shell(\.[0-9a-f]{10})?\.glb/g, names.shell)
           .replace(/achievements_case\.inside(\.[0-9a-f]{10})?\.glb/g, names.inside)
           .replace(/studio(\.[0-9a-f]{10})?\.hdr/g, names.hdr);
writeFileSync(site + 'index.html', html);
