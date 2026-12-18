// <kanto-case>: a leather badge case as a drop-in web component. It holds one of two sets:
// the Kanto gym badges (default) or, with set="achievements", the achievement badges.
//
//   <script type="importmap">{"imports":{"three":".../three.module.js","three/addons/":".../examples/jsm/"}}</script>
//   <script type="module" src="kanto-case.js"></script>
//   <kanto-case></kanto-case>
//   el.data = {trainer:{name:'Ash'}, badges:{Boulder:{earned:'2026-02-14'}, Cascade:{earned:'2026-03-02'}}};
//
// Attributes: set ("kanto" or "achievements"), src (model, default kanto_case.min.glb or achievements_case.min.glb
// next to this file), light (studio HDRI, default studio.hdr: a Radiance .hdr, or the same as base64 text in a .txt),
// loading="lazy" (fetch only once it scrolls into view).
// Events (bubble out of the shadow root): ready, caseopen, caseclose, badgepresent, badgereturn,
// profileopen; badge events carry {detail:{badge}}.
// Methods: open(), close(), present(name), putBack().   Requires three.js r170.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RGBELoader } from 'three/addons/loaders/RGBELoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { GTAOPass } from 'three/addons/postprocessing/GTAOPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';

const CSS = `
:host{--kc-bg:#0f0c15;display:block;position:relative;width:100%;height:min(80svh,720px);overflow:hidden;
  background:var(--kc-bg);color-scheme:dark;-webkit-tap-highlight-color:transparent}
:host([hidden]){display:none}
#stage{position:absolute;inset:0;width:100%;height:100%;display:block;touch-action:none;outline:none;cursor:grab}
#stage.drag{cursor:grabbing}
#stage.point{cursor:pointer}
#stage:focus-visible{box-shadow:inset 0 0 0 2px rgba(196,182,255,.6)}
.vignette{position:absolute;inset:0;pointer-events:none;background:radial-gradient(120% 95% at 50% 46%,transparent 52%,rgba(3,2,6,.6) 100%)}
#fade{position:absolute;inset:0;background:var(--kc-bg);pointer-events:none;transition:opacity .5s ease}
#fade.done{opacity:0}
#load{position:absolute;left:50%;top:50%;width:140px;height:2px;margin:-1px 0 0 -70px;border-radius:1px;background:rgba(255,255,255,.07);overflow:hidden;transition:opacity .6s;pointer-events:none}
#load i{display:block;height:100%;width:0;background:rgba(206,194,255,.75);transition:width .25s}
#load.done{opacity:0}
#load.fail i{width:100%;background:rgba(255,90,90,.6)}
@media(prefers-reduced-motion:reduce){#fade,#load,#load i{transition:none}}

/* ---- badge card: shown while a badge is held up.  Laid out like a mobile sheet (the user's reference): the
   badge itself up top, in a window of the card, then its name, what it is, a row of tags and the one action */
#card{--accent:#c8bcff;--ease:cubic-bezier(.2,.8,.2,1);--hole:clamp(150px,30svh,236px);--panel:rgba(17,13,28,.92);
  position:absolute;z-index:5;left:50%;top:50%;display:flex;flex-direction:column;
  width:min(400px,calc(100% - 32px));max-height:calc(100% - 32px);box-sizing:border-box;overflow:hidden;border-radius:24px;
  color:#efeaff;font:14px/1.5 ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,"Helvetica Neue",sans-serif;
  background:linear-gradient(180deg,transparent calc(var(--hole) - 6px),var(--panel) calc(var(--hole) + 30px));
  border:1px solid rgba(255,255,255,.08);box-shadow:0 30px 70px -24px rgba(0,0,0,.75);
  opacity:0;transform:translate(-50%,calc(-50% + 16px)) scale(.98);pointer-events:none;visibility:hidden;
  transition:opacity .18s ease,transform .18s ease,visibility 0s linear .18s}
#card.show{opacity:1;transform:translate(-50%,-50%) scale(1);visibility:visible;
  transition:opacity .4s var(--ease),transform .55s var(--ease),visibility 0s}
/* the window the held badge shows through: drags and clicks there go to the badge */
#card .hole{flex:none;height:var(--hole);pointer-events:none;
  background:radial-gradient(closest-side,transparent 56%,color-mix(in srgb,var(--accent) 22%,transparent) 76%,transparent)}
#card .body{position:relative;flex:1 1 auto;min-height:0;overflow:auto;padding:6px 24px 22px;text-align:center;pointer-events:auto}
#card .corner{position:absolute;z-index:1;top:12px;margin:0;pointer-events:auto}   /* above .body: in the side layout the body starts at the top and covered the X */
#card .num{left:18px;top:19px;font-size:12px;line-height:16px;letter-spacing:.06em;color:rgba(239,234,255,.46);font-variant-numeric:tabular-nums;pointer-events:none}
#card .close{right:12px;display:grid;place-items:center;width:32px;height:32px;padding:0;border-radius:50%;cursor:pointer;color:inherit;
  border:1px solid rgba(255,255,255,.1);background:rgba(10,8,16,.5);transition:background .2s ease}
#card .close:hover{background:rgba(255,255,255,.12)}
#card .close svg{width:14px;height:14px}
#card[data-mode=side]{--hole:0px;left:auto;right:max(16px,4%);width:min(360px,42%);transform:translate(16px,-50%) scale(.98)}
#card[data-mode=side].show{transform:translate(0,-50%) scale(1)}
#card[data-mode=side] .hole{display:none}
#card[data-mode=side] .body{padding:50px 20px 18px}
#card[data-mode=side] h2{font-size:22px}
#card .view>*{opacity:0;transform:translateY(6px);transition:opacity .15s ease,transform .15s ease}
#card.show .view:not([hidden])>*{opacity:1;transform:none;transition:opacity .45s var(--ease),transform .6s var(--ease);
  transition-delay:calc(var(--i,0) * 45ms + 80ms)}
@starting-style{#card.show .view:not([hidden])>*{opacity:0;transform:translateY(6px)}}
#card h2{margin:0 0 8px;font-size:26px;line-height:1.15;font-weight:700;letter-spacing:-.02em;color:#fbf9ff;text-wrap:balance}
#card .desc{max-width:36ch;margin:0 auto 16px;color:rgba(239,234,255,.72);text-wrap:pretty}
#card .tags{display:flex;flex-wrap:wrap;justify-content:center;gap:6px;margin:0 0 12px;padding:0;list-style:none}
#card .tags li{display:inline-flex;align-items:center;gap:7px;height:26px;padding:0 10px;box-sizing:border-box;border-radius:999px;
  font-size:12px;line-height:1;white-space:nowrap;color:#e6e0ff;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.08)}
#card .tags .ed{font-variant-numeric:tabular-nums}
#card .how{margin:0 0 18px;font-size:13px;color:rgba(239,234,255,.56)}
#card .btn{display:flex;align-items:center;justify-content:center;gap:8px;width:100%;height:48px;border:1px solid transparent;border-radius:999px;cursor:pointer;
  font-family:inherit;font-size:15px;font-weight:600;line-height:1;color:#16111f;background:#f3efff;
  transition:background .2s ease,color .2s ease,border-color .2s ease,box-shadow .2s ease,transform .12s ease}
#card .btn:hover{background:#fff}
#card .btn:active{transform:scale(.98)}
#card .btn.ghost{color:#efeaff;background:rgba(255,255,255,.07)}
#card .btn.ghost:hover{background:rgba(255,255,255,.12)}
#card .btn svg{width:16px;height:16px;flex:none}
#card .btn[data-on]{color:#efeaff;background:transparent;border-color:rgba(255,255,255,.3)}
#card .link{display:inline-flex;align-items:center;gap:4px;margin:8px auto 0;padding:6px 12px;border:0;border-radius:8px;background:none;cursor:pointer;
  font:inherit;font-size:13px;color:rgba(239,234,255,.6);transition:color .2s ease}
#card .link:hover{color:#fff}
#card .link svg{width:12px;height:12px}
#card button:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
#card #cardProfile{text-align:left}
#card .who{display:flex;align-items:center;gap:12px;margin:0 0 14px}
#card .avatar{flex:none;display:grid;place-items:center;width:44px;height:44px;border-radius:50%;font-weight:650;font-size:17px;color:#16111f;
  background:linear-gradient(135deg,#efe9ff,#b9a9ff)}
#card .who h2{margin:0;font-size:20px}
#card .who p{margin:0;color:rgba(239,234,255,.6)}
#card .chips{display:grid;grid-template-columns:repeat(8,1fr);gap:6px;margin:0 0 12px;padding:0;list-style:none}
#card .chips button{position:relative;display:grid;place-items:center;width:100%;aspect-ratio:1;border-radius:10px;cursor:pointer;padding:0;
  border:1px solid rgba(255,255,255,.08);background:rgba(255,255,255,.05);transition:transform .15s ease,background .2s ease,border-color .2s ease}
#card .chips svg{width:64%;height:64%;fill:var(--c);filter:drop-shadow(0 1px 1.5px rgba(0,0,0,.45))}
#card .chips button:hover:not(:disabled){background:rgba(255,255,255,.1);transform:translateY(-1px)}
#card .chips button[aria-current=true]{background:color-mix(in srgb,var(--c) 16%,transparent);border-color:color-mix(in srgb,var(--c) 75%,transparent)}
#card .chips button[data-equipped]::after{content:"";position:absolute;top:3px;right:3px;width:6px;height:6px;border-radius:50%;background:#efeaff}
#card .chips button:disabled{cursor:default;border-style:dashed}
#card .chips button:disabled svg{fill:rgba(239,234,255,.18);filter:none}
#card .since{margin:0 0 16px;font-size:13px;color:rgba(239,234,255,.56)}
#card [hidden]{display:none !important}
@media(prefers-reduced-motion:reduce){#card .view>*,#card.show .view:not([hidden])>*{transition:opacity .2s linear;transform:none}
  #card,#card.show{transform:translate(-50%,-50%);transition:opacity .2s linear,visibility 0s linear .2s}
  #card.show{transition:opacity .2s linear,visibility 0s}
  #card[data-mode=side],#card[data-mode=side].show{transform:translate(0,-50%)}}

/* the achievement set's card in Slabcash's own style (Slab DS): DM Sans, its dark surfaces and hairline borders,
   the brand purple for the action and the frame's glow, and the rarity tag in Slab's rarity colours */
#card.slab{--panel:rgba(17,18,22,.95);border-radius:20px;color:#dde3ec;font:14px/1.5 "DM Sans",ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;
  border-color:rgba(119,98,253,.55);box-shadow:0 0 28px -6px rgba(119,98,253,.45),0 30px 70px -24px rgba(0,0,0,.8)}
#card.slab .num{font:400 12px/16px "Fragment Mono",ui-monospace,Menlo,Consolas,monospace;letter-spacing:1px;color:#60616b}
#card.slab .close{border-color:#2a2b33;background:rgba(17,18,22,.6)}
#card.slab .close:hover{background:#1f2025}
#card.slab h2{font-weight:600;letter-spacing:-.6px;color:#fff}
#card.slab .desc{color:#a5acb7}
#card.slab .tags li{border-radius:6px;border-color:#2a2b33;background:#16171c;color:#dde3ec;font:500 12px/1 "DM Sans",ui-sans-serif,system-ui,sans-serif}
#card.slab .tags .rarity{border-color:var(--r);background:color-mix(in srgb,var(--r) 10%,transparent);color:var(--r)}
#card.slab .tags .rarity::before{content:"";width:7px;height:7px;border-radius:1px;background:currentColor;transform:rotate(45deg)}
#card.slab .tags .ed{font:400 12px/1 "Fragment Mono",ui-monospace,Menlo,Consolas,monospace;letter-spacing:.5px}
#card.slab .how{color:#60616b}
#card.slab .btn{color:#fff;background:#7762fd;box-shadow:0 10px 28px -12px rgba(119,98,253,.9)}
#card.slab .btn:hover{background:#8f7dff}
#card.slab .btn[data-on]{color:#b9adff;background:rgba(119,98,253,.1);border-color:rgba(119,98,253,.6);box-shadow:none}
#card.slab .btn[data-on]:hover{background:rgba(119,98,253,.18)}
#card.slab .btn.ghost{color:#dde3ec;background:#1f2025;box-shadow:none}
#card.slab .btn.ghost:hover{background:#34353e}
#card.slab .link{color:#a5acb7}
#card.slab .link:hover{color:#fff}
#card.slab button:focus-visible{outline-color:#8f7dff}
#card.slab .avatar{color:#fff;background:linear-gradient(135deg,#7762fd,#ffc300)}
#card.slab .who p,#card.slab .since{color:#a5acb7}
#card.slab .chips button{border-radius:8px;border-color:#1f2025;background:#111216}
#card.slab .chips button:hover:not(:disabled){background:#1f2025}
#card.slab .chips button[data-equipped]::after{background:#8f7dff;box-shadow:0 0 6px #8f7dff}
`;
// (MeshoptDecoder.useWorkers is not used: it builds its worker from its functions' source by name, and the
// site's minified bundle renames them, so the worker never answered and the live page stayed loading)
// the Slab DS typefaces, for the achievement set's card (fonts must be declared on the page, not in the shadow root)
function slabFonts() {
  if (document.getElementById('kc-slab-fonts')) return;
  const l = document.createElement('link');
  l.id = 'kc-slab-fonts'; l.rel = 'stylesheet';
  l.href = 'https://fonts.googleapis.com/css2?family=DM+Sans:opsz,wght@9..40,400;9..40,500;9..40,600&family=Fragment+Mono&display=swap';
  document.head.append(l);
}

const HTML = `
<canvas id="stage" tabindex="0" role="img"></canvas>
<div class="vignette"></div>
<div id="fade"></div>
<div id="load" role="progressbar" aria-label="Loading" aria-valuemin="0" aria-valuemax="100"><i id="loadbar"></i></div>
<section id="card" aria-live="polite" aria-label="Badge details">
  <div class="hole" id="cHole"></div>
  <p class="corner num" id="cCount"></p>
  <button class="corner close" id="cClose" type="button" aria-label="Put the badge back">
    <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><path d="M4 4l8 8M12 4l-8 8"/></svg></button>
  <div class="body">
    <div class="view" id="cardBadge">
      <h2 id="cTitle" style="--i:0"></h2>
      <p class="desc" id="cDesc" style="--i:1"></p>
      <ul class="tags" style="--i:2"><li class="rarity" id="cRarity" hidden></li><li id="cGym"></li><li class="ed" id="cEd" hidden></li><li id="cEarned"></li></ul>
      <p class="how" id="cHow" style="--i:3"><span id="cMetaLabel"></span>: <span id="cMeta"></span></p>
      <button class="btn" id="cEquip" type="button" style="--i:4" aria-pressed="false" hidden>Equip</button>
      <button class="btn" id="cProfile" type="button" style="--i:5">View profile
        <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 8h10M9 4l4 4-4 4"/></svg></button>
    </div>
    <div class="view" id="cardProfile" hidden>
      <div class="who" style="--i:0"><span class="avatar" id="pInitial"></span><div><h2 id="pName"></h2><p id="pCount"></p></div></div>
      <ul class="chips" id="pChips" style="--i:1" aria-label="Badges"></ul>
      <p class="since" id="pSince" style="--i:2"></p>
      <button class="btn ghost" id="pBack" type="button" style="--i:3">Back to badge</button>
    </div>
  </div>
</section>`;

// ------------------------------------------------------------------ badge details (the card shown while a badge is held up)
const KANTO_ORDER = ['Boulder', 'Cascade', 'Thunder', 'Rainbow', 'Soul', 'Marsh', 'Volcano', 'Earth'];
const KANTO_INFO = {
  Boulder: {gym:'Pewter City', type:'Rock',     leader:'Brock',     earned:'2026-02-14', accent:'#b4bcc4',
            text:'A faceted grey octagon, cut like a gemstone. The first badge of the journey, won by breaking through a wall of rock-type defense.'},
  Cascade: {gym:'Cerulean City', type:'Water',  leader:'Misty',     earned:'2026-03-02', accent:'#4f8cff',
            text:'A single drop of blue water. Earned by holding steady against the Cerulean Gym’s water-type tide.'},
  Thunder: {gym:'Vermilion City', type:'Electric', leader:'Lt. Surge', earned:'2026-03-21', accent:'#f2a04a',
            text:'An eight-point star around a burning orange gem. Proof you grounded the Vermilion Gym’s electric-type attack.'},
  Rainbow: {gym:'Celadon City', type:'Grass',   leader:'Erika',     earned:'2026-04-09', accent:'#7fd36a',
            text:'Eight colored petals around a silver star. Awarded for outlasting the Celadon Gym’s grass-type garden.'},
  Soul:    {gym:'Fuchsia City', type:'Poison',  leader:'Koga',      earned:'2026-05-03', accent:'#ff5c93',
            text:'A deep pink heart set in silver. Earned by seeing through the Fuchsia Gym’s poison tricks and invisible walls.'},
  Marsh:   {gym:'Saffron City', type:'Psychic', leader:'Sabrina',   earned:'2026-05-28', accent:'#e8bb45',
            text:'A solid gold disc with a domed center. Won against the Saffron Gym’s psychic-type mind games.'},
  Volcano: {gym:'Cinnabar Island', type:'Fire', leader:'Blaine',    earned:'2026-06-19', accent:'#ff5a45',
            text:'A red flame around a dark ember. Given to trainers who kept their cool in the Cinnabar Gym’s fire-type heat.'},
  Earth:   {gym:'Viridian City', type:'Ground', leader:'Giovanni',  earned:'2026-07-12', accent:'#45c266',
            text:'A green leaf on a silver stem. The eighth and final badge, and the last door before the League.'},
};
// little silhouettes of the badges for the profile (24 x 24)
const star = (n, r0, r1) => Array.from({length:2 * n}, (_, k) => {
  const a = Math.PI * k / n - Math.PI / 2, r = k % 2 ? r1 : r0;
  return `${(12 + r * Math.cos(a)).toFixed(2)},${(12 + r * Math.sin(a)).toFixed(2)}`; }).join(' ');
