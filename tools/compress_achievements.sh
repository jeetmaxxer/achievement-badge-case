#!/usr/bin/env bash
# web/achievements_case.glb (Blender export) -> what the viewer loads:
#   web/achievements_case.min.glb     the whole model, in one piece (for pages that give the viewer one file)
#   web/achievements_case.shell.glb   the closed case alone, and
#   web/achievements_case.inside.glb  the cushion, lining and badges: the site loads these two, so the closed
#                                     case shows before the inside has downloaded (see split_case.mjs)
# Textures at 1024 (the velvet roughness is flat, so 256; the leather roughness 512), the leather normal
# as AVIF, and meshopt "high" (filtered normals and morph targets). The leather roughness at 512 and the
# normal at AVIF quality 40 took 260 KB off the download (they were 226 KB and 104 KB, the two biggest
# parts of the model), with the closed case rendering within 0.2/255 on average of before, even at 4x zoom.
set -euo pipefail
cd "$(dirname "$0")"
GT=./node_modules/.bin/gltf-transform
IN=../web/achievements_case.glb
OUT=../web/achievements_case
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
"$GT" resize "$IN" "$T/a.glb" --pattern "{leather_color,leather_normal,velvet_color,velvet_normal}" --width 1024 --height 1024 >/dev/null
"$GT" resize "$T/a.glb" "$T/a2.glb" --pattern velvet_rough --width 256 --height 256 >/dev/null
"$GT" resize "$T/a2.glb" "$T/b.glb" --pattern leather_rough --width 512 --height 512 >/dev/null
"$GT" avif "$T/b.glb" "$T/c.glb" --pattern leather_normal --quality 40 >/dev/null
node split_case.mjs "$T/c.glb" "$T/min.glb" "$T/shell.glb" "$T/inside.glb"
for part in min shell inside; do
  "$GT" meshopt "$T/$part.glb" "$OUT.$part.glb" --level high --quantize-normal 14 --quantize-position 16 --quantize-texcoord 14 >/dev/null
done
ls -l "$IN" "$OUT".{min,shell,inside}.glb
