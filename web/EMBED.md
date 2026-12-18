# Embedding the badge case

`<kanto-case>` is a standard web component. Drop it into any page (plain HTML, React, Vue, a CMS) and feed it a user's real badges.

It holds one of two sets of eight:

- the Kanto gym badges (the default)
- the achievement badges, with `set="achievements"`: Member, Beta Tester, First Pack, Gem Mint, 10 / 100 / 1K Packs and Collector

## Files to ship

Put these files next to each other (only the model for the set you use):

| File | Size | Gzipped | What it is |
|---|---|---|---|
| `kanto-case.js` | 0.13 MB | 0.04 MB | the component |
| `kanto_case.min.glb` | 4.8 MB | 2.4 MB | the case with the Kanto badges (meshopt-compressed, 16-bit normals, AVIF leather grain) |
| `achievements_case.min.glb` | 0.87 MB | 0.47 MB | the case with the achievement badges, in one piece (same compression) |
| `achievements_case.shell.glb` + `achievements_case.inside.glb` | 0.27 + 0.61 MB | 0.18 + 0.29 MB | or the same model in two files: the closed case, then the inside (see `interior` below) |
| `studio.hdr` | 0.23 MB | 0.07 MB | the studio lighting (Radiance HDR): soft light panels on a dark gradient, made by `make_studio.mjs` |

About 0.6 MB in all for the achievement set (2.5 MB for Kanto). Serve them with gzip or brotli turned on; many hosts only compress text types, so add `.glb` and `.hdr` to the list if yours doesn't.

For the fastest first view, give the achievement set its model in two files: `src="achievements_case.shell.glb" interior="achievements_case.inside.glb"`. The closed case then shows once 0.18 MB of model is in. The inside (cushion, lining, badges) downloads after it while the case sits closed, and a tap to open waits for it. `tools/compress_achievements.sh` writes all three model files (`tools/split_case.mjs` does the split).

`kanto_case.glb` (15.5 MB) and `achievements_case.glb` (15.2 MB) are the uncompressed masters. Don't ship them.

Browsers: the leather grain is an AVIF texture (Chrome 85+, Firefox 93+, Safari 16.4+). Older browsers still show the case, just without the grain. The badges' stones are real see-through gems (refraction), which costs one extra render pass; the viewer's automatic quality drop covers slow GPUs.

The component needs **three.js 0.170** as a peer dependency, resolved through the bare specifiers `three` and `three/addons/`.

## Plain HTML

```html
<script type="importmap">
{"imports":{
  "three":"https://cdn.jsdelivr.net/npm/three@0.170.0/build/three.module.js",
  "three/addons/":"https://cdn.jsdelivr.net/npm/three@0.170.0/examples/jsm/"
}}
</script>
<script type="module" src="/badges/kanto-case.js"></script>

<kanto-case loading="lazy" style="height:560px">
  <script type="application/json">
  {
    "trainer": {"name": "Ash"},
    "badges": {
      "Boulder": {"earned": "2026-02-14"},
      "Cascade": {"earned": "2026-03-02"}
    }
  }
  </script>
</kanto-case>
```

## React (or any framework)

Set the data as a **property**, not an attribute:

```jsx
import { useEffect, useRef } from 'react';
import './kanto-case.js';   // three must resolve through your bundler (npm i three@0.170)

export function BadgeCase({ trainer, badges }) {
  const ref = useRef(null);
  useEffect(() => { ref.current.data = { trainer, badges }; }, [trainer, badges]);
  useEffect(() => {
    const el = ref.current;
    const onPresent = e => console.log('looking at', e.detail.badge);
    el.addEventListener('badgepresent', onPresent);
    return () => el.removeEventListener('badgepresent', onPresent);
  }, []);
  return <kanto-case ref={ref} loading="lazy" style={{ display: 'block', height: 560 }} />;
}
```

When the model comes from a bundler, pass its URL explicitly, for example `src={modelUrl}` and `light={hdrUrl}`.

## Data

```js
el.data = {
  trainer: { name: 'Ash' },
  locale: 'en-GB',                    // date formatting, default en-US
  badges: {
    Boulder: { earned: '2026-02-14' },
    Cascade: { earned: '2026-03-02', leader: 'Misty' },
    // optional per badge: gym, type, leader, text, accent ('#rrggbb')
  },
};
```