const KANTO_ICON = {
  Boulder: '<polygon points="8.2,2 15.8,2 22,8.2 22,15.8 15.8,22 8.2,22 2,15.8 2,8.2"/>',
  Cascade: '<path d="M12 2C12 2 4.8 10.4 4.8 15.2a7.2 7.2 0 0 0 14.4 0C19.2 10.4 12 2 12 2z"/>',
  Thunder: `<polygon points="${star(8, 10.5, 6.6)}"/>`,
  Rainbow: Array.from({length:8}, (_, k) => { const a = Math.PI * k / 4;
             return `<circle cx="${(12 + 7 * Math.cos(a)).toFixed(2)}" cy="${(12 + 7 * Math.sin(a)).toFixed(2)}" r="3.3"/>`; }).join('')
           + '<circle cx="12" cy="12" r="4"/>',
  Soul:    '<path d="M12 21.2C5.6 16.2 2.2 12.6 2.2 8.6a4.9 4.9 0 0 1 9.8-1.6 4.9 4.9 0 0 1 9.8 1.6c0 4-3.4 7.6-9.8 12.6z"/>',
  Marsh:   '<path fill-rule="evenodd" d="M12 1.8a10.2 10.2 0 1 1 0 20.4 10.2 10.2 0 0 1 0-20.4zm0 5.2a5 5 0 1 0 0 10 5 5 0 0 0 0-10z"/><circle cx="12" cy="12" r="3.4"/>',
  Volcano: '<path d="M12 22.2c-5.3 0-8.2-3.3-8.2-7.6 0-3.3 1.9-5.2 2.3-8.4l2.6 3.6 1.5-6.6 1.8 5.1 1.8-5.1 1.5 6.6 2.6-3.6c.4 3.2 2.3 5.1 2.3 8.4 0 4.3-2.9 7.6-8.2 7.6z"/>',
  Earth:   '<path d="M2.5 4.2 14 2.6l6.4 6.3-1 5.4-7.4 1-8.4-3.4z"/><path d="M15.6 14.2l5.6 7.4" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" style="color:var(--c)"/>',
};
// the achievement set (build_octagon_badges.py); every text can be overridden per badge through data.
// inlay: the colour of the badge's icon enamel. Always the badge's own hue (never a contrasting one), as saturated as
// the screen shows it: lighter on the dark badges, deeper on the light ones. The values are fitted to the rendered
// badge, so the icon's on-screen hue matches the metal or crystal around it
const ACH_ORDER = ['Member', 'Beta', 'FirstPack', 'GemMint', 'Packs10', 'Packs100', 'Packs1000', 'Collector'];
// colours and rarities are Slabcash's own (Slab DS): the five tiers are its Common to Legendary rarities
const SLAB_RARITY = {Common:'#7f7f7f', Uncommon:'#62fd7c', Rare:'#0bffde', Mythic:'#7762fd', Legendary:'#ffc300'};
// levels: the metal of the ring round each badge (the user: "bronze is the lowest level, iron is the second level,
// and then gold is like the final level. Make it all nice, shiny metals").  A badge's level comes from
// data.badges[name].level ('bronze' | 'iron' | 'gold', or 1 to 3); without one it follows the rarity.
// color: the polished metal's own reflectance
const LEVELS = ['bronze', 'iron', 'gold'];
// (retuned on "also improve coloring": a brown medal bronze rather than copper-orange, a neutral steel for iron,
// a soft yellow gold rather than brass)
// tarnish: how much the metal darkens in patches with handling (gold hardly does)
const LEVEL = {bronze:{name:'Bronze', color:'#c08a5f', roughness:0.08, tarnish:0.5},   // "a little more attractive": warmer, glossier
               iron:  {name:'Iron',   color:'#a3a9b0', roughness:0.11, tarnish:0.7},
               gold:  {name:'Gold',   color:'#ffc85a', roughness:0.06, tarnish:0.15}};   // richer yellow gold, glossier
const RARITY_LEVEL = {Common:'bronze', Uncommon:'iron', Rare:'iron', Mythic:'gold', Legendary:'gold'};
const ACH_INFO = {
  Member:    {title:'Member', group:'Account', how:'Signing up', earned:'2026-01-08', accent:'#5470ff', rarity:'Common', inlay:'#7073fe', number:1284, holders:6412, limit:10000,
              text:'You signed up and joined Slabcash. Every collection starts here.'},
  Beta:      {title:'Beta Tester', group:'Early access', how:'Joining the beta', earned:'2026-01-08', accent:'#c160ff', rarity:'Uncommon', inlay:'#b462fb', number:12, holders:50, limit:50,
              text:'You joined the beta and were opening packs before anyone else. Thanks for helping shape Slabcash.'},
  FirstPack: {title:'First Pack', group:'Milestone · Packs', how:'Opening your first pack', earned:'2026-01-09', accent:'#ff5a36', rarity:'Common', inlay:'#ff6c5f', number:2031, holders:5977, limit:10000,
              text:'You opened your first pack. The first rip is the one you remember.'},
  GemMint:   {title:'Gem Mint', group:'Pulls', how:'Pulling a slab graded 10', earned:'2026-02-21', accent:'#ff5aa5', rarity:'Rare', inlay:'#660542', number:96, holders:214, limit:500,
              text:'You pulled a slab graded a perfect 10, the highest grade a card can get.'},
  Packs10:   {title:'10 Packs', group:'Milestone · Packs', how:'Opening 10 packs', earned:'2026-01-15', accent:'#2fc650', rarity:'Common', inlay:'#0b5f1f', number:3412, holders:4180, limit:5000,
              text:'You opened 10 packs. The habit has started.'},
  Packs100:  {title:'100 Packs', group:'Milestone · Packs', how:'Opening 100 packs', earned:'2026-03-30', accent:'#2fc4e0', rarity:'Uncommon', inlay:'#043c4b', number:811, holders:1203, limit:2500,
              text:'You opened 100 packs. You’re a regular now.'},
  Packs1000: {title:'1K Packs', group:'Milestone · Packs', how:'Opening 1,000 packs', earned:'2026-09-12', accent:'#14b866', rarity:'Mythic', inlay:'#2bf885', number:41, holders:77, limit:250,
              text:'You opened 1,000 packs. Very few collectors ever get this far.'},
  Collector: {title:'Collector', group:'Vault', how:'Keeping 50 slabs in your vault', earned:'2026-06-04', accent:'#ff3352', rarity:'Legendary', inlay:'#710613', number:7, holders:23, limit:100,
              text:'You kept 50 slabs in your vault instead of selling them. A real collector holds on.'},
};
// the card's icons: the badges' own inlay outlines (generated from build_octagon_badges.py)
const ACH_ICON = {
  Member:    '<path fill-rule="evenodd" d="M6.18 14.95L6.04 14.51L2.51 11.39L2.24 10.96L2.09 10.39L2.17 9.55L2.4 9.09L2.74 8.75L3.43 8.39L8.12 7.95L8.41 7.83L10.33 3.43L10.89 2.82L11.45 2.55L11.96 2.47L12.54 2.55L13.04 2.77L13.58 3.31L15.43 7.62L15.62 7.86L20.56 8.39L21.01 8.57L21.59 9.11L21.8 9.48L21.92 10.11L21.77 10.91L21.44 11.44L17.84 14.69L17.82 15L18.83 19.46L18.65 20.44L18.31 20.95L17.69 21.38L16.79 21.52L16.1 21.32L12.02 18.94L11.72 19.02L7.77 21.38L7.26 21.52L6.79 21.52L6.05 21.25L5.63 20.89L5.3 20.37L5.16 19.46zM12.48 13.47L12.48 17.65L16.64 20.16L16.88 20.24L17.2 20.19L17.51 19.85L17.55 19.49L16.46 14.76zM11.52 13.47L7.53 14.76L6.44 19.49L6.48 19.85L6.68 20.13L6.96 20.24L7.29 20.19L11.52 17.65zM3.58 9.72L3.38 9.97L3.36 10.23L3.55 10.63L7.22 13.85L11.22 12.55L8.76 9.17L3.8 9.62zM20.21 9.62L15.23 9.17L12.77 12.55L16.77 13.85L20.44 10.63L20.6 10.38L20.6 9.94zM11.44 4.08L9.53 8.6L12 11.99L14.46 8.6L12.55 4.08L12.31 3.84L11.99 3.76L11.68 3.84z"/>',
  Beta:      '<path fill-rule="evenodd" d="M1.22 9.92L1.5 9.31L1.74 9.06L4.11 7.61L4.23 7.31L4.25 4.94L4.49 4.29L4.66 4.03L5.32 3.44L6.46 2.69L7.42 2.19L8.93 1.75L9.73 1.94L11.69 3.02L12.03 3.09L14.34 1.9L15.23 1.75L16.03 1.97L17.51 2.67L18.75 3.49L19.49 4.19L19.76 5.04L19.84 7.51L20.07 7.75L22.14 8.96L22.53 9.35L22.75 9.85L22.96 11.06L23 12.1L22.76 14.16L22.45 14.76L22.06 15.1L19.86 16.43L19.77 16.75L19.75 19.05L19.51 19.71L19.34 19.96L18.68 20.56L17.65 21.25L16.58 21.8L15.07 22.25L14.28 22.06L12.32 20.97L11.97 20.9L9.69 22.08L8.71 22.25L7.81 21.97L6.34 21.25L5.1 20.4L4.49 19.77L4.24 18.96L4.16 16.49L3.93 16.25L1.86 15.04L1.49 14.67L1.18 13.93L1 11.92zM2.47 11L2.45 12.71L2.55 13.54L2.69 13.88L5.13 15.3L5.54 15.78L5.64 16.21L5.66 18.8L5.73 19.05L7.12 20.06L8.33 20.65L8.9 20.83L11.86 19.35L12.46 19.43L14.83 20.75L15.08 20.81L16.03 20.49L16.89 20.05L17.75 19.48L18.25 19.05L18.33 18.84L18.35 16.25L18.51 15.68L18.87 15.29L21.23 13.94L21.4 13.76L21.52 13.07L21.54 11.14L21.34 10.15L18.87 8.7L18.45 8.22L18.35 7.79L18.34 5.2L18.27 4.96L16.74 3.87L15.08 3.17L12.14 4.65L11.54 4.56L9.18 3.25L8.91 3.19L7.98 3.5L7.12 3.94L6.25 4.51L5.75 4.95L5.67 5.15L5.65 7.74L5.5 8.31L5.09 8.73L2.66 10.16zM13.52 15.85L12.76 16.07L11.98 16.14L11.15 16.05L10.35 15.79L9.65 15.4L9.04 14.89L8.54 14.27L8.17 13.57L7.94 12.81L7.86 11.98L7.94 11.18L8.17 10.43L8.54 9.72L9.04 9.1L9.65 8.59L10.35 8.2L11.18 7.94L11.98 7.86L12.81 7.94L13.57 8.17L14.28 8.54L14.89 9.04L15.41 9.64L15.8 10.34L16.06 11.18L16.14 12.02L16.05 12.85L15.8 13.65L15.41 14.35L14.89 14.96L14.28 15.46zM12.72 13.74L13.32 13.35L13.73 12.75L13.85 12.39L13.85 11.63L13.72 11.24L13.32 10.65L12.71 10.25L12.38 10.15L11.64 10.15L11.24 10.27L10.65 10.68L10.25 11.29L10.12 11.98L10.15 12.37L10.25 12.71L10.65 13.32L11.25 13.72L11.99 13.88z"/>',
  FirstPack: '<path fill-rule="evenodd" d="M2.85 9.39L3.1 8.69L3.64 8.19L4.12 8.05L5.77 8.04L6.11 7.86L6.22 7.54L6.07 6.35L6.14 5.82L6.37 5.12L6.88 4.33L7.36 3.86L7.99 3.47L8.91 3.19L9.76 3.16L10.3 3.26L11.17 3.64L11.74 4.1L11.97 4.17L12.24 4.11L13.11 3.48L13.7 3.25L14.34 3.14L15.02 3.17L15.86 3.41L16.47 3.74L17.12 4.33L17.67 5.26L17.89 6.04L17.92 6.77L17.77 7.53L17.88 7.85L18.22 8.04L19.73 8.04L20.2 8.13L20.72 8.48L21.11 9.23L21.18 9.78L21.16 12.57L21 13.13L20.79 13.48L20.07 13.99L19.89 14.28L19.88 18.81L19.73 19.55L19.57 19.87L18.95 20.52L18.51 20.74L17.86 20.86L13.17 20.86L12.73 20.76L12.02 20.36L11.79 20.41L11.2 20.78L10.74 20.86L6.16 20.86L5.42 20.7L5.1 20.54L4.51 20.01L4.18 19.29L4.11 14.33L3.96 14.03L3.21 13.5L2.89 12.85L2.82 12.35zM18.51 14.21L13.23 14.22L13.12 14.29L13.14 19.62L17.76 19.67L18.15 19.6L18.39 19.45L18.6 19.18L18.7 18.8L18.7 14.4L18.65 14.26zM10.71 14.21L5.34 14.26L5.3 18.87L5.51 19.36L5.79 19.58L6.17 19.67L10.73 19.67L10.88 19.6L10.9 14.4L10.87 14.27zM4 12.33L4.15 12.76L4.28 12.82L10.83 12.79L10.9 12.64L10.88 9.3L10.73 9.23L4.2 9.24L4.03 9.55zM13.1 9.36L13.1 12.67L13.22 12.81L19.71 12.82L19.9 12.68L20 12.3L20 9.81L19.82 9.25L13.27 9.23zM7.48 5.54L7.3 6.07L7.28 6.92L7.43 7.37L7.71 7.8L10.74 7.83L10.87 7.77L10.9 5.04L10.52 4.63L10.07 4.42L9.58 4.33L9.02 4.37L8.5 4.54L8.09 4.8zM13.09 5.03L13.1 7.7L13.22 7.83L16.2 7.83L16.61 7.24L16.73 6.77L16.71 6.14L16.51 5.54L16.2 5.08L15.82 4.73L14.86 4.35L14.02 4.39L13.26 4.79zM10.06 5.64L10.23 6.06L10.22 6.46L10.06 6.83L9.77 7.11L9.39 7.25L8.99 7.25L8.62 7.08L8.34 6.79L8.2 6.42L8.2 6.01L8.37 5.64L8.66 5.36L9.03 5.22L9.44 5.23L9.81 5.39zM15.14 5.27L15.52 5.51L15.75 5.87L15.81 6.25L15.73 6.64L15.5 6.97L15.16 7.19L14.77 7.27L14.37 7.19L14.04 6.96L13.82 6.62L13.74 6.22L13.83 5.83L14.05 5.49L14.39 5.27L14.79 5.2z"/>',
  GemMint:   '<path fill-rule="evenodd" d="M2.2 9.37L2.06 8.87L2.14 8.22L4.11 4.36L4.57 3.88L5.15 3.52L5.71 3.32L6.55 3.2L9.24 3.21L9.74 3.37L10.2 3.72L10.46 3.79L10.72 3.73L11.31 3.32L11.9 3.2L12.6 3.29L13.28 3.73L13.53 3.79L13.79 3.72L14.34 3.33L14.78 3.21L17.53 3.21L18.61 3.42L19.2 3.73L19.7 4.14L20.15 4.75L21.79 8.07L21.92 8.42L21.91 9.03L21.77 9.44L21.22 10.17L21.46 11.19L21.4 11.69L21.17 12.14L14.4 20.26L13.96 20.63L13.34 20.8L12.78 20.72L12.06 20.35L11.76 20.4L11.25 20.7L10.77 20.8L10.21 20.7L9.72 20.4L2.79 12.11L2.57 11.62L2.53 11.23L2.78 10.19zM3.81 11.25L10.6 19.45L10.86 19.45L10.92 19.28L10.92 11.31L10.86 11.14L10.68 11.08L3.97 11.08zM13.31 11.08L13.14 11.14L13.08 11.31L13.09 19.34L13.29 19.51L20.11 11.42L20.17 11.25L20.01 11.08zM14.84 4.52L14.78 4.78L16.62 8.87L20.45 8.92L20.61 8.86L20.66 8.73L19.05 5.4L18.48 4.79L18.14 4.61L17.52 4.49zM3.38 8.85L3.57 8.92L7.41 8.87L9.22 4.78L9.22 4.58L9.07 4.49L6.56 4.49L5.72 4.67L5.13 5.15L3.35 8.67zM9.94 8.75L10.16 8.92L13.89 8.91L14.05 8.79L14.04 8.64L12.29 4.63L12.17 4.5L11.83 4.5z"/>',
  Packs10:   '<path fill-rule="evenodd" d="M2.03 15.92L2.33 15.26L3.29 14.54L3.49 14.14L3.33 13.72L2.33 12.96L2.02 12.28L2.05 11.62L2.29 11.1L2.75 10.65L3.33 10.28L3.49 9.91L3.33 9.49L2.64 9.03L2.21 8.54L2 7.87L2.2 7.01L2.76 6.41L11.19 1.5L11.99 1.3L12.8 1.49L21.17 6.37L21.8 7.03L22 7.68L21.85 8.43L21.73 8.63L21.32 9.07L20.66 9.5L20.51 9.92L20.66 10.28L21.27 10.66L21.72 11.11L21.97 11.76L21.98 12.16L21.73 12.86L21.32 13.29L20.66 13.72L20.51 14.14L20.66 14.51L21.36 14.97L21.8 15.48L22 16.22L21.82 16.96L21.18 17.62L12.8 22.51L12.04 22.7L11.2 22.51L2.83 17.63L2.19 16.96L2.02 16.51zM3.4 16.28L3.56 16.46L11.77 21.24L12 21.31L12.23 21.24L20.43 16.46L20.6 16.22L20.43 16L18.93 15.13L18.76 15.12L12.91 18.5L12.25 18.72L11.92 18.74L11.08 18.5L5.33 15.14L5.03 15.14L3.56 16zM3.4 11.94L3.42 12.09L3.56 12.23L11.77 17.01L12 17.08L12.23 17.01L20.43 12.23L20.6 11.99L20.43 11.77L18.93 10.9L18.76 10.89L12.91 14.27L11.92 14.51L11.08 14.27L5.33 10.91L5.03 10.91zM3.4 7.78L3.56 8L11.77 12.79L12 12.85L12.23 12.79L20.43 8L20.6 7.77L20.43 7.54L12.02 2.69L11.76 2.76L3.53 7.57z"/>',
  Packs100:  '<path fill-rule="evenodd" d="M3.36 10.65L4.13 8.71L4.82 7.47L6.4 5.32L7.98 3.68L9.18 2.64L11.33 1.15L12.02 1L12.67 1.16L13.9 1.93L15.49 3.2L16.87 4.53L18.2 6.06L19.7 8.37L20.23 9.5L20.72 10.92L21.07 12.75L21.13 13.55L21.05 15.1L20.63 16.87L20.13 18.04L19.18 19.51L17.98 20.77L16.58 21.77L15.08 22.47L13.2 22.92L11.36 22.98L9.44 22.63L7.9 22.03L6.4 21.08L5.57 20.35L4.79 19.47L3.84 17.97L3.2 16.3L2.94 14.98L2.88 13.42L3.05 11.91zM4.46 12.08L4.29 13.55L4.35 14.89L4.56 15.89L5.35 17.78L5.87 18.55L6.52 19.29L7.32 20L8.56 20.77L9.92 21.3L10.93 21.51L13.09 21.51L14.57 21.14L15.91 20.52L17.07 19.68L18.08 18.61L18.88 17.36L19.43 15.96L19.7 14.37L19.66 12.87L19.37 11.37L18.89 9.97L18 8.26L17.04 6.88L15.88 5.54L14.59 4.3L13.1 3.11L11.99 2.44L11.19 2.91L8.99 4.68L7.5 6.22L6.66 7.27L5.43 9.29L4.94 10.4zM8.77 19.01L8.52 18.2L8.47 17.56L8.63 16.33L8.85 15.63L9.71 14.08L11.03 12.64L11.7 12.22L12.11 12.18L12.54 12.31L13.69 13.34L14.74 14.78L15.17 15.69L15.47 16.85L15.53 17.67L15.43 18.45L15 19.47L14.44 20.17L13.89 20.59L13.41 20.85L12.69 21.07L11.93 21.14L10.72 20.9L10.1 20.59L9.44 20.04zM10.86 18.17L11.34 18.7L11.75 18.87L12.2 18.87L12.69 18.69L13.18 18.09L13.25 17.21L13.05 16.45L12.79 15.9L12 14.83L11.54 15.38L10.95 16.43L10.73 17.54z"/>',
  Packs1000: '<path fill-rule="evenodd" d="M3.98 4.61L4.26 4.18L4.7 3.8L5.17 3.57L5.77 3.47L18.21 3.47L18.78 3.56L19.29 3.8L19.9 4.42L20.18 5.19L20.22 9.35L20.06 10.11L19.64 10.75L19.1 11.16L15.71 12.7L15.51 12.88L15.48 13.3L15.86 13.87L16.28 14.88L16.44 15.87L16.34 17.09L15.93 18.18L15.52 18.81L14.95 19.41L14.2 19.95L13.22 20.37L12.28 20.52L11.45 20.5L10.71 20.34L10.01 20.06L9.45 19.73L8.47 18.79L8.17 18.36L7.71 17.27L7.56 16.3L7.72 14.89L8.09 13.97L8.52 13.29L8.54 12.99L8.29 12.7L4.81 11.11L4.47 10.87L4.09 10.41L3.86 9.91L3.78 9.38L3.81 5.23zM4.91 5.29L4.88 9.36L5.06 9.89L5.36 10.15L9.62 12.1L10.05 12.57L10.11 12.94L10 13.33L9.06 14.48L8.75 15.26L8.66 15.79L8.77 16.97L9.34 18.12L9.71 18.53L10.43 19.04L11.04 19.29L12.14 19.43L12.92 19.3L13.59 19.03L14.23 18.58L14.65 18.13L14.95 17.68L15.26 16.87L15.34 15.88L15.2 15.11L14.9 14.4L13.98 13.29L13.89 12.86L14 12.47L14.41 12.08L18.55 10.2L19.03 9.72L19.12 9.33L19.08 5.27L18.97 5.02L18.73 4.75L18.12 4.57L5.8 4.57L5.29 4.73zM12.07 12.61L11.62 12.54L9.58 11.61L9.3 11.4L9.12 11.1L9.11 5.68L9.41 5.19L9.82 5.02L14.24 5.03L14.73 5.34L14.9 5.74L14.86 11.14L14.45 11.59zM10.62 6.11L10.34 6.24L10.21 6.52L10.22 10.52L10.47 10.81L11.85 11.43L12.11 11.44L13.57 10.78L13.78 10.52L13.8 6.45L13.65 6.23L13.41 6.13zM12.57 18.95L11.98 19.01L11.39 18.94L10.33 18.48L9.56 17.69L9.13 16.66L9.13 15.51L9.56 14.48L10.33 13.68L11.42 13.22L12.57 13.22L13.6 13.64L14.4 14.42L14.67 14.91L14.86 15.51L14.86 16.69L14.4 17.75L13.6 18.53zM12.68 17.76L13.26 17.38L13.66 16.81L13.81 16.09L13.66 15.35L13.26 14.79L12.68 14.4L11.99 14.27L11.27 14.42L10.7 14.82L10.32 15.4L10.18 16.1L10.32 16.77L10.7 17.35L11.27 17.75L11.99 17.9z"/>',
  Collector: '<path fill-rule="evenodd" d="M2.25 7.77L2.38 7.3L2.65 6.82L3.13 6.32L3.76 6L4.72 5.91L5.48 6.16L6.09 6.65L6.5 7.33L6.62 7.94L6.81 8.19L7.79 8.63L8.19 8.61L9.97 6.19L9.99 5.94L9.79 5.23L9.8 4.71L10.05 3.88L10.38 3.45L10.79 3.1L11.34 2.85L11.87 2.76L12.47 2.81L13.03 3.02L13.53 3.38L13.91 3.87L14.18 4.71L14.16 5.34L13.98 5.94L14.02 6.24L15.59 8.44L15.83 8.63L16.18 8.63L17.2 8.15L17.73 6.84L18.29 6.3L19.04 5.94L19.78 5.91L20.34 6.04L20.88 6.34L21.37 6.86L21.62 7.3L21.75 7.9L21.7 8.6L21.28 9.46L20.77 9.93L20.23 10.21L20.07 10.48L19.34 15.08L19.13 15.8L18.71 16.58L18.73 16.84L19.04 17.5L19.1 17.92L19.08 19.84L18.97 20.23L18.55 20.82L17.79 21.21L6.54 21.24L5.99 21.14L5.55 20.91L5.17 20.52L4.93 19.93L4.92 17.68L5.28 16.61L4.69 15.34L3.9 10.49L3.75 10.24L3.23 9.94L2.65 9.39L2.32 8.73zM17.45 19.98L17.73 19.87L17.84 19.59L17.83 17.83L17.73 17.65L17.54 17.55L6.55 17.54L6.32 17.6L6.17 17.83L6.17 19.68L6.27 19.87L6.45 19.97zM3.5 8.23L3.71 8.7L3.99 8.94L4.65 9.22L5.04 9.71L5.91 15.01L6.13 15.53L6.54 15.95L6.93 16.14L7.43 16.22L16.55 16.22L17.06 16.14L17.43 15.95L17.8 15.6L18.1 14.87L18.91 9.76L19.3 9.23L20.04 8.9L20.31 8.65L20.49 8.01L20.36 7.62L20.08 7.32L19.7 7.16L19.08 7.28L18.78 7.54L18.64 7.84L18.52 8.63L18.15 9.12L16.13 10.04L15.75 10.09L15.33 9.99L14.89 9.63L12.7 6.57L12.61 5.91L12.89 5.24L12.92 4.8L12.66 4.3L12.21 4.05L11.94 4.02L11.49 4.16L11.16 4.5L11.05 4.79L11.08 5.24L11.36 5.91L11.27 6.57L9.08 9.63L8.72 9.95L8.29 10.09L7.84 10.04L5.83 9.13L5.46 8.65L5.32 7.8L5.16 7.52L4.87 7.27L4.57 7.17L4.11 7.21L3.72 7.49L3.54 7.81z"/>',
};
const HOW_TO = ' Click or press Enter to open it, click a badge (or use the arrow keys) to take it out and read about it, drag to look around, Escape to put it back.';
const SETS = {
  kanto: {
    order:KANTO_ORDER, info:KANTO_INFO, icon:KANTO_ICON, fields:['gym', 'type', 'leader', 'text', 'accent'],
    model:'kanto_case.min.glb', aria:'A purple leather case holding Kanto gym badges.' + HOW_TO,
    eyebrow:I => `${I.gym} Gym · ${I.type}`, title:(n, I) => `${n} Badge`, metaLabel:'Gym leader', meta:I => I.leader,
    count:(got, all) => `${got} of ${all} Kanto badges`,
  },
  achievements: {
    order:ACH_ORDER, info:ACH_INFO, icon:ACH_ICON, fields:['title', 'group', 'how', 'text', 'accent', 'rarity'],
    model:'achievements_case.min.glb', aria:'A purple leather case holding achievement badges.' + HOW_TO,
    slab:true,                                       // the card in Slabcash's own style (Slab DS), with its rarity tag
    equip:true,                                      // an Equip button: the badge a member shows on their profile
    eyebrow:I => I.group, title:(n, I) => I.title, metaLabel:null, meta:null,   // the description says why it was earned
    count:(got, all) => `${got} of ${all} badges`,
  },
};
const DATE_RE = /^\d{4}-\d{2}-\d{2}$/;
// data -> {trainer, locale, info}: with no badge list every badge shows its demo date; with a list,
// a badge that is missing or has no valid earned date is not earned yet (its pocket stands empty)
function normalize(data, SET) {
  const d = data && typeof data === 'object' ? data : {};
  const list = d.badges && typeof d.badges === 'object' ? d.badges : null;
  const info = {};
  for (const n of SET.order) {
    const own = list ? (list[n] && typeof list[n] === 'object' ? list[n] : {}) : {};
    const merged = {...SET.info[n]};
    for (const k of SET.fields) if (typeof own[k] === 'string' && own[k]) merged[k] = own[k];
    merged.earned = list ? (typeof own.earned === 'string' && DATE_RE.test(own.earned) ? own.earned : null) : SET.info[n].earned;
    const lv = typeof own.level === 'number' ? LEVELS[own.level - 1] : typeof own.level === 'string' ? own.level.trim().toLowerCase() : null;
    merged.level = LEVEL[lv] ? lv : LEVEL[merged.level] ? merged.level : RARITY_LEVEL[merged.rarity] ?? null;
    // its edition, after the user: "badges are limited, for example beta tester only has 50 people that have the
    // badge, you should see which number you are in receiving it".  limit: how many can ever be given out (none:
    // open-ended); holders: how many members have one; number: which one this member received (only once earned).
    // With a badge list, only what the data says (no demo numbers mixed into real ones).
    for (const k of ['number', 'holders', 'limit']) {
      const v = Math.floor(Number(list ? own[k] : SET.info[n][k]));
      merged[k] = v > 0 ? v : null;
    }
    if (!merged.earned) merged.number = null;
    if (merged.limit && merged.holders > merged.limit) merged.holders = merged.limit;
    info[n] = merged;
  }
  const name = d.trainer && typeof d.trainer.name === 'string' && d.trainer.name.trim() ? d.trainer.name.trim() : 'Trainer';
  // the badge the member has equipped (shown on their profile): one of the set's, and earned
  const equipped = typeof d.equipped === 'string' && info[d.equipped]?.earned ? d.equipped : null;
  return {trainer:{name}, locale:typeof d.locale === 'string' ? d.locale : 'en-US', info, equipped};
}

