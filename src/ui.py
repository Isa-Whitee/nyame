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
        --nx-muted:#97a3b3; --nx-accent:#4c90f0; --nx-good:#3ddc97; --nx-alert:#ff5a5f; --nx-gold:#f4b942; }
html, body, .stApp, .stMarkdown p, .stMarkdown li, h1, h2, h3, h4, h5, label, input, textarea { font-family: Inter, -apple-system, Helvetica, sans-serif; }
[data-testid="stIconMaterial"], .material-symbols-rounded { font-family: "Material Symbols Rounded" !important; }
code, pre, .nx-mono { font-family: 'JetBrains Mono', monospace !important; }
.stApp { background: var(--nx-bg); }
::selection { background: rgba(76,144,240,.35); color: #fff; }
:focus-visible { outline: 2px solid var(--nx-accent) !important; outline-offset: 2px; }
[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 1.6rem; padding-bottom: 3rem; max-width: 1500px; }
[data-testid="stSidebar"] { background: var(--nx-panel); border-right: 1px solid var(--nx-line); }
[data-testid="stSidebar"] [data-testid="stSidebarNavLink"] { border-radius: 6px; }
[data-testid="stSidebar"] [data-testid="stSidebarNavLink"][aria-current="page"] { background: rgba(76,144,240,.16); }
h1, h2, h3, h4 { letter-spacing: -0.01em; font-weight: 600 !important; }

/* Metric tiles: plain panels, the number carries the weight */
[data-testid="stMetric"] { background: var(--nx-panel); border: 1px solid var(--nx-line); border-radius: 8px; padding: 12px 14px 10px; }
[data-testid="stMetricLabel"] p { color: var(--nx-muted) !important; font-size: 13px !important; font-weight: 500 !important; }
[data-testid="stMetricValue"] { font-size: 26px !important; font-weight: 600; font-variant-numeric: tabular-nums; }

/* Tabs */
.stTabs [data-baseweb="tab-list"] { gap: 2px; border-bottom: 1px solid var(--nx-line); }
.stTabs [data-baseweb="tab"] { padding: 8px 14px; border-radius: 6px 6px 0 0; color: var(--nx-muted); }
.stTabs [aria-selected="true"] { color: var(--nx-text) !important; background: var(--nx-panel); }
.stTabs [data-baseweb="tab-highlight"] { background-color: var(--nx-accent); }

/* Inputs, cards, tables */
[data-testid="stExpander"] details { border: 1px solid var(--nx-line); border-radius: 8px; background: var(--nx-panel); }
[data-testid="stDataFrame"] { border: 1px solid var(--nx-line); border-radius: 8px; overflow: hidden; }
[data-testid="stFileUploaderDropzone"] { background: var(--nx-panel2); border: 1px dashed #35506f; border-radius: 8px; }
.stButton > button, .stDownloadButton > button { border-radius: 6px; font-weight: 500; }
iframe { border-radius: 8px; }

/* Nyame building blocks */
.nx-pill { display:inline-block; padding: 1px 8px; border-radius: 999px; font: 500 11px Inter, sans-serif;
    border: 1px solid; margin-right: 6px; white-space: nowrap; }
.nx-flow { display:flex; align-items:stretch; gap:0; overflow-x:auto; padding: 6px 2px 10px; }
.nx-step { min-width: 170px; max-width: 230px; background: var(--nx-panel); border: 1px solid var(--nx-line);
    border-radius: 8px; padding: 9px 11px; font-size: 12px; }
.nx-step .n { font: 600 12px Inter, sans-serif; color: var(--nx-muted); }
.nx-step .w { color: var(--nx-text); margin: 3px 0 4px; word-break: break-word; }
.nx-step .r { font-size: 12px; color: var(--nx-muted); font-variant-numeric: tabular-nums; }
.nx-step.src { border-color: #2ec4b680; } .nx-step.src .n { color: #2ec4b6; }
.nx-step.out { border-color: #3ddc9780; } .nx-step.out .n { color: #3ddc97; }
.nx-step.bad { border-color: var(--nx-alert); } .nx-step.bad .n { color: var(--nx-alert); }
.nx-arrow { align-self:center; color: #4a6585; padding: 0 6px; display:flex; }
.nx-intro { margin: 0 0 14px; }
.nx-page-title { font-size:24px; font-weight:700; color: var(--nx-text); letter-spacing:-0.015em; margin-bottom:6px; }
.nx-simple { color:#c5cbd3; font-size:15px; line-height:1.55; max-width:72ch; }
.nx-section { color: var(--nx-text); font-size:17px; font-weight:600; margin:28px 0 10px;
    border-top:1px solid var(--nx-line); padding-top:18px; }
.nx-card-h { font-weight:600; margin-bottom:6px; }
.nx-hint { color:#abb3bf; font-size:13px; padding-top:30px; }
.nx-side-h { color: var(--nx-muted); font-size:13px; font-weight:600; margin:12px 0 4px; }
.nx-ds { font-size: 13px; color:#c5cbd3; word-break: break-word; }
.nx-hero { padding: 0 0 18px; }
.nx-word { font: 700 34px Inter, sans-serif; letter-spacing: .32em; color:#f6f7f9; }
.nx-lede { color:#d3d8de; font-size:17px; line-height:1.5; margin-top:10px; max-width:520px; }
.nx-sub2 { color:#8b95a3; font-size:13px; margin-top:8px; }
.nx-case { background: rgba(244,185,66,.06); border:1px solid rgba(244,185,66,.35); border-radius:8px; padding:14px 16px; margin: 4px 0 12px; }
.nx-case-t { font-size:20px; font-weight:700; color: var(--nx-text); margin:0 0 4px; }
.nx-case-k { color:#e8c374; font-size:13px; font-weight:500; }
.nx-case-sum { color:#c5cbd3; font-size:14px; line-height:1.5; margin-top:8px; max-width:80ch; }
.nx-case-why { color: var(--nx-muted); font-size:12px; margin-top:4px; }
.nx-case-ev { margin:2px 0 0; padding-left:18px; color:#c5cbd3; font-size:13px; }
.nx-case-ev li { margin:2px 0; }
.nx-src { font: 500 11px 'JetBrains Mono', monospace; color:#8fb6f5; background:rgba(45,114,210,.12);
    border:1px solid rgba(76,144,240,.3); border-radius:4px; padding:0 5px; margin-right:6px; }
.nx-status { display:inline-block; padding:1px 9px; border-radius:999px; font-size:12px; font-weight:600; }
.nx-empty { border: 1px dashed #35506f; border-radius: 8px; padding: 28px; text-align:center; color: var(--nx-muted); }
.nx-empty b { color: var(--nx-text); font-size: 16px; }
.nx-home-step { margin: 0 0 4px; }
</style>
"""


def apply_theme():
    st.markdown(CSS, unsafe_allow_html=True)


def pill(text, color=ACCENT):
    return f"<span class='nx-pill' style='color:{color};border-color:{color}66;background:{color}14'>{html.escape(str(text))}</span>"


def flow(steps):
    """
    A pipeline drawn left to right. steps: [{"n": "SOURCE", "w": "what", "r": "rows", "cls": "src|out|bad|"}]
    """
    parts = []
    for i, s in enumerate(steps):
        if i:
            parts.append("<div class='nx-arrow'><svg width='16' height='16' viewBox='0 0 24 24' fill='none' stroke='currentColor' "
                         "stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><path d='M5 12h14M13 6l6 6-6 6'/></svg></div>")
        parts.append(f"<div class='nx-step {s.get('cls', '')}'><div class='n'>{html.escape(s['n'])}</div>"
                     f"<div class='w'>{html.escape(s['w'])}</div><div class='r'>{html.escape(s.get('r', ''))}</div></div>")
    st.markdown("<div class='nx-flow'>" + "".join(parts) + "</div>", unsafe_allow_html=True)


def empty(title, body):
    st.markdown(f"<div class='nx-empty'><b>{html.escape(title)}</b><br><br>{html.escape(body)}</div>",
                unsafe_allow_html=True)