- Badge keys: `Boulder Cascade Thunder Rainbow Soul Marsh Volcano Earth`.
- With `set="achievements"` the keys are `Member Beta FirstPack GemMint Packs10 Packs100 Packs1000 Collector`, and the optional per-badge texts are `title`, `group` (a tag under the description), `text` and `accent`. `text` is the description, and it says why the player earned the badge, in the second person ("You opened 100 packs. You're a regular now."); the card has no separate "Unlocked by" line. The built-in texts are placeholders; for example, Collector says "You kept 50 slabs in your vault…". Override them with your real rules (`how`, the old unlock line, is still accepted but no longer shown):

  ```js
  el.data = {
    trainer: { name: 'ash_k' },
    badges: {
      Member:    { earned: '2026-01-08' },
      Packs100:  { earned: '2026-03-30' },
      Collector: { earned: '2026-06-04', text: 'You kept 25 slabs in your vault instead of selling them.' },
    },
  };
  ```
- `earned` is `YYYY-MM-DD`. A badge that is missing, or has no valid date, isn't earned yet: its pocket stands empty and it can't be taken out.
- With no `badges` object at all, the case shows a demo with every badge earned.
- `level` (achievement set, per badge): the metal of the ring round the badge: `'bronze'`, `'iron'` or `'gold'` (or `1`, `2`, `3`). Without one, a badge's level follows its rarity: Common is bronze, Uncommon and Rare are iron, Mythic and Legendary are gold. Changing it repaints the ring live. The card has no level tag; the ring shows it. For example, `Packs10: { earned: '2026-01-15', level: 'gold' }`.
- `number`, `holders`, `limit` (achievement set, per badge; whole numbers). These are the badge's edition: the member's own number, how many members hold one, and how many can ever be given out. Each is optional.
  - They show as one tag in the card's tag row, between the badge's group and "Earned …". An earned badge shows its number stamped like a numbered card, "#12/50" ("#12" with no `limit`). The claimed count ("All 50 claimed", "38 of 50 claimed") is in the tag's tooltip and screen-reader label. The user turned down the first layout, "No. 12 of 50" under the name with a bar and a claimed line, and chose this one.
  - `number` is shown only on an earned badge. A badge not earned yet shows the claimed count in the tag instead: "38 of 50 claimed", "All 50 claimed", or "6,412 holders" with no `limit`.
  - Numbers are formatted in `locale`.
  - With a `badges` list, only the values given there show. Without one, the demo numbers in `ACH_INFO` show; those are placeholders.
  - For example, `Beta: { earned: '2026-01-08', number: 12, holders: 50, limit: 50 }`.
- `equipped` (achievement set): the name of the badge the member has equipped, e.g. `equipped: 'Collector'`. It must be an earned badge; anything else counts as none. Its card shows **✓ Equipped** instead of **Equip**, and its chip in the profile view has a purple dot.
- Setting `data` again updates the case live. A newly earned badge drops into its pocket while the viewer watches.
- The profile view (opened with "View profile" on the card) shows the trainer's name, a count such as "3 of 8", earned and missing badges, and the first earned date.
- The card is laid out like a mobile sheet. The held badge sits at the top, in a window of the card, with a glow in its own colour. Below it come the badge's name in large type, its description (why the player earned it), and a row of tags: rarity, group and the earned date. Then one full-width button, and "View profile" as a quiet link. A × in the corner puts the badge back. The case fades out completely behind a held badge (the screen shows only the badge and the sheet) and fades back in when the badge goes home. Drags and taps in the window go through to the badge, so it can still be turned.
- With `set="achievements"` the card is styled after the Slab DS: a dark panel with a purple border and glow, DM Sans with Fragment Mono labels (both loaded from Google Fonts once the case is ready, so they never compete with the model), a rarity tag (◆ Common … ◆ Legendary) in Slab's rarity colours, and a purple **Equip** pill. Override a badge's tag with `rarity` in its data. The Kanto set has no Equip button: its one action is **View profile**.

## Attributes

| Attribute | Default | |
|---|---|---|
| `set` | `kanto` | which badges: `kanto` or `achievements` |
| `src` | `kanto_case.min.glb` (or `achievements_case.min.glb`) next to the script | model URL |
| `interior` | none | the model's inside in a file of its own (`achievements_case.inside.glb`, with `src` set to `achievements_case.shell.glb`): the closed case shows first, the inside follows |
| `light` | `studio.hdr` next to the script | lighting: a Radiance `.hdr`, or the same as base64 text (for hosts that refuse `.hdr`) |
| `loading="lazy"` | off | don't fetch anything until the case is within 200px of the screen |

Changing `set`, `src`, `interior` or `light` reloads the viewer.

## Methods and state

```js
el.open();             // lift the lid
el.close();
el.present('Volcano'); // take a badge out and show its card (earned badges only)
el.putBack();
el.state;              // 'idle' | 'loading' | 'closed' | 'opening' | 'open' | 'closing'
```

