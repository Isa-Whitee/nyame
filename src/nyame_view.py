"""
Nyame's sight: the data web drawn as a cloud of glowing points that forms Nyame himself,
the all-seeing sky god: a colossal figure with a crown of sun rays, open arms and two giant
eyes that follow the mouse anywhere on the page.

Every thing in the data (a row, a person, a place, an email...) is one bright point in his body.
Thousands of faint points of dust fill in the rest of him. Slide "Form" from Nyame to Web and the
bright points fly out into one glowing cluster per kind of thing, labeled, with their links drawn.

Click a point to see what it is and everything it links to (with the file and row behind each link).
Drag to turn him, scroll to zoom. Color themes, motion, links, dust and point size are in the View panel.

Text from uploaded files reaches the page only as JSON data and is only ever written as text.
"""
import json

from graph_view import safe_json

MAX_POINTS = 3000

THEMES = {
    "Original": None,   # each kind keeps its own color
    "Gold": ["#ffd56b", "#f4b942", "#e39a2b", "#fff0bf", "#c9861f", "#ffe49a"],
    "Ocean": ["#4c90f0", "#00bbf9", "#7fdcff", "#2b6cd4", "#9ec9ff", "#36e0d0"],
    "Forest": ["#3ddc97", "#90be6d", "#2ec4b6", "#c4f08a", "#1e9e6a", "#7ee8b5"],
    "Lava": ["#ff5a5f", "#f78c40", "#ffb347", "#e63946", "#ff8fa3", "#ffd166"],
    "Aurora": ["#b48ead", "#7f8cff", "#3ddc97", "#f15bb5", "#00bbf9", "#c9a7ff"],
    "Mono": ["#f2f4f7", "#c9d1db", "#a7b2c0", "#e6edf3", "#8b98a9", "#ffffff"],
}


def nyame_html(g=None, styles=None, height=760, landing=False):
    """g is a CaseGraph (or None for the landing screen: Nyame alone, watching)."""
    styles = dict(styles or {})
    nodes, edges = [], []
    if g is not None:
        keep = list(g.nodes.values())[:MAX_POINTS]
        ids = {n["id"] for n in keep}
        for n in keep:
            styles.setdefault(n["type"], {"color": "#8d99ae"})
            nodes.append({"id": n["id"], "label": n["label"].replace("\n", " · "), "type": n["type"],
                          "details": n["details"]})
        edges = [{"from": e["from"], "to": e["to"], "lbl": e["label"], "evidence": e["evidence"] or ""}
                 for e in g.edges if e["from"] in ids and e["to"] in ids][:12000]
    counts = {}
    for n in nodes:
        counts[n["type"]] = counts.get(n["type"], 0) + 1
    legend = [{"type": t, "color": styles[t]["color"], "count": c}
              for t, c in sorted(counts.items(), key=lambda kv: -kv[1])]
    config = {"landing": landing, "themes": THEMES}

    return f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;600&display=swap" rel="stylesheet">
