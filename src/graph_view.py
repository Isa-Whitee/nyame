"""
Draws a CaseGraph as an interactive investigation canvas (vis-network), for the dashboard.

- every kind of thing gets its own glyph: a colored ring in its shape with a letter inside
- bigger nodes have more links
- click a node: its neighborhood lights up and the inspector shows its properties and every link,
  with the file and line behind each one; click a link in the inspector to jump there
- double-click a node: isolate everything within two links of it
- search box, legend chips that hide or show each kind, force or left-to-right layout, PNG export

Everything that came from an uploaded file reaches the page as JSON data and is only ever written
into the page as text (never as HTML), so a file can't inject code.
"""
import json
import math
from base64 import b64encode
from collections import Counter

from graph import STYLES

ALERT_TYPES = ("flag", "conflict", "flagged event", "clash")


def safe_json(value):
    """JSON that can sit inside a <script> tag. Text from uploaded files can never close the tag and run as code."""
    return json.dumps(value).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def _points(sides, radius, rotate=-90, inner=None):
    pts = []
    count = sides * (2 if inner else 1)
    for i in range(count):
        r = inner if inner and i % 2 else radius
        angle = math.radians(rotate + 360 * i / count)
        pts.append(f"{32 + r * math.cos(angle):.1f},{32 + r * math.sin(angle):.1f}")
    return " ".join(pts)


def _outline(shape, fill, stroke):
    common = f'fill="{fill}" stroke="{stroke}" stroke-width="3.2" stroke-linejoin="round"'
    if shape in ("square", "box"):
        return f'<rect x="11" y="11" width="42" height="42" rx="9" {common}/>'
    if shape == "hexagon":
        return f'<polygon points="{_points(6, 23, rotate=0)}" {common}/>'
    if shape == "diamond":
        return f'<polygon points="{_points(4, 24)}" {common}/>'
    if shape == "triangle":
        return f'<polygon points="{_points(3, 25)}" {common} transform="translate(0,3)"/>'
    if shape == "star":
        return f'<polygon points="{_points(5, 26, inner=12)}" {common}/>'
    return f'<circle cx="32" cy="32" r="22" {common}/>'


def glyph(kind):
    lower = kind.lower()
    if any(a in lower for a in ALERT_TYPES):
        return "!"
    letters = [w[0] for w in kind.replace("_", " ").split() if w[:1].isalnum()]
    return ("".join(letters[:2]) or kind[:1] or "?").upper()


def icon(kind, style):
    """An SVG badge for one kind of thing, as a data URI."""
    color = style["color"]
    text = glyph(kind)
    size = 22 if len(text) == 1 else 17
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64">'
           f'<circle cx="32" cy="32" r="31" fill="{color}" fill-opacity="0.13"/>'
           f'{_outline(style.get("shape", "dot"), "#141a23", color)}'
           f'<text x="32" y="{33 + size * 0.36:.1f}" text-anchor="middle" font-family="Inter,Helvetica,Arial,sans-serif" '
           f'font-weight="700" font-size="{size}" fill="{color}">{text}</text></svg>')
    return "data:image/svg+xml;base64," + b64encode(svg.encode()).decode()