## Events

All events bubble and cross shadow DOM.

| Event | `detail` |
|---|---|
| `ready` | model loaded |
| `caseopen` / `caseclose` | |
| `badgepresent` | `{ badge }` |
| `badgereturn` | `{ badge }` |
| `profileopen` | `{ badge, trainer }` |
| `equip` / `unequip` | `{ badge }`: the Equip button was pressed. These are cancelable. If you don't cancel, the card shows the change at once. To save first, call `e.preventDefault()`, then set `data.equipped` once it's saved. |

```js
el.addEventListener('equip', async e => {
  e.preventDefault();                                   // wait for the server
  await api.equip(e.detail.badge);
  el.data = { ...el.data, equipped: e.detail.badge };
});
```

## Sizing

The element is `display:block`, `width:100%` and `height:min(80svh, 720px)` by default; override with CSS.

- The case stands on a dark studio floor. `--kc-bg` (default `#0f0c15`) sets the colour that floor fades into, and the loading screen: `kanto-case { --kc-bg: … }`. It's read when the viewer mounts. Keep it dark; a light value leaves a visible horizon.
- In short, wide boxes (under 560px tall, or wider than 2.1:1), the card sits at the right, without its window, and the held badge stands to its left. Everywhere else the card is a centred sheet (at most 400px wide) and the badge is placed in its window: the viewer measures the window once the card holds the badge's text, then flies the badge there and sizes it to 70% of the window's height, so the whole octagon sits inside with a margin and never touches the name. The badge is never flown further than about 60% of the way to the case (it must stay in front of the case and the veil that hides it). In a tall box, or with the view zoomed in, that limit would show it too large, so the badge itself is scaled down while held and back to full size as it returns to its pocket.

## Touch and input

- **Tap**: open the case, take a badge out, or put it back.
- **Drag**: turn the case, or turn a held badge. Fling a held badge and it keeps spinning, then slows down. The camera always faces the case straight on, open or closed; turn it to look around and it glides back to the middle 0.6 s after you let go (`HERO`, `RECENTER` in kanto-case.js).
- **Pinch** or mouse wheel: zoom.
- **Keyboard**: Enter or Space opens and closes, ←/→ step through earned badges, Esc puts a badge back.
- **Page scrolling**: on a page that scrolls, vertical swipes over the case still scroll the page unless a badge is held up.

## Performance

- Rendering stops while the case is off-screen.
- On slow GPUs the viewer first drops ambient occlusion, then lowers the resolution.
- `prefers-reduced-motion` is respected (it also turns off the shine).
- The shine: every 7 seconds a soft band of light slides across the badges over 2.2 s, left to right on a slant across the view, so in the tray it passes from badge to badge; it is added in the badge materials' shaders (`addShine`), costs no extra pass, and is tuned in `SHINE_EVERY`, `SHINE_TAKES`, `SHINE_W` and `SHINE.amt`.
- Removing the element frees all GPU memory.

## Rebuilding the shipped files

After `export_glb()` in Blender (`build_case.py`), from `web/`. For the achievement set, run `build_case.py` with `BADGE_SET = 'achievements'` in its namespace (it then adds `build_achievement_badges.py` and `build_octagon_badges.py` and exports `achievements_case.glb`; `'achievements_enamel'` builds the earlier enamel-pin version instead), and put `achievements_case` in place of `kanto_case` below:

```
gltf-transform resize kanto_case.glb r1.glb --pattern "leather_{color,rough}" --width 1024 --height 1024
gltf-transform avif r1.glb r2.glb --pattern leather_normal --quality 50
gltf-transform meshopt r2.glb kanto_case.min.glb --level medium --quantize-normal 14 --quantize-position 16 --quantize-texcoord 14
node ../make_studio.mjs studio.hdr
node ../trim_hdr.mjs studio.hdr studio.hdr 3
```

