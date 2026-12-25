"""AdminLTE-style dark theme: info boxes, cards, progress bars, sidebar navigation."""
from __future__ import annotations

from contextlib import contextmanager
from html import escape
from urllib.parse import quote

import streamlit as st

BASE_CSS = """
@import url('https://fonts.googleapis.com/css2?family=Source+Sans+3:wght@300;400;600;700&display=swap');
html, body, .stApp { font-family: "Source Sans 3", "Segoe UI", system-ui, sans-serif; }
/* keep Streamlit icon fonts intact */
[data-testid="stIconMaterial"], span[class*="material"] { font-family: "Material Symbols Rounded", "Material Symbols Outlined" !important; }
.stApp { background: #2b3035; color: #dee2e6; }
.block-container { padding-top: 1.2rem; padding-bottom: 3rem; max-width: 100%; }
header[data-testid="stHeader"] { background: transparent; }
section[data-testid="stSidebar"] { background: #212529; border-right: 1px solid #373b3e; }
section[data-testid="stSidebar"] h2, section[data-testid="stSidebar"] h3 {
  font-size: .78rem; letter-spacing: .08em; text-transform: uppercase; color: #8f98a1; margin-top: 8px; }
/* brand */
.co-brand { display: flex; align-items: center; gap: 12px; padding: 6px 4px 14px; border-bottom: 1px solid #373b3e;
  margin-bottom: 10px; }
.co-logo { width: 38px; height: 38px; border-radius: 50%; background: #f8f9fa; color: #212529; display: grid;
  place-items: center; font-weight: 700; }
.co-brand b { font-size: 1.2rem; font-weight: 600; color: #f8f9fa; } .co-brand span { font-weight: 300; color: #adb5bd; }
.co-menu { font-size: .72rem; letter-spacing: .1em; color: #8f98a1; margin: 12px 4px 4px; text-transform: uppercase; }
/* sidebar navigation (the radio looks like AdminLTE nav links) */
.st-key-page div[role="radiogroup"] { gap: 2px; }
.st-key-page label { width: 100%; padding: 9px 12px; border-radius: 6px; cursor: pointer; margin: 0; }
.st-key-page label > div:first-child { display: none; }
.st-key-page label:hover { background: rgba(255,255,255,.07); }
.st-key-page label:has(input:checked) { background: rgba(255,255,255,.14); }
.st-key-page label p { font-size: 1rem; color: #ced4da; }
.st-key-page label:has(input:checked) p { color: #fff; font-weight: 600; }
/* page title bar */
.co-bar { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 10px;
  margin: 2px 0 14px; }
.co-bar h1 { font-size: 1.9rem; font-weight: 400; margin: 0; color: #f8f9fa; padding: 0; }
.co-crumb { color: #adb5bd; font-size: .95rem; } .co-crumb a { color: #6ea8fe; text-decoration: none; }
.co-badges { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 14px; }
.co-badge { padding: 4px 12px; border-radius: 4px; font-size: .8rem; font-weight: 600; color: #fff; }
.co-green { background: #198754; } .co-orange { background: #fd7e14; } .co-plum { background: #6f42c1; }
/* info boxes */
.co-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 12px; margin-bottom: 14px; }
.co-ibox { display: flex; gap: 12px; align-items: center; padding: 10px 12px; border-radius: 6px; background: #212529;
  border: 1px solid #373b3e; box-shadow: 0 1px 3px rgba(0,0,0,.25); }
.co-ico { width: 48px; height: 48px; border-radius: 6px; display: grid; place-items: center; flex: none; color: #fff; }
.co-blue { background: #0d6efd; } .co-greenb { background: #198754; } .co-red { background: #dc3545; }
.co-yellow { background: #ffc107; color: #212529; } .co-teal { background: #0dcaf0; color: #212529; }
.co-purple { background: #6f42c1; }
.co-label { color: #ced4da; font-size: .92rem; white-space: nowrap; } .co-value { font-size: 1.25rem; font-weight: 700; color: #fff; white-space: nowrap; }
.co-note { color: #8f98a1; font-size: .8rem; }
/* cards */
div[data-testid="stVerticalBlockBorderWrapper"]:has(> div > div > div > .co-card-head),
.co-cardbox { background: #212529; border: 1px solid #373b3e !important; border-radius: 6px; padding: 0;
  box-shadow: 0 1px 3px rgba(0,0,0,.25); }
.co-card-head { padding: 12px 18px; border-bottom: 1px solid #373b3e; display: flex; justify-content: space-between;
  font-size: 1.1rem; color: #f8f9fa; margin: -8px -8px 8px; }
.co-card-head i { color: #6c757d; font-style: normal; letter-spacing: 6px; }
.co-card-head.warn { background: #ffc107; color: #212529; font-weight: 600; border-radius: 5px 5px 0 0; }
/* progress rows */
.co-pb { margin: 12px 0; } .co-pb-top { display: flex; justify-content: space-between; color: #dee2e6; }
.co-pb-top b { color: #fff; } .co-pb-bar { height: 8px; background: #3d4247; border-radius: 2px; margin-top: 4px; overflow: hidden; }
.co-pb-fill { height: 100%; border-radius: 2px; }
/* bottom stats */
.co-stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); border-top: 1px solid #373b3e;
  margin-top: 8px; }
.co-stat { text-align: center; padding: 14px 6px; border-right: 1px solid #373b3e; }
.co-stat:last-child { border-right: 0; }
.co-delta { font-size: .95rem; } .co-up { color: #75b798; } .co-down { color: #ea868f; } .co-flat { color: #6edff6; }
.co-stat b { display: block; font-size: 1.4rem; color: #fff; } .co-stat span.t { color: #ced4da; font-size: .85rem; text-transform: uppercase; }
/* verdict, alerts */
.co-verdict div { margin: 8px 0; color: #dee2e6; }
.co-alert { border-radius: 4px; padding: 10px 16px; margin: 6px 0; border-left: 5px solid; color: #f1f3f5; }
.co-critique { background: rgba(220,53,69,.18); border-color: #dc3545; }
.co-attention { background: rgba(255,193,7,.15); border-color: #ffc107; }
.co-info { background: rgba(13,202,240,.12); border-color: #0dcaf0; }
.co-day { display: grid; grid-template-columns: 110px 1fr; gap: 12px; padding: 10px 0; border-bottom: 1px solid #373b3e; }
.co-tick { font-size: 2.4rem; font-weight: 300; color: #6ea8fe; text-align: center; }
.co-digit { display: inline-block; }
.co-marquee, .co-hero, .co-beam, .co-spark { display: none; }
iframe { border: 0; }
"""

