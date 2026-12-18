// Splits the case model in two, so the closed case can show before everything has downloaded:
//   shell:  what the closed case shows (the leather case, its stitching, hinges and clasp);
//   inside: what only shows once it opens (the cushion and its quilting, the lid's satin lining, the badges).
// The inside file keeps the inside parts' parents as empty nodes (Lid_Pivot for the lining), so the viewer can
// set each part into the same-named node of the shell.  Materials the shell already has (the velvet, the thread)
// lose their textures in the inside file: the viewer gives those parts the shell's material, so they're not sent twice.
// All three files (the whole model too, for pages that load it in one piece) leave out the scene's extras: Blender
// writes BlendKit's "assets used" record there, 1.4 MB of text (94 KB compressed) that the viewer never reads.
//   node split_case.mjs <in.glb> <whole.glb> <shell.glb> <inside.glb>
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { prune } from '@gltf-transform/functions';

const [src, wholeOut, shellOut, insideOut] = process.argv.slice(2);
const INSIDE = /^(Case_Cushion|Case_Stitch_Cushion|Case_Lining|Case_Badge_.+)$/;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS);
const PRUNE = prune({keepAttributes: true});          // a part's UVs stay, even where its own material has no texture
const read = async () => {
  const doc = await io.read(src);
  for (const s of doc.getRoot().listScenes()) s.setExtras({});
  return doc;
};
const allNodes = doc => doc.getRoot().listNodes();
const holdsInside = n => INSIDE.test(n.getName()) || n.listChildren().some(holdsInside);

const whole = await read();
await io.write(wholeOut, whole);

// shell: the inside parts go, with everything under them
const shell = await read();
for (const n of allNodes(shell)) {
  if (!INSIDE.test(n.getName()) || n.isDisposed()) continue;
  const all = []; n.traverse(c => all.push(c));
  for (const c of all.reverse()) c.dispose();       // children first, so none is left over loose
}
await shell.transform(PRUNE);

// inside: only the inside parts, and the (empty) nodes they hang from
const inside = await read();
const under = new Set();
for (const n of allNodes(inside)) if (INSIDE.test(n.getName())) n.traverse(c => under.add(c));
for (const n of allNodes(inside)) {
  if (n.isDisposed() || under.has(n)) continue;
  if (holdsInside(n)) n.setMesh(null);              // a parent of an inside part: kept, as a bare transform
  else n.dispose();
}
const shellMats = new Set(shell.getRoot().listMaterials().map(m => m.getName()));
for (const m of inside.getRoot().listMaterials()) {
  if (!shellMats.has(m.getName())) continue;
  m.setBaseColorTexture(null).setNormalTexture(null).setMetallicRoughnessTexture(null).setOcclusionTexture(null).setEmissiveTexture(null);
}
await inside.transform(PRUNE);

await io.write(shellOut, shell);
await io.write(insideOut, inside);
const names = doc => doc.getRoot().listScenes()[0].listChildren().map(n => n.getName() + (n.listChildren().length ? `{${n.listChildren().length}}` : ''));
console.log('shell: ', names(shell).join(' '));
console.log('inside:', names(inside).join(' '));
console.log('shared materials (shell copy used):', [...shellMats].filter(n => inside.getRoot().listMaterials().some(m => m.getName() === n)).join(', '));