<style>
  * {{ box-sizing:border-box; }}
  html,body {{ margin:0; height:100%; background:#000; color:#e6edf3; font-family:Inter,-apple-system,Helvetica,sans-serif;
              font-size:12px; overflow:hidden; user-select:none; }}
  #wrap {{ position:relative; height:{height}px; border-radius:12px; overflow:hidden;
           background: radial-gradient(ellipse at 50% 30%, #0d1420 0%, #030508 55%, #000 100%); border:1px solid #1a222e; }}
  canvas {{ position:absolute; inset:0; width:100%; height:100%; cursor:grab; }}
  canvas.drag {{ cursor:grabbing; }}
  .top {{ position:absolute; left:14px; top:12px; display:flex; gap:8px; align-items:center; z-index:3; }}
  .top input {{ width:240px; background:rgba(10,14,20,.8); border:1px solid #263140; color:#e6edf3; border-radius:7px;
               padding:7px 10px; font:inherit; outline:none; backdrop-filter:blur(6px); }}
  .top input:focus {{ border-color:#f4b942; }}
  .status {{ position:absolute; left:50%; top:14px; transform:translateX(-50%); color:#b99a5b; z-index:2;
             font:600 11px 'JetBrains Mono',monospace; letter-spacing:.16em; text-transform:uppercase; white-space:nowrap; }}
  .btn {{ background:rgba(10,14,20,.8); border:1px solid #263140; color:#e6edf3; border-radius:7px; padding:6px 10px;
         cursor:pointer; font:inherit; backdrop-filter:blur(6px); }}
  .btn:hover, .btn.on {{ border-color:#f4b942; color:#ffe7a8; }}
  .panel {{ position:absolute; right:12px; top:12px; width:236px; background:rgba(8,11,16,.86); border:1px solid #232c39;
           border-radius:10px; padding:10px 12px 12px; z-index:3; backdrop-filter:blur(8px); max-height:calc(100% - 70px); overflow:auto; }}
  .panel.hide {{ display:none; }}
  .panel h4 {{ margin:10px 0 6px; color:#7d8796; font:700 9px 'JetBrains Mono',monospace; letter-spacing:.16em; }}
  .panel h4:first-child {{ margin-top:2px; }}
  .theme {{ display:flex; align-items:center; gap:8px; padding:3px 5px; border-radius:5px; cursor:pointer; border:1px solid transparent; }}
  .theme.on {{ border-color:#5a6678; background:rgba(255,255,255,.04); }}
  .theme span {{ width:52px; color:#c9d1db; }}
  .theme i {{ flex:1; height:4px; border-radius:2px; }}
  .row {{ display:flex; align-items:center; justify-content:space-between; gap:8px; margin:5px 0; color:#c9d1db; }}
  .row input[type=range] {{ flex:1; accent-color:#f4b942; }}
  .row .ends {{ color:#7d8796; font-size:10px; }}
  .tog {{ width:28px; height:15px; border-radius:8px; background:#263140; position:relative; cursor:pointer; flex:none; }}
  .tog:after {{ content:""; position:absolute; left:2px; top:2px; width:11px; height:11px; border-radius:50%; background:#8b98a9; transition:.15s; }}
  .tog.on {{ background:#6b5420; }} .tog.on:after {{ left:15px; background:#f4b942; }}
  .legend {{ position:absolute; left:0; right:0; bottom:0; padding:8px 14px 10px; z-index:2;
            background:linear-gradient(transparent, rgba(0,0,0,.85) 40%); display:flex; flex-wrap:wrap; gap:4px 16px; align-items:center; }}
  .legend .by {{ width:100%; color:#7d8796; font:700 9px 'JetBrains Mono',monospace; letter-spacing:.16em; }}
  .legend .k {{ display:flex; align-items:center; gap:6px; color:#c9d1db; cursor:pointer; }}
  .legend .k.off {{ opacity:.3; }}
  .legend .k i {{ width:7px; height:7px; border-radius:50%; }}
  .legend .k b {{ color:#7d8796; font:400 11px 'JetBrains Mono',monospace; }}
  .tip {{ position:absolute; pointer-events:none; z-index:4; background:rgba(8,11,16,.92); border:1px solid #3a3020;
         border-radius:6px; padding:6px 9px; max-width:280px; display:none; }}
  .tip .ty {{ color:#f4b942; font:600 9px 'JetBrains Mono',monospace; letter-spacing:.12em; text-transform:uppercase; }}
  .insp {{ position:absolute; right:12px; top:12px; bottom:58px; width:300px; background:rgba(8,11,16,.93); border:1px solid #3a3020;
          border-radius:10px; z-index:5; overflow:auto; display:none; backdrop-filter:blur(8px); }}
  .insp .x {{ position:absolute; right:8px; top:6px; cursor:pointer; color:#8b98a9; font-size:16px; }}
  .insp .ty {{ margin:14px 14px 0; color:#f4b942; font:700 10px 'JetBrains Mono',monospace; letter-spacing:.14em; text-transform:uppercase; }}
  .insp h3 {{ margin:4px 14px 8px; font-size:16px; word-break:break-word; }}
  .insp .sec {{ padding:8px 14px 4px; color:#7d8796; font:700 9px 'JetBrains Mono',monospace; letter-spacing:.16em; border-top:1px solid #1d2531; }}
  .insp table {{ width:100%; border-collapse:collapse; }}
  .insp td {{ padding:3px 14px; vertical-align:top; word-break:break-word; border-bottom:1px solid #141b25; }}
  .insp td:first-child {{ color:#8b98a9; width:38%; font:11px 'JetBrains Mono',monospace; padding-right:4px; }}
  .insp .ln {{ padding:6px 14px; cursor:pointer; border-bottom:1px solid #141b25; }}
  .insp .ln:hover {{ background:rgba(244,185,66,.07); }}
  .insp .ln .r {{ color:#f4b942; font:10px 'JetBrains Mono',monospace; }}
  .insp .ln .e {{ color:#7d8796; font-size:11px; }}
  .hero {{ position:absolute; left:0; right:0; bottom:{70 if landing else 60}px; text-align:center; z-index:2; pointer-events:none; }}
  .hero .a {{ font-size:30px; font-weight:700; letter-spacing:.02em; color:#f3e7c9; text-shadow:0 0 30px rgba(244,185,66,.35); }}
  .hero .b {{ color:#b99a5b; margin-top:6px; font-size:14px; }}
</style></head><body>
<div id="wrap">
  <canvas id="c"></canvas>
  <div class="status" id="status"></div>
  <div class="top" id="top">
    <input id="q" placeholder="Ask Nyame to find…  (Enter)" autocomplete="off">
    <button class="btn" id="viewBtn">View</button>
  </div>
  <div class="panel hide" id="panel">
    <h4>APPEARANCE · COLOUR THEME</h4><div id="themes"></div>
    <h4>FORM</h4>
    <div class="row"><span class="ends">Nyame</span><input type="range" id="form" min="0" max="1" step="0.01" value="0"><span class="ends">Web</span></div>
    <h4>MOTION</h4>
    <div class="row">Turning <div class="tog on" id="turn"></div></div>
    <div class="row">Speed <input type="range" id="speed" min="0.2" max="3" step="0.1" value="1"></div>
    <h4>DRAWN</h4>
    <div class="row">Links <div class="tog on" id="links"></div></div>
    <div class="row">Nyame's body (dust) <div class="tog on" id="dust"></div></div>
    <div class="row">Eyes follow you <div class="tog on" id="eyesOn"></div></div>
    <div class="row">Point size <input type="range" id="psize" min="0.5" max="2.5" step="0.1" value="1"></div>
  </div>
  <div class="tip" id="tip"></div>
  <div class="insp" id="insp"></div>
  <div class="hero" id="hero"></div>
  <div class="legend" id="legend"></div>
</div>
<script>
const NODES = {safe_json(nodes)};
const EDGES = {safe_json(edges)};
const LEGEND = {safe_json(legend)};
const CFG = {json.dumps(config)};
const wrap = document.getElementById("wrap"), cv = document.getElementById("c"), ctx = cv.getContext("2d");
let W = 0, H = 0, DPR = Math.min(2, window.devicePixelRatio || 1);
function resize() {{ W = wrap.clientWidth; H = wrap.clientHeight; cv.width = W * DPR; cv.height = H * DPR; ctx.setTransform(DPR,0,0,DPR,0,0); }}
new ResizeObserver(resize).observe(wrap); resize();

// ---------- seeded randomness, so Nyame looks the same every time ----------
let seed = 7;
function rnd() {{ seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; }}
function gauss() {{ return (rnd() + rnd() + rnd() - 1.5) / 1.5; }}

// ---------- Nyame's body, in 3D units (about 4.4 tall) ----------
const HEAD = [0, 1.32, 0];
function shell(cx, cy, cz, rx, ry, rz, solid) {{
  const u = rnd() * 2 * Math.PI, v = Math.acos(2 * rnd() - 1), r = solid ? Math.cbrt(rnd()) : 0.86 + rnd() * 0.14;
  return [cx + rx * r * Math.sin(v) * Math.cos(u), cy + ry * r * Math.cos(v), cz + rz * r * Math.sin(v) * Math.sin(u)];
}}
function nyamePoint() {{
  const p = rnd();
  if (p < 0.24) return shell(HEAD[0], HEAD[1], HEAD[2], 0.56, 0.7, 0.5, false);                  // head
  if (p < 0.40) {{                                                                              // crown of sun rays
    const k = Math.floor(rnd() * 32), a = k / 32 * 2 * Math.PI + gauss() * 0.02, r = 0.85 + Math.pow(rnd(), 0.7) * (k % 2 ? 0.55 : 0.85);
    return [Math.cos(a) * r, HEAD[1] + Math.sin(a) * r * 1.05, -0.32 + gauss() * 0.03];
  }}
  if (p < 0.45) {{ const a = rnd() * 2 * Math.PI; return [Math.cos(a) * 0.86, HEAD[1] + Math.sin(a) * 0.9, -0.3]; }} // halo ring
  if (p < 0.50) return [gauss() * 0.06, 0.62 - rnd() * 2.6, gauss() * 0.05];                     // spine of light
  if (p < 0.64) return shell(0, 0.28, 0, 1.0, 0.36, 0.46, true);                                 // shoulders, chest
  if (p < 0.86) {{                                                                              // robe, flowing down
    const t = Math.pow(rnd(), 0.8), a = rnd() * 2 * Math.PI, r = (0.5 + t * 1.05) * (0.8 + rnd() * 0.2);
    return [Math.cos(a) * r, 0.2 - t * 2.3, Math.sin(a) * r * 0.55];
  }}
  const side = rnd() < 0.5 ? -1 : 1, t = rnd();                                                  // open arms, raised
  if (t < 0.85) {{
    const s = t / 0.85, x = 0.85 + s * 1.15, y = 0.42 + Math.sin(s * 1.3) * 0.85;
    return [side * x + gauss() * 0.07, y + gauss() * 0.07, gauss() * 0.08];
  }}
  const f = rnd() * 1.2 - 0.6, l = rnd() * 0.45;                                                 // open hands, fingers fanned
  return [side * (2.0 + Math.cos(f) * l), 1.38 + Math.sin(f + side * 0.2) * l + 0.1, gauss() * 0.04];
}}

// ---------- the clusters of the Web form ----------
const kinds = LEGEND.map(l => l.type);
const cluster = {{}};
kinds.forEach((k, i) => {{
  const n = kinds.length, a = -Math.PI / 2 + i / Math.max(1, n) * 2 * Math.PI;
  const ring = n === 1 ? 0 : 2.15;
  const r = 0.28 + 0.5 * Math.sqrt(LEGEND[i].count / Math.max(...LEGEND.map(l => l.count)));
  cluster[k] = {{ c: [Math.cos(a) * ring * 1.25, Math.sin(a) * ring * 0.78 + 0.02, (i % 2 ? 0.4 : -0.4)], r }};
}});

const kindWeights = LEGEND.map(l => Math.sqrt(l.count)), kindTotal = kindWeights.reduce((x, y) => x + y, 0);
function pickKind() {{ let r = rnd() * kindTotal; for (let i = 0; i < kinds.length; i++) {{ r -= kindWeights[i]; if (r <= 0) return kinds[i]; }} return kinds[kinds.length - 1]; }}

// ---------- points ----------
const DUST = CFG.landing ? 11000 : 8000;
const P = [];   // {{h:[x,y,z], w:[x,y,z], data:node|null, ci:color index, s:size, tw:twinkle phase}}
for (let i = 0; i < DUST; i++) {{
  const h = nyamePoint();
  let w, ci = Math.floor(rnd() * 6);
  if (kinds.length && rnd() < 0.75) {{   // in the Web form, most dust gathers into a glowing cloud around each kind
    const k = pickKind(), cl = cluster[k];
    w = [cl.c[0] + gauss() * cl.r * 1.3, cl.c[1] + gauss() * cl.r * 1.3, cl.c[2] + gauss() * cl.r * 1.3];
    ci = -1 - kinds.indexOf(k);
  }} else {{                               // the rest drifts out into a faint starfield
    const out = 3.6 + rnd() * 2, a = rnd() * 2 * Math.PI, b = Math.acos(2 * rnd() - 1);
    w = [Math.sin(b) * Math.cos(a) * out, Math.cos(b) * out * 0.7, Math.sin(b) * Math.sin(a) * out];
  }}
  P.push({{ h, w, data: null, ci, s: 1.1 + rnd() * 1.2, tw: rnd() * 6.28 }});
}}
const byId = {{}};
NODES.forEach((n, i) => {{
  const cl = cluster[n.type];
  const w = [cl.c[0] + gauss() * cl.r, cl.c[1] + gauss() * cl.r, cl.c[2] + gauss() * cl.r];
  const pt = {{ h: nyamePoint(), w, data: n, ci: kinds.indexOf(n.type), s: 1.6, tw: rnd() * 6.28, deg: 0 }};
  byId[n.id] = pt; P.push(pt);
}});
const LINKS = EDGES.filter(e => byId[e.from] && byId[e.to]);
LINKS.forEach(e => {{ byId[e.from].deg++; byId[e.to].deg++; }});
P.forEach(p => {{ if (p.data) p.s = 1.5 + Math.min(3, Math.log1p(p.deg)); }});

// ---------- state ----------
let theme = CFG.landing ? "Gold" : "Original", form = 0, formTarget = 0, turning = true, speed = 1, showLinks = true, showDust = true, eyesOn = true,
    psize = 1, yaw = 0, dragYaw = 0, pitch = 0.06, zoom = 1, t0 = performance.now(), hidden = new Set(),
    hover = null, selected = null, mouse = {{ x: -1, y: -1, last: 0 }}, blink = 0, nextBlink = 2500;
const projected = new Float32Array(P.length * 3);

function colorsOf(i, data) {{
  const pal = CFG.themes[theme];
  if (!pal) return data ? (LEGEND[i] || {{}}).color || "#8d99ae" : ["#4c90f0","#f4b942","#2ec4b6","#b48ead","#f78c40","#e9c46a"][i % 6];
  return pal[i % pal.length];
}}

function project(x, y, z, out, k) {{
  const cy = Math.cos(yaw), sy = Math.sin(yaw), cp = Math.cos(pitch), sp = Math.sin(pitch);
  let X = x * cy + z * sy, Z = -x * sy + z * cy;
  let Y = y * cp - Z * sp; Z = y * sp + Z * cp;
  const unit = Math.min(W / 6.4, H / 5.7) * zoom, f = 7.5 / (7.5 - Z);
  out[k] = W / 2 + X * unit * f; out[k + 1] = H * 0.5 - (Y - 0.05) * unit * f; out[k + 2] = Z;
}}

const ease = t => t < .5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2;

function frame(now) {{
  const t = (now - t0) / 1000;
  form += (formTarget - form) * 0.06;
  const e = ease(Math.max(0, Math.min(1, form)));
  if (turning) yaw = (form < 0.5 ? Math.sin(t * 0.22 * speed) * 0.5 : Math.sin(t * 0.15 * speed) * 0.45) + dragYaw;
  else yaw = dragYaw;
  const breathe = 1 + Math.sin(t * 1.1) * 0.012;

  ctx.clearRect(0, 0, W, H);
  // a faint glow behind his head
  const hp = new Float32Array(3); project(HEAD[0], HEAD[1], HEAD[2], hp, 0);
  const g = ctx.createRadialGradient(hp[0], hp[1], 0, hp[0], hp[1], H * 0.45);
  g.addColorStop(0, `rgba(244,185,66,${{0.16 * (1 - e)}})`); g.addColorStop(1, "rgba(0,0,0,0)");
  ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);

  for (let i = 0; i < P.length; i++) {{
    const p = P[i];
    const x = (p.h[0] + (p.w[0] - p.h[0]) * e) * breathe, y = (p.h[1] + (p.w[1] - p.h[1]) * e) * breathe, z = p.h[2] + (p.w[2] - p.h[2]) * e;
    project(x, y, z, projected, i * 3);
  }}

  ctx.globalCompositeOperation = "lighter";
  // links
  if (showLinks && LINKS.length) {{
    const base = Math.min(0.22, 14 / Math.sqrt(LINKS.length)) * (0.35 + 0.65 * e);
    ctx.lineWidth = 0.6;
    for (const l of LINKS) {{
      const a = byId[l.from], b = byId[l.to];
      if (hidden.has(a.data.type) || hidden.has(b.data.type)) continue;
      const hot = selected && (l.from === selected || l.to === selected);
      if (selected && !hot && e < 0.5) continue;
      ctx.strokeStyle = hot ? "rgba(255,214,107,.95)" : colorsOf(a.ci, true);
      ctx.globalAlpha = hot ? 0.9 : base;
      ctx.beginPath(); ctx.moveTo(projected[a.k], projected[a.k + 1]); ctx.lineTo(projected[b.k], projected[b.k + 1]); ctx.stroke();
    }}
  }}
  // points
  for (let i = 0; i < P.length; i++) {{
    const p = P[i], k = i * 3, z = projected[k + 2];
    const depth = Math.max(0.3, Math.min(1, 0.7 + z * 0.2));
    let a, s;
    if (p.data) {{
      if (hidden.has(p.data.type)) continue;
      const lit = !selected || p.data.id === selected || neighbors(selected).has(p.data.id);
      a = (lit ? 0.95 : 0.12) * depth; s = p.s * psize * (p.data.id === hover || p.data.id === selected ? 2.2 : 1);
    }} else {{
      if (!showDust) continue;
      a = (0.55 + 0.3 * Math.sin(t * 1.6 + p.tw)) * depth * (p.ci < 0 ? 1 - 0.55 * e : 1 - 0.85 * e) * (selected ? 0.5 : 1);
      s = p.s * psize * 0.9;
    }}
    ctx.globalAlpha = a;
    ctx.fillStyle = p.ci >= 0 ? colorsOf(p.ci, !!p.data) : (e > 0.5 ? colorsOf(-1 - p.ci, true) : colorsOf((-1 - p.ci) % 6, false));
    const x = projected[k], y = projected[k + 1];
    if (p.data) {{ ctx.beginPath(); ctx.arc(x, y, s, 0, 6.283); ctx.fill(); ctx.globalAlpha = a * 0.18; ctx.beginPath(); ctx.arc(x, y, s * 3, 0, 6.283); ctx.fill(); }}
    else ctx.fillRect(x - s / 2, y - s / 2, s, s);
  }}
  ctx.globalCompositeOperation = "source-over"; ctx.globalAlpha = 1;

  // cluster labels in the Web form
  if (e > 0.55) {{
    ctx.font = "600 11px Inter"; ctx.textAlign = "center";
    for (const k of kinds) {{
      if (hidden.has(k)) continue;
      const c = cluster[k], o = new Float32Array(3); project(c.c[0], c.c[1] + c.r * 1.25 + 0.12, c.c[2], o, 0);
      const label = `${{k}} · ${{LEGEND[kinds.indexOf(k)].count}}`, w = ctx.measureText(label).width + 14;
      ctx.globalAlpha = (e - 0.55) / 0.45;
      ctx.fillStyle = "rgba(8,11,16,.75)"; ctx.strokeStyle = "#5a6678"; ctx.lineWidth = 1;
      ctx.beginPath(); ctx.roundRect(o[0] - w / 2, o[1] - 10, w, 19, 4); ctx.fill(); ctx.stroke();
      ctx.fillStyle = "#e6edf3"; ctx.fillText(label, o[0], o[1] + 4);
    }}
    ctx.globalAlpha = 1;
  }}

  drawEyes(now, e);
  requestAnimationFrame(frame);
}}

// ---------- the eyes ----------
const EYE_Y = HEAD[1] + 0.08, EYE_X = 0.3, EYE_Z = 0.46, EYE_R = 0.25;
const look = [{{ x: 0, y: 0 }}, {{ x: 0, y: 0 }}];
function drawEyes(now, e) {{
  const fade = 1 - Math.min(1, e * 1.6);
  if (fade <= 0.01) return;
  if (now > nextBlink) {{ blink = now; nextBlink = now + 2600 + Math.random() * 4800; }}
  const b = now - blink < 170 ? Math.sin((now - blink) / 170 * Math.PI) : 0;   // 0 open, 1 closed
  const idle = now - mouse.last > 3500;
  [-1, 1].forEach((side, i) => {{
    const o = new Float32Array(3), edge = new Float32Array(3);
    project(side * EYE_X, EYE_Y, EYE_Z, o, 0); project(side * EYE_X + EYE_R, EYE_Y, EYE_Z, edge, 0);
    if (o[2] < 0.05) return;                    // he has turned away
    const r = Math.hypot(edge[0] - o[0], edge[1] - o[1]) * 1.12, h = r * 0.62 * (1 - b * 0.96);
    // where to look: the mouse, the chosen point, or (when you're still) wandering over the data
    let tx = mouse.x, ty = mouse.y;
    if (selected && byId[selected]) {{ tx = projected[byId[selected].k]; ty = projected[byId[selected].k + 1]; }}
    else if (idle || mouse.x < 0 || !eyesOn) {{ tx = o[0] + Math.sin(now / 1900 + i * 0.3) * 160; ty = o[1] + Math.cos(now / 2600) * 70; }}
    const dx = tx - o[0], dy = ty - o[1], d = Math.hypot(dx, dy) || 1, k = Math.min(1, d / (r * 6));
    look[i].x += (dx / d * r * 0.42 * k - look[i].x) * 0.2; look[i].y += (dy / d * h * 0.42 * k - look[i].y) * 0.2;

    ctx.save(); ctx.globalAlpha = fade;
    const glow = ctx.createRadialGradient(o[0], o[1], r * 0.2, o[0], o[1], r * 2.4);
    glow.addColorStop(0, "rgba(244,185,66,.38)"); glow.addColorStop(1, "rgba(244,185,66,0)");
    ctx.fillStyle = glow; ctx.beginPath(); ctx.arc(o[0], o[1], r * 2.4, 0, 6.283); ctx.fill();
    // the almond of the eye
    ctx.beginPath(); ctx.moveTo(o[0] - r, o[1]);
    ctx.quadraticCurveTo(o[0], o[1] - h * 1.6, o[0] + r, o[1]); ctx.quadraticCurveTo(o[0], o[1] + h * 1.6, o[0] - r, o[1]); ctx.closePath();
    ctx.fillStyle = "#020304"; ctx.fill(); ctx.save(); ctx.clip();
    const ix = o[0] + look[i].x, iy = o[1] + look[i].y, ir = r * 0.5;
    const iris = ctx.createRadialGradient(ix, iy, 0, ix, iy, ir);
    iris.addColorStop(0, "#fff3c4"); iris.addColorStop(0.3, "#f7c95a"); iris.addColorStop(0.75, "#c47a1c"); iris.addColorStop(1, "#2a1503");
    ctx.fillStyle = iris; ctx.beginPath(); ctx.arc(ix, iy, ir, 0, 6.283); ctx.fill();
    // iris fibres
    ctx.strokeStyle = "rgba(255,240,200,.25)"; ctx.lineWidth = 0.8;
    for (let a = 0; a < 6.283; a += 0.35) {{ ctx.beginPath(); ctx.moveTo(ix + Math.cos(a) * ir * 0.45, iy + Math.sin(a) * ir * 0.45); ctx.lineTo(ix + Math.cos(a) * ir * 0.95, iy + Math.sin(a) * ir * 0.95); ctx.stroke(); }}
    const pr = ir * (0.42 + 0.08 * Math.sin(now / 900));   // the pupil breathes
    ctx.fillStyle = "#000"; ctx.beginPath(); ctx.arc(ix, iy, pr, 0, 6.283); ctx.fill();
    ctx.fillStyle = "rgba(255,255,255,.9)"; ctx.beginPath(); ctx.arc(ix - ir * 0.3, iy - ir * 0.32, ir * 0.13, 0, 6.283); ctx.fill();
    ctx.restore();
    ctx.strokeStyle = "#f4b942"; ctx.lineWidth = Math.max(1.5, r * 0.06); ctx.shadowColor = "#f4b942"; ctx.shadowBlur = 14;
    ctx.beginPath(); ctx.moveTo(o[0] - r, o[1]);
    ctx.quadraticCurveTo(o[0], o[1] - h * 1.6, o[0] + r, o[1]); ctx.quadraticCurveTo(o[0], o[1] + h * 1.6, o[0] - r, o[1]); ctx.stroke();
    // when a thing is chosen, Nyame's gaze reaches it
    if (selected && byId[selected]) {{
      const sx = projected[byId[selected].k], sy = projected[byId[selected].k + 1];
      const beam = ctx.createLinearGradient(ix, iy, sx, sy);
      beam.addColorStop(0, "rgba(255,214,107,.5)"); beam.addColorStop(1, "rgba(255,214,107,0.05)");
      ctx.strokeStyle = beam; ctx.lineWidth = 1.2; ctx.shadowBlur = 8;
      ctx.beginPath(); ctx.moveTo(ix, iy); ctx.lineTo(sx, sy); ctx.stroke();
    }}
    ctx.restore();
  }});
}}

// ---------- neighbors, picking, inspector ----------
const adj = {{}};
for (const l of LINKS) {{ (adj[l.from] = adj[l.from] || []).push([l.to, l, "→"]); (adj[l.to] = adj[l.to] || []).push([l.from, l, "←"]); }}
const nset = {{}};
function neighbors(id) {{ return nset[id] || (nset[id] = new Set((adj[id] || []).map(x => x[0]))); }}
P.forEach((p, i) => p.k = i * 3);

function pick(x, y) {{
  let best = null, bd = 12 * 12;
  for (const p of P) {{
    if (!p.data || hidden.has(p.data.type)) continue;
    const dx = projected[p.k] - x, dy = projected[p.k + 1] - y, d = dx * dx + dy * dy;
    if (d < bd) {{ bd = d; best = p; }}
  }}
  return best;
}}
function el(tag, cls, text) {{ const x = document.createElement(tag); if (cls) x.className = cls; if (text !== undefined) x.textContent = text; return x; }}

function choose(id) {{
  selected = id;
  const insp = document.getElementById("insp");
  if (!id) {{ insp.style.display = "none"; return; }}
  const n = byId[id].data;
  insp.replaceChildren();
  const x = el("div", "x", "×"); x.onclick = () => choose(null);
  insp.append(x, el("div", "ty", "Nyame sees · " + n.type), el("h3", "", n.label));
  const tb = el("table");
  for (const line of (n.details || "").split("\\n").filter(Boolean)) {{
    const tr = el("tr"), i = line.indexOf(": ");
    if (i > 0 && i < 40) tr.append(el("td", "", line.slice(0, i)), el("td", "", line.slice(i + 2)));
    else {{ const td = el("td", "", line); td.colSpan = 2; tr.append(td); }}
    tb.append(tr);
  }}
  insp.append(el("div", "sec", "WHAT IT IS"), tb);
  const links = adj[id] || [];
  insp.append(el("div", "sec", `WHAT IT TOUCHES (${{links.length}})`));
  for (const [other, l, dir] of links.slice(0, 300)) {{
    const row = el("div", "ln"); const o = byId[other].data;
    row.append(el("div", "r", dir + " " + l.lbl), el("div", "", o.label));
    if (l.evidence) row.append(el("div", "e", l.evidence));
    row.onclick = () => choose(other); insp.append(row);
  }}
  insp.style.display = "block";
}}

// ---------- mouse: the eyes follow it everywhere on the page ----------
function setMouse(x, y) {{ mouse.x = x; mouse.y = y; mouse.last = performance.now(); }}
let dragging = false, dragX = 0, moved = 0;
cv.addEventListener("mousedown", ev => {{ dragging = true; dragX = ev.clientX; moved = 0; cv.classList.add("drag"); }});
window.addEventListener("mouseup", () => {{ dragging = false; cv.classList.remove("drag"); }});
window.addEventListener("mousemove", ev => {{
  const r = cv.getBoundingClientRect(); setMouse(ev.clientX - r.left, ev.clientY - r.top);
  if (dragging) {{ dragYaw += (ev.clientX - dragX) * 0.006; moved += Math.abs(ev.clientX - dragX); dragX = ev.clientX; }}
  const p = pick(mouse.x, mouse.y), tip = document.getElementById("tip");
  hover = p ? p.data.id : null;
  if (p) {{ tip.replaceChildren(el("div", "ty", p.data.type), el("div", "", p.data.label));
           tip.style.display = "block"; tip.style.left = (mouse.x + 14) + "px"; tip.style.top = (mouse.y + 10) + "px"; cv.style.cursor = "pointer"; }}
  else {{ tip.style.display = "none"; cv.style.cursor = ""; }}
}});
try {{
  const fr = window.frameElement;
  window.parent.document.addEventListener("mousemove", ev => {{ const f = fr.getBoundingClientRect(); setMouse(ev.clientX - f.left, ev.clientY - f.top); }});
}} catch (err) {{}}
cv.addEventListener("click", ev => {{ if (moved > 4) return; const p = pick(mouse.x, mouse.y); choose(p ? p.data.id : null); }});
cv.addEventListener("wheel", ev => {{ ev.preventDefault(); zoom = Math.max(0.5, Math.min(3.5, zoom * (ev.deltaY < 0 ? 1.08 : 0.93))); }}, {{ passive: false }});

// ---------- controls ----------
const panel = document.getElementById("panel");
document.getElementById("viewBtn").onclick = () => panel.classList.toggle("hide");
const themes = document.getElementById("themes");
for (const name of Object.keys(CFG.themes)) {{
  const row = el("div", "theme" + (name === theme ? " on" : "")); const bar = el("i");
  const pal = CFG.themes[name] || ["#4c90f0", "#f4b942", "#2ec4b6", "#b48ead", "#f78c40", "#ff5a5f"];
  bar.style.background = `linear-gradient(90deg, ${{pal.join(",")}})`;
  row.append(el("span", "", name), bar);
  row.onclick = () => {{ theme = name; [...themes.children].forEach(c => c.classList.remove("on")); row.classList.add("on"); drawLegend(); }};
  themes.append(row);
}}
document.getElementById("form").oninput = ev => {{ formTarget = +ev.target.value; }};
document.getElementById("speed").oninput = ev => {{ speed = +ev.target.value; }};
document.getElementById("psize").oninput = ev => {{ psize = +ev.target.value; }};
function toggle(id, set) {{ const b = document.getElementById(id); b.onclick = () => {{ b.classList.toggle("on"); set(b.classList.contains("on")); }}; }}
toggle("turn", v => {{ if (!v) dragYaw = yaw; turning = v; }}); toggle("links", v => showLinks = v);
toggle("dust", v => showDust = v); toggle("eyesOn", v => eyesOn = v);
document.getElementById("q").addEventListener("keydown", ev => {{
  if (ev.key !== "Enter") return;
  const q = ev.target.value.trim().toLowerCase(); if (!q) return;
  const hit = NODES.find(n => n.label.toLowerCase() === q) || NODES.find(n => n.label.toLowerCase().includes(q))
           || NODES.find(n => (n.details || "").toLowerCase().includes(q));
  if (hit) choose(hit.id); else ev.target.style.borderColor = "#ff5a5f";
}});
document.getElementById("q").addEventListener("input", ev => ev.target.style.borderColor = "");

function drawLegend() {{
  const box = document.getElementById("legend"); box.replaceChildren();
  if (!LEGEND.length) return;
  box.append(el("div", "by", "BY KIND"));
  LEGEND.forEach((l, i) => {{
    const k = el("div", "k" + (hidden.has(l.type) ? " off" : "")), dot = el("i");
    dot.style.background = colorsOf(i, true); dot.style.boxShadow = "0 0 6px " + colorsOf(i, true);
    k.append(dot, el("span", "", l.type), el("b", "", l.count.toLocaleString()));
    k.onclick = () => {{ hidden.has(l.type) ? hidden.delete(l.type) : hidden.add(l.type); drawLegend(); }};
    box.append(k);
  }});
}}
drawLegend();
document.getElementById("status").textContent = NODES.length
  ? `Nyame sees ${{NODES.length.toLocaleString()}} things · ${{LINKS.length.toLocaleString()}} links` : "Nyame is watching";
if (CFG.landing) {{
  const hero = document.getElementById("hero");
  hero.append(el("div", "a", "Nothing is hidden from Nyame."), el("div", "b", "Give him your data. He will see every thing in it, and everything it touches."));
  document.getElementById("top").style.display = "none";
}}
requestAnimationFrame(frame);
</script></body></html>"""