- Keep meshopt at `--level medium`: `high` forces 8-bit normals, which makes the enamel highlights wobble.
- **The achievement badges are plain octagons** (`plain_badge` in `build_octagon_badges.py`, after the user's octagon references), with icons only and no words. The icons are all mirror-symmetric so the mirrored back reads the same: a five-point star (Member, Material Symbols), gear (Beta, Phosphor), gift (First Pack, Phosphor), stack of three layers (10 Packs, Phosphor), flame (100 Packs, Phosphor), medal on a ribbon (1K Packs, Phosphor), cut gem (Gem Mint, Material Symbols) and crown (Collector, Material Symbols). Phosphor is MIT-licensed and Material Symbols Apache-2.0. `badge_icons.json` (next to the .blend) holds each icon as outlines, with its source and licence under `_sources`; every corner is rounded. `compose_icons.py` makes the file from `icon_outlines.json`: `python compose_icons.py icon_outlines.json badge_icons.json`. Each icon reaches `ICON_R` (0.66) of the table's apothem.
- **Common (Member, First Pack, 10 Packs): holographic silver.** A solid step-cut octagon in `KB_Holo` with the icon engraved in its table. The cutter (`facet_solid`) has upright walls `FACET_LIP` (= `ENGRAVE`, 0.035) deep, then a shallow V down the middle of each part (see Faceted icons). Its satin finish (`KB_Silver_Satin`, boolean `material_mode = 'TRANSFER'`) goes onto the floor and walls, so the icon reads matte in the polished table. The viewer's `holoMetal` lays a rainbow over the silver's reflections. The colour is fixed to the badge and turns with the reflection, at `HOLO_AMT` (0.26), with a light thin-film iridescence on top.
- **Uncommon and up (Beta, 100 Packs, Gem Mint, 1K Packs, Collector): clear crystal.** A step-cut stone over a mirror silver foil, with the icon raised in frosted glass of the same stone (`KB_Crystal_<Stone>_Frost`, milky and tinted). Rarity shows in the cut: `ROWS` gives 1 row of crown facets for Uncommon, 2 for Rare, 3 for Mythic and 4 for Legendary. Stones: Beta amethyst, 100 Packs aquamarine, Gem Mint pink tourmaline, 1K Packs emerald, Collector ruby. Following the user's crystal-ball references, the glass is clear and highly refractive: index of at least 2.0, `dispersion` 6, colour reached in 4.5× `CRYSTAL_DEPTH`. `fireCrystal` adds fire, coloured flashes per crown facet (not the table) that move as the badge turns.
- **Wear and flaws on every badge** (the user: "slight wear, scratches, and imperfections on every gem"). Every badge gets hairline scratches (`kcScratch` in `KC_NOISE`), duller thumb patches and worn edges. The stones add pinpoint inclusions at three depths, a faint veil and slight colour zoning seen down the bent view ray, plus polish waves and chipped, rubbed facet edges. On the silver, the rainbow is worn through at the edges. Edge wear needs each triangle's distance to the cut's real edges (creases and rims, not diagonals). `edgeDistances` adds this as the `kcEdge` attribute when the model loads. Every badge has its own pattern: seeded from the stone's name, and the holo material is cloned per badge.
- **Ring and levels** (2026-12-07): every badge sits in a thin polished octagonal ring, `bezel_ring` in build_octagon_badges.py. The ring is one two-sided piece swept from the `BEZEL` section. The section is 0.04 wide, a stadium with domed top and bottom (`DOME_*`), like half-round bezel wire: a highlight runs along its crest. Its top sits just above the girdle it holds. Its outside is the badge's old outline, so the case pockets still fit. The stone or holo plate inside is cut to `BEZEL_IN - CLEAR`. The ring's material is `KB_Ring_Bronze`, `KB_Ring_Iron` or `KB_Ring_Gold`, from `LEVEL_OF_TIER`. The viewer gives each badge its own copy of that material (`ringMetal`: slight wear like the rest of the badge, after "maybe also some imperfections on the ring around": hairline scratches, edges rubbed back to bright metal, a few tiny dings, duller thumb patches, and faint tarnish patches whose strength is the level's `tarnish`: bronze 1, iron 0.7, gold 0.15). The ring's rubbed spots are its eight corners and a little of the dome's crest, worked out from position (the dome's facets would all count as edges). It colours the copy from the badge's level (`LEVEL` in kanto-case.js), so the data can set any badge to any level. Unlike the stones, the rings reflect the sharp studio, not the blurred one, so a thin rim still shows crisp polished highlights.
- **Faceted icons** (2026-12-07). The user found the icons' material bland and chose faceted icons ("Yes, faceted icons"), then asked for "way less, like 70% less".
  - `facet_roof` turns each filled icon into a roof. Its height is s × the exact distance to the outline, so flat facets rise from the straight edges, shallow cones go round the curves, and crisp ridges run down the middle of each part, with hips out to its corners. The roof's points are the outline's samples (`FACET_STEP` 0.004 apart) plus its medial axis (the inside circumcentres of the outline's Delaunay triangles). Its edges are flipped wherever that fits the true roof better, so they follow the ridges.
  - Every icon peaks at `FACET_H` (0.02), with slopes no steeper than `FACET_S` (0.165, about 9°). These are 30% of the first build's 0.065 and 0.55.
  - The glass icons (`facet_solid`, `KB_Crystal_<Stone>_Frost`) stand on a `FACET_WALL` (0.01) upright wall, their foot sunk 0.02 into the stone. The holo badges have the same roof cut upside down.
  - `sharpen_facets` marks the creases between facets sharp from 6°.
  - The viewer gives the frosted glass a polished clear coat (`clearcoat` 1, `clearcoatRoughness` 0.03, `roughness` 0.28, was 0.4), so each facet takes its own reflection.
- **Crisp icons**: `crisp(ob, sharp_deg)` cleans the engraved bodies and the raised icons after their boolean or curve fill. It welds, removes slivers, merges coplanar triangles, makes every flat face exactly flat, drops custom normals and shades flat planes flat. The engraving has straight walls (no cove, no lip bevel). The raised icon's edges are sharp, with no bevel.
- **Corner guards** (2026-12-07). The user chose them from six sketches of the ring reaching onto the stone ("I like the corner guards, lets do that for some"), then asked for them "thicker and little less wide".
  - Gem Mint, 1K Packs and Collector (Rare and up, `GUARDED` in build_octagon_badges.py) have metal plates over the stone's four diagonal sides, like the corners of a graded slab.
  - `corner_guards` sweeps one section along each diagonal side. It runs from `GUARD_OUT` (over the ring, just inside the outline) along the crown's facets in to `GUARD_IN` (0.8) and ends in a rounded lip. It is `GUARD_T` (0.045) thick, standing proud of the ring, and sunk 0.006 into the stone. The last tweak was "thicker, more outbold".
  - They use the ring's own material, so the viewer gives them the level's metal and wear. Back copies come from `add_back`.
  - Nothing reaches past the ring, so the case's pockets still fit. That is why `tools/rebuild_achievement_badges.py` can rebuild just the badges inside the saved case and export. Then run `tools/compress_achievements.sh`.
- **The SLAB wordmark in the lid** (2026-12-07, the user: "can we have this logo on the box when it has been opened? maybe dark purple satin, make it blend in nice"). Only for `set="achievements"` (`SET.slab`). It's not in the model: `satinLogo` in kanto-case.js draws it into the `KC_Satin` lining (`Case_Lining`) in the shader.
  - The letter outlines (`SLAB_WORD`) are the wordmark's vectors from the Slabcash brand deck in Figma (page "09 Brand Deck", nodes 488:38–41).
  - They're drawn once to a 1024×640 RG texture: R holds the letters, G the letters blurred.
  - Then "engrain it instead": the letters are pressed into the satin, sunk `LOGO.depth` (0.045 world units) with short sloped walls. G is used as a bump, turned downward.
  - The pressed floor takes the lining's own colour times `LOGO.tint`: a deeper, redder purple. It's a little glossier, with a tighter sheen.
  - Size and place come from `LOGO.width`/`x`/`z`, in the lining's units (it is 2 × 1.05, centred on 0).
- **Reflections**: the badges reflect a copy of the studio light blurred by `BADGE_BLUR` (0.09 rad, `blurredStudio`), so sharp lamp edges don't draw lines over the icons. The case keeps the sharp studio.
- All the metal is silver: there is no gold on any badge. The tiers are Slabcash's rarities. The card's icons in `kanto-case.js` (`ACH_ICON`) are the icon outlines, each scaled so its farthest point is 1, patched in with `node ../patch_icons.js icons.json kanto-case.js` (`icons.json`: `{badge: outlines}`).
- Earlier styles (cloisonné enamel for Common, inlaid octagon gems on plinths, bezels, studs and stars) are still in `build_octagon_badges.py` (`cloisonne_badge`, `octagon_badge`) and `cloisonne2d.py`, but are not built. `LAYOUT` picks what is built.
- The outlines are unchanged, so after a material or relief change the badges alone can be rebuilt inside the finished case. They are removed and rebuilt in the `Case Badges` collection, then exported.
- After changing the shapes, rebuild the whole case (not only the badges) so the cushion is pressed again and each pocket follows its badge's outline.
- The lighting is synthetic on purpose. Polished metal mirrors its surroundings, and a photographed studio (Blender renders still use one, `export_hdri()`) shows up in the badges as doorways, light stands and ceiling rails. `make_studio.mjs` places soft panels where the reflections land: a soft horizon line at the camera's height (37°) for badges held up to the viewer, a dim panel behind the case for badges lying in it, a high key light, two side strips and a pale table top in front.
- `trim_hdr.mjs` rounds off the lowest 3 bits of each HDR mantissa (at most 3% of a pixel's brightness). Renders match the full file to within 2/255, and it compresses to a quarter.