def graph_html(g, height=680, styles=None):
    styles = dict(styles or STYLES)
    degree = Counter()
    for e in g.edges:
        degree[e["from"]] += 1
        degree[e["to"]] += 1
    for n in g.nodes.values():   # a kind of thing nobody styled still gets drawn
        styles.setdefault(n["type"], {"color": "#8d99ae", "shape": "dot", "size": 14})
    icons = {t: icon(t, s) for t, s in styles.items()}

    nodes = []
    for n in g.nodes.values():
        style = styles[n["type"]]
        size = style.get("size", 16) * 1.15 + min(18, 5 * math.log1p(degree[n["id"]]))
        nodes.append({"id": n["id"], "label": n["label"], "type": n["type"], "details": n["details"],
                      "image": icons[n["type"]], "size": round(size, 1), "degree": degree[n["id"]]})
    edges = []
    for i, e in enumerate(g.edges):
        if e["from"] not in g.nodes or e["to"] not in g.nodes:
            continue
        alert = e["label"] == "involves" or e["label"].startswith("says")
        edges.append({"id": i, "from": e["from"], "to": e["to"], "lbl": e["label"], "evidence": e["evidence"] or "",
                      "alert": alert, "dashes": e["label"] in ("part of", "mentions")})
    counts = Counter(n["type"] for n in g.nodes.values())
    legend = [{"type": t, "color": styles[t]["color"], "icon": icons[t], "count": counts[t]}
              for t in styles if counts[t]]

    return f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<script src="https://unpkg.com/vis-network@9.1.9/standalone/umd/vis-network.min.js"></script>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;600&display=swap" rel="stylesheet">
