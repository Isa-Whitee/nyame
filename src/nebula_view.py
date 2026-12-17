"""
The web, drawn as a nebula.

- The blazing core is the MAIN TOPIC: the thing the imported files are most about.
- Every other thing (people, places, IDs) and every record (a row, a line of a statement) is a point of
  light on an orbit ring around it. One ring per group (a file, or a kind of thing), closest rings for the
  groups closest to the topic. Comets of light circle the rings; thin lines are the links.
- Two giant eyes watch from behind the nebula and follow your mouse. Click a point or a line: Nyame's hands of light
  drop strings onto it and pull it into focus, the chain back to the core lights up, and the panel explains
  how it connects to the main topic, in the order it happened, with the source behind every step.
  Cmd/Ctrl-click to light up several at once and see them on one timeline.
- Left-drag spins it any way, right-drag (or shift-drag) moves it, scroll zooms. F focuses, R resets.

Text from uploaded files reaches the page only as JSON and is only ever written as text, never as HTML.
"""
from graph_view import safe_json


def nebula_html(web, topic, height=780):
    nodes = list(web.nodes.values())
    payload = [{**{k: n[k] for k in ("id", "label", "kind", "group", "details", "when", "when_label", "source", "text")},
                "case_kind": n.get("case_kind", "")} for n in nodes]
    edges = [{"a": e["from"], "b": e["to"], "l": e["label"], "ev": e["evidence"]} for e in web.edges]
    return TEMPLATE.replace("__HEIGHT__", str(height)).replace("__NODES__", safe_json(payload)) \
        .replace("__EDGES__", safe_json(edges)).replace("__TOPIC__", safe_json(topic))


