"""Shared look for every Nyame page: a dark operations-console theme and a few small building blocks."""
import html

import streamlit as st

ACCENT = "#4c90f0"
PALETTE = ["#4c90f0", "#f4b942", "#2ec4b6", "#b48ead", "#f78c40", "#e76f51", "#90be6d", "#f15bb5", "#00bbf9",
           "#c9a227", "#7f8cff", "#3ddc97"]

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;600&display=swap');
:root { --nx-bg:#0b0f15; --nx-panel:#121821; --nx-panel2:#18202b; --nx-line:#263140; --nx-text:#e6edf3;
        --nx-muted:#8b98a9; --nx-accent:#4c90f0; --nx-good:#3ddc97; --nx-alert:#ff5a5f; }
html, body, .stApp, .stMarkdown p, .stMarkdown li, h1, h2, h3, h4, h5, label, input, textarea { font-family: Inter, -apple-system, Helvetica, sans-serif; }
[data-testid="stIconMaterial"], .material-symbols-rounded { font-family: "Material Symbols Rounded" !important; }
code, pre, .nx-mono { font-family: 'JetBrains Mono', monospace !important; }
.stApp { background: radial-gradient(1200px 600px at 70% -10%, #13203380 0%, transparent 60%), var(--nx-bg); }
[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 1.6rem; padding-bottom: 3rem; max-width: 1500px; }
[data-testid="stSidebar"] { background: var(--nx-panel); border-right: 1px solid var(--nx-line); }
[data-testid="stSidebar"] [data-testid="stSidebarNavLink"] { border-radius: 6px; }
[data-testid="stSidebar"] [data-testid="stSidebarNavLink"][aria-current="page"] { background: rgba(76,144,240,.16); }
h1, h2, h3, h4 { letter-spacing: -0.01em; font-weight: 600 !important; }

/* Metric tiles */
[data-testid="stMetric"] { background: var(--nx-panel); border: 1px solid var(--nx-line); border-radius: 10px;
    padding: 12px 14px 10px; position: relative; overflow: hidden; }
[data-testid="stMetric"]:before { content: ""; position: absolute; left: 0; top: 0; bottom: 0; width: 3px; background: var(--nx-accent); }
[data-testid="stMetricLabel"] p { color: var(--nx-muted) !important; font-size: 11px !important; letter-spacing: .08em;
    text-transform: uppercase; font-weight: 600 !important; }
[data-testid="stMetricValue"] { font-family: 'JetBrains Mono', monospace; font-size: 26px !important; }

/* Tabs */
.stTabs [data-baseweb="tab-list"] { gap: 2px; border-bottom: 1px solid var(--nx-line); }
.stTabs [data-baseweb="tab"] { padding: 8px 14px; border-radius: 6px 6px 0 0; color: var(--nx-muted); }
.stTabs [aria-selected="true"] { color: var(--nx-text) !important; background: var(--nx-panel); }
.stTabs [data-baseweb="tab-highlight"] { background-color: var(--nx-accent); }

/* Inputs, cards, tables */
[data-testid="stExpander"] details { border: 1px solid var(--nx-line); border-radius: 10px; background: var(--nx-panel); }
[data-testid="stDataFrame"] { border: 1px solid var(--nx-line); border-radius: 8px; overflow: hidden; }
[data-testid="stFileUploaderDropzone"] { background: var(--nx-panel2); border: 1px dashed #35506f; border-radius: 10px; }
.stButton > button, .stDownloadButton > button { border-radius: 6px; font-weight: 500; }
iframe { border-radius: 10px; }

/* Nyame building blocks */
.nx-head { display:flex; align-items:flex-end; justify-content:space-between; gap:16px; margin: 0 0 14px; }
.nx-eyebrow { color: var(--nx-accent); font: 600 11px 'JetBrains Mono', monospace; letter-spacing: .14em; text-transform: uppercase; }
.nx-title { font-size: 28px; font-weight: 700; margin: 2px 0 2px; color: var(--nx-text); }
.nx-sub { color: var(--nx-muted); font-size: 14px; max-width: 820px; }
.nx-brand { display:flex; align-items:center; gap:10px; padding: 4px 2px 10px; }
.nx-brand .mark { width: 30px; height: 30px; border-radius: 8px; display:grid; place-items:center;
    background: conic-gradient(from 200deg, #4c90f0, #2ec4b6, #b48ead, #4c90f0); box-shadow: 0 0 18px rgba(76,144,240,.45); }
.nx-brand .mark span { width: 12px; height: 12px; border-radius: 50%; background: #0b0f15; box-shadow: 0 0 0 3px #0b0f15aa; }
.nx-brand .name { font: 700 17px Inter, sans-serif; letter-spacing: .22em; color: var(--nx-text); }
.nx-brand .tag { color: var(--nx-muted); font-size: 11px; margin-top: -2px; }
.nx-card { background: var(--nx-panel); border: 1px solid var(--nx-line); border-radius: 10px; padding: 14px 16px; }
.nx-pill { display:inline-block; padding: 2px 8px; border-radius: 999px; font: 600 10px 'JetBrains Mono', monospace;
    letter-spacing: .06em; text-transform: uppercase; border: 1px solid; margin-right: 6px; }
.nx-flow { display:flex; align-items:stretch; gap:0; overflow-x:auto; padding: 6px 2px 10px; }
.nx-step { min-width: 170px; max-width: 230px; background: var(--nx-panel); border: 1px solid var(--nx-line);
    border-radius: 9px; padding: 9px 11px; font-size: 12px; position: relative; }
.nx-step .n { font: 600 10px 'JetBrains Mono', monospace; color: var(--nx-accent); letter-spacing: .1em; }
.nx-step .w { color: var(--nx-text); margin: 3px 0 4px; word-break: break-word; }
.nx-step .r { font: 11px 'JetBrains Mono', monospace; color: var(--nx-muted); }
.nx-step.src { border-color: #2ec4b6aa; } .nx-step.src .n { color: #2ec4b6; }
.nx-step.out { border-color: #3ddc97aa; box-shadow: 0 0 0 1px #3ddc9733; } .nx-step.out .n { color: #3ddc97; }
.nx-step.bad { border-color: var(--nx-alert); } .nx-step.bad .n { color: var(--nx-alert); }
.nx-arrow { align-self:center; color: #35506f; padding: 0 6px; font-size: 18px; }
.nx-explain { display:flex; gap:14px; align-items:flex-start; background: var(--nx-panel); border:1px solid var(--nx-line);
    border-left:3px solid var(--nx-accent); border-radius:8px; padding:14px 16px; margin: 0 0 12px; }
.nx-step-no { flex:none; width:30px; height:30px; border-radius:6px; display:grid; place-items:center; background:rgba(76,144,240,.15);
    color:#8fb6f5; font:700 14px 'JetBrains Mono', monospace; }
.nx-page-title { font-size:20px; font-weight:700; color: var(--nx-text); margin-bottom:3px; }
.nx-simple { color:#c5cbd3; font-size:14.5px; line-height:1.55; max-width:900px; }
.nx-section { color: var(--nx-muted); font:600 11px 'JetBrains Mono', monospace; letter-spacing:.14em; margin:18px 0 8px;
    border-top:1px solid var(--nx-line); padding-top:12px; }
.nx-card-h { font-weight:600; margin-bottom:6px; }
.nx-hint { color:#abb3bf; font-size:13px; padding-top:30px; }
.nx-side-h { color: var(--nx-muted); font:600 10px 'JetBrains Mono', monospace; letter-spacing:.14em; margin:10px 0 2px; }
.nx-ds { font: 12px 'JetBrains Mono', monospace; color:#c5cbd3; word-break: break-all; }
.nx-hero { padding: 0 0 14px; }
.nx-word { font: 700 34px Inter, sans-serif; letter-spacing: .32em; color:#f6f7f9; }
.nx-lede { color:#d3d8de; font-size:17px; line-height:1.5; margin-top:10px; max-width:520px; }
.nx-sub2 { color:#7d8796; font-size:12px; margin-top:8px; }
.nx-case { background: linear-gradient(90deg, rgba(76,144,240,.10), rgba(76,144,240,0) 70%); border:1px solid var(--nx-line);
    border-left:3px solid #f4b942; border-radius:8px; padding:12px 16px; margin: 4px 0 12px; }
.nx-case-k { color:#f4b942; font:600 10.5px 'JetBrains Mono', monospace; letter-spacing:.12em; }
.nx-case-t { font-size:20px; font-weight:700; color: var(--nx-text); margin:2px 0 4px; }
.nx-case-sum { color:#c5cbd3; font-size:14px; line-height:1.5; margin-bottom:6px; max-width:950px; }
.nx-case-why { color: var(--nx-muted); font-size:12px; margin-top:4px; }
.nx-case-ev { margin:2px 0 0; padding-left:18px; color:#c5cbd3; font-size:13px; }
.nx-case-ev li { margin:2px 0; }
.nx-src { font: 500 10.5px 'JetBrains Mono', monospace; color:#8fb6f5; background:rgba(45,114,210,.12);
    border:1px solid rgba(76,144,240,.3); border-radius:3px; padding:0 5px; margin-right:6px; }
.nx-status { display:inline-block; padding:2px 9px; border-radius:999px; font:600 11px 'JetBrains Mono', monospace; }
.nx-empty { border: 1px dashed #35506f; border-radius: 12px; padding: 28px; text-align:center; color: var(--nx-muted); }
.nx-empty b { color: var(--nx-text); font-size: 16px; }
</style>
"""


def apply_theme():
    st.markdown(CSS, unsafe_allow_html=True)


def header(eyebrow, title, subtitle=""):
    st.markdown(
        f"<div class='nx-head'><div><div class='nx-eyebrow'>{html.escape(eyebrow)}</div>"
        f"<div class='nx-title'>{html.escape(title)}</div>"
        f"<div class='nx-sub'>{html.escape(subtitle)}</div></div></div>", unsafe_allow_html=True)


def pill(text, color=ACCENT):
    return f"<span class='nx-pill' style='color:{color};border-color:{color}66;background:{color}14'>{html.escape(str(text))}</span>"


def flow(steps):
    """
    A pipeline drawn left to right. steps: [{"n": "SOURCE", "w": "what", "r": "rows", "cls": "src|out|bad|"}]
    """
    parts = []
    for i, s in enumerate(steps):
        if i:
            parts.append("<div class='nx-arrow'>➜</div>")
        parts.append(f"<div class='nx-step {s.get('cls', '')}'><div class='n'>{html.escape(s['n'])}</div>"
                     f"<div class='w'>{html.escape(s['w'])}</div><div class='r'>{html.escape(s.get('r', ''))}</div></div>")
    st.markdown("<div class='nx-flow'>" + "".join(parts) + "</div>", unsafe_allow_html=True)


def empty(title, body):
    st.markdown(f"<div class='nx-empty'><b>{html.escape(title)}</b><br><br>{html.escape(body)}</div>",
                unsafe_allow_html=True)
