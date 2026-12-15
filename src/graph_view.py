"""Draws a CaseGraph as an interactive web page (vis-network), for the dashboard."""
import json

from graph import STYLES


def safe_json(value):
    """JSON that can sit inside a <script> tag. Text from uploaded files can never close the tag and run as code."""
    return json.dumps(value).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def graph_html(g, height=680, styles=None):
    styles = styles or STYLES
    nodes = []
    for n in g.nodes.values():
        style = styles[n["type"]]
        nodes.append({
            "id": n["id"], "label": n["label"], "title": f"{n['type']}\n{n['details']}".strip(),
            "group": n["type"], "color": {"background": style["color"], "border": "#e6edf3",
                                          "highlight": {"background": "#ffffff", "border": style["color"]}},
            "shape": style["shape"], "size": style["size"],
            "font": {"color": "#e6edf3", "size": 13, "strokeWidth": 3, "strokeColor": "#0d1117"},
        })
    edges = [{
        "from": e["from"], "to": e["to"], "label": e["label"], "title": e["evidence"] or e["label"],
        "arrows": "to", "font": {"color": "#8b949e", "size": 10, "strokeWidth": 0, "align": "middle"},
        "color": {"color": "#ff5a5f" if e["label"] == "involves" else "#3a4554", "highlight": "#ffffff"},
        "dashes": e["label"] in ("part of", "mentions"),
    } for e in g.edges]

    legend = "".join(
        f"<span><i style='background:{s['color']}'></i>{t}</span>" for t, s in styles.items()
    )
    return f"""
<!DOCTYPE html><html><head>
<script src="https://unpkg.com/vis-network@9.1.9/standalone/umd/vis-network.min.js"></script>
<style>
  body {{ margin:0; background:#0d1117; font-family: -apple-system, Helvetica, sans-serif; }}
  #net {{ height:{height}px; border:1px solid #30363d; border-radius:8px; background:#0d1117; }}
  .legend {{ color:#c9d1d9; font-size:12px; padding:8px 4px; display:flex; flex-wrap:wrap; gap:14px; }}
  .legend i {{ display:inline-block; width:10px; height:10px; border-radius:2px; margin-right:6px; }}
  .tip {{ color:#8b949e; font-size:12px; padding:0 4px 6px; }}
</style></head><body>
<div class="legend">{legend}</div>
<div class="tip">Drag to move things. Scroll to zoom. Hover a node or a line to see the evidence behind it.</div>
<div id="net"></div>
<script>
  const data = {{ nodes: new vis.DataSet({safe_json(nodes)}), edges: new vis.DataSet({safe_json(edges)}) }};
  const options = {{
    physics: {{ solver: "forceAtlas2Based", forceAtlas2Based: {{ gravitationalConstant: -70, springLength: 120 }},
               stabilization: {{ iterations: 250 }} }},
    interaction: {{ hover: true, tooltipDelay: 120 }},
    edges: {{ smooth: {{ type: "continuous" }} }},
  }};
  const box = document.getElementById("net");
  const net = new vis.Network(box, data, options);
  net.once("stabilizationIterationsDone", () => net.fit());
  // A graph drawn inside a hidden tab has no size yet. Re-fit it whenever its box changes size.
  new ResizeObserver(() => {{ if (box.offsetWidth > 0) {{ net.redraw(); net.fit(); }} }}).observe(box);
</script></body></html>"""