ANIM_CSS = """
@keyframes co-fade { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: none; } }
@keyframes co-roll { from { opacity: 0; transform: translateY(-.8em); } to { opacity: 1; transform: none; } }
@keyframes co-grow { from { width: 0; } }
.co-fade { animation: co-fade .6s cubic-bezier(.22,1,.36,1) both; }
.co-digit { animation: co-roll .55s cubic-bezier(.22,1,.36,1) both; }
.co-pb-fill { animation: co-grow 1.2s cubic-bezier(.22,1,.36,1) both; }
.co-ibox { transition: transform .2s, box-shadow .2s; }
.co-ibox:hover { transform: translateY(-3px); box-shadow: 0 10px 22px rgba(0,0,0,.4); }
@media (prefers-reduced-motion: reduce) { * { animation: none !important; transition: none !important; } }
"""

ICONS = {
    "fuel": "M5 3h9v18H5zM14 9h3v8a2 2 0 004 0V8l-3-3",
    "cost": "M12 2v20M17 6H9.5a3 3 0 000 6h5a3 3 0 010 6H6",
    "co2": "M7 18h10a4 4 0 000-8 6 6 0 00-11.500 1.500A3.500 3.500 0 007 18z",
    "time": "M12 3a9 9 0 100 18 9 9 0 000-18zM12 7v5l3 3",
    "comfort": "M12 20s-8-4.500-8-11a4.500 4.500 0 018-3 4.500 4.500 0 018 3c0 6.500-8 11-8 11z",
    "alert": "M12 3l10 18H2zM12 10v5M12 18v.5",
}
BOX_COLORS = {"fuel": "blue", "cost": "greenb", "co2": "purple", "time": "yellow",
              "comfort": "teal", "alert": "red"}


PLOTLY_BTN_CSS = """
.js-plotly-plot .updatemenu-item-rect{fill:#0d6efd !important;stroke:#0d6efd !important;rx:5px;ry:5px;}
.js-plotly-plot .updatemenu-button:hover .updatemenu-item-rect{fill:#0a58ca !important;}
.js-plotly-plot .updatemenu-button:active .updatemenu-item-rect{fill:#084298 !important;}
.js-plotly-plot .updatemenu-item-text{fill:#ffffff !important;font-weight:600;}
"""


def icon_css() -> str:
    """CSS masks: st.html strips inline SVG, so icons are drawn as masked boxes."""
    rules = []
    for name, path in ICONS.items():
        svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="black" '
               f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="{path}"/></svg>')
        rules.append(f'.ic-{name}::before {{ -webkit-mask-image: url("data:image/svg+xml,{quote(svg)}"); '
                     f'mask-image: url("data:image/svg+xml,{quote(svg)}"); }}')
    return ("\n.co-ico::before { content: ''; width: 28px; height: 28px; background: currentColor; "
            "-webkit-mask-repeat: no-repeat; mask-repeat: no-repeat; -webkit-mask-size: contain; "
            "mask-size: contain; -webkit-mask-position: center; mask-position: center; }\n" + "\n".join(rules))


