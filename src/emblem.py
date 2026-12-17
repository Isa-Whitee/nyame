"""
Nyame's emblem: an all-seeing eye inside a sun of rays (Nyame is the sky god who sees everything).
Drawn here as original SVG, so it can be used anywhere without anyone else's artwork.
"""
import math
import os

GOLD = "#f4b942"
EMBLEM_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "nyame_emblem.svg")


def rays(count=24, inner=33, outer=47, width=4.2):
    parts = []
    for i in range(count):
        a = 2 * math.pi * i / count
        long = outer if i % 2 == 0 else outer - 6
        tip = (50 + long * math.cos(a), 50 + long * math.sin(a))
        left = (50 + inner * math.cos(a - math.radians(width)), 50 + inner * math.sin(a - math.radians(width)))
        right = (50 + inner * math.cos(a + math.radians(width)), 50 + inner * math.sin(a + math.radians(width)))
        parts.append(f"{left[0]:.2f},{left[1]:.2f} {tip[0]:.2f},{tip[1]:.2f} {right[0]:.2f},{right[1]:.2f}")
    return "".join(f'<polygon points="{p}"/>' for p in parts)


def emblem_svg(size=100, pupil_id=""):
    """The emblem as SVG text. pupil_id names the iris group so a script can move it."""
    pid = f' id="{pupil_id}"' if pupil_id else ""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" width="{size}" height="{size}">
<defs>
  <radialGradient id="nyGlow" cx="50%" cy="50%" r="50%">
    <stop offset="0%" stop-color="{GOLD}" stop-opacity=".55"/><stop offset="100%" stop-color="{GOLD}" stop-opacity="0"/>
  </radialGradient>
  <radialGradient id="nyIris" cx="50%" cy="50%" r="50%">
    <stop offset="0%" stop-color="#fff3c4"/><stop offset="35%" stop-color="#f7c95a"/>
    <stop offset="75%" stop-color="#c47a1c"/><stop offset="100%" stop-color="#3a1f05"/>
  </radialGradient>
  <clipPath id="nyLid"><path d="M16 50 Q50 20 84 50 Q50 80 16 50 Z"/></clipPath>
</defs>
<circle cx="50" cy="50" r="49" fill="url(#nyGlow)"/>
<g fill="{GOLD}" opacity=".95">{rays()}</g>
<circle cx="50" cy="50" r="32" fill="#0b0f15" stroke="{GOLD}" stroke-width="1.6"/>
<path d="M16 50 Q50 20 84 50 Q50 80 16 50 Z" fill="#05070b" stroke="{GOLD}" stroke-width="2.4" stroke-linejoin="round"/>
<g clip-path="url(#nyLid)"><g{pid}>
  <circle cx="50" cy="50" r="13.5" fill="url(#nyIris)"/>
  <circle cx="50" cy="50" r="5.6" fill="#000"/>
  <circle cx="46" cy="46" r="2.2" fill="#fff" opacity=".9"/>
</g></g>
</svg>"""


def write_emblem_file():
    """Saves the emblem as assets/nyame_emblem.svg (used for the app logo)."""
    os.makedirs(os.path.dirname(EMBLEM_PATH), exist_ok=True)
    svg = emblem_svg()
    if not os.path.exists(EMBLEM_PATH) or open(EMBLEM_PATH).read() != svg:
        with open(EMBLEM_PATH, "w") as f:
            f.write(svg)
    return EMBLEM_PATH


def watching_emblem_html(size=86, caption=True):
    """
    The emblem whose eye follows the mouse anywhere on the page (not only inside its own frame),
    and blinks now and then.
    """
    label = ("<div class='t'><div class='n'>NYAME</div><div class='s'>sees all · knows all</div></div>"
             if caption else "")
    return f"""<!DOCTYPE html><html><head><style>
html,body {{ margin:0; background:transparent; overflow:hidden; font-family:Inter,-apple-system,Helvetica,sans-serif; }}
.w {{ display:flex; align-items:center; gap:12px; height:{size}px; }}
.t .n {{ color:#f3e7c9; font-weight:700; letter-spacing:.32em; font-size:18px; }}
.t .s {{ color:#b99a5b; font-size:11px; letter-spacing:.08em; margin-top:2px; }}
svg {{ filter: drop-shadow(0 0 10px rgba(244,185,66,.35)); }}
#lid {{ transform-origin:50px 50px; transition: transform .09s ease-in; }}
</style></head><body><div class="w">{emblem_svg(size, "pupil").replace('<g clip-path="url(#nyLid)">', '<g clip-path="url(#nyLid)"><g id="lid">', 1).replace('</g></g>\n</svg>', '</g></g></g>\n</svg>')}{label}</div>
<script>
const pupil = document.getElementById("pupil"), lid = document.getElementById("lid");
const svg = document.querySelector("svg");
let tx = 0, ty = 0, x = 0, y = 0;
function look(clientX, clientY) {{
  const r = svg.getBoundingClientRect();
  const dx = clientX - (r.left + r.width / 2), dy = clientY - (r.top + r.height / 2);
  const d = Math.hypot(dx, dy) || 1, k = Math.min(1, d / 260);
  tx = dx / d * 9 * k; ty = dy / d * 5 * k;
}}
window.addEventListener("mousemove", e => look(e.clientX, e.clientY));
try {{  // follow the mouse over the whole app, not just this little frame
  const frame = window.frameElement;
  window.parent.document.addEventListener("mousemove", e => {{
    const f = frame.getBoundingClientRect(); look(e.clientX - f.left, e.clientY - f.top);
  }});
}} catch (e) {{}}
(function tick() {{ x += (tx - x) * .18; y += (ty - y) * .18;
  pupil.setAttribute("transform", `translate(${{x.toFixed(2)}} ${{y.toFixed(2)}})`); requestAnimationFrame(tick); }})();
(function blink() {{ setTimeout(() => {{ lid.style.transform = "scaleY(.06)";
  setTimeout(() => {{ lid.style.transform = "scaleY(1)"; blink(); }}, 140); }}, 2800 + Math.random() * 4200); }})();
</script></body></html>"""