// ------------------------------------------------------------------ the viewer: one per element
function mount(host, shadow, opts) {
  const W = 11.34, D = 6.14, HB = 0.9, HL = 0.62, TOP = HB + HL;   // case (build_case.py; 1 unit = 1.5 cm)
  const LID_OPEN = -102 * Math.PI / 180;
  const REDUCED = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const COARSE = matchMedia('(pointer: coarse)').matches;
  const BG = new THREE.Color(0x0f0c15);             // the page can restyle it: kanto-case { --kc-bg: … }
  try { const css = getComputedStyle(host).getPropertyValue('--kc-bg').trim(); if (css) BG.setStyle(css); } catch (_) {}
  const V3 = THREE.Vector3, Q = THREE.Quaternion, $ = id => shadow.getElementById(id);
  const clamp = THREE.MathUtils.clamp, lerp = THREE.MathUtils.lerp;
  const damp = (dt, k) => 1 - Math.exp(-dt * k);
  const emit = (type, detail) => host.dispatchEvent(new CustomEvent(type, {detail, bubbles:true, composed:true}));
  const SET = SETS[opts.set] || SETS.kanto, ORDER = SET.order, ICON = SET.icon;
  let DATA = normalize(opts.data, SET), disposed = false;
  const earned = n => !!DATA.info[n].earned;
  const fmtDate = s => { const [y, m, d] = s.split('-').map(Number);
    try { return new Intl.DateTimeFormat(DATA.locale, {day:'numeric', month:'long', year:'numeric'}).format(new Date(y, m - 1, d)); }
    catch (_) { return s; } };
  const fmtShort = s => { const [y, m, d] = s.split('-').map(Number);
    try { return new Intl.DateTimeFormat(DATA.locale, {day:'numeric', month:'short', year:'numeric'}).format(new Date(y, m - 1, d)); }
    catch (_) { return s; } };

  const canvas = $('stage');
  canvas.setAttribute('aria-label', SET.aria);
  const size = {w:Math.max(1, host.clientWidth), h:Math.max(1, host.clientHeight)};
  const LAYOUT = {mode:'below', spot:null};          // the badge in the card's window, or the card beside it on short wide boxes
  const cardEl = $('card'), cardBadge = $('cardBadge'), cardProfile = $('cardProfile');
  cardEl.classList.toggle('slab', !!SET.slab);
  if (SET.equip) $('cProfile').className = 'link';   // the set's one action is Equip; the profile stays a quiet link
  function cardLayout() {
    const {w, h} = size;
    LAYOUT.mode = (h < 560 && w > h * 1.25) || w > h * 2.1 ? 'side' : 'below';
    cardEl.dataset.mode = LAYOUT.mode;
  }
  // where the card's window sits on screen, once the card holds a badge's text (the card's height follows the text):
  // its centre and the radius the badge should fill, in pixels.  Layout sizes only, so the card's entrance
  // animation does not move it
  function measureHole() {
    if (LAYOUT.mode !== 'below') return null;
    const hole = $('cHole'), top = size.h / 2 - cardEl.offsetHeight / 2 + cardEl.clientTop + hole.offsetTop;
    return {x:size.w / 2, y:top + hole.offsetHeight * 0.52, r:hole.offsetHeight * 0.35};
  }
  const renderer = new THREE.WebGLRenderer({canvas, antialias:false, powerPreference:'high-performance'});
  const perf = {n:0, t:0, level:0};                  // drops ambient occlusion, then resolution, on slow GPUs
  const dpr = () => Math.min(devicePixelRatio, perf.level >= 2 ? 1 : COARSE ? 1.5 : 2);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.NeutralToneMapping;
  renderer.toneMappingExposure = 1.1;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  const ANISO = renderer.capabilities.getMaxAnisotropy();

  const scene = new THREE.Scene();
  scene.background = BG.clone();
  scene.fog = new THREE.Fog(BG.clone(), 40, 90);
  const camera = new THREE.PerspectiveCamera(30, 1, 0.2, 400);

  const composer = new EffectComposer(renderer, new THREE.WebGLRenderTarget(1, 1, {type:THREE.HalfFloatType, samples:4}));
  composer.addPass(new RenderPass(scene, camera));
  const gtao = new GTAOPass(scene, camera, 1, 1);
  gtao.output = GTAOPass.OUTPUT.Default;
  gtao.blendIntensity = 0.9;
  gtao.updateGtaoMaterial({radius:0.5, distanceExponent:1.4, thickness:0.6, scale:1.0, samples:16, distanceFallOff:1.0, screenSpaceRadius:false});
  gtao.updatePdMaterial({lumaPhi:10, depthPhi:2, normalPhi:3, radius:5, radiusExponent:1, rings:2, samples:16});
  composer.addPass(gtao);
  composer.addPass(new OutputPass());

  // ---------------------------------------------------------------- light: studio HDRI plus a shadow-casting key
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environmentIntensity = 1.7;
  const key = new THREE.DirectionalLight(0xfff3e8, 2.6);
  key.position.set(-6, 15, 9);
  key.castShadow = true;
  key.shadow.mapSize.setScalar(COARSE ? 2048 : 4096);
  Object.assign(key.shadow.camera, {left:-11, right:11, top:11, bottom:-11, near:2, far:45});
  key.shadow.bias = -0.00012;
  key.shadow.normalBias = 0.02;
  scene.add(key, key.target);
  const rim = new THREE.DirectionalLight(0xd6ccff, 0.8);
  rim.position.set(8, 7, -12);
  scene.add(rim);
  const floor = new THREE.Mesh(new THREE.CircleGeometry(220, 96), new THREE.MeshStandardMaterial({color:0x2b2733, roughness:0.86, metalness:0}));
  floor.rotation.x = -Math.PI / 2;
  floor.position.y = -0.002;
  floor.receiveShadow = true;
  scene.add(floor);

  const UP = new Map();
  function physical(m) {                              // clear coat and sheen need the physical material
    if (m.isMeshPhysicalMaterial) return m;
    if (!UP.has(m)) {
      const p = new THREE.MeshPhysicalMaterial();
      THREE.MeshStandardMaterial.prototype.copy.call(p, m);
      p.defines = {STANDARD:'', PHYSICAL:''};
      UP.set(m, p);
    }
    return UP.get(m);
  }
  // see-through gemstones, foil-backed by the polished silver they sit on, like real jewellery:
  // refraction, colour that deepens with depth, and a touch of fire (dispersion)
  const STONE = {        // colour, index of refraction, dispersion (20 / Abbe number), depth for the full colour
    diamond:  ['#f3f6ff', 2.33, 0.36, 4.0],
    smoky:    ['#7a7782', 1.54, 0.29, 0.5],
    ruby:     ['#ff1626', 1.77, 0.28, 0.6],
    garnet:   ['#8a0618', 1.79, 0.3, 0.22],
    pink:     ['#ff2a8e', 1.77, 0.28, 0.5],
    sapphire: ['#1f5bff', 1.77, 0.28, 0.45],
    aqua:     ['#3cc0ff', 1.62, 0.3, 0.5],
    emerald:  ['#00b056', 1.58, 0.36, 0.5],
    peridot:  ['#93dc2c', 1.65, 0.3, 0.45],
    citrine:  ['#ffd51c', 1.55, 0.3, 0.6],
    topaz:    ['#ff6c14', 1.62, 0.3, 0.7],
    amethyst: ['#a63de4', 1.54, 0.3, 0.5],
    ice:      ['#bfe6ff', 1.9, 0.38, 1.2],
    // the achievement set's crystals: Slabcash brand colours (Slab DS colour primitives)
    violet:   ['#632dda', 1.54, 0.3, 0.5],
    cyan:     ['#0bffde', 1.6, 0.3, 0.5],
    lilac:    ['#df9cff', 1.6, 0.3, 0.5],
    jade:     ['#22a447', 1.58, 0.36, 0.5],
    cherry:   ['#ff3d43', 1.77, 0.28, 0.6],
    // the cloisonne achievement badges' stones (Uncommon and up): deep jewel tones, each badge one hue,
    // a paler or deeper stone of the same hue where a cell is lit or shaded
    amethystmid:     ['#b545ee', 1.54, 0.3, 0.5],  amethystlight:   ['#d49bff', 1.54, 0.3, 0.5],
    aquamarinemid:   ['#1fb6d6', 1.58, 0.3, 0.5],  aquamarinelight: ['#8fe3f5', 1.58, 0.3, 0.5],
    tourmalinemid:   ['#ea2f86', 1.62, 0.3, 0.5],  tourmalinelight: ['#ff78b6', 1.62, 0.3, 0.5],
    tourmalinedark:  ['#b01564', 1.62, 0.3, 0.5],
    emeraldmid:      ['#00c070', 1.58, 0.36, 0.5],
    rubymid:         ['#ff1636', 1.77, 0.28, 0.6], rubylight:       ['#ff5a6e', 1.77, 0.28, 0.6],
  };
  const GEM = {
    KB_Boulder_NW:'diamond', KB_Boulder_W:'diamond', KB_Boulder_Center:'smoky', KB_Boulder_N:'smoky', KB_Boulder_NE:'smoky',
    KB_Boulder_E:'smoky', KB_Boulder_SE:'smoky', KB_Boulder_S:'smoky', KB_Boulder_SW:'smoky',
    KB_Cascade_Blue:'sapphire', KB_Soul_Pink:'pink', KB_Volcano_Red:'ruby', KB_Volcano_DarkRed:'garnet',
    KB_Earth_Dark:'emerald', KB_Earth_Light:'peridot', KB_Rainbow_CenterBlue:'sapphire',
    KB_Rainbow_N:'ruby', KB_Rainbow_NE:'topaz', KB_Rainbow_E:'citrine', KB_Rainbow_SE:'emerald',
    KB_Rainbow_S:'peridot', KB_Rainbow_SW:'aqua', KB_Rainbow_W:'sapphire', KB_Rainbow_NW:'amethyst',
  };
  const CABOCHON = new Set(['KB_Soul_Pink', 'KB_Cascade_Blue']);   // tall domes: shallow refraction, or they bend the view out to the lining
  const gemOf = name => {
    if (GEM[name]) return GEM[name];
    if (/^KB_Thunder_(Table|N|NE|E|SE|S|SW|W|NW)$/.test(name)) return 'topaz';
    const g = /^KB_(?:Gem|Crystal)_([A-Za-z]+)$/.exec(name)?.[1].toLowerCase();   // the achievement set names its stones
    return g && STONE[g] ? g : null;
  };
  const METAL = /^KB_(Silver|Gold|Bronze|RoseGold|Cobalt|Mint|Tangerine|Grape|Scarlet|Lime)$/;
  // the octagon badges' crystals: full step-cut stones over a satin plate, colour reached in about their own depth
  const CRYSTAL_DEPTH = {diamond:3, ice:0.45, amethyst:0.16, sapphire:0.14, emerald:0.13, ruby:0.075, citrine:0.2, pink:0.3,
                         violet:0.22, cyan:0.2, lilac:0.3, jade:0.13, cherry:0.075,
                         amethystmid:0.14, amethystlight:0.3, aquamarinemid:0.2, aquamarinelight:0.4,
                         tourmalinemid:0.14, tourmalinelight:0.3, tourmalinedark:0.09, emeraldmid:0.17,
                         rubymid:0.075, rubylight:0.2};
  // a crystal's own tint where it differs from the set's stone (the pink is a lighter, candy pink: clear of the ruby)
  // (Slab's violet turns blue through a full stone, so its tint starts redder and lighter)
  const CRYSTAL_HEX = {pink:'#ff3d9e', violet:'#a578ff'}, CRYSTAL_WHITE = {ruby:0.08, pink:0.3, cherry:0.08, rubymid:0.08, rubylight:0.15};
  const WHITE = new THREE.Color(1, 1, 1);
  // the metal plate under the stones is engine-turned (a fine wavy sunburst, as under real
  // translucent enamel), so you see the engraving through the colour; the reverse stays plain
  const engravedOf = {};
  function engravedMetal(m, name) {
    if (engravedOf[name]) return engravedOf[name];
    const engraved = engravedOf[name] = m.clone();
    engraved.name = name + '_Engraved';
    const VARY = 'varying vec3 vKcPos; varying vec3 vKcNrm; varying vec3 vKcX; varying vec3 vKcZ;';
    engraved.onBeforeCompile = sh => {
      sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\n' + VARY)
        .replace('#include <begin_vertex>', `#include <begin_vertex>
          vKcPos = position; vKcNrm = normal;
          vKcX = normalize(normalMatrix * vec3(1., 0., 0.)); vKcZ = normalize(normalMatrix * vec3(0., 0., 1.));`);
      sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\n' + VARY)
        .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
          if (vKcNrm.y > 0.5) {                    // the face under the stones (badge front is local +Y)
            float a = atan(vKcPos.z, vKcPos.x), r = length(vKcPos.xz);
            float ph = a * 160.0 + 2.5 * sin(r * 10.0);
            float k = 0.1 * clamp(1.5 - fwidth(ph) * 0.9, 0.0, 1.0) * smoothstep(0.03, 0.12, r);   // fades out before it can alias
            normal = normalize(normal + (cos(a) * vKcZ - sin(a) * vKcX) * sin(ph) * k);
          }`);
    };
    engraved.customProgramCacheKey = () => 'kc-engraved';
    return engraved;
  }
  // holographic silver (the Common achievement badges, KB_Holo): a pale, polished grey whose reflections
  // run through the rainbow, like a holo foil.  The colour is fixed to the surface (its place on the badge)
  // and turns with the reflection, so it slides across the facets as the badge tilts or the view moves;
  // the brightness stays the metal's own, only the hue is laid on
  // flaws shared by every badge ("make sure there is slight wear, scratches, and imperfections on every gem"):
  // value noise, and hairline scratches: short straight lines at random angles, a few longer, kept to their
  // own cells so they stay sparse, antialiased so they hold up small in the tray
  // The value noise (random values on a lattice, smoothly blended) reads its lattice from a small texture rather than
  // hashing eight corners in the shader: the same kind of noise, one texture read instead of eight hashes.  The
  // stones call it about thirty times, and computed in place Chrome on Windows took seconds to compile it (3.6 s for
  // the crystals' shader on an Intel laptop GPU; 1 s this way).  Each texel holds layer z in red and layer z + 1 in
  // green, layer z + 1 being the same field moved by (37, 17), so one bilinear read gives both layers.
  const NOISE = (() => {
    const N = 256, h = new Uint8Array(N * N), d = new Uint8Array(N * N * 2);
    let s = 0x2545f491;                                  // xorshift: any even spread of values does
    for (let i = 0; i < h.length; i++) { s ^= s << 13; s ^= s >>> 17; s ^= s << 5; h[i] = s >>> 24; }
    for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
      d[(y * N + x) * 2] = h[y * N + x];
      d[(y * N + x) * 2 + 1] = h[((y + 17) & 255) * N + ((x + 37) & 255)];
    }
    const t = new THREE.DataTexture(d, N, N, THREE.RGFormat, THREE.UnsignedByteType);
    Object.assign(t, {wrapS:THREE.RepeatWrapping, wrapT:THREE.RepeatWrapping, minFilter:THREE.LinearFilter,
                      magFilter:THREE.LinearFilter, generateMipmaps:false, needsUpdate:true});
    return t;
  })();
  const KC_NOISE = `
          uniform sampler2D kcNoiseTex;
          float kcHash(vec3 p) { p = fract(p * 0.3183099 + 0.1); p *= 17.0; return fract(p.x * p.y * p.z * (p.x + p.y + p.z)); }
          float kcNoise(vec3 x) {
            vec3 i = floor(x), f = fract(x); f = f * f * (3.0 - 2.0 * f);
            vec2 rg = texture2D(kcNoiseTex, (mod(i.xy + vec2(37.0, 17.0) * i.z, 256.0) + f.xy + 0.5) / 256.0).rg;
            return mix(rg.x, rg.y, f.z);
          }
          float kcFbm(vec3 p) { return 0.5 * kcNoise(p) + 0.25 * kcNoise(p * 2.03 + 11.0) + 0.125 * kcNoise(p * 4.1 + 23.0) + 0.125 * kcNoise(p * 8.3 + 37.0); }
          float kcScratch(vec3 p, float seed) {
            float s = 0.0;
            for (int k = 0; k < 4; k++) {
              float sc = k < 2 ? 2.4 : 1.1;
              vec2 q = p.xz * sc + vec2(float(k) * 0.37, float(k) * 0.61), cell = floor(q), f = fract(q) - 0.5;
              float h1 = kcHash(vec3(cell, seed + float(k) * 7.0)), h2 = kcHash(vec3(cell + 17.0, seed + float(k))),
                    h3 = kcHash(vec3(cell - 5.0, seed + 3.0 + float(k)));
              float a = h2 * 6.2832;
              vec2 dir = vec2(cos(a), sin(a)), c = (vec2(h3, fract(h3 * 7.13)) - 0.5) * 0.24;
              float dist = abs(dot(f - c, vec2(-dir.y, dir.x))) / sc, along = abs(dot(f - c, dir));
              float len = 0.12 + 0.12 * fract(h1 * 13.7), wv = 0.0008 + 0.0012 * fract(h2 * 5.3);
              float line = (1.0 - smoothstep(wv, wv + min(fwidth(dist), 0.01), dist)) * (1.0 - smoothstep(len * 0.6, len, along));
              s = max(s, line * step(0.58, h1) * (0.4 + 0.6 * fract(h3 * 3.1)));
            }
            return s;
          }`;
  function seedOf(name) {                                 // each badge its own flaws, from its name
    let h = 7;
    for (const c of name) h = (h * 31 + c.charCodeAt(0)) % 100003;
    return new V3(h % 97, (h >> 3) % 89, (h >> 6) % 83).multiplyScalar(0.37);
  }
  const HOLO_AMT = 0.26;
  function holoMetal(m) {
    const seed = seedOf(m.userData.kcTag || m.name);
    m.onBeforeCompile = sh => {
      sh.uniforms.kcSeed = {value:seed};
      sh.uniforms.kcNoiseTex = {value:NOISE};
      sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nattribute vec3 kcEdge;\nvarying vec3 vKcHP, vKcE;')
        .replace('#include <begin_vertex>', '#include <begin_vertex>\nvKcHP = position; vKcE = kcEdge;');
      sh.fragmentShader = sh.fragmentShader.replace('#include <common>', `#include <common>
          varying vec3 vKcHP, vKcE; uniform vec3 kcSeed;
          ${KC_NOISE}
          vec3 kcHue(float h) { return clamp(abs(mod(h * 6.0 + vec3(0.0, 4.0, 2.0), 6.0) - 3.0) - 1.0, 0.0, 1.0); }`)
        .replace('#include <roughnessmap_fragment>', `#include <roughnessmap_fragment>
          // handled, not new: hairline scratches, duller thumb patches, and the edges rubbed back to bare silver
          float kcEd = vKcE.x + vKcE.y + vKcE.z > 0.0 ? min(min(vKcE.x, vKcE.y), vKcE.z) : 1e3;
          float kcWear = smoothstep(0.024, 0.005, kcEd) * smoothstep(0.3, 0.6, kcNoise((vKcHP + kcSeed) * 14.0));
          float kcScr = kcScratch(vKcHP, kcSeed.x);
          roughnessFactor = clamp(roughnessFactor + 0.1 * smoothstep(0.6, 0.82, kcFbm((vKcHP + kcSeed) * vec3(2.6, 6.0, 2.6) + 5.0))
                                  + 0.15 * kcScr + 0.1 * kcWear, 0.0, 1.0);`)
        .replace('vec3 outgoingLight = totalDiffuse + totalSpecular + totalEmissiveRadiance;', `{
          vec3 rw = inverseTransformDirection(reflect(-normalize(vViewPosition), normal), viewMatrix);
          float h = dot(vKcHP, vec3(0.9, 0.55, 0.75)) * 0.85 + dot(rw, vec3(0.8, 0.45, -0.6)) * 0.7;
          vec3 tint = mix(vec3(1.0), kcHue(fract(h)), ${HOLO_AMT.toFixed(2)});
          tint /= mix(1.0, dot(tint, vec3(0.2126, 0.7152, 0.0722)), 0.75);    // hue only, not brightness
          tint = mix(tint, vec3(1.0), 0.75 * kcWear);                         // the rainbow film worn through at the edges
          totalSpecular *= tint * (1.0 + 0.1 * kcScr);
        }
        vec3 outgoingLight = totalDiffuse + totalSpecular + totalEmissiveRadiance;`);
    };
    m.customProgramCacheKey = () => 'kc-holo';
  }
  // the ring round every achievement badge (KB_Ring_*): polished metal, its colour the badge's level (paintLevels).
  // Handled, not new ("maybe also some imperfections on the ring around"), kept slight: hairline scratches, its
  // edges rubbed back to bright metal, a few tiny dings, duller thumb patches, and a faint tarnish in patches on the
  // flats, strongest on bronze, less on iron, hardly any on gold (kcTarnish, from the level)
  function ringMetal(m) {
    const seed = seedOf((m.userData.kcTag || m.name) + '_Ring');
    m.userData.kcTarnish ??= {value:0.5};
    m.onBeforeCompile = sh => {
      sh.uniforms.kcSeed = {value:seed};
      sh.uniforms.kcNoiseTex = {value:NOISE};
      sh.uniforms.kcTarnish = m.userData.kcTarnish;
      sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vKcRP;')
        .replace('#include <begin_vertex>', '#include <begin_vertex>\nvKcRP = position;');
      sh.fragmentShader = sh.fragmentShader.replace('#include <common>', `#include <common>
          varying vec3 vKcRP; uniform vec3 kcSeed; uniform float kcTarnish;
          ${KC_NOISE}`)
        .replace('#include <roughnessmap_fragment>', `#include <roughnessmap_fragment>
          float kcScr = kcScratch(vKcRP, kcSeed.x);
          // rubbed back to bright metal where a ring takes the knocks: its eight corners, and a little along the
          // crest of its dome (the ring is round in section, so these come from where the point is, not from edges)
          float kcK = abs(fract((atan(vKcRP.z, vKcRP.x) - 0.3927) / 0.7854 + 0.5) - 0.5);     // 0 at a corner
          float kcRub = max(smoothstep(0.06, 0.0, kcK), 0.5 * smoothstep(0.062, 0.069, abs(vKcRP.y)))
                        * smoothstep(0.3, 0.6, kcNoise((vKcRP + kcSeed) * 30.0));
          float kcTarn = kcTarnish * smoothstep(0.45, 0.78, kcFbm((vKcRP + kcSeed) * 9.0 + 2.0)) * (1.0 - kcRub);
          float kcPit = smoothstep(0.8, 0.9, kcNoise((vKcRP + kcSeed) * 60.0 + 9.0));
          diffuseColor.rgb = mix(diffuseColor.rgb, diffuseColor.rgb * vec3(0.62, 0.56, 0.5), 0.7 * kcTarn);   // tarnish: darker, warmer
          diffuseColor.rgb *= 1.0 + 0.1 * kcRub;                                                              // rubbed edges: bright metal
          roughnessFactor = clamp(roughnessFactor + 0.08 * smoothstep(0.6, 0.82, kcFbm((vKcRP + kcSeed) * vec3(2.6, 6.0, 2.6) + 5.0))
                                  + 0.28 * kcScr + 0.16 * kcTarn + 0.12 * kcPit - 0.04 * kcRub, 0.02, 1.0);`)
        .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
          // tiny dings: the surface dished in a little where the ring was knocked
          normal = normalize(normal + 0.22 * kcPit * (vec3(kcNoise(vKcRP * 160.0), kcNoise(vKcRP * 160.0 + 17.0), kcNoise(vKcRP * 160.0 + 31.0)) - 0.5));`);
    };
    m.customProgramCacheKey = () => 'kc-ring';
  }
  // fire: a cut stone throws coloured flashes.  Each crown facet (not the table) catches a colour from its
  // own tilt against the view, and the colour moves on as the badge turns, after the user's crystal-ball
  // reference; the flashes are brightest where the stone is already bright.
  // flaws ("add imperfections to the gems"): no real stone is perfect.  Inside, a scatter of pinpoint
  // crystals at three depths and a wispy veil (a healed fracture) seen down the bent view ray, so they sit in
  // the stone and shift against its surface as it turns, plus a faint unevenness in the colour; on the
  // surface, handled patches a touch duller and the slight waves of a hand polish.  All in the stone's own
  // space, so the flaws stay put as the badge moves
  const FIRE_AMT = 0.6;
  function fireCrystal(m) {
    const seed = seedOf(m.name);                          // each stone its own flaws
    m.onBeforeCompile = sh => {
      sh.uniforms.kcSeed = {value:seed};
      sh.uniforms.kcNoiseTex = {value:NOISE};
      sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nattribute vec3 kcEdge;\nvarying vec3 vKcON, vKcOP, vKcOV, vKcE;')
        .replace('#include <begin_vertex>', `#include <begin_vertex>
          vKcON = normal; vKcOP = position; vKcE = kcEdge;
          vKcOV = position - (inverse(modelMatrix) * vec4(cameraPosition, 1.0)).xyz;`);
      sh.fragmentShader = sh.fragmentShader.replace('#include <common>', `#include <common>
          varying vec3 vKcON, vKcOP, vKcOV, vKcE; uniform vec3 kcSeed;
          vec3 kcFireHue(float h) { return clamp(abs(mod(h * 6.0 + vec3(0.0, 4.0, 2.0), 6.0) - 3.0) - 1.0, 0.0, 1.0); }
          ${KC_NOISE}`)
        .replace('#include <roughnessmap_fragment>', `#include <roughnessmap_fragment>
          // worn edges ("maybe some wear on edges of the gems"): the facet edges rubbed pale and rough, wider in
          // places, with a few small chips, and broken into stretches, not a drawn outline
          float kcEd = vKcE.x + vKcE.y + vKcE.z > 0.0 ? min(min(vKcE.x, vKcE.y), vKcE.z) : 1e3;
          float kcNick = kcNoise((vKcOP + kcSeed) * 38.0);
          float kcW = 0.006 + 0.014 * kcNick * kcNick + 0.025 * smoothstep(0.8, 0.95, kcNoise((vKcOP + kcSeed) * 9.0));
          float kcWear = smoothstep(kcW, kcW * 0.3, kcEd) * smoothstep(0.25, 0.55, kcNoise((vKcOP + kcSeed) * 16.0 + 3.0));
          roughnessFactor = mix(roughnessFactor, 0.45, kcWear);
          float kcScr = kcScratch(vKcOP, kcSeed.x);          // hairline scratches across the facets
          roughnessFactor = mix(roughnessFactor, 0.3, kcScr);
          roughnessFactor = clamp(roughnessFactor + 0.14 * smoothstep(0.58, 0.8, kcFbm((vKcOP + kcSeed) * vec3(2.6, 6.0, 2.6) + 5.0))
                                  + 0.025 * kcNoise(vKcOP * 70.0), 0.0, 1.0);`)
        .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
          normal = normalize(normal + 0.018 * (vec3(kcNoise(vKcOP * 5.0), kcNoise(vKcOP * 5.0 + 17.0), kcNoise(vKcOP * 5.0 + 31.0)) - 0.5));`)
        .replace('#include <transmission_fragment>', `#include <transmission_fragment>
          {
            vec3 ro = refract(normalize(vKcOV), normalize(vKcON), 0.5);     // the view ray, bent into the stone
            float pin = 0.0;
            for (int k = 0; k < 3; k++) {
              vec3 q = vKcOP + kcSeed + ro * (0.025 + 0.025 * float(k));
              pin += smoothstep(0.9, 0.97, kcNoise(q * 11.0 + float(k) * 9.7)) * smoothstep(0.45, 0.7, kcNoise(q * 2.5 + 4.0));
            }
            vec3 q = vKcOP + kcSeed + ro * 0.04;      // a faint, soft wisp, not a crack
            float veil = smoothstep(0.07, 0.0, abs(kcFbm(q * 2.2 + 2.0) - 0.5)) * smoothstep(0.6, 0.8, kcNoise(q * 1.4 + 8.0));
            float lumT = dot(totalDiffuse, vec3(0.2126, 0.7152, 0.0722));
            totalDiffuse *= (1.0 - 0.6 * clamp(pin, 0.0, 1.0)) * mix(0.86, 1.06, kcFbm((vKcOP + kcSeed) * 1.8 + 13.0));
            totalDiffuse += veil * (0.03 + 0.16 * lumT) * mix(vec3(1.0), diffuseColor.rgb, 0.5);
            totalDiffuse = mix(totalDiffuse, (0.12 + 0.9 * lumT) * mix(vec3(1.0), diffuseColor.rgb, 0.35), 0.35 * kcWear);
            totalDiffuse += kcScr * (0.02 + 0.18 * lumT) * mix(vec3(1.0), diffuseColor.rgb, 0.4);
          }`)
        .replace('vec3 outgoingLight = totalDiffuse + totalSpecular + totalEmissiveRadiance;', `{
          vec3 fn = inverseTransformDirection(normalize(cross(dFdx(vViewPosition), dFdy(vViewPosition))), viewMatrix);   // the facet's own normal
          vec3 vw = inverseTransformDirection(normalize(vViewPosition), viewMatrix);
          float h = dot(fn, vec3(2.3, 3.1, 1.7)) + dot(vw, vec3(1.1, -0.7, 0.9)) * 1.6;
          float flash = pow(0.5 + 0.5 * sin(h * 9.0), 8.0) * (1.0 - smoothstep(0.97, 0.995, abs(normalize(vKcON).y)));
          float lum = dot(totalDiffuse + totalSpecular, vec3(0.2126, 0.7152, 0.0722));
          totalSpecular += kcFireHue(fract(h * 0.7)) * flash * ${FIRE_AMT.toFixed(2)} * (0.25 + lum);
        }
        vec3 outgoingLight = totalDiffuse + totalSpecular + totalEmissiveRadiance;`);
    };
    m.customProgramCacheKey = () => 'kc-fire';
  }
  // where a stone's facet edges are, for their wear: every point of a triangle gets its distance to each of the
  // triangle's sides that is a real edge of the cut (a crease, or the stone's rim), not a diagonal across a facet
  const edged = new WeakMap();
  function edgeDistances(geo) {
    if (edged.has(geo)) return edged.get(geo);
    const g = geo.index ? geo.toNonIndexed() : geo.clone(), P = g.attributes.position, n = P.count, FAR = 100;
    const a = new V3(), b = new V3(), c = new V3(), e1 = new V3(), e2 = new V3(), CREASE = Math.cos(THREE.MathUtils.degToRad(4));
    const keys = Array.from({length:n}, (_, i) => `${Math.round(P.getX(i) * 1e4)},${Math.round(P.getY(i) * 1e4)},${Math.round(P.getZ(i) * 1e4)}`);
    const side = (t, i) => { const k1 = keys[3 * t + (i + 1) % 3], k2 = keys[3 * t + (i + 2) % 3]; return k1 < k2 ? k1 + '|' + k2 : k2 + '|' + k1; };
    const normals = [], sides = new Map();
    for (let t = 0; t < n / 3; t++) {
      a.fromBufferAttribute(P, 3 * t); b.fromBufferAttribute(P, 3 * t + 1); c.fromBufferAttribute(P, 3 * t + 2);
      normals.push(e1.subVectors(b, a).cross(e2.subVectors(c, a)).normalize().clone());
      for (let i = 0; i < 3; i++) { const k = side(t, i); if (!sides.has(k)) sides.set(k, []); sides.get(k).push(t); }
    }
    const E = new Float32Array(n * 3);
    for (let t = 0; t < n / 3; t++) for (let i = 0; i < 3; i++) {     // i: the side opposite corner i
      const share = sides.get(side(t, i));
      const real = share.length < 2 || share.some(u => u !== t && normals[u].dot(normals[t]) < CREASE);
      a.fromBufferAttribute(P, 3 * t + i); b.fromBufferAttribute(P, 3 * t + (i + 1) % 3); c.fromBufferAttribute(P, 3 * t + (i + 2) % 3);
      const base = b.distanceTo(c), h = base > 1e-9 ? e1.subVectors(b, a).cross(e2.subVectors(c, a)).length() / base : 0;
      for (let v = 0; v < 3; v++) E[(3 * t + v) * 3 + i] = real ? (v === i ? h : 0) : FAR;
    }
    g.setAttribute('kcEdge', new THREE.BufferAttribute(E, 3));
    edged.set(geo, g);
    return g;
  }
  // an emblem or name set into a crystal's table lies on its surface, but three.js draws whatever is
  // behind a see-through surface as if it lay a full stone's depth down, so the glass would show
  // the relief a second time, shifted, like a ghost: the relief is left out of that (transmission) pass
  const ZERO = new THREE.Matrix4().makeScale(0, 0, 0);
  function surfaceRelief(o) {
    const keep = new THREE.Matrix4();
    let hidden = false;
    o.onBeforeRender = r => {
      const rt = r.getRenderTarget();
      if (rt && rt.texture.minFilter === THREE.LinearMipmapLinearFilter) { keep.copy(o.matrixWorld); o.matrixWorld.copy(ZERO); hidden = true; }
    };
    o.onAfterRender = () => { if (hidden) { o.matrixWorld.copy(keep); hidden = false; } };
  }
  // a slight shine: now and then a soft band of light slides across the badges, as when the case is
  // tipped under a lamp.  It runs across the view (left to right, on a slant), so in the tray it passes
  // from badge to badge, and it crosses a badge held up too; each facet catches it a little differently
  const SHINE = {dir:{value:new V3(1, 0, 0)}, pos:{value:1e4}, amt:{value:REDUCED ? 0 : 0.55}};
  const SHINE_EVERY = 7, SHINE_TAKES = 2.2, SHINE_W = 0.16;    // seconds between sweeps, a sweep's length, band (world units)
  const shone = new Set();
  function addShine(m) {
    if (shone.has(m) || REDUCED) return; shone.add(m);
    const prev = m.onBeforeCompile, key = m.customProgramCacheKey === THREE.Material.prototype.customProgramCacheKey ? '' : m.customProgramCacheKey();
    m.onBeforeCompile = (sh, r) => {
      if (prev && prev !== THREE.Material.prototype.onBeforeCompile) prev.call(m, sh, r);
      Object.assign(sh.uniforms, {kcShineDir:SHINE.dir, kcShinePos:SHINE.pos, kcShineAmt:SHINE.amt});
      sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vKcW;')
        .replace('#include <project_vertex>', '#include <project_vertex>\nvKcW = (modelMatrix * vec4(transformed, 1.0)).xyz;');
      sh.fragmentShader = sh.fragmentShader.replace('#include <common>',
          '#include <common>\nvarying vec3 vKcW; uniform vec3 kcShineDir; uniform float kcShinePos, kcShineAmt;')
        .replace('#include <opaque_fragment>', `{
          float d = (dot(vKcW, kcShineDir) - kcShinePos) / ${SHINE_W.toFixed(3)};
          float band = exp(-d * d) + 0.35 * exp(-d * d * 0.12);      // a bright core in a soft glow
          float facet = 0.55 + 0.45 * sin(dot(normal, vec3(7.1, 11.3, 5.7)));   // facets flash unevenly
          // a prism's band: the spectrum runs across it, red leading, violet trailing
          vec3 spec = clamp(abs(mod((0.5 - d * 0.32) * 6.0 + vec3(0.0, 4.0, 2.0), 6.0) - 3.0) - 1.0, 0.0, 1.0);
          outgoingLight += kcShineAmt * band * facet * mix(vec3(1.0), spec, 0.6) * mix(vec3(1.0), diffuseColor.rgb, 0.25);
        }
        #include <opaque_fragment>`);
    };
    m.customProgramCacheKey = () => 'kc-shine' + key;
    m.needsUpdate = true;
  }
  function shineStep() {
    if (REDUCED) return;
    const u = (time % SHINE_EVERY) / SHINE_TAKES;                 // 0..1 while a sweep runs
    if (u > 1) { SHINE.pos.value = 1e4; return; }
    const dir = SHINE.dir.value.setFromMatrixColumn(camera.matrixWorld, 0);
    dir.addScaledVector(tmp.setFromMatrixColumn(camera.matrixWorld, 1), -0.35).normalize();   // on a slant
    const half = camera.position.distanceTo(tgtNow) * Math.tan(camera.fov * Math.PI / 360) * camera.aspect * 1.25;
    SHINE.pos.value = dir.dot(tgtNow) + lerp(-half, half, u * u * (3 - 2 * u));
  }
  // the Slabcash wordmark in the satin inside the lid, after the user: "can we have this logo on the box when it has been
  // opened? maybe dark purple satin, make it blend in nice".  The letters are the wordmark's own outlines (the Slabcash
  // brand deck in Figma).  Then, "engrain it instead": they are pressed into the satin, as a stamp leaves them, their
  // floor sunk below the cloth with short sloped walls.  Pressed satin goes deeper in colour and a little glossier, so
  // the floor is a darker, redder purple with a tighter sheen and catches the light a little differently from the cloth
  // around it.  Seen only with the case open: closed, the lining faces down into the tray.
  const SLAB_WORD = {w:722.533, h:431.2, letters:[            // its box, then each letter's x and outline, in the deck's units
    [0, 'M102.41 151.459V64.68H70.07V142.835C70.07 148.764 69.531 159.005 80.85 164.395L123.97 185.955C156.849 202.125 172.48 221.529 172.48 265.188V344.96C172.48 398.86 161.7 431.2 118.58 431.2H53.9C10.78 431.2 0 398.86 0 344.96V258.181C0 256.564 1.07798 255.486 2.69498 255.486H67.375C68.992 255.486 70.07 256.564 70.07 258.181V366.52H102.41V266.805C102.41 260.876 102.949 250.635 91.63 245.245L48.51 223.685C15.631 207.515 0 188.111 0 144.452V86.24C0 32.34 10.78 0 53.9 0H118.58C161.7 0 172.48 32.34 172.48 86.24V151.459C172.48 153.076 171.402 154.154 169.785 154.154H105.105C103.488 154.154 102.41 153.076 102.41 151.459Z'],
    [194.228, 'M132.055 431.2H2.69501C1.07801 431.2 0 430.122 0 428.505V2.695C0 1.07799 1.07801 0 2.69501 0H67.375C68.992 0 70.07 1.07799 70.07 2.695V366.52H132.055C133.672 366.52 134.75 367.598 134.75 369.215V428.505C134.75 430.122 133.672 431.2 132.055 431.2Z'],
    [345.17, 'M164.934 2.695L188.65 428.505C188.65 430.661 187.572 431.2 185.955 431.2H121.275C119.658 431.2 118.58 430.661 118.58 428.505L113.19 320.705H75.46L70.07 428.505C70.07 430.661 68.992 431.2 67.375 431.2H2.69496C1.07796 431.2 0 430.661 0 428.505L23.716 2.695C23.716 0.538996 24.794 0 26.411 0H162.239C163.856 0 164.934 0.538996 164.934 2.695ZM88.935 64.68L79.233 256.025H109.417L99.715 64.68H88.935Z'],
    [550.053, 'M172.48 86.24V160.622C172.48 189.728 155.771 198.352 147.147 199.43V210.21C155.232 211.288 172.48 219.912 172.48 249.018V344.96C172.48 398.86 161.7 431.2 118.58 431.2H2.69501C1.07801 431.2 0 430.122 0 428.505V2.695C0 1.07799 1.07801 0 2.69501 0H118.58C161.7 0 172.48 32.34 172.48 86.24ZM70.0699 64.68V169.785H102.41V64.68H70.0699ZM102.41 366.52V239.855H70.0699V366.52H102.41Z'],
  ]};
  // where it sits and how it looks: the lining is 2 wide and 1.05 high in its own units, centred on 0
  const LOGO = {width:0.56, x:0, z:0,
    tint:{value:new THREE.Color(0.68, 0.46, 0.6)},           // the lining's colour times this: a deeper, redder purple
    sheen:{value:new THREE.Color(1.15, 0.8, 1.05)},          // its sheen, times this
    sheenRough:{value:0.24}, gloss:{value:0.72},             // gloss: the roughness times this
    depth:{value:0.045}};                                     // how far the letters are pressed in, in world units
  let logoTex = null;
  function logoTexture() {        // R: the letters; G: the letters blurred, the walls of the pressing
    const W = 1024, H = 640, PAD = 48, k = (W - 2 * PAD) / SLAB_WORD.w, n = W * H;
    const cv = document.createElement('canvas'); cv.width = W; cv.height = H;
    const g = cv.getContext('2d', {willReadFrequently:true});
    g.fillStyle = '#fff';
    g.translate(PAD, (H - SLAB_WORD.h * k) / 2); g.scale(k, k);
    for (const [x, d] of SLAB_WORD.letters) { g.save(); g.translate(x, 0); g.fill(new Path2D(d)); g.restore(); }
    const px = g.getImageData(0, 0, W, H).data;
    let a = new Float32Array(n), b = new Float32Array(n);
    for (let i = 0; i < n; i++) a[i] = px[i * 4 + 3] / 255;
    const R = 4, box = (src, dst, len, count, step, stride) => {   // a running-sum box blur along rows or columns
      for (let j = 0; j < count; j++) {
        const o = j * stride; let s = 0;
        for (let i = 0; i < R && i < len; i++) s += src[o + i * step];
        for (let i = 0; i < len; i++) {
          if (i + R < len) s += src[o + (i + R) * step];
          if (i - R - 1 >= 0) s -= src[o + (i - R - 1) * step];
          dst[o + i * step] = s / (2 * R + 1);
        }
      }
    };
    for (let p = 0; p < 3; p++) { box(a, b, W, H, 1, W); box(b, a, H, W, W, 1); }   // three passes: near enough a gaussian
    const d = new Uint8Array(n * 2);
    for (let i = 0; i < n; i++) { d[i * 2] = px[i * 4 + 3]; d[i * 2 + 1] = Math.round(a[i] * 255); }
    const t = new THREE.DataTexture(d, W, H, THREE.RGFormat, THREE.UnsignedByteType);
    Object.assign(t, {minFilter:THREE.LinearMipmapLinearFilter, magFilter:THREE.LinearFilter, generateMipmaps:true,
                      anisotropy:ANISO, needsUpdate:true});
    const sx = LOGO.width * W / (W - 2 * PAD);
    t.userData.box = new THREE.Vector4(LOGO.x, LOGO.z, sx, sx * H / W);   // the texture's rectangle on the lining
    return t;
  }
  function satinLogo(m) {
    logoTex ??= logoTexture();
    m.onBeforeCompile = sh => {
      Object.assign(sh.uniforms, {kcLogoTex:{value:logoTex}, kcLogoBox:{value:logoTex.userData.box}, kcLogoTint:LOGO.tint,
                                  kcLogoSheen:LOGO.sheen, kcLogoSheenRough:LOGO.sheenRough, kcLogoGloss:LOGO.gloss, kcLogoDepth:LOGO.depth});
      sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nvarying vec2 vKcLogo;')
        .replace('#include <begin_vertex>', '#include <begin_vertex>\nvKcLogo = position.xz;');
      sh.fragmentShader = sh.fragmentShader.replace('#include <common>', `#include <common>
          varying vec2 vKcLogo; uniform sampler2D kcLogoTex; uniform vec4 kcLogoBox; uniform vec3 kcLogoTint, kcLogoSheen;
          uniform float kcLogoSheenRough, kcLogoGloss, kcLogoDepth;`)
        .replace('#include <map_fragment>', `#include <map_fragment>
          vec2 kcLuv = (vKcLogo - kcLogoBox.xy) / kcLogoBox.zw + 0.5;      // (the texture's border is empty: clamped, nothing)
          vec2 kcL = texture2D(kcLogoTex, kcLuv).rg;
          diffuseColor.rgb = mix(diffuseColor.rgb, diffuseColor.rgb * kcLogoTint, kcL.r);`)
        .replace('#include <roughnessmap_fragment>', `#include <roughnessmap_fragment>
          roughnessFactor = mix(roughnessFactor, roughnessFactor * kcLogoGloss, kcL.r);`)
        .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
          {   // the pressing: the blurred letters as a bump, sunk (as three's bump map, with its height in world units)
            float kcH = kcL.g;
            vec2 kcDH = -kcLogoDepth * vec2(texture2D(kcLogoTex, kcLuv + dFdx(kcLuv)).g - kcH, texture2D(kcLogoTex, kcLuv + dFdy(kcLuv)).g - kcH);
            vec3 kcSX = dFdx(-vViewPosition), kcSY = dFdy(-vViewPosition), kcR1 = cross(kcSY, normal), kcR2 = cross(normal, kcSX);
            float kcDet = dot(kcSX, kcR1) * faceDirection;
            normal = normalize(abs(kcDet) * normal - sign(kcDet) * (kcDH.x * kcR1 + kcDH.y * kcR2));
          }`)
        .replace('#include <lights_physical_fragment>', `#include <lights_physical_fragment>
          #ifdef USE_SHEEN
            material.sheenColor = mix(material.sheenColor, material.sheenColor * kcLogoSheen, kcL.r);
            material.sheenRoughness = mix(material.sheenRoughness, kcLogoSheenRough, kcL.r);
          #endif`);
    };
    m.customProgramCacheKey = () => 'kc-satin-logo';
  }
  const dressed = new Set(), holoOf = {}, ringOf = {};
  function dress(mesh) {
    if (/_(Emblem|Name)(_Rear)?(_\d+)?$/.test(mesh.name)) surfaceRelief(mesh);   // _1, _2: one mesh per material
    const mats = [].concat(mesh.material).map(m => {
      const name = m.name.replace(/_flat$/, '');
      if (METAL.test(name) && /_Back$/.test(mesh.name)) return engravedMetal(m, name);
      if (name === 'KB_Holo') {                     // one per badge, so each wears differently
        const tag = mesh.name.split('_')[0];
        return holoOf[tag] ??= Object.assign(physical(m).clone(), {userData:{kcTag:tag}});
      }
      if (/^KB_Ring_[A-Za-z]+$/.test(name)) {       // one per badge: its level can change on its own
        const tag = mesh.name.split('_')[0];
        return ringOf[tag] ??= Object.assign(physical(m).clone(), {userData:{kcTag:tag}});
      }
      if (name.startsWith('KB_') && !/Silver|Gold|Bronze|Cobalt|Mint|Tangerine|Grape|Scarlet|Lime/.test(name)) return physical(m);
      return m;
    });
    mesh.material = Array.isArray(mesh.material) ? mats : mats[0];
    if (mats.some(m => /^KB_(Crystal_[A-Za-z]+|Holo)$/.test(m.name.replace(/_flat$/, '')))) mesh.geometry = edgeDistances(mesh.geometry);
    for (const m of mats) {
      if (dressed.has(m)) continue; dressed.add(m);
      for (const t of [m.map, m.normalMap, m.roughnessMap, m.metalnessMap]) if (t) t.anisotropy = ANISO;
      const name = m.name.replace(/_flat$/, '');
      if (name === 'KB_Icon_White') {                 // the icons' enamel: soft satin white, so the shape reads first
        Object.assign(m, {metalness:0, roughness:0.45, roughnessMap:null, metalnessMap:null, map:null,
                          clearcoat:0.25, clearcoatRoughness:0.3, specularIntensity:0.6});
      } else if (METAL.test(name)) {                          // polished, factory-new metal
        Object.assign(m, {metalness:1, roughness:name === 'KB_Silver' ? 0.1 : 0.12, roughnessMap:null, bumpMap:null});
      } else if (/^KB_(Silver|Gold|Bronze)_Engraved$/.test(name)) {   // satin-bright, so it glows back up through the stones
        Object.assign(m, {metalness:1, roughness:0.38, roughnessMap:null, bumpMap:null});
      } else if (/^KB_(Silver|Gold|RoseGold|Cobalt)_Satin$/.test(name)) {   // frosted relief on a solid-metal badge
        // rough enough to stay a soft grey whatever the mirror field around it is showing
        Object.assign(m, {metalness:1, roughness:0.56, roughnessMap:null, bumpMap:null});
      } else if (/^KB_(Silver|Gold)_Foil$/.test(name)) {              // the mirror under a crystal: lights it from behind
        Object.assign(m, {metalness:1, roughness:0.06, roughnessMap:null, bumpMap:null});
        m.color.set('#f2f3f7');
      } else if (name === 'KB_Holo') {                                 // holographic silver
        Object.assign(m, {metalness:1, roughness:0.13, roughnessMap:null, metalnessMap:null, map:null, bumpMap:null,
                          iridescence:0.12, iridescenceIOR:1.5, iridescenceThicknessRange:[260, 620]});
        m.color.set('#e4e6ec');
        holoMetal(m);
      } else if (/^KB_Ring_[A-Za-z]+$/.test(name)) {                 // the ring: its level's metal, mirror-polished
        Object.assign(m, {metalness:1, roughness:0.1, roughnessMap:null, metalnessMap:null, map:null, bumpMap:null});
        ringMetal(m);
      } else if (/^KB_Crystal_[A-Za-z]+_Frost$/.test(name)) {         // an icon raised in the glass, its top frosted
        const stone = gemOf(name.replace(/_Frost$/, '')), [base, ior, dispersion] = STONE[stone], hex = CRYSTAL_HEX[stone] ?? base;
        // milky enough to stand out against the clear stone around it, still in the stone's own colour.  Since the icons
        // are faceted (the user: "Yes, faceted icons"), a polished clear coat over the milky glass: each facet takes
        // its own reflection, so they flash in turn as the badge moves (frosted alone, 0.4 rough, they read flat)
        Object.assign(m, {metalness:0, roughness:0.28, roughnessMap:null, metalnessMap:null, map:null,
                          clearcoat:1, clearcoatRoughness:0.03, side:THREE.FrontSide,
                          transmission:0.55, thickness:0.05, ior:Math.max(ior, 2.0), dispersion:dispersion * 2, specularIntensity:1,
                          attenuationDistance:(CRYSTAL_DEPTH[stone] ?? 0.15) * 3,
                          iridescence:0.25, iridescenceIOR:1.4, iridescenceThicknessRange:[300, 700]});
        m.attenuationColor.set(hex);
        m.color.set(hex).lerp(WHITE, 0.4);
      } else if (name.startsWith('KB_Crystal_')) {
        const stone = gemOf(name), [base, ior, dispersion] = STONE[stone], hex = CRYSTAL_HEX[stone] ?? base;
        // cut crystal over a bright mirror foil, after the user's references (a faceted crystal ball, a glass
        // sphere): clear enough to see the room and the foil's reflections through it, bent hard by a high
        // index, with strong fire (colour fringes where it bends) and a thin-film pink and cyan on the edges;
        // the badge's colour is a light tint, not a dye
        Object.assign(m, {metalness:0, roughness:0.01, roughnessMap:null, metalnessMap:null, map:null, clearcoat:0, side:THREE.FrontSide,
                          transmission:1, thickness:0.4, ior:Math.max(ior, 2.0), dispersion:6, specularIntensity:1,
                          attenuationDistance:(CRYSTAL_DEPTH[stone] ?? 0.15) * 4.5,
                          iridescence:0.35, iridescenceIOR:1.4, iridescenceThicknessRange:[300, 700]});
        m.attenuationColor.set(hex);
        m.color.set(hex).lerp(WHITE, (CRYSTAL_WHITE[stone] ?? 0.2) + 0.3);
        fireCrystal(m);
      } else if (gemOf(name)) {
        // front faces only: a double-sided stone would colour the light twice and turn muddy
        // the achievement set's stones are broad, flat fields of colour: a thin layer reads pastel
        // over the bright engraving, so they take their colour in a third of the depth
        const [hex, ior, dispersion, depth] = STONE[gemOf(name)], field = name.startsWith('KB_Gem_');
        Object.assign(m, {metalness:0, roughness:0.015, roughnessMap:null, metalnessMap:null, map:null, clearcoat:0, side:THREE.FrontSide,
                          transmission:1, thickness:CABOCHON.has(name) ? 0.03 : 0.12, ior, dispersion, specularIntensity:1,
                          attenuationDistance:CABOCHON.has(name) ? depth / 4 : field ? depth * 0.3 : depth});
        m.attenuationColor.set(hex);
        m.color.set(hex).lerp(WHITE, field ? 0.12 : 0.3);
      } else if (name.startsWith('KB_')) {            // enamel under a glassy clear coat
        Object.assign(m, {clearcoat:1, clearcoatRoughness:0.03, clearcoatRoughnessMap:null, roughness:Math.min(m.roughness, 0.16)});
      } else if (name === 'KC_Leather') {
        Object.assign(m, {roughness:1, sheen:0.12, sheenRoughness:0.5, clearcoat:0.18, clearcoatRoughness:0.38});
      } else if (name === 'KC_Velvet') {
        Object.assign(m, {roughness:1, sheen:1, sheenRoughness:0.45, specularIntensity:0.3});
        m.color.setScalar(1.6); m.sheenColor.set(0xb6a2ff);
      } else if (name === 'KC_Satin') {
        Object.assign(m, {roughness:0.3, sheen:0.5, sheenRoughness:0.35});
        m.color.setScalar(1.5);
        if (SET.slab) satinLogo(m);                                // Slabcash's case only
      } else if (name === 'KC_Thread' || name === 'KC_Thread_Velvet') {   // saddle stitching / quilting
        Object.assign(m, {sheen:0.45, sheenRoughness:0.4});
        m.sheenColor.copy(m.color).lerp(new THREE.Color(1, 1, 1), name === 'KC_Thread' ? 0.4 : 0.25);
      } else if (name === 'KC_Hardware') {
        Object.assign(m, {metalness:1, roughness:0.12});            // polished nickel clasp and hinges
      }
      // the rings keep the sharp studio: on a thin rim, crisp highlights are what make it read as polished metal
      // (in the blurred one it looked like a flat painted line)
      if (SET.slab && name.startsWith('KB_') && !/^KB_Ring_/.test(name)) useBadgeEnv(m, /^KB_Crystal_[A-Za-z]+$/.test(name) ? 1.15 : 1);
      m.needsUpdate = true;
    }
  }

  // ---------------------------------------------------------------- framing
  const PHI_CLOSED = 0.92, PHI_OPEN = 1.02;
  let pivot = new V3(0, HB, -D / 2 - 0.07);
  const lidLocal = new THREE.Box3(new V3(-W / 2, 0, 0.07), new V3(W / 2, HL, D + 0.07));
  let fitC = {tgt:new V3(0, TOP / 2, 0), d:30}, fitO = {tgt:new V3(0, 2, 0), d:34};
  const scratchCam = new THREE.PerspectiveCamera(), tmp = new V3();
  function boxCorners(b, out = []) {
    for (const x of [b.min.x, b.max.x]) for (const y of [b.min.y, b.max.y]) for (const z of [b.min.z, b.max.z]) out.push(new V3(x, y, z));
    return out;
  }
  function fit(points, phi, mx, my) {
    scratchCam.fov = camera.fov; scratchCam.aspect = camera.aspect; scratchCam.updateProjectionMatrix();
    const tgt = new THREE.Box3().setFromPoints(points).getCenter(new V3());
    const dir = new V3().setFromSphericalCoords(1, phi, 0);
    let lo = 1, hi = 400;
    for (let i = 0; i < 28; i++) {
      const d = (lo + hi) / 2;
      scratchCam.position.copy(tgt).addScaledVector(dir, d); scratchCam.lookAt(tgt); scratchCam.updateMatrixWorld();
      const ok = points.every(p => { tmp.copy(p).project(scratchCam); return Math.abs(tmp.x) <= mx && Math.abs(tmp.y) <= my; });
      ok ? hi = d : lo = d;
    }
    return {tgt, d:hi};
  }
  function refit() {
    const narrow = size.w < 700;
    const closed = boxCorners(new THREE.Box3(new V3(-W / 2, 0, -D / 2), new V3(W / 2, TOP, D / 2)));
    const base = boxCorners(new THREE.Box3(new V3(-W / 2, 0, -D / 2), new V3(W / 2, HB, D / 2)));
    const rot = new Q().setFromAxisAngle(new V3(1, 0, 0), LID_OPEN);
    const open = base.concat(boxCorners(lidLocal).map(p => p.applyQuaternion(rot).add(pivot)));
    fitC = fit(closed, PHI_CLOSED, narrow ? 0.88 : 0.68, 0.66);
    fitO = fit(open, PHI_OPEN, narrow ? 0.94 : 0.8, narrow ? 0.7 : 0.8);
  }
  function resize() {
    size.w = Math.max(1, host.clientWidth); size.h = Math.max(1, host.clientHeight);
    renderer.setPixelRatio(dpr());
    renderer.setSize(size.w, size.h, false);
    composer.setPixelRatio(dpr()); composer.setSize(size.w, size.h);
    camera.aspect = size.w / size.h; camera.updateProjectionMatrix();
    cardLayout();
    LAYOUT.spot = active ? measureHole() : null;
    refit();
    touchMode();
  }

  // ---------------------------------------------------------------- state
  let root = null, lid = null, state = 'loading', openF = 0, lidAnim = null, active = null, hovered = null, time = 0;
  const badges = [];
  // the velvet under a badge springs back as the badge lifts off it (morph target "Relax_<badge>":
  // the pocket with its badge gone).  A hover lets it puff up a little; a badge held up leaves only
  // a soft dent; a badge coming home presses it down again; a badge not yet earned leaves it empty.
  let cushion = null;
  const VELVET = {max:0.88, reach:1.1, rise:0.25, k:150, zeta:0.42};
  // the camera stays square on to the case (the user: "Keep the camera angle in the middle"): the front view open or
  // closed, and after a drag to look around it glides back to the middle (RECENTER seconds after letting go)
  const HERO = 0, RECENTER = 0.6;
  let recenterIn = 0;
  const orbit = {theta:HERO, dphi:0, zoom:1};        // where the camera is
  const goal = {theta:HERO, dphi:0, zoom:1};         // where the viewer is steering it
  const tgtNow = new V3();
  const ease = {
    inOut: t => t < .5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2,
    outBack: t => 1 + 1.9 * (t - 1) ** 3 + 0.9 * (t - 1) ** 2,
  };

  // ---------------------------------------------------------------- loading
  let pending = 2;
  const loadBar = $('loadbar'), loadEl = $('load');
  // the closed case shows as soon as its own few shaders are ready.  The badges' (most of them: glass, frost, foil,
  // holo, metal) compile after that, while the case sits closed and they are out of sight; until then they are
  // hidden, and a tap that opens the case sooner waits for them.  (Compiling all of it up front kept the page
  // blank for seconds on a phone.)
  // Compiled for the composer's target, which is what every frame draws into (linear colour, tone mapped later by
  // OutputPass): three picks a shader's variant by the target bound when it compiles, and compiled with none bound
  // (the screen's variant) each one was built again, all at once, the first time a frame drew it.  That froze the page
  // for seconds right after loading.
  let trayDone = false, openWhenReady = false;
  const compileEach = objs => {
    const was = renderer.getRenderTarget();
    renderer.setRenderTarget(composer.readBuffer);
    const all = objs.map(o => renderer.compileAsync(o, camera, scene).catch(() => {}));   // (builds them now, waits after)
    renderer.setRenderTarget(was);
    return Promise.all(all);
  };
  function ready() {
    if (disposed || --pending > 0 || !root) return;
    // what waits: the badges, and with the model in two files the whole inside (cushion, lining and badges)
    const later = new Set([...badges.map(b => b.g), ...insideTop]), parts = [];
    for (const g of later) g.visible = false;
    (function walk(o) { if (later.has(o)) return; if (o.isMesh) parts.push(o); for (const c of o.children) walk(c); })(scene);
    compileEach(parts).then(() => {
      if (disposed) return;
      state = 'closed';
      loadEl.classList.add('done');
      setTimeout(() => $('fade').classList.add('done'), 50);
      emit('ready');
      // the closed case's first frame goes up before the badges' softened light is made (it blocked the page for
      // over 0.1 s, before the case could show): they are hidden until the case opens
      return new Promise(r => { requestAnimationFrame(() => setTimeout(r)); setTimeout(r, 100); });
    }).then(() => {
      if (disposed) return;
      makeBadgeEnv();
      // the inside's file, unpacked now the case is up (waiting for it first, if it hasn't arrived yet)
      return insideFile?.then(buf => gltfLoader.parseAsync(buf, '')).then(addInside);
    }).then(() => {
      if (disposed) return;
      return compileEach([...new Set([...badges.map(b => b.g), ...insideTop])]);
    }).then(() => {
      if (disposed) return;
      trayDone = true;
      for (const b of badges) b.g.visible = b.shown;
      for (const o of insideTop) if (!badges.some(b => b.g === o)) o.visible = true;
      if (openWhenReady) { openWhenReady = false; openCase(); }
    }).catch(err => console.error('<kanto-case> inside', err));   // (the case stays shut: there's nothing to open onto)
  }
  // the badges see the studio softened (the user: "make sure the hdri is blurred enough so you can see the icons"):
  // its lamps' sharp edges drew bright lines across the stones, the mirror foil under them and the silver,
  // louder than the icons, so the badges take their reflections from a copy blurred by about BADGE_BLUR radians
  const BADGE_BLUR = 0.09, badgeMats = new Set();
  let badgeEnv = null;
  function useBadgeEnv(m, boost = 1) {
    badgeMats.add(m);
    m.envMapIntensity = scene.environmentIntensity * boost;     // a material's own map skips the scene's intensity
    if (badgeEnv) { m.envMap = badgeEnv; m.needsUpdate = true; }
  }
  function blurredStudio(hdr) {
    const {data, width:w0, height:h0} = hdr, F = hdr.type === THREE.HalfFloatType ? THREE.DataUtils.fromHalfFloat : v => v;
    const W = 256, H = 128, img = new Float32Array(W * H * 3), across = new Float32Array(W * H * 3);
    for (let y = 0; y < H; y++) {                        // averaged down to 256 x 128
      const v0 = Math.floor(y * h0 / H), v1 = Math.max(v0 + 1, Math.floor((y + 1) * h0 / H));
      for (let x = 0; x < W; x++) {
        const u0 = Math.floor(x * w0 / W), u1 = Math.max(u0 + 1, Math.floor((x + 1) * w0 / W));
        let r = 0, g = 0, b = 0;
        for (let v = v0; v < v1; v++) for (let u = u0; u < u1; u++) {
          const i = (v * w0 + u) * 4; r += F(data[i]); g += F(data[i + 1]); b += F(data[i + 2]);
        }
        const n = (v1 - v0) * (u1 - u0), o = (y * W + x) * 3;
        img[o] = r / n; img[o + 1] = g / n; img[o + 2] = b / n;
      }
    }
    const gauss = s => { const R = Math.ceil(s * 3), k = []; let t = 0;
      for (let i = -R; i <= R; i++) { const w = Math.exp(-i * i / (2 * s * s)); k.push(w); t += w; }
      return {R, k:k.map(w => w / t)}; };
    for (let y = 0; y < H; y++) {                        // across, wrapping round, wider toward the poles
      const lat = ((y + 0.5) / H - 0.5) * Math.PI;
      const {R, k} = gauss(Math.min(W / 4, BADGE_BLUR / (2 * Math.PI / W) / Math.max(Math.cos(lat), 0.05)));
      for (let x = 0; x < W; x++) {
        let r = 0, g = 0, b = 0;
        for (let i = -R; i <= R; i++) {
          const o = (y * W + ((x + i) % W + W) % W) * 3, w = k[i + R];
          r += img[o] * w; g += img[o + 1] * w; b += img[o + 2] * w;
        }
        const o = (y * W + x) * 3; across[o] = r; across[o + 1] = g; across[o + 2] = b;
      }
    }
    const out = new Uint16Array(W * H * 4), {R, k} = gauss(BADGE_BLUR / (Math.PI / H)), half = THREE.DataUtils.toHalfFloat;
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {   // then down, held at the poles
      let r = 0, g = 0, b = 0;
      for (let i = -R; i <= R; i++) {
        const o = (clamp(y + i, 0, H - 1) * W + x) * 3, w = k[i + R];
        r += across[o] * w; g += across[o + 1] * w; b += across[o + 2] * w;
      }
      const o = (y * W + x) * 4; out[o] = half(r); out[o + 1] = half(g); out[o + 2] = half(b); out[o + 3] = half(1);
    }
    const tex = new THREE.DataTexture(out, W, H, THREE.RGBAFormat, THREE.HalfFloatType);
    Object.assign(tex, {colorSpace:THREE.LinearSRGBColorSpace, minFilter:THREE.LinearFilter, magFilter:THREE.LinearFilter,
                        generateMipmaps:false, flipY:true, mapping:THREE.EquirectangularReflectionMapping, needsUpdate:true});
    return tex;
  }
  function loadLight(url) {
    fetch(url).then(r => { if (!r.ok) throw new Error(r.status); return r.arrayBuffer(); }).then(body => {
      if (disposed) return;
      // Radiance .hdr (starts "#?"), or the same stored as base64 text; told apart by the bytes,
      // since a hosted asset URL carries no file extension
      const head = new Uint8Array(body, 0, 2);
      const buf = head[0] === 35 && head[1] === 63 ? body
        : Uint8Array.from(atob(new TextDecoder().decode(body).replace(/\s+/g, '')), c => c.charCodeAt(0)).buffer;
      const hdr = new RGBELoader().parse(buf);
      const tex = new THREE.DataTexture(hdr.data, hdr.width, hdr.height, THREE.RGBAFormat, hdr.type);
      Object.assign(tex, {colorSpace:THREE.LinearSRGBColorSpace, minFilter:THREE.LinearFilter, magFilter:THREE.LinearFilter,
                          generateMipmaps:false, flipY:true, mapping:THREE.EquirectangularReflectionMapping, needsUpdate:true});
      scene.environment = pmrem.fromEquirectangular(tex).texture;
      tex.dispose();
      studioHdr = hdr;                                   // the badges' softened copy is made once the case shows
    }).catch(err => console.error('<kanto-case> studio light', err)).finally(() => ready());
  }
  let studioHdr = null;
  function makeBadgeEnv() {
    if (!studioHdr || badgeEnv) return;
    const soft = blurredStudio(studioHdr);
    studioHdr = null;
    badgeEnv = pmrem.fromEquirectangular(soft).texture;
    soft.dispose();
    for (const m of badgeMats) { m.envMap = badgeEnv; m.needsUpdate = true; }
  }
  // the model's meshes made ready to draw: the whole model, or one of its two halves as it arrives
  function prepare(part) {
    part.traverse(o => { if (o.isMesh) { o.castShadow = o.receiveShadow = true; dress(o); } });
    // an icon set into a crystal would cast its shadow onto the plate under the stone, where the glass
    // shows it as a dark copy of the icon a stone's depth below it
    part.traverse(o => {
      const tag = o.isMesh && /^(.+)_Emblem(_Rear)?(_\d+)?$/.exec(o.name)?.[1];
      if (tag && part.getObjectByName(tag + '_Crystal')) o.castShadow = false;
    });
    // each icon's enamel in its badge's own inlay colour (white where the set gives none)
    const inlays = new Map();
    part.traverse(o => {
      const tag = o.isMesh && /^(.+)_Emblem(_Rear)?(_\d+)?$/.exec(o.name)?.[1], hex = tag && SET.info[tag]?.inlay;
      if (!hex || o.material.name?.replace(/_flat$/, '') !== 'KB_Icon_White') return;
      if (!inlays.has(tag)) {        // coloured enamel: a little less sheen, so the colour stays deep
        const m = o.material.clone();
        m.color.set(hex);
        Object.assign(m, {roughness:0.5, specularIntensity:0.3, clearcoat:0.15, clearcoatRoughness:0.2});
        inlays.set(tag, m);
      }
      o.material = inlays.get(tag);
    });
    part.traverse(o => { if (o.isMesh) for (const m of [].concat(o.material)) if (/^KB_/.test(m.name)) addShine(m); });
  }
  function measureLid() {
    root.updateMatrixWorld(true);
    pivot = lid.position.clone();
    lidLocal.setFromObject(lid).translate(tmp.copy(pivot).negate());
    refit();
  }
  // The model can come in two files (the `interior` attribute; the site does this): the closed case alone (leather,
  // stitching, hinges, clasp), then the inside (cushion, lining, badges), which only shows once the case opens.  The
  // closed case shows as soon as its own file is in; the inside is fetched only then, so the two don't split the
  // connection and the first one arrives no later.  It's unpacked once the closed case is up (from the cache it
  // arrived at once, and unpacking it held the case back by 0.2 s), and its parts sit hidden until their shaders
  // are built.
  let insideFile = null, gltfLoader = null;   // the inside's bytes arriving (a promise), when it's a file of its own
  const insideTop = [];                 // the inside's parts, as set into the case
  function addInside(gltf) {
    if (disposed) return;
    // materials the case has already (the velvet) are its own copy: the inside's file sends them without textures
    const have = new Map();
    root.traverse(o => { if (o.isMesh) for (const m of [].concat(o.material)) have.set(m.name, m); });
    gltf.scene.traverse(o => {
      if (o.isMesh) o.material = Array.isArray(o.material) ? o.material.map(m => have.get(m.name) ?? m) : have.get(o.material.name) ?? o.material;
    });
    prepare(gltf.scene);
    // each part into the case's node of the same name (the lining into the lid's Lid_Pivot), or onto the root
    (function graft(from, into) {
      for (const c of [...from.children]) {
        const same = !c.isMesh && into.children.find(o => !o.isMesh && o.name === c.name);
        if (same) graft(c, same);
        else { c.visible = false; into.add(c); insideTop.push(c); }
      }
    })(gltf.scene, root);
    measureLid();
    setupInside();
  }
  function loadModel(url, insideUrl) {
    const loader = gltfLoader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
    loader.load(url, gltf => {
      if (disposed) return;
      if (insideUrl) {
        insideFile = new THREE.FileLoader().setResponseType('arraybuffer').loadAsync(insideUrl);
        insideFile.catch(() => {});                      // (a failure is reported where it's used, in ready())
      }
      root = gltf.scene;
      scene.add(root);
      prepare(root);
      lid = root.getObjectByName('Lid_Pivot');
      measureLid();
      if (!insideUrl) setupInside();
      loadBar.style.width = '100%';
      ready();
    }, e => {
      if (e.total) { const p = 100 * e.loaded / e.total; loadBar.style.width = p + '%'; loadEl.setAttribute('aria-valuenow', Math.round(p)); }
    }, err => { console.error('<kanto-case> model', err); loadEl.classList.add('fail'); });
  }
  function setupInside() {              // the cushion and the badges, once the model holds them
    cushion = root.getObjectByName('Case_Cushion');
    if (cushion && !cushion.morphTargetInfluences) cushion = null;
    for (const keyName of ORDER) {
      const g = root.getObjectByName('Case_Badge_' + keyName);
      if (!g) continue;
      const box = new THREE.Box3().setFromObject(g), sz = box.getSize(new V3()), c = box.getCenter(new V3()), s = g.scale.x;
      const proxy = new THREE.Mesh(new THREE.BoxGeometry(sz.x / s, (sz.y + 0.4) / s, sz.z / s), new THREE.MeshBasicMaterial({visible:false}));
      proxy.position.copy(c.sub(g.position).divideScalar(s));
      proxy.userData.i = badges.length;
      g.add(proxy);
      badges.push({i:badges.length, name:keyName, g, proxy, r:Math.max(sz.x, sz.z) / 2,
                   home:{p:g.position.clone(), q:g.quaternion.clone(), s}, lift:0, mode:'home', t:0,
                   from:{p:new V3(), q:new Q(), s}, presentK:1, spin:0, yaw:0, pitch:0, uyaw:0, upitch:0, vyaw:0,
                   morph:cushion ? cushion.morphTargetDictionary['Relax_' + keyName] : undefined, w:0, wv:0, shown:true});
    }
    applyEarned(false);
    paintLevels();
  }
  let started = false;
  function start() {
    if (started || disposed) return;
    started = true;
    loadLight(opts.light);
    loadModel(opts.src, opts.interior);
  }

  // badges not earned yet: out of the case, their pocket empty.  One earned while the case is on
  // screen drops into its pocket.
  function applyEarned(animate) {
    for (const b of badges) {
      const on = earned(b.name);
      if (on === b.shown) continue;
      b.shown = on;
      if (!on) {
        if (b === active) { active = null; hideCard(); }
        if (hovered === b) hovered = null;
        b.g.visible = false; b.mode = 'home'; b.lift = 0;
        b.g.position.copy(b.home.p); b.g.quaternion.copy(b.home.q); b.g.scale.setScalar(b.home.s);
      } else {
        b.g.visible = trayDone;                          // (before that the whole tray is hidden; it shows once compiled)
        if (animate && !REDUCED) {
          b.from.p.copy(b.home.p); b.from.p.y += 3; b.from.q.copy(b.home.q); b.from.s = b.home.s; b.t = 0; b.mode = 'back';
          b.g.position.copy(b.from.p);
        }
      }
    }
  }
  function paintLevels() {                          // each ring in its badge's level of metal
    for (const [tag, m] of Object.entries(ringOf)) {
      const L = LEVEL[DATA.info[tag]?.level] ?? LEVEL.iron;
      m.color.set(L.color);
      m.roughness = L.roughness;
      (m.userData.kcTarnish ??= {value:0}).value = L.tarnish;
    }
  }
  function setData(data) {
    DATA = normalize(data, SET);
    paintLevels();
    if (badges.length) applyEarned(state !== 'loading');
    if (cardFor) { if (cardProfile.hidden) showCard(cardFor); else showProfile(false); }
  }

  // ---------------------------------------------------------------- actions
  function openCase() {
    if (state !== 'closed') return;
    if (!trayDone) { openWhenReady = true; return; }      // the badges are still compiling: opens the moment they're ready
    state = 'opening';
    lidAnim = {open:true, t:0, dur:REDUCED ? 0.01 : 1.6};
    goal.theta = Math.round(goal.theta / (2 * Math.PI)) * 2 * Math.PI;   // swing round to the front
    goal.dphi = 0;
    emit('caseopen');
  }
  function closeCase() {
    if (state !== 'open') return;
    const wasPresenting = !!active;
    if (active) putBack();
    hovered = null;
    state = 'closing';
    goal.theta = HERO + Math.round((goal.theta - HERO) / (2 * Math.PI)) * 2 * Math.PI;   // back to the front
    goal.dphi = 0;
    lidAnim = {open:false, t:0, dur:REDUCED ? 0.01 : 1.15, delay:wasPresenting && !REDUCED ? 0.8 : 0};
    emit('caseclose');
  }
  function snapFrom(b) { b.from.p.copy(b.g.position); b.from.q.copy(b.g.quaternion); b.from.s = b.g.scale.x; b.t = 0; }
  function present(b) {
    if (state !== 'open' || active === b || !b.shown) return;
    hideCard();
    if (active) { snapFrom(active); active.mode = 'back'; emit('badgereturn', {badge:active.name}); }
    active = b; snapFrom(b);
    fillCard(b);                                      // its text now, so the card's window is measured before the badge flies to it
    b.mode = 'out'; b.spin = 0; b.uyaw = b.upitch = b.yaw = b.pitch = b.vyaw = 0;
    hovered = null;
    touchMode();
    emit('badgepresent', {badge:b.name});
  }
  function putBack() {
    if (!active) return;
    hideCard();
    const b = active;
    snapFrom(b); b.mode = 'back'; active = null;
    touchMode();
    emit('badgereturn', {badge:b.name});
  }

  // ---------------------------------------------------------------- the card: what the badge is, where and when it was earned
  let cardFor = null;
  const CARD_AT = 0.5;                                // seconds into the spin when the card comes up
  function showView(v, focus) {
    cardBadge.hidden = v !== 'badge';
    cardProfile.hidden = v !== 'profile';
    if (focus) (v === 'badge' ? $(SET.equip ? 'cEquip' : 'cProfile') : $('pBack')).focus({preventScroll:true});
  }
  function fillCard(b) {
    const I = DATA.info[b.name];
    cardEl.style.setProperty('--accent', I.accent);
    const rarity = $('cRarity'), r = SET.slab && SLAB_RARITY[I.rarity] ? I.rarity : null;
    rarity.hidden = !r;
    if (r) { rarity.textContent = r; rarity.style.setProperty('--r', SLAB_RARITY[r]); }
    // (no level tag: the user, "you can skip the 'bronze level' tags"; the ring's own metal shows the level)
    $('cGym').textContent = SET.eyebrow(I);
    $('cCount').textContent = `${ORDER.indexOf(b.name) + 1} / ${ORDER.length}`;
    $('cTitle').textContent = SET.title(b.name, I);
    fillEdition(I);
    $('cDesc').textContent = I.text;
    $('cEarned').hidden = !I.earned;
    $('cEarned').textContent = I.earned ? `Earned ${fmtShort(I.earned)}` : '';
    $('cHow').hidden = !SET.meta;
    if (SET.meta) { $('cMetaLabel').textContent = SET.metaLabel; $('cMeta').textContent = SET.meta(I); }
    paintEquip(b);
    LAYOUT.spot = measureHole();
  }
  // the badge's edition, one tag in the tag row (the user turned down "No. 12 of 50" with a bar under the name and
  // chose the tag): the member's own copy stamped like a numbered card, "#12/50" ("#12" when there is no limit).
  // A badge not yet earned says how many are out there instead: "38 of 50 claimed", "All 50 claimed", "214 holders".
  // The claimed count of an earned one goes in the tag's tooltip and label.
  function fillEdition(I) {
    const nf = new Intl.NumberFormat(DATA.locale), f = v => nf.format(v), {number, holders, limit} = I, ed = $('cEd');
    const held = limit ? (holders >= limit ? `All ${f(limit)} claimed` : `${f(holders || 0)} of ${f(limit)} claimed`)
               : holders ? `${f(holders)} ${holders === 1 ? 'holder' : 'holders'}` : '';
    ed.hidden = !(number || held);
    ed.textContent = number ? `#${number}${limit ? `/${limit}` : ''}` : held;
    const own = number ? `Number ${f(number)}${limit ? ` of ${f(limit)}` : ''}` : '';
    ed.title = number && held ? held : '';
    if (own) ed.setAttribute('aria-label', held ? `${own}, ${held}` : own); else ed.removeAttribute('aria-label');
  }
  const CHECK = '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3.5 8.5l3 3 6-7"/></svg>';
  function paintEquip(b) {
    const bt = $('cEquip'), on = !!b && DATA.equipped === b.name;
    bt.hidden = !SET.equip;
    bt.toggleAttribute('data-on', on);
    bt.setAttribute('aria-pressed', String(on));
    bt.innerHTML = on ? `${CHECK}Equipped` : 'Equip';
  }
  function showCard(b) {
    cardFor = b;
    fillCard(b);
    showView('badge');
    cardEl.classList.add('show');
  }
  function hideCard() {
    if (cardEl.contains(shadow.activeElement)) canvas.focus({preventScroll:true});
    cardFor = null;
    cardEl.classList.remove('show');
  }
  function showProfile(focus) {
    const got = ORDER.filter(earned);
    $('pInitial').textContent = DATA.trainer.name.charAt(0).toUpperCase();
    $('pName').textContent = DATA.trainer.name;
    $('pCount').textContent = SET.count(got.length, ORDER.length);
    const first = got.map(n => DATA.info[n].earned).sort()[0];
    $('pSince').textContent = first ? `Collecting since ${fmtDate(first)}` : '';
    $('pSince').hidden = !first;
    const ul = $('pChips');
    ul.textContent = '';
    for (const n of ORDER) {
      const li = document.createElement('li'), bt = document.createElement('button');
      bt.type = 'button';
      const name = SET.title(n, DATA.info[n]), label = earned(n) ? name : `${name}, not earned yet`;
      bt.title = label;
      bt.setAttribute('aria-label', label);
      bt.setAttribute('aria-current', String(!!cardFor && cardFor.name === n));
      bt.toggleAttribute('data-equipped', DATA.equipped === n);
      if (DATA.equipped === n) bt.setAttribute('aria-label', `${label}, equipped`);
      bt.disabled = !earned(n);
      bt.style.setProperty('--c', DATA.info[n].accent);
      bt.innerHTML = `<svg viewBox="0 0 24 24" aria-hidden="true">${ICON[n]}</svg>`;
      bt.addEventListener('click', () => {
        const b = badges.find(x => x.name === n);
        if (b && b === active) showView('badge'); else if (b) present(b);
      });
      li.append(bt);
      ul.append(li);
    }
    showView('profile', focus);
  }
  $('cProfile').addEventListener('click', e => {
    if (!cardFor) return;
    showProfile(e.detail === 0);
    emit('profileopen', {badge:cardFor.name, trainer:{...DATA.trainer}});
  });
  $('pBack').addEventListener('click', e => showView('badge', e.detail === 0));
  // Equip: the page hears "equip" (or "unequip") with the badge's name.  Unless it cancels the event (to save it
  // first and answer through data.equipped), the card shows the change at once
  $('cEquip').addEventListener('click', () => {
    if (!cardFor) return;
    const name = cardFor.name, on = DATA.equipped === name;
    const go = host.dispatchEvent(new CustomEvent(on ? 'unequip' : 'equip', {detail:{badge:name}, bubbles:true, composed:true, cancelable:true}));
    if (go) { DATA.equipped = on ? null : name; paintEquip(cardFor); }
  });
  $('cClose').addEventListener('click', () => putBack());
  cardEl.addEventListener('keydown', e => { if (e.key === 'Escape') { e.preventDefault(); putBack(); } });

  // ---------------------------------------------------------------- pointer: click, hover, drag to orbit (or turn a held badge), pinch or wheel to zoom
  const ray = new THREE.Raycaster(), ndc = new THREE.Vector2(), inv = new THREE.Matrix4(), localRay = new THREE.Ray();
  const caseBox = new THREE.Box3(new V3(-W / 2, 0, -D / 2 - 0.2), new V3(W / 2, TOP, D / 2 + 0.2));
  function aim(x, y) {
    const r = canvas.getBoundingClientRect();
    ndc.set((x - r.left) / r.width * 2 - 1, -(y - r.top) / r.height * 2 + 1);
    ray.setFromCamera(ndc, camera);
  }
  function pickBadge() {
    const proxies = badges.filter(b => b.shown && (b.mode === 'home' || b === active)).map(b => b.proxy);
    const hit = ray.intersectObjects(proxies, false)[0];
    return hit ? badges[hit.object.userData.i] : null;
  }
  function onLid() {
    if (!lid) return false;
    inv.copy(lid.matrixWorld).invert();
    localRay.copy(ray.ray).applyMatrix4(inv);
    return localRay.intersectsBox(lidLocal);
  }
  function onCase() { return ray.ray.intersectsBox(caseBox); }
  // on a page that scrolls, a vertical swipe over the case scrolls the page; while a badge is held up
  // (or on a page that doesn't scroll) every drag belongs to the case
  function touchMode() {
    const se = document.scrollingElement;
    const scrolls = !!se && se.scrollHeight > se.clientHeight + 1;
    canvas.style.touchAction = scrolls && !active ? 'pan-y' : 'none';
  }

  const pointers = new Map();
  let press = null, pinch0 = 0, fling = {v:0, t:0};
  canvas.addEventListener('pointerdown', e => {
    try { canvas.setPointerCapture(e.pointerId); } catch (_) {}
    if (e.pointerType === 'mouse') pointers.clear();    // one mouse, one pointer: a lost pointerup must not turn the next click into a pinch
    pointers.set(e.pointerId, {x:e.clientX, y:e.clientY});
    if (pointers.size === 1) press = {x:e.clientX, y:e.clientY, moved:false, touch:e.pointerType === 'touch'};
    else { press = null; pinch0 = pinchDist(); }
    if (active) active.vyaw = 0;                       // catch a spinning badge
    fling = {v:0, t:e.timeStamp};
  });
  function pinchDist() { const [a, b] = [...pointers.values()]; return Math.hypot(a.x - b.x, a.y - b.y); }
  canvas.addEventListener('pointermove', e => {
    const p = pointers.get(e.pointerId);
    if (p) {
      const dx = e.clientX - p.x, dy = e.clientY - p.y;
      p.x = e.clientX; p.y = e.clientY;
      if (pointers.size === 2) {
        const d = pinchDist();
        if (pinch0 > 0) goal.zoom = clamp(goal.zoom * pinch0 / d, 0.45, 1.7);
        pinch0 = d;
        return;
      }
      if (press && !press.moved && Math.hypot(e.clientX - press.x, e.clientY - press.y) > (press.touch ? 8 : 5)) { press.moved = true; hovered = null; }
      if (press && press.moved) {
        canvas.classList.add('drag');
        if (active && active.mode === 'out') {
          active.uyaw += dx * 0.011;
          active.upitch = clamp(active.upitch + dy * 0.008, -1.2, 1.2);
          const dt = Math.max(1, e.timeStamp - fling.t) / 1000;    // how fast it's being turned, for the fling
          fling.v = lerp(fling.v, dx * 0.011 / dt, 0.5); fling.t = e.timeStamp;
        } else {
          goal.theta -= dx * 0.0065;
          goal.dphi -= dy * 0.005;
          recenterIn = RECENTER;
        }
      }
      return;
    }
    if (e.pointerType === 'touch' || state === 'loading') return;
    aim(e.clientX, e.clientY);
    hovered = state === 'open' && !active ? pickBadge() : null;
    const can = hovered || (state === 'closed' && onCase()) || (state === 'open' && !active && onLid()) || (active && pickBadge() === active);
    canvas.classList.toggle('point', !!can);
  });
  function release(e) {
    pointers.delete(e.pointerId);
    canvas.classList.remove('drag');
    if (pointers.size === 1) { const [q] = pointers.values(); press = {x:q.x, y:q.y, moved:true}; return; }
    if (press && press.moved && active && active.mode === 'out' && e.timeStamp - fling.t < 80)
      active.vyaw = clamp(fling.v, -18, 18);           // let go mid-turn: it keeps spinning and slows down
    if (!press || press.moved || pointers.size) { press = null; return; }
    press = null;
    aim(e.clientX, e.clientY);
    if (state === 'closed') { if (onCase()) openCase(); return; }
    if (state !== 'open') return;
    const b = pickBadge();
    if (active) { if (b === active) active.spin = 0; else putBack(); return; }
    if (b) present(b);
    else if (onLid()) closeCase();
  }
  canvas.addEventListener('pointerup', release);
  canvas.addEventListener('pointercancel', e => { pointers.delete(e.pointerId); press = null; canvas.classList.remove('drag'); });
  canvas.addEventListener('pointerleave', e => { if (e.pointerType !== 'touch' && !pointers.size) { hovered = null; canvas.classList.remove('point'); } });
  canvas.addEventListener('wheel', e => {
    if (state === 'loading') return;
    e.preventDefault();
    goal.zoom = clamp(goal.zoom * Math.exp(e.deltaY * 0.0012), 0.45, 1.7);
  }, {passive:false});
  canvas.addEventListener('keydown', e => {
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault();
      if (state === 'closed') openCase();
      else if (state === 'open') active ? putBack() : closeCase();
    } else if (e.key === 'Escape') putBack();
    else if (state === 'open' && (e.key === 'ArrowRight' || e.key === 'ArrowLeft')) {
      const list = badges.filter(b => b.shown);
      if (!list.length) return;
      e.preventDefault();
      const k = active ? list.indexOf(active) : -1;
      present(list[k < 0 ? 0 : (k + (e.key === 'ArrowRight' ? 1 : list.length - 1)) % list.length]);
    }
  });

  // ---------------------------------------------------------------- the badge held up to the camera
  const fwd = new V3(), camRight = new V3(), camUp = new V3(), toCam = new V3(), m4 = new THREE.Matrix4();
  const qFace = new Q(), qYaw = new Q(), qPitch = new Q(), qTilt = new Q(), qSpin = new Q();
  // taking a badge out: it pops out of its pocket already whirling (two turns), glides to the middle of
  // the screen and the whirl eases off into a face-on stop
  const FLY = 0.75, SPIN = {turns:2, dur:1.25, from:0.08};
  const spinAngle = s => REDUCED ? 0 : SPIN.turns * 2 * Math.PI * (1 - (1 - Math.min(1, s / SPIN.dur)) ** 3);
  function presentPose(b, outP, outQ) {
    camera.getWorldDirection(fwd);
    const camDist = camera.position.distanceTo(tgtNow);
    const th = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2));
    const side = LAYOUT.mode === 'side', spot = !side && LAYOUT.spot;
    // badge radius, as a share of half the view's height: filling the card's window, or large beside the card
    const want = spot ? b.r / (spot.r / (size.h / 2) * th) : b.r / (0.42 * th * Math.min(1, camera.aspect * 1.5));
    // it stays in front of the case (and the veil that hides it); where that clamp would show it larger or smaller
    // than wanted (a tall window, a zoomed-in view), the badge itself is scaled so it still fits its window
    const d = clamp(want, 3, camDist * 0.62);
    b.presentD = d;
    b.presentK = clamp(d / want, 0.2, 2);
    camRight.set(1, 0, 0).applyQuaternion(camera.quaternion);
    camUp.set(0, 1, 0).applyQuaternion(camera.quaternion);
    // in the card's window when the card is a sheet; left of the card when it sits beside
    outP.copy(camera.position).addScaledVector(fwd, d);
    if (spot) {
      outP.addScaledVector(camRight, (spot.x / size.w * 2 - 1) * d * th * camera.aspect);
      outP.addScaledVector(camUp, (1 - spot.y / size.h * 2) * d * th);
    } else if (side) outP.addScaledVector(camRight, -0.36 * d * th * camera.aspect);
    else outP.addScaledVector(camUp, 0.2 * d * th);
    toCam.copy(fwd).negate();
    qFace.setFromRotationMatrix(m4.makeBasis(camRight, toCam, tmp.copy(camUp).negate()));   // face toward the viewer, top edge up
    qYaw.setFromAxisAngle(camUp, b.yaw + (REDUCED ? 0 : Math.sin(time * 0.6) * 0.12));
    qPitch.setFromAxisAngle(camRight, b.pitch + (REDUCED ? 0 : Math.sin(time * 0.45) * 0.05));
    outQ.copy(qFace).premultiply(qYaw).premultiply(qPitch);
  }

  // ---------------------------------------------------------------- reveal effects, only while a badge is held up
  // the case fades away behind the badge, a soft halo in the badge's colour flares as the spin settles, a small
  // light sweeps across its face (a real glint on the metal and enamel) and a few sparkles twinkle round the rim
  function fxTex(px, draw) {
    const c = document.createElement('canvas');
    c.width = c.height = px;
    draw(c.getContext('2d'), px / 2);
    const t = new THREE.CanvasTexture(c);
    t.colorSpace = THREE.SRGBColorSpace;
    return t;
  }
  const glowTex = fxTex(128, (g, c) => {
    const r = g.createRadialGradient(c, c, 0, c, c, c);
    [[0, 1], [0.22, 0.42], [0.55, 0.1], [1, 0]].forEach(([o, a]) => r.addColorStop(o, `rgba(255,255,255,${a})`));
    g.fillStyle = r; g.fillRect(0, 0, 2 * c, 2 * c);
  });
  const sparkTex = fxTex(64, (g, c) => {
    const r = g.createRadialGradient(c, c, 0, c, c, c * 0.45);
    r.addColorStop(0, 'rgba(255,255,255,1)'); r.addColorStop(1, 'rgba(255,255,255,0)');
    g.fillStyle = r; g.fillRect(0, 0, 2 * c, 2 * c);
    g.fillStyle = '#fff';
    for (const [w, h] of [[c * 0.08, c * 0.96], [c * 0.96, c * 0.08]]) {    // four-point star
      g.beginPath(); g.moveTo(c - w, c); g.lineTo(c, c - h); g.lineTo(c + w, c); g.lineTo(c, c + h); g.closePath(); g.fill();
    }
  });
  const fxMat = (map, extra) => new THREE.SpriteMaterial({map, transparent:true, depthWrite:false, fog:false, toneMapped:false,
                                                           blending:THREE.AdditiveBlending, opacity:0, ...extra});
  const fxGroup = new THREE.Group();
  scene.add(fxGroup);
  const veil = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.MeshBasicMaterial({color:BG, transparent:true,
                              opacity:0, depthWrite:false, fog:false, toneMapped:false}));
  const halo = new THREE.Sprite(fxMat(glowTex));
  const sparks = Array.from({length:12}, () => {
    const s = new THREE.Sprite(fxMat(sparkTex));
    s.visible = false;
    fxGroup.add(s);
    return {s, off:new V3(), t0:0, life:1, size:1, spin:0};
  });
  fxGroup.add(veil, halo);
  const glint = new THREE.PointLight(0xffffff, 0, 5, 2);                  // in the scene from the start, so no shader rebuild
  scene.add(glint);
  { const render = gtao.render.bind(gtao);                                  // effects stay out of the occlusion pass
    gtao.render = (...a) => { const v = fxGroup.visible; fxGroup.visible = false; render(...a); fxGroup.visible = v; }; }
  const FX = {b:null, veil:0, halo:0, lastSpin:0, accent:new THREE.Color(), white:new THREE.Color(1, 1, 1)};
  const bump = (x, c, w) => Math.exp(-(((x - c) / w) ** 2));
  function updateFx(dt) {
    const b = active && active.mode === 'out' ? active : null;
    if (b && b !== FX.b) { FX.b = b; FX.lastSpin = 0; FX.accent.set(DATA.info[b.name].accent); for (const p of sparks) p.s.visible = false; }
    const src = FX.b;
    FX.veil += ((b ? 1 : 0) - FX.veil) * damp(dt, b ? 4.5 : 7);
    fxGroup.visible = !!src && (FX.veil > 0.003 || FX.halo > 0.003);
    glint.intensity = 0;
    if (!fxGroup.visible) return;
    const th = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)), p = src.g.position, s = src.spin;
    const R = src.r * src.presentK;                  // the held badge's radius, at the size it is shown
    camera.getWorldDirection(fwd);
    // veil: a camera-facing sheet in the page's own colour just behind where the badge is held.  A held badge is
    // shown on its own (the user: "REMOVE THE CASE FROM HERE"): the case fades out behind it and back in after
    const L = (src.presentD || 8) + 1.3;
    veil.position.copy(camera.position).addScaledVector(fwd, L);
    veil.quaternion.copy(camera.quaternion);
    veil.scale.set(2.6 * L * th * camera.aspect, 2.6 * L * th, 1);
    veil.material.opacity = FX.veil;
    // halo: a glow in the badge's colour, flaring as the whirl comes to rest
    const haloWant = b ? (REDUCED ? 0.2 : 0.2 * clamp((s - 0.25) / 0.5, 0, 1) + 0.38 * bump(s, 1.05, 0.28)) : 0;
    FX.halo += (haloWant - FX.halo) * damp(dt, b ? 9 : 8);
    halo.position.copy(p).addScaledVector(fwd, 0.6);
    halo.scale.setScalar(R * 3.1 * (1 + 0.1 * bump(s, 1.05, 0.3)));
    halo.material.color.copy(FX.accent).lerp(FX.white, 0.25);
    halo.material.opacity = FX.halo;
    if (!b || REDUCED) { for (const q of sparks) q.s.visible = false; return; }
    // glint: a small light passes diagonally across the face, top left to bottom right
    const gk = (s - 0.8) / 0.85;
    if (gk > 0 && gk < 1) {
      const r = R;
      glint.position.copy(p).addScaledVector(fwd, -1.6)
        .addScaledVector(camRight, lerp(-1.5 * r, 1.5 * r, gk)).addScaledVector(camUp, lerp(0.9 * r, -0.9 * r, gk));
      glint.intensity = 4 * Math.sin(Math.PI * gk) ** 1.5;
    }
    // sparkles: once per spin, as it settles
    if (FX.lastSpin < 0.85 && s >= 0.85) {
      sparks.forEach((q, i) => {
        const a = (i / sparks.length) * Math.PI * 2 + Math.random() * 0.5, rr = R * (0.8 + Math.random() * 0.4);
        q.off.copy(camRight).multiplyScalar(Math.cos(a) * rr).addScaledVector(camUp, Math.sin(a) * rr).addScaledVector(fwd, -0.35);
        q.t0 = s + Math.random() * 0.55; q.life = 0.5 + Math.random() * 0.35;
        q.size = R * (0.28 + Math.random() * 0.26); q.spin = (Math.random() - 0.5) * 3;
        q.s.material.color.copy(FX.accent).lerp(FX.white, 0.65);
        q.s.visible = true;
      });
    }
    FX.lastSpin = s;
    for (const q of sparks) {
      if (!q.s.visible) continue;
      const k = (s - q.t0) / q.life;
      if (k >= 1) { q.s.visible = false; continue; }
      const v = k > 0 ? Math.sin(Math.PI * k) : 0;
      q.s.position.copy(p).add(q.off);
      q.s.scale.setScalar(q.size * (0.35 + 0.65 * v));
      q.s.material.rotation += q.spin * dt;
      q.s.material.opacity = 0.95 * v;
    }
  }

  // ---------------------------------------------------------------- frame loop (runs only while the element is on screen)
  const clock = new THREE.Clock(), poseP = new V3(), poseQ = new Q(), ctrl = new V3(), AX = new V3(1, 0, 0);
  function bez(out, a, c, b, t) { return out.set(0, 0, 0).addScaledVector(a, (1 - t) ** 2).addScaledVector(c, 2 * (1 - t) * t).addScaledVector(b, t * t); }
  function tick() {
    const raw = clock.getDelta();
    // (timed from when the badges are ready: the inside arriving and compiling makes a few slow frames before that)
    if (trayDone && perf.level < 2 && document.visibilityState === 'visible' && raw < 0.5) {
      perf.t += raw;
      if (++perf.n === 90) {
        if (perf.t / perf.n > 0.034) {
          perf.level++;
          if (perf.level === 1) gtao.enabled = false; else resize();
        }
        perf.n = perf.t = 0;
      }
    }
    frame(Math.min(raw, 0.05), true);
  }
  let onScreen = true;
  function loop() { renderer.setAnimationLoop(onScreen && !disposed ? tick : null); if (onScreen) clock.getDelta(); }
  function frame(dt, draw) {
    time += dt;
    if (lidAnim) {
      if (lidAnim.delay > 0) lidAnim.delay -= dt;
      else {
        lidAnim.t += dt / lidAnim.dur;
        const p = Math.min(1, lidAnim.t);
        openF = lidAnim.open ? ease.outBack(p) : 1 - ease.inOut(p);
        if (p >= 1) { state = lidAnim.open ? 'open' : 'closed'; openF = lidAnim.open ? 1 : 0; lidAnim = null; }
      }
    }
    if (lid) lid.rotation.x = LID_OPEN * openF;
    const fr = clamp(openF, 0, 1);

    // camera: framing follows the lid, the viewer steers around it, and it drifts back to the middle once let go
    if (recenterIn > 0 && !pointers.size && (recenterIn -= dt) <= 0) {
      goal.theta = HERO + Math.round((goal.theta - HERO) / (2 * Math.PI)) * 2 * Math.PI;
      goal.dphi = 0;
    }
    const base = lerp(PHI_CLOSED, PHI_OPEN, fr);
    goal.dphi = clamp(goal.dphi, 0.2 - base, 1.45 - base);
    const k = damp(dt, 7);
    orbit.theta += (goal.theta - orbit.theta) * k;
    orbit.dphi += (goal.dphi - orbit.dphi) * k;
    orbit.zoom += (goal.zoom - orbit.zoom) * k;
    const r = lerp(fitC.d, fitO.d, fr) * orbit.zoom;
    tgtNow.lerpVectors(fitC.tgt, fitO.tgt, fr);
    camera.position.setFromSphericalCoords(r, base + orbit.dphi, orbit.theta).add(tgtNow);
    camera.lookAt(tgtNow);
    camera.updateMatrixWorld();
    scene.fog.near = r + 14; scene.fog.far = r + 60;

    // badges
    for (const b of badges) {
      const g = b.g;
      if (!b.shown) {                                // not earned: no badge, an empty pocket
        if (b.morph !== undefined) { b.w = 1; b.wv = 0; cushion.morphTargetInfluences[b.morph] = 1; }
        continue;
      }
      if (b.mode === 'home') {
        const want = b === hovered && state === 'open' ? 1 : 0;
        b.lift += (want - b.lift) * damp(dt, want ? 9 : 7);
        g.position.copy(b.home.p); g.position.y += 0.42 * b.lift;
        qTilt.setFromAxisAngle(AX, 0.18 * b.lift);
        g.quaternion.copy(b.home.q).premultiply(qTilt);
      } else if (b.mode === 'out') {
        b.t = Math.min(1, b.t + dt / (REDUCED ? 0.01 : FLY));
        if (b.t >= SPIN.from) b.spin += dt;
        if (b.vyaw && !pointers.size) {               // a flung badge spins on and slows down
          b.uyaw += b.vyaw * dt;
          b.vyaw *= Math.exp(-2.2 * dt);
          if (Math.abs(b.vyaw) < 0.05) b.vyaw = 0;
        }
        b.yaw += (b.uyaw - b.yaw) * damp(dt, 10);
        b.pitch += (b.upitch - b.pitch) * damp(dt, 10);
        presentPose(b, poseP, poseQ);
        const e = REDUCED ? 1 : 1 - (1 - b.t) ** 3;   // quick off the cushion, a long soft glide into place
        ctrl.lerpVectors(b.from.p, poseP, 0.3).y += 2.4;
        bez(g.position, b.from.p, ctrl, poseP, e);
        g.quaternion.slerpQuaternions(b.from.q, poseQ, e);
        g.quaternion.premultiply(qSpin.setFromAxisAngle(camUp, spinAngle(b.spin)));   // the whirl, about the view's upright
        g.scale.setScalar(lerp(b.from.s, b.home.s * b.presentK, e));
        if (b === active && cardFor !== b && b.spin >= CARD_AT) showCard(b);
      } else if (b.mode === 'back') {
        b.t = Math.min(1, b.t + dt / (REDUCED ? 0.01 : 0.8));
        const e = ease.inOut(b.t);
        ctrl.lerpVectors(b.from.p, b.home.p, 0.7).y += 1.6;
        bez(g.position, b.from.p, ctrl, b.home.p, e);
        g.quaternion.slerpQuaternions(b.from.q, b.home.q, e);
        g.scale.setScalar(lerp(b.from.s, b.home.s, e));
        if (b.t >= 1) { b.mode = 'home'; b.lift = 0; }
      }
      // velvet: follows the badge up on a soft, slightly bouncy spring; never rises into it
      if (b.morph !== undefined) {
        const h = Math.max(0, g.position.y - b.home.p.y);
        const u = clamp(h / VELVET.reach, 0, 1);
        const want = VELVET.max * u * u * (3 - 2 * u);
        if (REDUCED || dt === 0) { b.w = want; b.wv = 0; }
        else {
          b.wv += (VELVET.k * (want - b.w) - 2 * VELVET.zeta * Math.sqrt(VELVET.k) * b.wv) * dt;
          b.w += b.wv * dt;
        }
        const cap = h / VELVET.rise;                 // the badge's underside pins it down as it lands
        if (b.w > cap) { b.w = cap; b.wv = Math.min(b.wv, 0); }
        cushion.morphTargetInfluences[b.morph] = b.w;
      }
    }
    updateFx(dt);
    shineStep();
    // while the model's shaders compile, nothing is drawn (the page shows its fade): a frame drawing it would wait for
    // them, and stall the page.  Frames before the model arrives still draw, building the floor's and the effects' shaders
    // while the download runs
    if (draw && (state !== 'loading' || !root)) composer.render(dt);
  }

  // ---------------------------------------------------------------- size, visibility, start
  const ro = new ResizeObserver(() => resize());
  ro.observe(host);
  const io = new IntersectionObserver(entries => {
    const e = entries[entries.length - 1];
    onScreen = e.isIntersecting;
    if (onScreen) start();                           // loading="lazy": fetch once it comes near the screen
    loop();
  }, {rootMargin:'200px'});
  io.observe(host);
  resize();
  if (!opts.lazy) start();
  loop();

  function dispose() {
    disposed = true;
    renderer.setAnimationLoop(null);
    ro.disconnect(); io.disconnect();
    scene.traverse(o => {
      if (o.geometry) o.geometry.dispose();
      for (const m of [].concat(o.material || [])) {
        for (const v of Object.values(m)) if (v && v.isTexture) v.dispose();
        m.dispose();
      }
    });
    for (const t of [glowTex, sparkTex, NOISE, logoTex]) t?.dispose();
    if (scene.environment) scene.environment.dispose();
    badgeEnv?.dispose(); pmrem.dispose(); gtao.dispose(); composer.dispose();
    renderer.dispose(); renderer.forceContextLoss();
  }

  const api = {
    setData, dispose, get state() { return state; },
    open: openCase, close: closeCase, putBack,
    present: name => { const b = badges.find(x => x.name.toLowerCase() === String(name).toLowerCase()); if (b) present(b); },
  };
  if (globalThis.__KC_TEST__) Object.defineProperties(api, Object.getOwnPropertyDescriptors({   // deterministic stepping for automated checks
    badges, camera, scene, composer, FX, SHINE, get cushion() { return cushion; }, get time() { return time; }, set time(v) { time = v; },
    pause: () => { onScreen = false; loop(); },
    step: (n, dt = 1 / 60, draw = false) => { for (let i = 0; i < n; i++) frame(dt, draw && i === n - 1); },
    draw: () => composer.render(1e-6),
  }));
  return api;
}