def icon(name: str) -> str:
    """Kept for callers that want an icon element."""
    return f'<span class="co-ico-i ic-{name}"></span>'


def inject(animations: bool) -> None:
    """Inject the style sheet once per run."""
    st.html(f"<style>{BASE_CSS}{PLOTLY_BTN_CSS}{icon_css()}{ANIM_CSS if animations else ''}</style>")


def delay(index: int) -> str:
    """Staggered entrance delay."""
    return f"animation-delay:{index * 0.07:.2f}s"


def brand() -> None:
    """Sidebar brand block."""
    st.html('<div class="co-brand"><div class="co-logo">C</div><div><b>CruiseOps</b> '
            '<span>Graph</span></div></div><div class="co-menu">Navigation</div>')


def title_bar(title: str, crumb: str) -> None:
    """Page title with a Home / page breadcrumb."""
    st.html(f'<div class="co-bar co-fade"><h1>{escape(title)}</h1><div class="co-crumb">'
            f'<a>Accueil</a> / {escape(crumb)}</div></div>')


def badges(items: list[tuple[str, str]]) -> None:
    """Status badges (data source, data quality)."""
    st.html('<div class="co-badges">' + "".join(
        f'<span class="co-badge co-{c}">{escape(t)}</span>' for t, c in items) + "</div>")


def cards(items: list[tuple[str, str, str, str]]) -> None:
    """AdminLTE info boxes: (icon, label, value, note)."""
    html = "".join(
        f'<div class="co-ibox co-fade" style="{delay(i)}"><div class="co-ico co-{BOX_COLORS[ic]} ic-{ic}"></div>'
        f'<div><div class="co-label">{escape(label)}</div><div class="co-value">{escape(value)}</div>'
        f'<div class="co-note">{escape(note)}</div></div></div>'
        for i, (ic, label, value, note) in enumerate(items))
    st.html(f'<div class="co-grid">{html}</div>')


@contextmanager
def card(title: str, warn: bool = False):
    """Bordered card with an AdminLTE header."""
    with st.container(border=True):
        st.html(f'<div class="co-card-head{" warn" if warn else ""}"><span>{escape(title)}</span>'
                f'<i>&minus; &times;</i></div>')
        yield


def progress(rows: list[tuple[str, str, float, str]]) -> None:
    """Rows of (label, value text, percent 0-100, colour)."""
    html = "".join(
        f'<div class="co-pb"><div class="co-pb-top"><span>{escape(label)}</span><b>{escape(text)}</b></div>'
        f'<div class="co-pb-bar"><div class="co-pb-fill" style="width:{max(0, min(100, pct)):.0f}%;'
        f'background:{color};{delay(i)}"></div></div></div>' for i, (label, text, pct, color) in enumerate(rows))
    st.html(html)


def stats(items: list[tuple[str, str, str, str]]) -> None:
    """Bottom stat row: (delta text, direction up/down/flat, big value, caption)."""
    marks = {"up": "&#9650;", "down": "&#9660;", "flat": "&#9664;"}
    html = "".join(
        f'<div class="co-stat"><div class="co-delta co-{d}">{marks[d]} {escape(delta)}</div>'
        f'<b>{escape(value)}</b><span class="t">{escape(cap)}</span></div>' for delta, d, value, cap in items)
    st.html(f'<div class="co-stats">{html}</div>')


def sparkles(token: int) -> str:
    """Kept for compatibility: no confetti in this theme."""
    return ""


def verdict(lines: list[str], extra: str = "") -> None:
    """Main recommendation text."""
    body = "".join(f"<div>{escape(line)}</div>" for line in lines)
    st.html(f'<div class="co-verdict">{body}</div>')


def ticker(text: str, label: str) -> None:
    """Rolling-digit headline (pure CSS); the value stays real text."""
    digits = "".join(
        f'<span class="co-digit" style="animation-delay:{i * 0.06:.2f}s">{escape(c)}</span>'
        if c != " " else "<span>&nbsp;</span>" for i, c in enumerate(text))
    st.html(f'<div><div class="co-tick" aria-label="{escape(text)}">{digits}</div>'
            f'<div class="co-note" style="text-align:center">{escape(label)}</div></div>')


def alert(level: str, title: str, text: str) -> str:
    """One alert card."""
    return (f'<div class="co-alert co-{level} co-fade"><b>{escape(level.capitalize())} · '
            f'{escape(title)}</b> : {escape(text)}</div>')


def section(title: str, note: str = "") -> None:
    """Section heading."""
    st.html(f'<div class="co-fade"><h3 style="font-weight:400;margin:8px 0 0;color:#f8f9fa">{escape(title)}</h3>'
            f'<div class="co-note">{escape(note)}</div></div>')


