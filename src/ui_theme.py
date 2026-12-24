"""All CSS and animations. Only decorative .co-* elements are animated."""
from __future__ import annotations

from html import escape

import streamlit as st

BASE_CSS = """
html, body, .stApp { font-family: -apple-system, "SF Pro Display", "Segoe UI", Inter, sans-serif; }
.block-container { padding-top: 2.4rem; padding-bottom: 3rem; }
.co-hero { position: relative; overflow: hidden; border-radius: 28px; padding: 34px 36px;
  background: linear-gradient(135deg, #FFF3E6, #F9EAF0); box-shadow: 0 12px 34px rgba(123,94,167,.10); }
.co-title { position: relative; font-size: 3.1rem; font-weight: 300; letter-spacing: -.02em;
  line-height: 1.15; background: linear-gradient(90deg, #FF7A66, #FFB88C, #B8A1E3, #FF7A66);
  background-size: 300% 100%; -webkit-background-clip: text; background-clip: text; color: transparent; }
.co-sub { position: relative; color: #8A7A72; margin-top: 4px; }
.co-badges { position: relative; display: flex; flex-wrap: wrap; gap: 8px; margin-top: 14px; }
.co-badge { padding: 5px 14px; border-radius: 99px; font-size: .84rem; font-weight: 600; }
.co-green { background: #D8F0E2; color: #2F6B47; } .co-orange { background: #FFE3C7; color: #8A4B12; }
.co-plum { background: #EFE8FA; color: #5E4386; }
.co-blob { position: absolute; width: 220px; height: 220px; border-radius: 50%; filter: blur(46px);
  opacity: .45; pointer-events: none; }
.co-marquee { overflow: hidden; white-space: nowrap; margin: 12px 0; padding: 9px 0;
  border-radius: 99px; background: #F3E9DD; }
.co-track { display: inline-block; } .co-track span { margin: 0 20px; color: #8A7A72; }
.co-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 12px; }
.co-card { position: relative; overflow: hidden; border-radius: 22px; padding: 16px 18px;
  background: rgba(255,255,255,.65); backdrop-filter: blur(12px); border: 1px solid #F0E4D6;
  box-shadow: 0 2px 6px rgba(59,47,47,.04), 0 10px 28px rgba(59,47,47,.07); }
.co-label { color: #8A7A72; font-size: .8rem; display: flex; align-items: center; gap: 6px; }
.co-value { font-size: 1.55rem; font-weight: 300; color: #3B2F2F; }
.co-note { color: #8A7A72; font-size: .78rem; }
.co-beam { position: relative; border-radius: 26px; padding: 2px; margin: 14px 0;
  background: linear-gradient(90deg, #FF7A66, #FFD166, #B8A1E3, #F4A6C0, #FF7A66); background-size: 300% 100%; }
.co-beam-in { border-radius: 24px; background: #FFFCF8; padding: 18px 22px; position: relative; }
.co-alert { border-radius: 16px; padding: 10px 16px; margin: 6px 0; border-left: 5px solid; }
.co-critique { background: #FFE3DE; border-color: #FF7A66; }
.co-attention { background: #FFF0C9; border-color: #E8A93B; }
.co-info { background: #EFE8FA; border-color: #B8A1E3; }
.co-day { display: grid; grid-template-columns: 110px 1fr; gap: 12px; padding: 10px 0;
  border-bottom: 1px solid #EADFD2; }
.co-tick { font-size: 2.6rem; font-weight: 300; color: #7B5EA7; }
.co-digit { display: inline-block; }
.co-spark { position: absolute; top: 14px; width: 9px; height: 9px; border-radius: 2px;
  opacity: 0; pointer-events: none; }
"""