// ------------------------------------------------------------------ the element
class KantoCase extends HTMLElement {
  static observedAttributes = ['src', 'interior', 'light', 'set'];
  #v = null;
  #data = undefined;
  #queued = false;

  get data() { return this.#data; }
  set data(d) { this.#data = d; this.#v?.setData(d); }
  get state() { return this.#v ? this.#v.state : 'idle'; }
  open() { this.#v?.open(); }
  close() { this.#v?.close(); }
  present(name) { this.#v?.present(name); }
  putBack() { this.#v?.putBack(); }
  get viewer() { return globalThis.__KC_TEST__ ? this.#v : undefined; }

  connectedCallback() {
    if (this.#queued || this.#v) return;
    this.#queued = true;
    queueMicrotask(() => {                           // attributes and data set right after creation still count
      this.#queued = false;
      if (!this.isConnected || this.#v) return;
      this.#mount();
    });
  }
  disconnectedCallback() {
    queueMicrotask(() => { if (!this.isConnected && this.#v) { this.#v.dispose(); this.#v = null; } });
  }
  attributeChangedCallback(name, oldV, newV) {
    if (oldV === newV || !this.#v) return;
    this.#v.dispose(); this.#v = null;                 // a different model or light: start again
    this.#mount();
  }
  #mount() {
    const shadow = this.shadowRoot || this.attachShadow({mode:'open'});
    shadow.innerHTML = `<style>${CSS}</style>${HTML}`;
    if (this.#data === undefined) {                  // plain HTML: <kanto-case><script type="application/json">{...}</script></kanto-case>
      const s = this.querySelector('script[type="application/json"]');
      if (s) try { this.#data = JSON.parse(s.textContent); } catch (e) { console.error('<kanto-case> data', e); }
    }
    const set = SETS[this.getAttribute('set')] ? this.getAttribute('set') : 'kanto';
    // the card's typefaces only once the case shows: fetched at the start, they took bandwidth from the model
    if (SETS[set].slab) this.addEventListener('ready', slabFonts, {once:true});
    this.#v = mount(this, shadow, {
      set,
      src: this.getAttribute('src') || new URL(SETS[set].model, import.meta.url).href,
      interior: this.getAttribute('interior'),        // the model's inside, in a file of its own (see loadModel)
      light: this.getAttribute('light') || new URL('studio.hdr', import.meta.url).href,
      lazy: this.getAttribute('loading') === 'lazy',
      data: this.#data,
    });
  }
}
if (!customElements.get('kanto-case')) customElements.define('kanto-case', KantoCase);
export { KantoCase };