TEMPLATE = r"""<!DOCTYPE html><html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap" rel="stylesheet">
<style>
*{box-sizing:border-box}
html,body{margin:0;height:100%;background:#000;color:#e6edf3;font-family:Inter,-apple-system,Helvetica,sans-serif;font-size:12px;overflow:hidden}
#wrap{position:relative;height:__HEIGHT__px;border-radius:10px;overflow:hidden;background:#000;border:1px solid #1c232d}
canvas{position:absolute;inset:0;width:100%;height:100%;cursor:grab}
.mono{font-family:'JetBrains Mono',monospace}
.hud{position:absolute;z-index:3}
.tl{left:12px;top:12px;display:flex;gap:8px;align-items:center}
.tl input{width:min(230px,52vw);background:rgba(14,18,24,.85);border:1px solid #2a3340;color:#e6edf3;border-radius:6px;padding:7px 10px;font:inherit;outline:none}
.tl input:focus{border-color:#4c90f0}
.topic{background:rgba(14,18,24,.85);border:1px solid #2a3340;border-radius:6px;padding:6px 10px;color:#abb3bf}
.topic b{color:#fff;font-weight:600}
.tr{right:12px;top:12px;display:flex;gap:6px}
.btn{background:rgba(30,36,44,.9);border:1px solid #333d4a;color:#e6edf3;border-radius:999px;padding:6px 12px;cursor:pointer;font:500 12px Inter;white-space:nowrap}
.btn:hover,.btn.on{border-color:#8fb6f5;background:rgba(45,114,210,.25)}
.bl{left:12px;bottom:10px;color:#7d8796;font:11px 'JetBrains Mono',monospace}
.br{right:12px;bottom:10px;color:#5d6673;font-size:11px}
.tip{position:absolute;pointer-events:none;z-index:6;background:rgba(14,18,24,.94);border:1px solid #333d4a;border-radius:6px;padding:6px 9px;max-width:300px;display:none}
.tip .hint2{color:#7d8796;font-size:10.5px;margin-top:3px}
.tip .k{color:#8fb6f5;font:600 9px 'JetBrains Mono',monospace;letter-spacing:.12em;text-transform:uppercase}
/* analysis panel: the Palantir-style read-out */
.an{position:absolute;right:0;top:0;bottom:0;width:min(380px,100%);background:rgba(17,20,24,.97);border-left:1px solid #2f343c;z-index:8;display:none;overflow:auto}
.an .hd{padding:14px 16px 10px;border-bottom:1px solid #2f343c;position:sticky;top:0;background:#111418;z-index:1}
.an .eyebrow{color:#8f99a8;font:600 10px 'JetBrains Mono',monospace;letter-spacing:.14em}
.an h3{margin:4px 0 2px;font-size:16px;line-height:1.3;word-break:break-word}
.an .meta{color:#8f99a8;font-size:11px}
.an .x{position:absolute;right:12px;top:10px;color:#8f99a8;cursor:pointer;font-size:18px}
.an .sec{padding:12px 16px 4px;color:#8f99a8;font:600 10px 'JetBrains Mono',monospace;letter-spacing:.14em;border-top:1px solid #252a31}
.an .sum{padding:4px 16px 8px;line-height:1.55;color:#d3d8de}
.chain{display:flex;flex-wrap:wrap;align-items:center;gap:4px;padding:4px 16px 10px}
.chip{display:inline-flex;align-items:center;gap:6px;background:#1c2127;border:1px solid #383e47;border-radius:4px;padding:3px 7px;cursor:pointer;max-width:330px}
.chip:hover{border-color:#8fb6f5}
.chip .ic{width:16px;height:16px;border-radius:3px;display:grid;place-items:center;font:700 9px 'JetBrains Mono',monospace;color:#111418;flex:none}
.chip span{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.arrow{color:#5f6b7c;font:10px 'JetBrains Mono',monospace;padding:0 2px}
.tlx{position:relative;padding:4px 16px 8px 16px}
.ev{display:grid;grid-template-columns:84px 14px 1fr;gap:0 6px;padding:6px 0}
.ev .t{color:#d3d8de;font:500 11px 'JetBrains Mono',monospace;text-align:right;padding-top:1px}
.ev .t.u{color:#5f6b7c}
.ev .t small{display:block;color:#7d8796;font-weight:400;font-size:10px;margin-top:1px}
.ev .d{position:relative}.ev .d:before{content:"";position:absolute;left:6px;top:-6px;bottom:-6px;width:1px;background:#383e47}
.ev .d i{position:absolute;left:2px;top:4px;width:9px;height:9px;border-radius:50%;background:#111418;border:2px solid #8fb6f5}
.ev .src{display:inline-block;font:500 10px 'JetBrains Mono',monospace;color:#8fb6f5;background:rgba(45,114,210,.12);border:1px solid rgba(76,144,240,.3);border-radius:3px;padding:0 5px;margin-bottom:3px}
.ev .tx{color:#c5cbd3;line-height:1.45;word-break:break-word}
.ev .tx b{color:#fff;background:rgba(244,185,66,.16);border-radius:2px;padding:0 2px;font-weight:600}
.ev .tags{margin-top:3px}.ev .tags em{font-style:normal;font:600 9px 'JetBrains Mono',monospace;border-radius:3px;padding:0 4px;margin-right:3px;color:#111418}
.props{width:100%;border-collapse:collapse;margin:2px 0 10px}
.props td{padding:4px 16px;border-bottom:1px solid #1f242b;vertical-align:top;word-break:break-word}
.props td:first-child{color:#8f99a8;width:36%;font:11px 'JetBrains Mono',monospace}
.srcs{padding:2px 16px 12px;display:flex;flex-wrap:wrap;gap:6px}
.srcs span{font:11px 'JetBrains Mono',monospace;color:#c5cbd3;background:#1c2127;border:1px solid #383e47;border-radius:3px;padding:2px 6px}
.acts{padding:10px 16px 16px;display:flex;gap:6px}
.hint{padding:10px 16px;color:#8f99a8;line-height:1.5;border-top:1px solid #252a31}
#wrap{box-shadow:inset 0 0 0 1px #374759}
.tl input,.topic,.btn,.cz,.tip{border-radius:3px;background:#101925f5;border-color:#344354}
.topic{max-width:21vw;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.an{width:350px;background:#0d151ffb;border-color:#354654}
.an .hd{background:#142131;border-top:2px solid #da9354}
.an .eyebrow{color:#ffc47e}.an .sec{color:#96bde2}
.bl,.br{color:#afc2d5;background:#09111cda;padding:5px;pointer-events:none}
@media(max-width:980px){.br,.topic{display:none}}
@media(max-width:779px){.an{top:62%;width:100%;border-top:1px solid #46566b}.tl input{width:160px}}
@media(max-width:510px){.tl input{width:calc(100vw - 48px)}.tr{left:12px;top:49px}.cz{top:84px}}
/* phones: the read-out takes the bottom half, so Nyame's eyes and hands stay in view above it */
@media (max-width:600px){.br{display:none}.bl{right:12px;line-height:1.4}.an{top:auto;height:52%;width:100%;border-left:0;border-top:1px solid #2f343c;border-radius:12px 12px 0 0}}
</style></head><body>
<div id="wrap">
<canvas id="c"></canvas>
<div class="hud tl"><input id="q" placeholder="Search the web…  (Enter)" autocomplete="off"></div>
<div class="hud tr"><button class="btn" id="reset">Reset view</button></div>
<div class="hud bl" id="note"></div>
<div class="hud br">Click a point to see how it connects · drag to spin · scroll to zoom</div>
<div class="tip" id="tip"></div>
<div class="an" id="an"></div>
</div>
<script>
"use strict";
const NODES = __NODES__, EDGES = __EDGES__, TOPIC_ID = __TOPIC__;
const wrap = document.getElementById("wrap"), cv = document.getElementById("c"), ctx = cv.getContext("2d");
let W = 0, H = 0, DPR = Math.min(2, window.devicePixelRatio || 1);
function resize(){ W = wrap.clientWidth; H = wrap.clientHeight; cv.width = W*DPR; cv.height = H*DPR; ctx.setTransform(DPR,0,0,DPR,0,0); }
new ResizeObserver(resize).observe(wrap); resize();
let seed = 11; const rnd = () => (seed = seed*16807 % 2147483647) / 2147483647;
const gauss = () => (rnd()+rnd()+rnd()-1.5)/1.5;
const el = (t, c, x) => { const e = document.createElement(t); if (c) e.className = c; if (x !== undefined) e.textContent = x; return e; };

// ---------- graph ----------
const n = NODES.length, idx = {}; NODES.forEach((d, i) => idx[d.id] = i);
const adj = NODES.map(() => []);
EDGES.forEach((e, k) => { e.k = k; e.i = idx[e.a]; e.j = idx[e.b]; if (e.i === undefined || e.j === undefined) return; adj[e.i].push([e.j, k]); adj[e.j].push([e.i, k]); });
const LINKS = EDGES.filter(e => e.i !== undefined && e.j !== undefined);
const T = idx[TOPIC_ID] ?? 0;
const dist = new Array(n).fill(Infinity), parent = new Array(n).fill(-1), pedge = new Array(n).fill(-1);
if (n) { dist[T] = 0; const q = [T]; for (let h = 0; h < q.length; h++) { const u = q[h]; for (const [v, k] of adj[u]) if (dist[v] === Infinity) { dist[v] = dist[u] + 1; parent[v] = u; pedge[v] = k; q.push(v); } } }
const degree = adj.map(a => a.length);

// ---------- big files: an overview first, every detail one click or search away ----------
// With thousands of points the picture turns to noise. So a big web opens showing only the core, the most
// connected things and each group's ring (with its count). Click or search anything and its own web
// (its links and its closest neighbours) lights up on top; the panel still lists every record behind it.
const BIG = n > 400, SHOW_MAX = W <= 600 ? 24 : 60, NEAR_MAX = W <= 600 ? 20 : 40;   // fewer on a phone
const shown = new Set([T]);
if (BIG) {
  NODES.map((d, i) => i).filter(i => i !== T && NODES[i].kind !== "record")
    .sort((a, b) => degree[b] - degree[a]).slice(0, SHOW_MAX).forEach(i => shown.add(i));
  for (const [v] of adj[T].slice(0, 20)) shown.add(v);       // what the case itself points at
}
const visible = i => !BIG || shown.has(i) || lit.has(i);
function nearest(i){   // a point's closest neighbours: things first (most connected), then dated records
  if (!BIG || adj[i].length <= NEAR_MAX) return adj[i];
  const rank = ([v]) => (NODES[v].kind === "record" ? 1e6 : 0) - degree[v] + (NODES[v].when ? 0 : 1e5);
  let records = 0;   // at most 12 records on the picture; the panel's timeline still lists every one
  return adj[i].slice().sort((a, b) => rank(a) - rank(b))
    .filter(([v]) => NODES[v].kind !== "record" || ++records <= 12).slice(0, NEAR_MAX);
}

// ---------- groups = rings, closest groups innermost ----------
// Small groups share a ring, and there are never more than MAX_RINGS, so the picture stays readable.
const MAX_RINGS = 8;
const groupsMap = Object.create(null);
NODES.forEach((d, i) => { if (i === T) return; (groupsMap[d.group] = groupsMap[d.group] || []).push(i); });
const meanDist = members => { const reach = members.filter(i => dist[i] < Infinity);
  return (reach.length ? reach.reduce((s, i) => s + dist[i], 0) / reach.length : 99) + (reach.length < members.length ? 3 : 0); };
const fold = (list, name) => ({ name, members: list.flatMap(g => g.members), mean: Math.max(...list.map(g => g.mean)) + 0.5 });
let groups = Object.entries(groupsMap).map(([name, members]) => ({ name, members, mean: meanDist(members) }));
const small = groups.filter(g => g.members.length < 3);
groups = groups.filter(g => g.members.length >= 3).sort((a, b) => a.mean - b.mean || b.members.length - a.members.length);
const smallThings = small.filter(g => NODES[g.members[0]].kind !== "record"), smallRecords = small.filter(g => NODES[g.members[0]].kind === "record");
if (smallThings.length) groups.push(fold(smallThings, "other things"));
if (smallRecords.length) groups.push(fold(smallRecords, "other records"));
if (groups.length > MAX_RINGS) groups = groups.slice(0, MAX_RINGS - 1).concat([fold(groups.slice(MAX_RINGS - 1), "everything else")]);
const GROUP_COLORS = ["#8fb6f5","#f4b942","#3ddc97","#c9a7ff","#ff8fa3","#36e0d0","#ffd166","#7f8cff","#f78c40","#90be6d","#f15bb5","#a7b2c0"];
const pos = new Array(n);
pos[T] = [0, 0, 0];
const rings = [];
groups.forEach((g, k) => {
  const R = groups.length === 1 ? 1.6 : 1.1 + k * 3.3 / (groups.length - 1);
  // gentle, alternating tilts: orderly orbits rather than a tangle
  const ax = (k % 2 ? 1 : -1) * (0.12 + rnd() * 0.3), az = (rnd() - 0.5) * 0.7;
  const rot = (p) => { let [x, y, z] = p; let y1 = y*Math.cos(ax) - z*Math.sin(ax), z1 = y*Math.sin(ax) + z*Math.cos(ax);
                       let x2 = x*Math.cos(az) - y1*Math.sin(az), y2 = x*Math.sin(az) + y1*Math.cos(az); return [x2, y2, z1]; };
  const ms = g.members.slice().sort((a, b) => dist[a] - dist[b] || degree[b] - degree[a]);
  const off = rnd() * 6.283;
  // in a big web the points on show are spaced evenly round the ring, so they never bunch up
  const front = BIG ? ms.filter(i => shown.has(i)) : [], back = BIG ? ms.filter(i => !shown.has(i)) : ms;
  const slot = new Map(); front.forEach((i, j) => slot.set(i, j / front.length)); back.forEach((i, j) => slot.set(i, (j + 0.5) / back.length));
  ms.forEach(i => {
    const a = off + slot.get(i) * 6.283 + gauss() * 0.03, r = R * (1 + gauss() * 0.035);
    pos[i] = rot([Math.cos(a) * r, gauss() * 0.04 * R, Math.sin(a) * r]);
  });
  rings.push({ name: g.name, count: g.members.length, R, rot, color: GROUP_COLORS[k % GROUP_COLORS.length], angle: 0 });
  g.members.forEach(i => NODES[i].ring = k);
});
const RMAX = rings.length ? rings[rings.length - 1].R : 1;
// the few things that matter most get a name on the picture even before anything is clicked
const TOP = NODES.map((d, i) => i).filter(i => i !== T && NODES[i].kind !== "record" && dist[i] < Infinity)
  .sort((a, b) => degree[b] - degree[a]).slice(0, 6);

// dust: a faint haze around the core
const DUST = [];
for (let i = 0; i < 1800; i++) {
  const r = Math.pow(rnd(), 1.6) * (RMAX + 0.6) + 0.12, arm = Math.floor(rnd() * 2), a = r * 1.2 + arm * 3.1416 + gauss() * 0.6;
  DUST.push([Math.cos(a) * r, gauss() * 0.12 * Math.sqrt(r), Math.sin(a) * r]);
}
// comets: a few lights circling the rings
const COMETS = [];
for (let i = 0; i < 7; i++) {
  const ring = rings.length ? rings[Math.floor(rnd() * rings.length)] : null;
  const R = (ring ? ring.R : 1.5) * (1.04 + rnd() * 0.25) + 0.15;
  const ax = (rnd() - 0.5) * 0.9, az = (rnd() - 0.5) * 0.9;
  COMETS.push({ R, ax, az, ph: rnd() * 6.283, sp: (0.12 + rnd() * 0.2) * (rnd() < 0.5 ? -1 : 1), len: 0.6 + rnd() * 0.6 });
}
const STARS = Array.from({ length: 240 }, () => [rnd(), rnd(), rnd() * 0.9 + 0.3, rnd()]);

// ---------- view state ----------
const DEF = { color: "#ffffff", glow: 1, psz: 1, lsz: 1, lnk: 1, rng: 1, trl: 1, trs: 1, spn: 1, stars: true, names: true, bygroup: false, high: true };
const S = DEF;   // one calm look, no settings to fiddle with
let M = [1,0,0, 0,1,0, 0,0,1];          // rotation
function mul(A, B){ const C = new Array(9); for (let r = 0; r < 3; r++) for (let c = 0; c < 3; c++) C[r*3+c] = A[r*3]*B[c] + A[r*3+1]*B[3+c] + A[r*3+2]*B[6+c]; return C; }
const rotX = a => [1,0,0, 0,Math.cos(a),-Math.sin(a), 0,Math.sin(a),Math.cos(a)];
const rotY = a => [Math.cos(a),0,Math.sin(a), 0,1,0, -Math.sin(a),0,Math.cos(a)];
M = mul(rotX(0.42), M);
const M0 = M.slice();
let zoom = 1, panX = 0, panY = 0, F = [0,0,0], Ft = [0,0,0], zoomT = 1;
const P = new Float32Array(n * 3);
function proj(p, out, k){
  const x = p[0]-F[0], y = p[1]-F[1], z = p[2]-F[2];
  const X = M[0]*x+M[1]*y+M[2]*z, Y = M[3]*x+M[4]*y+M[5]*z, Z = M[6]*x+M[7]*y+M[8]*z;
  const unit = Math.min(stage, H*.82) / (2 * RMAX + 2.2) * zoom, f = 10 / (10 - Z);
  out[k] = stage/2 + panX + X*unit*f; out[k+1] = (W<780 && sel.length ? H*.41 : H*.57) + panY - Y*unit*f; out[k+2] = Z;
}
const tmp = new Float32Array(3);

// ---------- selection & story ----------
let sel = [], hover = -1, lit = new Set(), litEdges = new Set();
function chainTo(i){ const out = [i]; let u = i; while (parent[u] >= 0) { u = parent[u]; out.push(u); } return out.reverse(); }
function chainEdges(i){ const out = []; let u = i; while (parent[u] >= 0) { out.push(pedge[u]); u = parent[u]; } return out.reverse(); }
function evidence(i){
  const recs = new Set();
  for (const u of chainTo(i)) if (NODES[u].kind === "record") recs.add(u);
  if (NODES[i].kind === "record") { recs.add(i); for (const [t] of adj[i]) for (const [r] of adj[t].slice(0, 6)) if (NODES[r].kind === "record") recs.add(r); }
  else for (const [r] of adj[i].slice(0, 14)) if (NODES[r].kind === "record") recs.add(r);
  return [...recs];
}
function relight(){
  lit = new Set(); litEdges = new Set();
  for (const i of sel) { chainTo(i).forEach(u => lit.add(u)); chainEdges(i).forEach(k => litEdges.add(k)); lit.add(i);
                         for (const [v, k] of nearest(i)) { lit.add(v); litEdges.add(k); } }
}
function choose(i, add, edge=null){
  thread=edge;
  document.getElementById("tip").style.display="none";
  if (i < 0) { sel = []; pull = null; thread = null; panX = 0; panY = 0; relight(); panel(); return; }
  if (add) { const at = sel.indexOf(i); if (at >= 0) { sel.splice(at, 1); thread=null; } else { sel.push(i); touch(i); } }
  else { sel = [i]; touch(i); }
  if(thread){
    Ft=pos[thread.i].map((v,j)=>(v+pos[thread.j][j])/2);
    panX=panY=0;zoomT=1;
  }
  relight(); panel();
}
const LETTERS = "ABCDEFGHIJKLMNOP";
const TAGC = ["#8fb6f5","#f4b942","#3ddc97","#c9a7ff","#ff8fa3","#36e0d0"];
function kindIcon(i){
  const d = NODES[i]; const c = i === T ? "#ffffff" : S.bygroup && rings[d.ring] ? rings[d.ring].color : (d.kind === "record" ? "#8f99a8" : "#8fb6f5");
  const ic = el("span", "ic", i === T || d.kind === "case" ? "★" : (d.kind === "record" ? "R" : (d.group[0] || "?").toUpperCase())); ic.style.background = c; return ic;
}
function chip(i){
  const c = el("span", "chip"); c.append(kindIcon(i), el("span", "", NODES[i].label)); c.title = NODES[i].group;
  c.onclick = () => { choose(i, false); focusOn(i); }; return c;
}
function highlighted(text, names){
  // writes text with the chain's names in bold, as text nodes only (never HTML)
  const frag = document.createDocumentFragment(); const lower = text.toLowerCase();
  const hits = [];
  for (const nm of names) { if (nm.length < 3) continue; let p = lower.indexOf(nm); while (p >= 0) { hits.push([p, p + nm.length]); p = lower.indexOf(nm, p + nm.length); } }
  hits.sort((a, b) => a[0] - b[0] || b[1] - a[1]);
  let at = 0;
  for (const [s, e] of hits) { if (s < at) continue; frag.append(document.createTextNode(text.slice(at, s))); frag.append(el("b", "", text.slice(s, e))); at = e; }
  frag.append(document.createTextNode(text.slice(at))); return frag;
}
function fmtRange(evs){
  const dated = evs.filter(i => NODES[i].when).sort((a, b) => NODES[a].when < NODES[b].when ? -1 : 1);
  if (!dated.length) return "no times written";
  const f = NODES[dated[0]].when_label.replace(" (day assumed)", ""), l = NODES[dated[dated.length-1]].when_label.replace(" (day assumed)", "");
  return f === l ? f : `${f} → ${l}`;
}
function panel(){
  window.parent.postMessage({nyamePick:sel.length ? NODES[sel[sel.length-1]].id : null},"*");
  const an = document.getElementById("an"); an.replaceChildren();
  if (!sel.length) { an.style.display = "none"; return; }
  const hd = el("div", "hd"), x = el("div", "x", "×"); x.onclick = () => choose(-1);
  const topic = NODES[T].label;
  const allEv = new Map();   // record -> set of selection letters
  sel.forEach((i, s) => evidence(i).forEach(r => { if (!allEv.has(r)) allEv.set(r, new Set()); allEv.get(r).add(s); }));
  const evs = [...allEv.keys()].sort((a, b) => (NODES[a].when === "") - (NODES[b].when === "") || (NODES[a].when < NODES[b].when ? -1 : NODES[a].when > NODES[b].when ? 1 : 0));
  const sources = {}; evs.forEach(r => { const g = NODES[r].group; sources[g] = (sources[g] || 0) + 1; });
  hd.append(x, el("div", "eyebrow", sel.length > 1 ? `CONNECTION ANALYSIS · ${sel.length} WEBS` : "CONNECTION ANALYSIS"));
  hd.append(el("h3", "", sel.length > 1 ? sel.map(i => NODES[i].label).join("  +  ") : NODES[sel[0]].label));
  hd.append(el("div", "meta", `${NODES[sel[0]].kind === "record" ? "Record" : "Thing"} · ${sel.length > 1 ? "several groups" : NODES[sel[0]].group} · main topic: ${topic}`));
  an.append(hd); an.scrollTop=0;
  if(thread){
    an.append(el("div","sec","SELECTED RELATIONSHIP"),
              el("div","sum",NODES[thread.i].label+"  —  "+thread.l+"  —  "+NODES[thread.j].label));
  }
  an.append(el("div","sec",lit.size+" LINKED OBJECTS · "+litEdges.size+" HIGHLIGHTED LINKS"));

  // the chain(s) back to the main topic
  sel.forEach((i, s) => {
    const chain = chainTo(i), ce = chainEdges(i);
    an.append(el("div", "sec", sel.length > 1 ? `CHAIN ${LETTERS[s]} · ${Math.max(0, chain.length - 1)} LINKS FROM THE TOPIC` : `LINK CHAIN · ${Math.max(0, chain.length - 1)} LINKS FROM THE TOPIC`));
    const box = el("div", "chain");
    if (dist[i] === Infinity) box.append(el("span", "arrow", "Not connected to the main topic in these files."), chip(i));
    else chain.forEach((u, k) => { if (k) box.append(el("span", "arrow", "─ " + EDGES[ce[k-1]].l + " →")); box.append(chip(u)); });
    an.append(box);
  });

  // plain-language summary
  const sum = el("div", "sum");
  if (sel.length === 1) {
    const i = sel[0], chain = chainTo(i);
    if (i === T) sum.textContent = `This is the main topic: it reaches ${new Set(adj[T].map(([v]) => NODES[v].group)).size} groups directly. Below is everything written about it, oldest first.`;
    else if (dist[i] === Infinity) sum.textContent = `Nothing in these files links ${NODES[i].label} to ${topic}. It stands on its own. Its own records are below.`;
    else {
      const via = chain.slice(1, -1).filter(u => NODES[u].kind === "thing").map(u => NODES[u].label);
      sum.textContent = `${NODES[i].label} connects to ${topic} in ${chain.length - 1} link${chain.length > 2 ? "s" : ""}` +
        (via.length ? `, through ${via.join(", then ")}` : " directly") +
        `. ${evs.length} record${evs.length === 1 ? "" : "s"} in ${Object.keys(sources).length} source${Object.keys(sources).length === 1 ? "" : "s"} back this up (${fmtRange(evs)}).`;
    }
  } else {
    const shared = [...lit].filter(u => u !== T && NODES[u].kind === "thing" && sel.filter(s => chainTo(s).includes(u) || adj[s].some(([v]) => v === u)).length > 1);
    sum.textContent = `${sel.length} webs, read together on one timeline (${fmtRange(evs)}). ` +
      (shared.length ? `They meet at ${shared.slice(0, 4).map(u => NODES[u].label).join(", ")}.` : `They meet only through ${topic}.`);
  }
  an.append(el("div", "sec", "SUMMARY"), sum);

  // the timeline
  an.append(el("div", "sec", `TIMELINE · OLDEST FIRST · ${evs.length} RECORDS`));
  const names = [...lit].filter(u => NODES[u].kind === "thing").map(u => NODES[u].label.toLowerCase());
  const tl = el("div", "tlx");
  for (const r of evs.slice(0, 80)) {
    const d = NODES[r], row = el("div", "ev");
    const t = el("div", "t" + (d.when ? "" : " u"), d.when ? "" : "undated");
    if (d.when) { const [day, time] = d.when_label.replace(" (day assumed)", "*").split(" · ");
      t.append(document.createTextNode(time || day)); if (time) t.append(el("small", "", day.replace(/, \d{4}/, ""))); }
    const dot = el("div", "d"); dot.append(el("i"));
    const body = el("div"); body.append(el("span", "src", d.source));
    const tx = el("div", "tx"); tx.append(highlighted(d.text || d.label, names)); body.append(tx);
    if (sel.length > 1) { const tags = el("div", "tags"); for (const s of allEv.get(r)) { const t2 = el("em", "", LETTERS[s]); t2.style.background = TAGC[s % TAGC.length]; tags.append(t2); } body.append(tags); }
    body.style.cursor = "pointer"; body.onclick = () => { choose(r, false); focusOn(r); };
    row.append(t, dot, body); tl.append(row);
  }
  if (evs.some(r => NODES[r].when_label.includes("assumed"))) tl.append(el("div", "meta", "* only a time was written; the day is the one the files mostly talk about."));
  an.append(tl);

  an.append(el("div", "sec", "SOURCES"));
  const sb = el("div", "srcs"); Object.entries(sources).sort((a, b) => b[1] - a[1]).forEach(([g, c]) => sb.append(el("span", "", `${g} · ${c}`))); an.append(sb);
  if (sel.length === 1) {
    const props = el("table", "props");
    for (const line of (NODES[sel[0]].details || "").split("\n").filter(Boolean).slice(0, 30)) {
      const tr = el("tr"), k = line.indexOf(": ");
      if (k > 0 && k < 40) tr.append(el("td", "", line.slice(0, k)), el("td", "", line.slice(k + 2)));
      else { const td = el("td", "", line); td.colSpan = 2; tr.append(td); }
      props.append(tr);
    }
    an.append(el("div", "sec", "PROPERTIES"), props);
  }
  const acts = el("div", "acts"), fb = el("button", "btn", "Focus"), cb = el("button", "btn", "Copy brief");
  fb.onclick = () => focusOn(sel[sel.length - 1]);
  cb.onclick = () => { const lines = [document.querySelector(".an h3").textContent, sum.textContent, ""];
    evs.forEach(r => lines.push(`${NODES[r].when_label || "undated"} | ${NODES[r].source} | ${NODES[r].text || NODES[r].label}`));
    try { navigator.clipboard.writeText(lines.join("\n")); cb.textContent = "Copied"; } catch (e) { cb.textContent = "Can't copy here"; } };
  acts.append(fb, cb); an.append(acts);
  an.append(el("div", "hint", "⌘/Ctrl-click more points or lines to add them to this read-out. Click empty space or press Esc to clear."));
  an.style.display = "block";
}


const quiet=matchMedia('(prefers-reduced-motion: reduce)');
let stage=W, thread=null, candidate=null;
const widthForGraph=()=>W-(sel.length && W>=780?350:0);
// ---------- Nyame's eyes: two giant eyes behind the nebula, always watching ----------
// Each eye is a dark glass ball with a gold iris painted on its surface, so the iris slides and squashes as the
// ball turns toward what it looks at: your mouse, or whatever you clicked.
const look = [[0, 0], [0, 0]], mouse = { x: -1, y: -1, t: -1e9 };
let blinkAt = 0, nextBlink = 3000;
const narrow = () => W <= 600;
function panelWidth(){ const an = document.getElementById("an"); return an.style.display === "block" && !narrow() ? an.offsetWidth : 0; }
function eyeLayout(){
  const room = W - panelWidth(), R = Math.max(34, Math.min(130, Math.min(room, H) * 0.15));
  const cx = room / 2, cy = Math.max(R * 1.3, H * 0.19);
  return { R, cy, eyes: [[cx - R * 1.45, cy], [cx + R * 1.45, cy]] };
}
function eyeTarget(now, L){
  if (sel.length) { let gx = 0, gy = 0; sel.forEach(i => { gx += P[i*3]; gy += P[i*3+1]; }); return [gx / sel.length, gy / sel.length]; }
  if (now - mouse.t < 4000) return [mouse.x, mouse.y];
  return [L.eyes[0][0] + L.R * 1.45 + Math.sin(now / 2600) * L.R * 2, L.cy + L.R * 2 + Math.cos(now / 3400) * L.R];
}
function drawEyeball(cx, cy, r, lx, ly, open, alpha, now){
  ctx.save(); ctx.globalAlpha = alpha;
  const glow = ctx.createRadialGradient(cx, cy, r * 0.5, cx, cy, r * 2);
  glow.addColorStop(0, "rgba(244,185,66,.16)"); glow.addColorStop(1, "rgba(244,185,66,0)");
  ctx.fillStyle = glow; ctx.beginPath(); ctx.arc(cx, cy, r * 2, 0, 6.283); ctx.fill();
  // the almond he looks out through: lids close by flattening it
  const h = r * 0.62 * open;
  const almond = () => { ctx.beginPath(); ctx.moveTo(cx - r * 1.2, cy); ctx.quadraticCurveTo(cx, cy - h * 2, cx + r * 1.2, cy);
                         ctx.quadraticCurveTo(cx, cy + h * 2, cx - r * 1.2, cy); ctx.closePath(); };
  ctx.save(); almond(); ctx.clip();
  const ball = ctx.createRadialGradient(cx - r * 0.35, cy - r * 0.4, r * 0.05, cx, cy, r * 1.15);
  ball.addColorStop(0, "#2a3342"); ball.addColorStop(0.55, "#0d121a"); ball.addColorStop(1, "#000");
  ctx.fillStyle = ball; ctx.fillRect(cx - r * 1.2, cy - r, r * 2.4, r * 2);
  const m = Math.min(0.9, Math.hypot(lx, ly)), squash = Math.max(0.35, Math.sqrt(1 - m * m)), ir = r * 0.5;
  ctx.save(); ctx.translate(cx + lx * r * 0.6, cy + ly * r * 0.6); ctx.rotate(Math.atan2(ly, lx)); ctx.scale(squash, 1);
  const iris = ctx.createRadialGradient(0, 0, 0, 0, 0, ir);
  iris.addColorStop(0, "#fff3c4"); iris.addColorStop(0.35, "#f7c95a"); iris.addColorStop(0.8, "#b8701a"); iris.addColorStop(1, "#2a1503");
  ctx.fillStyle = iris; ctx.beginPath(); ctx.arc(0, 0, ir, 0, 6.283); ctx.fill();
  ctx.fillStyle = "#000"; ctx.beginPath(); ctx.arc(0, 0, ir * (0.42 + 0.05 * Math.sin(now / 900)), 0, 6.283); ctx.fill();
  ctx.restore();
  ctx.fillStyle = "rgba(255,255,255,.7)"; ctx.beginPath(); ctx.arc(cx - r * 0.36, cy - r * 0.32, r * 0.07, 0, 6.283); ctx.fill();
  ctx.restore();
  almond(); ctx.strokeStyle = "rgba(244,185,66,.85)"; ctx.lineWidth = Math.max(1.5, r * 0.035);
  ctx.shadowColor = "#f4b942"; ctx.shadowBlur = 14; ctx.stroke();
  ctx.restore();
}
function drawEyes(now){
  const L = eyeLayout(), [tx, ty] = eyeTarget(now, L);
  if (now > nextBlink) { blinkAt = now; nextBlink = now + 2800 + Math.random() * 5000; }
  const b = now - blinkAt < 180 ? Math.sin((now - blinkAt) / 180 * Math.PI) : 0;
  L.eyes.forEach(([ex, ey], k) => {
    const dx = tx - ex, dy = ty - ey, d = Math.hypot(dx, dy) || 1, f = Math.min(1, d / (L.R * 5));
    look[k][0] += (dx / d * 0.7 * f - look[k][0]) * 0.12; look[k][1] += (dy / d * 0.7 * f - look[k][1]) * 0.12;
    drawEyeball(ex, ey, L.R, look[k][0], look[k][1], 1 - b * 0.97, sel.length ? 0.75 : 0.55, now);
  });
  return L;
}

// ---------- Nyame's hands: on a click, hands of light come down under his eyes and pull the web into focus ----------
function makeHand(side){   // side -1 = left hand, 1 = right; fingers point down
  const pts = [], tips = [];
  for (let k = 0; k < 170; k++) { const a = rnd() * 6.283, d = Math.sqrt(rnd()); pts.push([Math.cos(a) * d * 0.55, Math.sin(a) * d * 0.42, rnd()]); }
  for (const [x, len] of [[-0.36, 0.5], [-0.12, 0.66], [0.12, 0.64], [0.35, 0.48]]) {
    for (let k = 0; k < 38; k++) { const s = rnd(); pts.push([x * (1 + s * 0.12) + (rnd() - 0.5) * 0.16, 0.3 + s * len, rnd()]); }
    tips.push([x * 1.12, 0.3 + len]);
  }
  for (let k = 0; k < 34; k++) { const s = rnd(); pts.push([-side * (0.5 + s * 0.38) + (rnd() - 0.5) * 0.14, 0.05 + s * 0.36, rnd()]); }
  return { pts, tips };
}
const HANDS = [makeHand(-1), makeHand(1)];
let pull = null;   // { i, t0, focused }
function touch(i){ pull = { i, t0: performance.now(), focused: false }; }
function drawPull(now, L){
  if (!pull || !sel.includes(pull.i)) { pull = null; return; }
  const age = now - pull.t0, IN = 350, REACH = 450, PULL = 900, HOLD = 700, OUT = 600;
  if (age > IN + REACH + PULL + HOLD + OUT) { pull = null; return; }
  if (!pull.focused && age > IN + REACH) { pull.focused = true; if (!thread) focusOn(pull.i); }   // the strings pull it into the middle
  const ease = t => { t = Math.max(0, Math.min(1, t)); return t * t * (3 - 2 * t); };
  const a = ease(age / IN) * (1 - ease((age - IN - REACH - PULL - HOLD) / OUT));
  const tug = ease((age - IN - REACH) / PULL), s = L.R * 1.05;
  const hy = L.cy + L.R * 0.75 - (1 - ease(age / IN)) * 24 - tug * 10;
  const hands = [[L.eyes[0][0] - L.R * 0.3, hy], [L.eyes[1][0] + L.R * 0.3, hy]];
  const px = P[pull.i*3], py = P[pull.i*3+1], reach = ease((age - IN * 0.6) / REACH);
  ctx.save(); ctx.globalCompositeOperation = "lighter";
  // the strings: grow down from the fingertips to the point, slack at first, then pulled tight
  if (reach > 0) {
    ctx.strokeStyle = `rgba(244,185,66,${0.8 * a})`; ctx.lineWidth = 1.1; ctx.shadowColor = "#f4b942"; ctx.shadowBlur = 8;
    hands.forEach(([hx, hhy], k) => { for (const f of [1, 2]) {
      const tip = HANDS[k].tips[f], sx = hx + tip[0] * s, sy = hhy + tip[1] * s;
      const ex = sx + (px - sx) * reach, ey = sy + (py - sy) * reach, sag = 60 * (1 - tug) * reach;
      ctx.beginPath(); ctx.moveTo(sx, sy); ctx.quadraticCurveTo((sx + ex) / 2, (sy + ey) / 2 + sag, ex, ey); ctx.stroke(); } });
    ctx.shadowBlur = 0;
    const g = ctx.createRadialGradient(px, py, 0, px, py, 26); g.addColorStop(0, `rgba(255,236,190,${0.5 * a * reach})`); g.addColorStop(1, "rgba(255,236,190,0)");
    ctx.fillStyle = g; ctx.beginPath(); ctx.arc(px, py, 26, 0, 6.283); ctx.fill();
  }
  // the hands, made of the nebula's own points of light
  hands.forEach(([hx, hhy], k) => {
    const g = ctx.createRadialGradient(hx, hhy + s * 0.3, 0, hx, hhy + s * 0.3, s * 1.1);
    g.addColorStop(0, `rgba(244,185,66,${0.14 * a})`); g.addColorStop(1, "rgba(244,185,66,0)");
    ctx.fillStyle = g; ctx.beginPath(); ctx.arc(hx, hhy + s * 0.3, s * 1.1, 0, 6.283); ctx.fill();
    ctx.fillStyle = "#f6edd8";
    for (const [x, y, ph] of HANDS[k].pts) { ctx.globalAlpha = a * (0.4 + 0.35 * Math.sin(now / 260 + ph * 40)); ctx.fillRect(hx + x * s - 0.9, hhy + y * s - 0.9, 1.8, 1.8); }
    ctx.globalAlpha = 1;
  });
  ctx.restore();
}
// ---------- drawing ----------
const hex = c => [parseInt(c.slice(1,3),16), parseInt(c.slice(3,5),16), parseInt(c.slice(5,7),16)];
let last = performance.now(), dragging = 0, moved = 0, lx = 0, ly = 0, vx = 0, vy = 0, idleSince = 0, spinNow = 0, frameNo = 0, pointerIn = false;
const ringPoint = (r, a) => r.rot([Math.cos(a) * r.R, 0, Math.sin(a) * r.R]);
function placeRingLabels(cx, cy){
  // each ring's name goes on the far side of its own ring, clear of the core and the other names
  const placed = [[cx, cy + 24]];
  for (let q = rings.length - 1; q >= 0; q--) { const r = rings[q]; let best = null, bs = -1;
    for (let a = 0; a < 40; a++) { const ang = a / 40 * 6.283; proj(ringPoint(r, ang), tmp, 0);
      const x = tmp[0], y = tmp[1]; if (x < 80 || x > W - 80 || y < 70 || y > H - 50) continue;
      let clear = Infinity; for (const [px, py] of placed) clear = Math.min(clear, Math.hypot((x - px) * 0.5, y - py));
      const score = Math.min(clear, 80) + Math.hypot(x - cx, y - cy) * 0.12 + tmp[2] * 4 + (ang === r.angle ? 12 : 0);
      if (score > bs) { bs = score; best = [ang, clear]; } }
    r.show = !!best && best[1] >= 24;
    if (r.show) { r.angle = best[0]; proj(ringPoint(r, r.angle), tmp, 0); placed.push([tmp[0], tmp[1]]); } }
}
function frame(now){
  if(n>350 && now-last<32){requestAnimationFrame(frame);return;}
  const dt = Math.min(0.05, (now - last) / 1000); last = now; frameNo++;
  if (!dragging) {
    // momentum from the last drag, then the slow drift returns
    if (Math.abs(vx) + Math.abs(vy) > 1e-5) { M = mul(rotX(vy), mul(rotY(vx), M)); vx *= 0.92; vy *= 0.92; }
    // the web holds still while the pointer is over it, so a dot stays where you're aiming
    const want = (!sel.length && !pointerIn && now - idleSince > 2500) ? 0.05 * S.spn : 0;
    if (pointerIn && !dragging) spinNow *= 0.85;
    spinNow += (want - spinNow) * 0.03;
    M = mul(rotY(dt * spinNow), M);
  }
  for (let a = 0; a < 3; a++) F[a] += (Ft[a] - F[a]) * 0.09;
  zoom += (zoomT - zoom) * 0.12;
  const [cr, cg, cb] = hex(S.color), col = a => `rgba(${cr},${cg},${cb},${a})`;
  const busy = sel.length > 0;
  ctx.globalCompositeOperation = "source-over"; ctx.globalAlpha = 1; ctx.fillStyle = "#060c15"; ctx.fillRect(0, 0, W, H);
  stage+=(widthForGraph()-stage)*(quiet.matches?1:.14);
  if (S.stars) { ctx.fillStyle = "#cfd6df"; for (const [x, y, s, ph] of STARS) { ctx.globalAlpha = 0.18 + 0.12 * Math.sin(now / 1400 + ph * 30); ctx.fillRect(x * W, y * H, s, s); } }
  for (let i = 0; i < n; i++) proj(pos[i], P, i * 3);
  ctx.globalCompositeOperation = "source-over"; ctx.globalAlpha = 1;
  const EL = drawEyes(now);
  const cx = P[T*3], cy = P[T*3+1];
  const unit = Math.min(stage, H*.82) / (2 * RMAX + 2.2) * zoom;
  ctx.globalCompositeOperation = "lighter";
  // the core's glow
  for (const [r, a] of [[unit * 2.6, 0.08], [unit * 1.1, 0.14], [unit * 0.45, 0.32]]) {
    const g = ctx.createRadialGradient(cx, cy, 0, cx, cy, r); g.addColorStop(0, col(a * S.glow)); g.addColorStop(1, col(0));
    ctx.globalAlpha = 1; ctx.fillStyle = g; ctx.beginPath(); ctx.arc(cx, cy, r, 0, 6.283); ctx.fill();
  }
  // dust, drawn in one colour pass
  ctx.globalAlpha = busy ? 0.08 : 0.16; ctx.fillStyle = col(1);
  for (let i = 0; i < DUST.length; i += S.high ? 1 : 3) { proj(DUST[i], tmp, 0); ctx.fillRect(tmp[0], tmp[1], 1, 1); }
  // orbit rings
  if (S.rng > 0) { ctx.lineWidth = 1;
    rings.forEach(r => { ctx.beginPath();
      for (let a = 0; a <= 72; a++) { proj(ringPoint(r, a / 72 * 6.283), tmp, 0); a ? ctx.lineTo(tmp[0], tmp[1]) : ctx.moveTo(tmp[0], tmp[1]); }
      ctx.globalAlpha = 0.07 * S.rng * (busy ? 0.5 : 1); ctx.strokeStyle = S.bygroup ? r.color : col(1); ctx.stroke(); }); }
  // links: all quiet ones in a single path
  ctx.lineWidth = 0.5; ctx.strokeStyle = col(1);
  ctx.globalAlpha = Math.min(0.31, 7 / Math.sqrt(LINKS.length + 1)) * S.lnk * (busy ? 0.3 : 1);
  ctx.beginPath();
  for (const e of LINKS) { if (busy || litEdges.has(e.k) || !visible(e.i) || !visible(e.j)) continue; ctx.moveTo(P[e.i*3], P[e.i*3+1]); ctx.lineTo(P[e.j*3], P[e.j*3+1]); }
  ctx.stroke();
  // what the mouse is over shows its own links
  if (hover >= 0 && !dragging) { ctx.globalAlpha = 0.5; ctx.strokeStyle = "#cfe0ff"; ctx.lineWidth = 0.9; ctx.beginPath();
    for (const [v] of nearest(hover)) { if (!visible(v)) continue; ctx.moveTo(P[hover*3], P[hover*3+1]); ctx.lineTo(P[v*3], P[v*3+1]); } ctx.stroke(); }
  // lit links: the chain back to the core, with light running along it
  for (const k of litEdges) { if(thread && thread.k===k)continue; const e = EDGES[k]; if (e.i === undefined) continue;
    const x1 = P[e.i*3], y1 = P[e.i*3+1], x2 = P[e.j*3], y2 = P[e.j*3+1];
    ctx.globalAlpha = 0.85; ctx.strokeStyle = "#ffd98a"; ctx.lineWidth = 1.6; ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();
    const f = (now / 1100 + k * 0.37) % 1; ctx.globalAlpha = 1; ctx.fillStyle = "#fff"; ctx.beginPath(); ctx.arc(x1 + (x2 - x1) * f, y1 + (y2 - y1) * f, 2, 0, 6.283); ctx.fill(); }
  // comets
  if (S.trl > 0) { ctx.strokeStyle = col(1);
    for (const c of COMETS) {
      const head = c.ph + now / 1000 * c.sp * S.trs; let px0 = null, py0 = null;
      const rotc = p => { let [x, y, z] = p; const y1 = y*Math.cos(c.ax) - z*Math.sin(c.ax), z1 = y*Math.sin(c.ax) + z*Math.cos(c.ax); return [x*Math.cos(c.az) - y1*Math.sin(c.az), x*Math.sin(c.az) + y1*Math.cos(c.az), z1]; };
      for (let s = 0; s <= 20; s++) { const a = head - Math.sign(c.sp) * c.len * s / 20; proj(rotc([Math.cos(a) * c.R, 0, Math.sin(a) * c.R]), tmp, 0);
        if (px0 !== null) { ctx.globalAlpha = 0.45 * S.trl * (1 - s / 20) * (busy ? 0.35 : 1); ctx.lineWidth = 1.3 * (1 - s / 20) + 0.2; ctx.beginPath(); ctx.moveTo(px0, py0); ctx.lineTo(tmp[0], tmp[1]); ctx.stroke(); }
        else { ctx.globalAlpha = 0.85 * Math.min(1, S.trl) * (busy ? 0.35 : 1); ctx.fillStyle = "#fff"; ctx.beginPath(); ctx.arc(tmp[0], tmp[1], 1.6, 0, 6.283); ctx.fill(); }
        px0 = tmp[0]; py0 = tmp[1]; } } }
  // points: dimmed ones first, then the lit ones on top
  for (const litPass of (busy ? [false, true] : [true])) for (let i = 0; i < n; i++) { if (i === T || !visible(i)) continue;
    const on = !busy || lit.has(i); if (busy && on !== litPass) continue;
    const d = NODES[i], x = P[i*3], y = P[i*3+1], z = P[i*3+2];
    const depth = Math.max(0.4, Math.min(1, 0.78 + z * 0.07));
    let r = (n>350 && !busy ? .53 : 1) * (d.kind === "record" ? 2 : 2.8 + Math.min(3, Math.log1p(degree[i]) * 0.9)) * S.psz;
    if (sel.includes(i)) r *= 1.9;
    const c = S.bygroup && rings[d.ring] ? rings[d.ring].color : (busy && on ? "#ffe3a3" : S.color);
    ctx.fillStyle = c; ctx.globalAlpha = (on ? 0.95 : 0.12) * depth; ctx.beginPath(); ctx.arc(x, y, r, 0, 6.283); ctx.fill();
    if (on && (busy || n<350) && d.kind !== "record") { ctx.globalAlpha = 0.14 * depth * S.glow; ctx.beginPath(); ctx.arc(x, y, r * 3, 0, 6.283); ctx.fill(); }
  }
  // the core itself
  const coreR = Math.max(7, unit * 0.16);
  ctx.globalAlpha = 1; ctx.fillStyle = "#fff"; ctx.beginPath(); ctx.arc(cx, cy, coreR, 0, 6.283); ctx.fill();
  ctx.globalCompositeOperation = "source-over";
  // a ring around whatever the mouse is over: easy to see what a click will pick
  if (hover >= 0 && !dragging) { const hx = P[hover*3], hy = P[hover*3+1];
    ctx.globalAlpha = 0.9; ctx.strokeStyle = "#ffffff"; ctx.lineWidth = 1.4; ctx.beginPath(); ctx.arc(hx, hy, hover === T ? coreR + 6 : 9, 0, 6.283); ctx.stroke(); }
  // labels
  const ls = S.lsz;
  ctx.textAlign = "center";
  // every label claims a box; a label that would overlap one already drawn is skipped, so text never piles up
  const taken = [];
  const claim = (x, y, w, h) => { const b = [x - w / 2 - 4, y - h / 2 - 2, x + w / 2 + 4, y + h / 2 + 2];
    for (const t of taken) if (b[0] < t[2] && b[2] > t[0] && b[1] < t[3] && b[3] > t[1]) return false;
    taken.push(b); return true; };
  if (NODES[T]) { ctx.font = `600 ${14 * ls}px Inter`; claim(cx, cy + coreR + 25, ctx.measureText(NODES[T].label).width, 34 * ls); claim(cx, cy, coreR * 2, coreR * 2); }
  for (const i of new Set([...sel, hover])) if (i >= 0 && i !== T) claim(P[i*3], P[i*3+1] - 22, 180 * ls, 20);
  if (S.names) {
    if (frameNo % 24 === 1) placeRingLabels(cx, cy);
    const dim = busy ? 0.3 : 1;
    rings.forEach(r => { if (!r.show) return; proj(ringPoint(r, r.angle), tmp, 0);
      ctx.font = `600 ${12 * ls}px Inter`;
      if (!claim(tmp[0], tmp[1] + 2, Math.max(ctx.measureText(r.name).width, 40 * ls), 30 * ls)) return;
      ctx.globalAlpha = 0.95 * dim; ctx.fillStyle = S.bygroup ? r.color : "#eef1f5"; ctx.fillText(r.name, tmp[0], tmp[1] - 8);
      ctx.globalAlpha = 0.5 * dim; ctx.fillStyle = "#c5cbd3"; ctx.font = `${10 * ls}px Inter`; ctx.fillText(`${r.count.toLocaleString()} ${r.count === 1 ? "item" : "items"}`, tmp[0], tmp[1] + 13); });
    if (!busy) for (const i of TOP) { if (i === hover) continue;
      const lab = NODES[i].label.length > 26 ? NODES[i].label.slice(0, 25) + "…" : NODES[i].label;
      ctx.font = `500 ${10.5 * ls}px Inter`;
      if (!claim(P[i*3], P[i*3+1] + 13, ctx.measureText(lab).width, 14 * ls)) continue;
      ctx.globalAlpha = 0.75; ctx.fillStyle = "#dfe6ee"; ctx.fillText(lab, P[i*3], P[i*3+1] + 17); }
  }
  ctx.globalAlpha = 1;
  const eyebrow = NODES[T] && NODES[T].case_kind ? NODES[T].case_kind.toUpperCase() : "MAIN TOPIC";
  ctx.fillStyle = "#9aa4b2"; ctx.font = `600 ${9.5 * ls}px 'JetBrains Mono'`; ctx.fillText(eyebrow, cx, cy + coreR + 16);
  ctx.fillStyle = "#fff"; ctx.font = `600 ${14 * ls}px Inter`; const title=NODES[T]?.label||"", half=Math.min(stage*.36,ctx.measureText(title).width/2)+6;
  ctx.fillText(title,Math.max(half,Math.min(stage-half,cx)),cy+coreR+32,stage*.72);
  for (const i of new Set([...sel, hover])) { if (i < 0 || i === T) continue;
    const x = P[i*3], y = P[i*3+1], label = NODES[i].label.length > 42 ? NODES[i].label.slice(0, 40) + "…" : NODES[i].label;
    ctx.font = `500 ${11.5 * ls}px Inter`; const w = ctx.measureText(label).width + 12;
    ctx.globalAlpha = 0.94; ctx.fillStyle = "rgba(14,18,24,.94)"; ctx.strokeStyle = sel.includes(i) ? "#ffd98a" : "#5a6472"; ctx.lineWidth = 1;
    ctx.beginPath(); ctx.roundRect(x - w / 2, y - 32, w, 19, 4); ctx.fill(); ctx.stroke();
    ctx.globalAlpha = 1; ctx.fillStyle = "#fff"; ctx.fillText(label, x, y - 18); }
  drawPull(now, EL);
  requestAnimationFrame(frame);
}

// ---------- picking: generous and sticky, so dots are easy to hit ----------
const PICK = 12;
function pickNode(x, y){
  if (hover >= 0) { const dx = P[hover*3] - x, dy = P[hover*3+1] - y; if (dx*dx + dy*dy < (PICK + 8) ** 2) return hover; }
  let best = -1, bs = Infinity;
  for (let i = 0; i < n; i++) { if (i === T || !visible(i)) continue;
    const dx = P[i*3] - x, dy = P[i*3+1] - y, d2 = dx*dx + dy*dy; if (d2 > PICK * PICK) continue;
    // nearer the mouse wins; among close ones, prefer things over records and the front over the back
    const score = Math.sqrt(d2) - (NODES[i].kind === "record" ? 0 : 3) - P[i*3+2] * 1.5;
    if (score < bs) { bs = score; best = i; } }
  if (best < 0) { const dx = P[T*3] - x, dy = P[T*3+1] - y; const R = Math.max(22, Math.min(stage, H*.82) / (2 * RMAX + 2.2) * zoom * 0.2); if (dx*dx + dy*dy < R*R) best = T; }
  return best; }
function pickEdge(x, y){ candidate=null; let best = -1, bd = 6;
  for (const e of LINKS) { if (!visible(e.i) || !visible(e.j) || (sel.length && !litEdges.has(e.k))) continue; const x1 = P[e.i*3], y1 = P[e.i*3+1], x2 = P[e.j*3], y2 = P[e.j*3+1];
    const vx2 = x2 - x1, vy2 = y2 - y1, L = vx2*vx2 + vy2*vy2 || 1, t = Math.max(0, Math.min(1, ((x - x1)*vx2 + (y - y1)*vy2) / L));
    const d = Math.hypot(x1 + t*vx2 - x, y1 + t*vy2 - y); if (d < bd) { candidate=e; bd = d; best = dist[e.i] > dist[e.j] ? e.i : e.j; } }
  return best; }
function focusOn(i){ if (i < 0) return; Ft = pos[i].slice(); zoomT = Math.max(zoomT, 1.5); panX = 0; panY = narrow() && sel.length ? -H * 0.16 : 0; }
function resetView(){ M = M0.slice(); Ft = [0,0,0]; zoomT = 1; panX = 0; panY = 0; vx = vy = 0; }

cv.addEventListener("contextmenu", e => e.preventDefault());
cv.addEventListener("mousedown", e => { dragging = (e.button === 2 || e.shiftKey) ? 2 : 1; moved = 0; lx = e.clientX; ly = e.clientY; vx = vy = 0; });
window.addEventListener("mouseup", () => { if (dragging) idleSince = performance.now(); dragging = 0; });
cv.addEventListener("mouseenter", () => { pointerIn = true; });
cv.addEventListener("mouseleave", () => { pointerIn = false; idleSince = performance.now(); hover = -1; document.getElementById("tip").style.display = "none"; });
try { const fr = window.frameElement; window.parent.document.addEventListener("mousemove", e => {
  const f = fr.getBoundingClientRect(), r = cv.getBoundingClientRect(); mouse.x = e.clientX - f.left - r.left; mouse.y = e.clientY - f.top - r.top; mouse.t = performance.now(); }); } catch (e) {}
window.addEventListener("mousemove", e => {
  const r = cv.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
  mouse.x = x; mouse.y = y; mouse.t = performance.now();
  if (dragging) { const dx = e.clientX - lx, dy = e.clientY - ly; moved += Math.abs(dx) + Math.abs(dy); lx = e.clientX; ly = e.clientY;
    if (dragging === 1) { vx = dx * 0.005; vy = dy * 0.005; M = mul(rotX(vy), mul(rotY(vx), M)); } else { panX += dx; panY += dy; }
    idleSince = performance.now(); }
  if (x < 0 || y < 0 || x > W || y > H) return;
  pointerIn = true;
  hover = dragging ? -1 : pickNode(x, y);
  const tip = document.getElementById("tip");
  if (hover >= 0) { const d = NODES[hover]; tip.replaceChildren(el("div", "k", hover === T ? "main topic" : `${d.kind === "case" ? "the case" : d.kind} · ${d.group}`), el("div", "", d.label));
    if (d.when_label) tip.append(el("div", "mono", d.when_label));
    tip.append(el("div", "hint2", sel.length ? "click to read it · ⌘/Ctrl-click to add it" : "click to see how it connects"));
    tip.style.display = "block"; tip.style.left = Math.min(x + 16, W - 300) + "px"; tip.style.top = (y + 14) + "px"; cv.style.cursor = "pointer"; }
  else { tip.style.display = "none"; cv.style.cursor = dragging ? "grabbing" : pickEdge(x,y)>=0 ? "pointer" : "grab"; }
});
cv.addEventListener("click", e => { if (moved > 5) return;
  const r = cv.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
  candidate=null; let i = pickNode(x, y); if (i < 0) i = pickEdge(x, y);
  if (i < 0) { if (!(e.metaKey || e.ctrlKey)) choose(-1); return; }
  choose(i, e.metaKey || e.ctrlKey, candidate); });
cv.addEventListener("wheel", e => { e.preventDefault(); zoomT = Math.max(0.4, Math.min(6, zoomT * (e.deltaY < 0 ? 1.1 : 0.9))); }, { passive: false });
window.addEventListener("keydown", e => { if (e.target.tagName === "INPUT") return;
  if (e.key === "f" || e.key === "F") focusOn(sel.length ? sel[sel.length - 1] : T);
  if (e.key === "r" || e.key === "R") resetView();
  if (e.key === "Escape") choose(-1); });
document.getElementById("reset").onclick = resetView;
document.getElementById("q").addEventListener("keydown", e => { if (e.key !== "Enter") return;
  const q = e.target.value.trim().toLowerCase(); if (!q) return;
  let i = NODES.findIndex(d => d.label.toLowerCase() === q); if (i < 0) i = NODES.findIndex(d => d.label.toLowerCase().includes(q));
  if (i < 0) i = NODES.findIndex(d => (d.text || d.details || "").toLowerCase().includes(q));
  if (i >= 0) { choose(i, false); focusOn(i); } else e.target.style.borderColor = "#ff5a5f"; });
document.getElementById("q").addEventListener("input", e => e.target.style.borderColor = "");


if (BIG) document.getElementById("note").textContent =
  `Showing the ${shown.size - 1} most connected of ${n.toLocaleString()} · search or click anything to open its web`;
requestAnimationFrame(frame);
</script></body></html>"""