ANIM_CSS = """
@keyframes co-fade { from { opacity: 0; transform: translateY(10px); filter: blur(6px); }
  to { opacity: 1; transform: none; filter: none; } }
@keyframes co-flow { from { background-position: 0% 0; } to { background-position: 300% 0; } }
@keyframes co-float { 50% { transform: translate(24px, 18px) scale(1.08); } }
@keyframes co-scroll { to { transform: translateX(-50%); } }
@keyframes co-sweep { to { transform: translateX(260%); } }
@keyframes co-roll { from { opacity: 0; transform: translateY(-.8em); }
  to { opacity: 1; transform: none; } }
.co-digit { animation: co-roll .55s cubic-bezier(.22,1,.36,1) both; }
@keyframes co-pop { 0% { opacity: 1; transform: none; } 100% { opacity: 0;
  transform: translateY(70px) rotate(220deg); } }
.co-fade { animation: co-fade .65s cubic-bezier(.22,1,.36,1) both; }
.co-title, .co-beam { animation: co-flow 9s linear infinite; }
.co-blob { animation: co-float 11s ease-in-out infinite; }
.co-track { animation: co-scroll 28s linear infinite; }
.co-card { transition: transform .25s, box-shadow .25s; }
.co-card:hover { transform: translateY(-3px); box-shadow: 0 16px 34px rgba(255,122,102,.18); }
.co-card::after { content: ""; position: absolute; top: 0; left: -60%; width: 40%; height: 100%;
  background: linear-gradient(100deg, transparent, rgba(255,255,255,.75), transparent); pointer-events: none; }
.co-card:hover::after { animation: co-sweep .9s ease-out; }
.co-spark { animation: co-pop 1.6s ease-out forwards; }
.st-key-run button { background: linear-gradient(110deg, #FF7A66 40%, #FFB88C 50%, #FF7A66 60%);
  background-size: 300% 100%; animation: co-flow 4s linear infinite; }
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


def icon(name: str) -> str:
    """Inline SVG icon."""
    return (f'<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="#FF7A66" '
            f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="{ICONS[name]}"/></svg>')


def inject(animations: bool) -> None:
    """Inject the style sheet once per run."""
    st.html(f"<style>{BASE_CSS}{ANIM_CSS if animations else ''}</style>")


def delay(index: int) -> str:
    """Staggered entrance delay."""
    return f"animation-delay:{index * 0.07:.2f}s"


def hero(subtitle: str, badges: list[tuple[str, str]], ports: list[str]) -> None:
    """Header with gradient title, badges and port marquee."""
    blobs = "".join(f'<div class="co-blob" style="background:{c};{pos}"></div>' for c, pos in (
        ("#FFB88C", "top:-80px;right:60px"), ("#B8A1E3", "bottom:-110px;right:300px"),
        ("#FFD166", "top:-90px;left:45%")))
    tags = "".join(f'<span class="co-badge co-{c}">{escape(t)}</span>' for t, c in badges)
    words = "".join(f"<span>{escape(p)}</span><span>&bull;</span>" for p in ports)
    st.html(f'<div class="co-hero co-fade">{blobs}<div class="co-title">CruiseOps Graph</div>'
            f'<div class="co-sub">{escape(subtitle)}</div><div class="co-badges">{tags}</div></div>'
            f'<div class="co-marquee"><div class="co-track">{words * 4}</div></div>')


def cards(items: list[tuple[str, str, str, str]]) -> None:
    """Glass cards: (icon, label, value, note)."""
    html = "".join(
        f'<div class="co-card co-fade" style="{delay(i)}"><div class="co-label">{icon(ic)}{escape(label)}</div>'
        f'<div class="co-value">{escape(value)}</div><div class="co-note">{escape(note)}</div></div>'
        for i, (ic, label, value, note) in enumerate(items))
    st.html(f'<div class="co-grid">{html}</div>')


def sparkles(token: int) -> str:
    """CSS confetti; the token makes the browser replay it."""
    colors = ["#FF7A66", "#FFD166", "#8FBF9F", "#B8A1E3", "#F4A6C0"]
    return "".join(
        f'<i class="co-spark" data-run="{token}" style="left:{4 + i * 4.6:.1f}%;'
        f'background:{colors[i % 5]};animation-delay:{(i % 7) * 0.08:.2f}s"></i>' for i in range(20))


def verdict(lines: list[str], extra: str = "") -> None:
    """Main result card with animated border."""
    body = "".join(f"<div>{escape(line)}</div>" for line in lines)
    st.html(f'<div class="co-beam"><div class="co-beam-in">{extra}'
            f'<div class="co-label">Verdict du commandant</div>{body}</div></div>')


def ticker(text: str, label: str) -> None:
    """Rolling-digit headline (pure CSS); the value stays real text."""
    digits = "".join(
        f'<span class="co-digit" style="animation-delay:{i * 0.06:.2f}s">{escape(c)}</span>'
        if c != " " else "<span>&nbsp;</span>" for i, c in enumerate(text))
    st.html(f'<div style="text-align:center"><div class="co-tick" aria-label="{escape(text)}">{digits}</div>'
            f'<div class="co-note">{escape(label)}</div></div>')


def alert(level: str, title: str, text: str) -> str:
    """One alert card."""
    return (f'<div class="co-alert co-{level} co-fade"><b>{escape(level.capitalize())} · '
            f'{escape(title)}</b> : {escape(text)}</div>')


def section(title: str, note: str = "") -> None:
    """Section heading that fades in (never wraps a chart)."""
    st.html(f'<div class="co-fade"><h3 style="font-weight:300;margin:8px 0 0">{escape(title)}</h3>'
            f'<div class="co-note">{escape(note)}</div></div>')