<style>
  :root {{ --bg:#0b0f15; --panel:#121821; --panel2:#18202b; --line:#263140; --text:#e6edf3; --muted:#8b98a9;
          --accent:#4c90f0; --alert:#ff5a5f; }}
  * {{ box-sizing:border-box; }}
  html, body {{ margin:0; height:100%; background:transparent; color:var(--text);
               font-family: Inter, -apple-system, Helvetica, sans-serif; font-size:12px; }}
  .shell {{ height:{height}px; display:grid; grid-template-rows:40px 1fr 26px; grid-template-columns:1fr 300px;
           border:1px solid var(--line); border-radius:10px; overflow:hidden; background:var(--bg); }}
  .bar {{ grid-column:1/3; display:flex; align-items:center; gap:6px; padding:0 8px; background:var(--panel);
          border-bottom:1px solid var(--line); }}
  .bar input {{ flex:0 1 260px; background:var(--bg); border:1px solid var(--line); color:var(--text);
               border-radius:6px; padding:6px 9px; font:inherit; outline:none; }}
  .bar input:focus {{ border-color:var(--accent); box-shadow:0 0 0 2px rgba(76,144,240,.25); }}
  .btn {{ background:var(--panel2); border:1px solid var(--line); color:var(--text); border-radius:6px;
          padding:5px 9px; cursor:pointer; font:inherit; font-weight:500; white-space:nowrap; }}
  .btn:hover {{ border-color:var(--accent); }}
  .btn.on {{ background:rgba(76,144,240,.18); border-color:var(--accent); color:#cfe1ff; }}
  .sep {{ width:1px; height:20px; background:var(--line); margin:0 2px; }}
  .stage {{ position:relative; overflow:hidden;
           background: radial-gradient(ellipse at 50% 40%, #132033 0%, #0b0f15 70%);
  }}
  .stage:before {{ content:""; position:absolute; inset:0; pointer-events:none; opacity:.35;
           background-image: radial-gradient(#2a3a50 1px, transparent 1px); background-size:22px 22px; }}
  #net {{ position:absolute; inset:0; }}
  .legend {{ position:absolute; left:10px; top:10px; display:flex; flex-direction:column; gap:4px; z-index:2;
            max-height:calc(100% - 20px); overflow:auto; }}
  .chip {{ display:flex; align-items:center; gap:7px; padding:4px 9px 4px 5px; border-radius:999px; cursor:pointer;
          background:rgba(18,24,33,.86); border:1px solid var(--line); backdrop-filter: blur(4px); user-select:none; }}
  .chip img {{ width:18px; height:18px; }}
  .chip b {{ font-family:'JetBrains Mono',monospace; font-weight:600; color:var(--muted); margin-left:auto; padding-left:8px; }}
  .chip.off {{ opacity:.35; }}
  .side {{ grid-row:2/4; grid-column:2; background:var(--panel); border-left:1px solid var(--line); overflow:auto; }}
  .side .empty {{ color:var(--muted); padding:18px 16px; line-height:1.6; }}
  .side h3 {{ margin:0; padding:14px 16px 4px; font-size:15px; font-weight:600; word-break:break-word; }}
  .kind {{ display:inline-flex; align-items:center; gap:6px; margin:12px 16px 0; padding:2px 8px; border-radius:4px;
          font-size:10px; letter-spacing:.08em; text-transform:uppercase; font-weight:700; }}
  .section {{ padding:10px 16px 4px; color:var(--muted); font-size:10px; letter-spacing:.1em; text-transform:uppercase;
             font-weight:700; border-top:1px solid var(--line); margin-top:12px; }}
  .props {{ width:100%; border-collapse:collapse; margin:4px 0; }}
  .props td {{ padding:4px 16px; vertical-align:top; border-bottom:1px solid rgba(38,49,64,.6); word-break:break-word; }}
  .props td:first-child {{ color:var(--muted); width:38%; padding-right:6px; font-family:'JetBrains Mono',monospace; font-size:11px; }}
  .link {{ display:flex; gap:8px; align-items:flex-start; padding:7px 16px; cursor:pointer; border-bottom:1px solid rgba(38,49,64,.6); }}
  .link:hover {{ background:var(--panel2); }}
  .link img {{ width:18px; height:18px; flex:none; margin-top:1px; }}
  .link .rel {{ color:var(--accent); font-family:'JetBrains Mono',monospace; font-size:10px; }}
  .link .ev {{ color:var(--muted); font-size:11px; margin-top:2px; }}
  .status {{ grid-column:1; display:flex; align-items:center; gap:14px; padding:0 10px; background:var(--panel);
            border-top:1px solid var(--line); color:var(--muted); font-family:'JetBrains Mono',monospace; font-size:11px; }}
  .status .dot {{ width:7px; height:7px; border-radius:50%; background:#3ddc97; box-shadow:0 0 6px #3ddc97; }}
  div.vis-tooltip {{ background:#121821 !important; color:#e6edf3 !important; border:1px solid #263140 !important;
          border-radius:6px !important; font-family:Inter,sans-serif !important; font-size:12px !important;
          padding:7px 9px !important; white-space:pre-wrap !important; max-width:340px; box-shadow:0 8px 24px rgba(0,0,0,.5); }}
</style></head><body>
<div class="shell">
  <div class="bar">
    <input id="q" list="names" placeholder="Search the graph…  (Enter)" autocomplete="off">
    <datalist id="names"></datalist>
    <button class="btn" id="fit" title="Fit everything in view">Fit</button>
    <button class="btn" id="all" title="Show every node again">Show all</button>
    <span class="sep"></span>
    <button class="btn on" id="force" title="Force-directed layout">Force</button>
    <button class="btn" id="tree" title="Left-to-right layout">Hierarchy</button>
    <button class="btn on" id="phys" title="Freeze or unfreeze the layout">Live</button>
    <button class="btn" id="labels" title="Show what each link means">Link labels</button>
    <span class="sep"></span>
    <button class="btn" id="png" title="Download a picture">Export PNG</button>
  </div>
  <div class="stage"><div class="legend" id="legend"></div><div id="net"></div></div>
  <div class="side" id="side"><div class="empty"><b style="color:#e6edf3">Inspector</b><br>
    Click any node to see its properties and every link, with the file and line it came from.<br><br>
    Double-click a node to isolate its neighborhood. Click a legend chip to hide or show a kind.</div></div>
  <div class="status"><span class="dot"></span><span id="count"></span><span id="hint"></span></div>
</div>
<script>
const NODES = {safe_json(nodes)};
const EDGES = {safe_json(edges)};
const LEGEND = {safe_json(legend)};
const byId = Object.fromEntries(NODES.map(n => [n.id, n]));
const iconOf = Object.fromEntries(LEGEND.map(l => [l.type, l.icon]));
const colorOf = Object.fromEntries(LEGEND.map(l => [l.type, l.color]));
const big = NODES.length > 250;
let showEdgeLabels = EDGES.length <= 60, hiddenTypes = new Set(), isolated = null, selected = null;

function nodeView(n) {{
  return {{ id:n.id, label: n.label.length > 34 ? n.label.slice(0, 32) + "…" : n.label, shape:"image", image:n.image,
           size:n.size, title: n.type + "\\n" + (n.details || ""),
           font:{{ color:"#d5dde7", size:15, face:"Inter", strokeWidth:5, strokeColor:"#0b0f15", vadjust:2 }} }};
}}
function edgeView(e) {{
  const base = e.alert ? "rgba(255,90,95,.75)" : "rgba(130,150,180,.38)";
  return {{ id:e.id, from:e.from, to:e.to, label: showEdgeLabels ? e.lbl : undefined, title: e.lbl + (e.evidence ? "\\n" + e.evidence : ""),
           dashes:e.dashes, width: e.alert ? 1.6 : 1, color:{{ color:base, highlight:"#9cc3ff", hover:"#9cc3ff" }},
           arrows:{{ to:{{ enabled:true, scaleFactor:.45 }} }},
           font:{{ color:"#8b98a9", size:12, face:"JetBrains Mono", strokeWidth:3, strokeColor:"#0b0f15", align:"middle" }} }};
}}
const nodes = new vis.DataSet(NODES.map(nodeView));
const edges = new vis.DataSet(EDGES.map(edgeView));
const box = document.getElementById("net");
const options = {{
  autoResize:true,
  physics: {{ solver:"forceAtlas2Based", forceAtlas2Based:{{ gravitationalConstant:-48, centralGravity:.025,
             springLength:85, springConstant:.08, damping:.5, avoidOverlap:.4 }},
             stabilization:{{ iterations: big ? 150 : 300, updateInterval:25 }}, maxVelocity:40 }},
  layout: {{ improvedLayout: !big }},
  interaction: {{ hover:true, tooltipDelay:180, hideEdgesOnDrag:big, navigationButtons:false, multiselect:false }},
  edges: {{ smooth:{{ type: big ? "continuous" : "dynamic" }}, selectionWidth:1.5, hoverWidth:.6 }},
  nodes: {{ shapeProperties:{{ interpolation:false }} }},
}};
let net = new vis.Network(box, {{ nodes, edges }}, options);
wire();

function wire() {{
  net.once("stabilizationIterationsDone", () => net.fit({{ animation:{{ duration:500, easingFunction:"easeOutQuad" }} }}));
  net.on("click", p => p.nodes.length ? select(p.nodes[0]) : (p.edges.length ? null : clearSelection()));
  net.on("doubleClick", p => {{ if (p.nodes.length) isolate(p.nodes[0], 2); }});
}}

function neighborsOf(id) {{
  const out = [];
  for (const e of EDGES) {{
    if (e.from === id) out.push([e.to, e, "out"]);
    else if (e.to === id) out.push([e.from, e, "in"]);
  }}
  return out;
}}

function visibleIds() {{
  return new Set(NODES.filter(n => !hiddenTypes.has(n.type) && (!isolated || isolated.has(n.id))).map(n => n.id));
}}

function paint() {{
  const showSet = visibleIds();
  const lit = selected ? new Set([selected, ...neighborsOf(selected).map(x => x[0])]) : null;
  nodes.update(NODES.map(n => ({{ id:n.id, hidden: !showSet.has(n.id), opacity: !lit || lit.has(n.id) ? 1 : .14,
                                  font:{{ color: !lit || lit.has(n.id) ? "#d5dde7" : "rgba(213,221,231,.15)" }} }})));
  edges.update(EDGES.map(e => {{
    const on = !lit || e.from === selected || e.to === selected;
    const v = edgeView(e);
    if (!on) v.color = {{ color:"rgba(130,150,180,.05)" }};
    else if (lit) v.color = {{ color: e.alert ? "#ff5a5f" : "#7fb0ff" }};
    v.hidden = !(showSet.has(e.from) && showSet.has(e.to));
    if (lit && on) v.label = e.lbl;
    return v;
  }}));
  const shown = showSet.size;
  document.getElementById("count").textContent =
    `${{shown.toLocaleString()}} / ${{NODES.length.toLocaleString()}} nodes · ${{EDGES.length.toLocaleString()}} links`;
  document.getElementById("hint").textContent = isolated ? "isolated view — press Show all to go back" : "";
}}

function el(tag, cls, text) {{ const x = document.createElement(tag); if (cls) x.className = cls; if (text !== undefined) x.textContent = text; return x; }}

function select(id) {{
  selected = id;
  const n = byId[id];
  paint();
  net.selectNodes([id]);
  const side = document.getElementById("side");
  side.replaceChildren();
  const kind = el("span", "kind");
  const c = colorOf[n.type] || "#8d99ae";
  kind.style.background = c + "22"; kind.style.color = c; kind.style.border = "1px solid " + c + "55";
  const img = el("img"); img.src = n.image; img.width = 14; kind.append(img, el("span", "", n.type));
  side.append(kind, el("h3", "", n.label.replace(/\\n/g, " · ")));
  const props = el("table", "props");
  const lines = (n.details || "").split("\\n").filter(Boolean);
  for (const line of lines) {{
    const tr = el("tr"); const i = line.indexOf(": ");
    if (i > 0 && i < 40) tr.append(el("td", "", line.slice(0, i)), el("td", "", line.slice(i + 2)));
    else {{ const td = el("td", "", line); td.colSpan = 2; td.style.color = "#e6edf3"; td.style.fontFamily = "Inter"; tr.append(td); }}
    props.append(tr);
  }}
  const stats = el("tr"); stats.append(el("td", "", "links"), el("td", "", String(n.degree))); props.append(stats);
  side.append(el("div", "section", "Properties"), props);
  const links = neighborsOf(id);
  side.append(el("div", "section", `Linked to (${{links.length}})`));
  links.sort((a, b) => a[1].lbl.localeCompare(b[1].lbl));
  for (const [other, e, dir] of links.slice(0, 300)) {{
    const o = byId[other]; if (!o) continue;
    const row = el("div", "link"); const im = el("img"); im.src = o.image;
    const body = el("div");
    body.append(el("div", "rel", (dir === "out" ? "→ " : "← ") + e.lbl), el("div", "", o.label.replace(/\\n/g, " · ")));
    if (e.evidence) body.append(el("div", "ev", e.evidence));
    row.append(im, body); row.onclick = () => {{ focus(other); }};
    side.append(row);
  }}
  const actions = el("div"); actions.style.padding = "12px 16px";
  const iso = el("button", "btn", "Isolate neighborhood"); iso.onclick = () => isolate(id, 2);
  actions.append(iso); side.append(actions);
}}

function clearSelection() {{
  selected = null; net.unselectAll(); paint();
}}

function focus(id) {{
  if (hiddenTypes.has(byId[id].type)) {{ hiddenTypes.delete(byId[id].type); drawLegend(); }}
  if (isolated && !isolated.has(id)) isolated = null;
  select(id);
  net.focus(id, {{ scale: 1.15, animation:{{ duration:450, easingFunction:"easeInOutQuad" }} }});
}}

function isolate(id, steps) {{
  const keep = new Set([id]); let frontier = [id];
  for (let s = 0; s < steps; s++) {{
    const next = [];
    for (const f of frontier) for (const [o] of neighborsOf(f)) if (!keep.has(o)) {{ keep.add(o); next.push(o); }}
    frontier = next;
  }}
  isolated = keep; select(id);
  setTimeout(() => net.fit({{ nodes:[...keep], animation:{{ duration:450 }} }}), 60);
}}

function drawLegend() {{
  const box = document.getElementById("legend"); box.replaceChildren();
  for (const l of LEGEND) {{
    const chip = el("div", "chip" + (hiddenTypes.has(l.type) ? " off" : ""));
    const im = el("img"); im.src = l.icon;
    chip.append(im, el("span", "", l.type), el("b", "", String(l.count)));
    chip.title = "Click to hide or show. Double-click to show only this kind.";
    chip.onclick = () => {{ hiddenTypes.has(l.type) ? hiddenTypes.delete(l.type) : hiddenTypes.add(l.type); drawLegend(); paint(); }};
    chip.ondblclick = () => {{ hiddenTypes = new Set(LEGEND.map(x => x.type).filter(t => t !== l.type)); drawLegend(); paint(); }};
    box.append(chip);
  }}
}}

const names = document.getElementById("names");
for (const n of NODES.slice(0, 3000)) {{ const o = el("option"); o.value = n.label.replace(/\\n/g, " "); names.append(o); }}
document.getElementById("q").addEventListener("keydown", ev => {{
  if (ev.key !== "Enter") return;
  const q = ev.target.value.trim().toLowerCase(); if (!q) return;
  const hit = NODES.find(n => n.label.replace(/\\n/g, " ").toLowerCase() === q)
           || NODES.find(n => n.label.toLowerCase().includes(q))
           || NODES.find(n => (n.details || "").toLowerCase().includes(q));
  if (hit) focus(hit.id); else ev.target.style.borderColor = "#ff5a5f";
}});
document.getElementById("q").addEventListener("input", ev => ev.target.style.borderColor = "");
document.getElementById("fit").onclick = () => net.fit({{ animation:{{ duration:400 }} }});
document.getElementById("all").onclick = () => {{ isolated = null; hiddenTypes.clear(); drawLegend(); clearSelection();
                                                  setTimeout(() => net.fit({{ animation:{{ duration:400 }} }}), 60); }};
const physBtn = document.getElementById("phys");
physBtn.onclick = () => {{ const on = !physBtn.classList.contains("on"); physBtn.classList.toggle("on", on);
                           physBtn.textContent = on ? "Live" : "Frozen"; net.setOptions({{ physics:{{ enabled:on }} }}); }};
const labelBtn = document.getElementById("labels");
labelBtn.classList.toggle("on", showEdgeLabels);
labelBtn.onclick = () => {{ showEdgeLabels = !showEdgeLabels; labelBtn.classList.toggle("on", showEdgeLabels); paint(); }};
function relayout(tree) {{
  document.getElementById("tree").classList.toggle("on", tree);
  document.getElementById("force").classList.toggle("on", !tree);
  net.setOptions(tree
    ? {{ layout:{{ hierarchical:{{ enabled:true, direction:"LR", sortMethod:"hubsize", levelSeparation:190, nodeSpacing:70 }} }},
        physics:{{ enabled:false }}, edges:{{ smooth:{{ type:"cubicBezier", forceDirection:"horizontal" }} }} }}
    : {{ layout:{{ hierarchical:{{ enabled:false }} }}, physics:{{ enabled:true }}, edges:{{ smooth:{{ type: big ? "continuous" : "dynamic" }} }} }});
  physBtn.classList.toggle("on", !tree); physBtn.textContent = tree ? "Frozen" : "Live";
  setTimeout(() => net.fit({{ animation:{{ duration:400 }} }}), 80);
}}
document.getElementById("tree").onclick = () => relayout(true);
document.getElementById("force").onclick = () => relayout(false);
document.getElementById("png").onclick = () => {{
  const src = box.querySelector("canvas"); const out = document.createElement("canvas");
  out.width = src.width; out.height = src.height; const ctx = out.getContext("2d");
  ctx.fillStyle = "#0b0f15"; ctx.fillRect(0, 0, out.width, out.height); ctx.drawImage(src, 0, 0);
  const a = document.createElement("a"); a.download = "nyame-graph.png"; a.href = out.toDataURL("image/png"); a.click();
}};
drawLegend(); paint();
// A graph drawn inside a hidden tab has no size yet. Re-fit it whenever its box changes size.
new ResizeObserver(() => {{ if (box.offsetWidth > 0) {{ net.redraw(); net.fit(); }} }}).observe(box);
</script></body></html>"""
