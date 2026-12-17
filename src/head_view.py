"""
The front door: Nyame's head, made of points of light, in 3D.

Drag in any direction to circle him fully (over the top, underneath, behind). His eyes follow your mouse
anywhere on the page; turn him away and you see the back of his head. He blinks now and then, and drifts
slowly when left alone. A faint ring of light behind him is the only hint of who he is.
"""

HEAD_HTML = r"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
html,body{margin:0;height:100%;background:transparent;overflow:hidden}
#w{position:relative;height:__HEIGHT__px;border-radius:12px;overflow:hidden;
   background:radial-gradient(ellipse at 50% 45%,#0e1622 0%,#05070a 60%,#000 100%);border:1px solid #1c232d}
canvas{position:absolute;inset:0;width:100%;height:100%;cursor:grab}
canvas:active{cursor:grabbing}
.h{position:absolute;left:0;right:0;bottom:12px;text-align:center;color:#5d6673;font:11px Inter,Helvetica,sans-serif;letter-spacing:.04em}
</style></head><body><div id="w"><canvas id="c"></canvas><div class="h">drag to turn him any way</div></div>
<script>
"use strict";
const w = document.getElementById("w"), cv = document.getElementById("c"), ctx = cv.getContext("2d");
let W = 0, H = 0; const DPR = Math.min(2, devicePixelRatio || 1);
function resize(){ W = w.clientWidth; H = w.clientHeight; cv.width = W*DPR; cv.height = H*DPR; ctx.setTransform(DPR,0,0,DPR,0,0); }
new ResizeObserver(resize).observe(w); resize();
let seed = 5; const rnd = () => (seed = seed*16807 % 2147483647) / 2147483647;

// ---------- the head, as a sculpted distance field ----------
const len3 = (x, y, z) => Math.sqrt(x*x + y*y + z*z);
function ell(p, c, r){ const x = (p[0]-c[0])/r[0], y = (p[1]-c[1])/r[1], z = (p[2]-c[2])/r[2]; return (len3(x, y, z) - 1) * Math.min(r[0], r[1], r[2]); }
function cap(p, a, b, r){ const pa = [p[0]-a[0], p[1]-a[1], p[2]-a[2]], ba = [b[0]-a[0], b[1]-a[1], b[2]-a[2]];
  const h = Math.max(0, Math.min(1, (pa[0]*ba[0]+pa[1]*ba[1]+pa[2]*ba[2]) / (ba[0]*ba[0]+ba[1]*ba[1]+ba[2]*ba[2])));
  return len3(pa[0]-ba[0]*h, pa[1]-ba[1]*h, pa[2]-ba[2]*h) - r; }
const smin = (a, b, k) => { const h = Math.max(0, Math.min(1, 0.5 + 0.5*(b-a)/k)); return b + (a-b)*h - k*h*(1-h); };
const smax = (a, b, k) => -smin(-a, -b, k);
const EYES = [[-0.3, 0.12, 0.68], [0.3, 0.12, 0.68]];
function head(p){
  let d = ell(p, [0, 0.28, -0.06], [0.78, 0.93, 0.9]);                       // cranium
  d = smin(d, ell(p, [0, -0.32, 0.12], [0.6, 0.62, 0.66]), 0.25);             // face and jaw
  d = smin(d, ell(p, [0, -0.78, 0.42], [0.23, 0.17, 0.2]), 0.15);              // chin
  d = smin(d, ell(p, [0, 0.27, 0.66], [0.52, 0.1, 0.16]), 0.1);                // brow
  d = smin(d, cap(p, [0, 0.12, 0.8], [0, -0.22, 0.98], 0.075), 0.08);          // nose bridge
  d = smin(d, ell(p, [0, -0.26, 0.93], [0.13, 0.08, 0.1]), 0.06);              // nose tip
  for (const s of [-1, 1]) {
    d = smin(d, ell(p, [s*0.42, -0.08, 0.58], [0.17, 0.12, 0.13]), 0.12);       // cheekbones
    d = smin(d, ell(p, [s*0.8, 0.04, 0.0], [0.07, 0.2, 0.13]), 0.06);          // ears
    d = smax(d, -ell(p, [s*0.3, 0.12, 0.74], [0.16, 0.1, 0.12]), 0.05);         // eye sockets
  }
  d = smin(d, ell(p, [0, -0.45, 0.84], [0.2, 0.045, 0.07]), 0.04);             // upper lip
  d = smin(d, ell(p, [0, -0.54, 0.82], [0.17, 0.045, 0.07]), 0.04);            // lower lip
  d = smin(d, cap(p, [0, -0.7, -0.05], [0, -1.6, -0.12], 0.36), 0.2);          // neck
  return d;
}
const PTS = [];
for (let tries = 0; PTS.length < 9000 && tries < 900000; tries++) {
  const p = [(rnd()*2 - 1) * 0.95, rnd() * 2.75 - 1.6, (rnd()*2 - 1) * 1.1];
  const d = head(p);
  if (Math.abs(d) < 0.012) {
    const fade = p[1] < -1.0 ? Math.max(0, 1 - (-1.0 - p[1]) / 0.6) : 1;   // the neck fades into nothing
    if (rnd() < fade) PTS.push([p[0], p[1], p[2], rnd()]);
  }
}
// a faint ring of light behind him: the only hint of who he is
const HALO = Array.from({ length: 700 }, () => { const a = rnd() * 6.283, r = 1.32 + (rnd() - 0.5) * 0.05; return [Math.cos(a) * r, 0.25 + Math.sin(a) * r, -0.55, rnd()]; });

// ---------- view ----------
const mul = (A, B) => { const C = new Array(9); for (let r = 0; r < 3; r++) for (let c = 0; c < 3; c++) C[r*3+c] = A[r*3]*B[c] + A[r*3+1]*B[3+c] + A[r*3+2]*B[6+c]; return C; };
const rotX = a => [1,0,0, 0,Math.cos(a),-Math.sin(a), 0,Math.sin(a),Math.cos(a)];
const rotY = a => [Math.cos(a),0,Math.sin(a), 0,1,0, -Math.sin(a),0,Math.cos(a)];
let M = mul(rotX(0.06), rotY(-0.35)), drag = false, lx = 0, ly = 0, vx = 0, vy = 0, idleAt = 0;
const mouse = { x: -1, y: -1, t: 0 };
function proj(x, y, z){
  const X = M[0]*x+M[1]*y+M[2]*z, Y = M[3]*x+M[4]*y+M[5]*z, Z = M[6]*x+M[7]*y+M[8]*z;
  const u = Math.min(W, H) / 3.3, f = 6 / (6 - Z);
  return [W/2 + X*u*f, H*0.47 - (Y - 0.15)*u*f, Z];
}
const look = [[0, 0], [0, 0]];
let blinkAt = 0, nextBlink = 2500;
function frame(now){
  if (!drag) { M = mul(rotY(vx), mul(rotX(vy), M)); vx *= 0.94; vy *= 0.94;
    if (now - idleAt > 2500) M = mul(rotY(Math.sin(now / 4000) * 0.0012), M); }
  ctx.clearRect(0, 0, W, H);
  ctx.globalCompositeOperation = "lighter";
  for (const [x, y, z, ph] of HALO) { const [sx, sy, sz] = proj(x, y, z); ctx.globalAlpha = 0.12 + 0.08 * Math.sin(now / 900 + ph * 30); ctx.fillStyle = "#f4d48a"; ctx.fillRect(sx, sy, 1.2, 1.2); }
  for (const [x, y, z, ph] of PTS) {
    const [sx, sy, sz] = proj(x, y, z);
    const depth = Math.max(0.12, Math.min(1, 0.55 + sz * 0.5));
    ctx.globalAlpha = depth * (0.5 + 0.25 * Math.sin(now / 700 + ph * 40)); ctx.fillStyle = sz > 0.2 ? "#eef3ff" : "#9fb4d6";
    ctx.fillRect(sx - 0.7, sy - 0.7, 1.4, 1.4);
  }
  ctx.globalCompositeOperation = "source-over"; ctx.globalAlpha = 1;
  // the eyes: only seen when he faces you
  if (now > nextBlink) { blinkAt = now; nextBlink = now + 2600 + Math.random() * 4500; }
  const b = now - blinkAt < 170 ? Math.sin((now - blinkAt) / 170 * Math.PI) : 0;
  EYES.forEach((e, i) => {
    const facing = M[6]*e[0]*0.4 + M[7]*0 + M[8]*1;                 // how much the eye points toward you
    if (facing < 0.15) return;
    const [sx, sy] = proj(e[0], e[1], e[2] + 0.02), [ex] = proj(e[0] + 0.13, e[1], e[2] + 0.02);
    const r = Math.abs(ex - sx) * 1.05, a = Math.min(1, (facing - 0.15) * 3);
    let tx = mouse.x, ty = mouse.y;
    if (mouse.x < 0 || now - mouse.t > 4000) { tx = sx + Math.sin(now / 2100 + i) * 120; ty = sy + Math.cos(now / 2900) * 50; }
    const dx = tx - sx, dy = ty - sy, d = Math.hypot(dx, dy) || 1, k = Math.min(1, d / (r * 8));
    look[i][0] += (dx / d * r * 0.42 * k - look[i][0]) * 0.18; look[i][1] += (dy / d * r * 0.28 * k - look[i][1]) * 0.18;
    const ix = sx + look[i][0], iy = sy + look[i][1], h = r * 0.6 * (1 - b * 0.95);
    ctx.save(); ctx.globalAlpha = a;
    const g = ctx.createRadialGradient(sx, sy, 0, sx, sy, r * 2.4); g.addColorStop(0, "rgba(244,185,66,.25)"); g.addColorStop(1, "rgba(244,185,66,0)");
    ctx.fillStyle = g; ctx.beginPath(); ctx.arc(sx, sy, r * 2.4, 0, 6.283); ctx.fill();
    ctx.beginPath(); ctx.moveTo(sx - r, sy); ctx.quadraticCurveTo(sx, sy - h * 1.5, sx + r, sy); ctx.quadraticCurveTo(sx, sy + h * 1.5, sx - r, sy); ctx.closePath();
    ctx.fillStyle = "#020304"; ctx.fill(); ctx.save(); ctx.clip();
    const ir = r * 0.5, ig = ctx.createRadialGradient(ix, iy, 0, ix, iy, ir);
    ig.addColorStop(0, "#fff3c4"); ig.addColorStop(0.35, "#f7c95a"); ig.addColorStop(0.8, "#b8701a"); ig.addColorStop(1, "#2a1503");
    ctx.fillStyle = ig; ctx.beginPath(); ctx.arc(ix, iy, ir, 0, 6.283); ctx.fill();
    ctx.fillStyle = "#000"; ctx.beginPath(); ctx.arc(ix, iy, ir * (0.42 + 0.06 * Math.sin(now / 900)), 0, 6.283); ctx.fill();
    ctx.fillStyle = "rgba(255,255,255,.85)"; ctx.beginPath(); ctx.arc(ix - ir * 0.3, iy - ir * 0.3, ir * 0.13, 0, 6.283); ctx.fill();
    ctx.restore();
    ctx.strokeStyle = "rgba(244,185,66,.85)"; ctx.lineWidth = Math.max(1, r * 0.07); ctx.shadowColor = "#f4b942"; ctx.shadowBlur = 10;
    ctx.beginPath(); ctx.moveTo(sx - r, sy); ctx.quadraticCurveTo(sx, sy - h * 1.5, sx + r, sy); ctx.quadraticCurveTo(sx, sy + h * 1.5, sx - r, sy); ctx.stroke();
    ctx.restore();
  });
  requestAnimationFrame(frame);
}
cv.addEventListener("mousedown", e => { drag = true; lx = e.clientX; ly = e.clientY; });
window.addEventListener("mouseup", () => { drag = false; idleAt = performance.now(); });
function track(x, y){ mouse.x = x; mouse.y = y; mouse.t = performance.now(); }
window.addEventListener("mousemove", e => {
  const r = cv.getBoundingClientRect(); track(e.clientX - r.left, e.clientY - r.top);
  if (drag) { const dx = e.clientX - lx, dy = e.clientY - ly; lx = e.clientX; ly = e.clientY;
    vx = dx * 0.008; vy = dy * 0.008; M = mul(rotY(vx), mul(rotX(vy), M)); idleAt = performance.now(); }
});
try { const fr = window.frameElement; window.parent.document.addEventListener("mousemove", e => { const f = fr.getBoundingClientRect(); track(e.clientX - f.left, e.clientY - f.top); }); } catch (e) {}
requestAnimationFrame(frame);
</script></body></html>"""


def head_html(height=520):
    return HEAD_HTML.replace("__HEIGHT__", str(height))