def intro_mode() -> None:
    """Welcome screen: no sidebar, no padding, big glowing button over the waves."""
    st.html("""<style>
section[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"], header[data-testid="stHeader"] { display: none; }
.block-container { padding: 0 !important; }
[data-testid="stIFrame"], iframe { height: calc(100vh - 66px) !important; min-height: 460px; }
[data-testid="stMain"], .stMain { overflow-y: hidden; }
.stApp { background: #0f3257 !important; }
.st-key-enter button p { font-size: 1.2rem; }
.st-key-enter { margin-top: -118px; position: relative; z-index: 10; }
.st-key-enter button { height: 58px; border-radius: 99px; font-size: 1.15rem; font-weight: 600; border: 0;
  background: linear-gradient(110deg, #0a3d8f, #0f5f86); color: #e9f1ff; box-shadow: 0 0 0 0 rgba(15,95,134,.55); animation: co-pulse 2.2s infinite; }
@keyframes co-pulse { 70% { box-shadow: 0 0 0 18px rgba(15,95,134,0); } 100% { box-shadow: 0 0 0 0 rgba(15,95,134,0); } }
.st-key-enter button:hover { background: linear-gradient(110deg, #0d4cb0, #14799f); color: #fff; }
.st-key-gh, .st-key-li { margin-top: -62px; position: relative; z-index: 10; }
.st-key-gh { animation: co-bob 4.6s ease-in-out infinite; }
.st-key-li { animation: co-bob 5.4s ease-in-out -1.7s infinite; }
@keyframes co-bob { 0%,100% { transform: translateY(0) rotate(-1.6deg); } 50% { transform: translateY(-9px) rotate(1.6deg); } }
.st-key-gh a, .st-key-li a { position: relative; display: flex; justify-content: center; align-items: center; gap: 10px;
  height: 48px; border-radius: 99px; text-decoration: none; color: #e9f1ff !important; font-weight: 600; letter-spacing: .02em;
  border: 2px solid transparent; transition: transform .25s, box-shadow .25s;
  background: linear-gradient(#0f3257, #0f3257) padding-box, linear-gradient(110deg, #1b4f84 30%, #6ea8fe 45%, #20c997 55%, #1b4f84 70%) border-box;
  background-size: 100% 100%, 260% 100%; animation: co-spin 3.2s linear infinite; box-shadow: 0 6px 18px rgba(0,0,0,.35); }
@keyframes co-spin { from { background-position: 0 0, 130% 0; } to { background-position: 0 0, -130% 0; } }
.st-key-gh a > *, .st-key-li a > * { flex: 0 0 auto !important; width: auto !important; margin: 0 !important; }
.st-key-gh a::before, .st-key-li a::before { content: ""; width: 20px; height: 20px; background-size: contain; background-repeat: no-repeat; }
.st-key-gh a::before { background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16'%3E%3Cpath fill='white' d='M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0016 8c0-4.42-3.58-8-8-8z'/%3E%3C/svg%3E"); }
.st-key-li a::before { background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16'%3E%3Cpath fill='white' fill-rule='evenodd' d='M2 0h12a2 2 0 012 2v12a2 2 0 01-2 2H2a2 2 0 01-2-2V2a2 2 0 012-2zm1.2 6.2v6.6h2.1V6.2H3.2zM4.25 3a1.2 1.2 0 100 2.4 1.2 1.2 0 000-2.4zM6.9 6.2v6.6H9V9.3c0-1 .5-1.6 1.3-1.6s1.2.6 1.2 1.6v3.5h2.1V8.9c0-1.9-1-2.9-2.5-2.9-.9 0-1.6.4-2.1 1.1V6.2H6.9z'/%3E%3C/svg%3E"); }
.st-key-gh a::after, .st-key-li a::after { content: ""; position: absolute; left: 12%; right: 12%; bottom: -14px; height: 10px; border-radius: 50%;
  border: 2px solid rgba(158,197,254,.55); opacity: 0; transform: scale(.5); animation: co-ripple 3.2s ease-out infinite; pointer-events: none; }
.st-key-li a::after { animation-delay: -1.1s; }
@keyframes co-ripple { 0% { opacity: .8; transform: scale(.5); } 100% { opacity: 0; transform: scale(1.5); } }
.st-key-gh a:hover, .st-key-li a:hover { transform: translateY(-4px) scale(1.06); box-shadow: 0 0 26px rgba(110,168,254,.55); color: #fff !important; }
.st-key-gh a:active, .st-key-li a:active { transform: scale(.94); }
@media (prefers-reduced-motion: reduce) { .st-key-gh, .st-key-li, .st-key-gh a, .st-key-li a, .st-key-gh a::after, .st-key-li a::after { animation: none !important; } }
</style>""")
