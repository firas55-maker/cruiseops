"""Animated welcome screen: a cruise ship bobbing on parallax waves, then 'Entrer dans la plateforme'."""
from __future__ import annotations

import streamlit as st

HEIGHT = 640


def _windows() -> str:
    """Rows of cabin windows and portholes."""
    out = []
    for x in range(78, 450, 17):
        out.append(f'<rect x="{x}" y="120" width="9" height="9" rx="2" fill="#9ec5fe"/>')
        out.append(f'<rect x="{x}" y="134" width="9" height="9" rx="2" fill="#9ec5fe"/>')
    for x in range(108, 400, 18):
        out.append(f'<rect x="{x}" y="86" width="10" height="9" rx="2" fill="#6ea8fe"/>')
        out.append(f'<rect x="{x}" y="99" width="10" height="9" rx="2" fill="#6ea8fe"/>')
    for x in range(146, 340, 16):
        out.append(f'<rect x="{x}" y="58" width="9" height="8" rx="2" fill="#9ec5fe"/>')
    for x in range(60, 470, 24):
        out.append(f'<circle cx="{x}" cy="175" r="4" fill="#cfe2ff"/>')
    return "".join(out)


def _wave(width_periods: int, amp: int, color: str, opacity: float) -> str:
    path = "M0 60 " + "q100 -%d 200 0 t200 0 " % amp * width_periods
    path += f"L{400 * width_periods} 200 L0 200 Z"
    return (f'<svg viewBox="0 0 {400 * width_periods} 200" preserveAspectRatio="none">'
            f'<path d="{path}" fill="{color}" fill-opacity="{opacity}"/></svg>')


def scene(title: str, subtitle: str, detail: str) -> str:
    """Self-contained HTML page (CSS animations only)."""
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
*{{box-sizing:border-box;margin:0}} html,body{{height:100%;overflow:hidden;background:#0b1d33;
font-family:"Source Sans 3","Segoe UI",system-ui,sans-serif}}
.sky{{position:absolute;inset:0;background:linear-gradient(180deg,#0b1d33 0%,#15406b 48%,#3d7db5 72%,#f2b36b 100%)}}
.sun{{position:absolute;left:50%;top:58%;width:230px;height:230px;margin-left:-115px;border-radius:50%;
background:radial-gradient(circle,#ffd98a 0%,rgba(255,193,7,.55) 35%,transparent 70%);animation:glow 6s ease-in-out infinite}}
.star{{position:absolute;width:3px;height:3px;border-radius:50%;background:#fff;animation:tw 3s ease-in-out infinite}}
.cloud{{position:absolute;height:34px;border-radius:40px;background:rgba(255,255,255,.18);filter:blur(1px);
animation:drift linear infinite}}
.cloud::before,.cloud::after{{content:"";position:absolute;background:inherit;border-radius:50%}}
.cloud::before{{width:46%;height:150%;left:14%;top:-60%}} .cloud::after{{width:34%;height:120%;right:12%;top:-40%}}
.text{{position:absolute;top:44px;width:100%;text-align:center;color:#fff;padding:0 20px;animation:up 1.2s .2s both}}
.text h1{{font-size:clamp(2.4rem,6vw,4.4rem);font-weight:300;letter-spacing:-.02em}}
.text h1 b{{font-weight:700}} .text p{{color:#cfe2ff;font-size:clamp(1rem,2vw,1.3rem);margin-top:6px}}
.text small{{display:block;margin-top:10px;color:#ffd98a;letter-spacing:.14em;text-transform:uppercase;font-size:.8rem}}
.ship{{position:absolute;left:50%;bottom:150px;width:min(560px,82vw,100vh);margin-left:calc(min(560px,82vw,100vh) / -2);
animation:sail 9s ease-in-out infinite,up 1.4s .5s both;transform-origin:50% 90%}}
.ship svg{{width:100%;height:auto;display:block}} .smoke{{animation:smoke 4s ease-out infinite}}
.sea{{position:absolute;left:0;width:100%;overflow:hidden}} .sea svg{{width:200%;height:100%;display:block}}
.s1{{bottom:92px;height:120px}} .s1 svg{{animation:slide 14s linear infinite}}
.s2{{bottom:46px;height:140px}} .s2 svg{{animation:slide 9s linear infinite reverse}}
.s3{{bottom:0;height:130px}} .s3 svg{{animation:slide 6s linear infinite}}
@keyframes slide{{to{{transform:translateX(-50%)}}}}
@keyframes sail{{0%,100%{{transform:translate(-14px,0) rotate(-1.4deg)}}50%{{transform:translate(14px,-12px) rotate(1.4deg)}}}}
@keyframes drift{{from{{transform:translateX(-30vw)}}to{{transform:translateX(130vw)}}}}
@keyframes tw{{50%{{opacity:.15}}}} @keyframes glow{{50%{{transform:scale(1.12);opacity:.8}}}}
@keyframes up{{from{{opacity:0;transform:translateY(24px)}}to{{opacity:1}}}}
@keyframes smoke{{0%{{opacity:.7;transform:translate(0,0) scale(.6)}}100%{{opacity:0;transform:translate(26px,-46px) scale(1.5)}}}}

.plane{{position:absolute;left:0;top:33%;width:min(640px,78vw);z-index:4;cursor:pointer;will-change:transform}}
.plane svg{{width:100%;display:block;overflow:visible;filter:drop-shadow(0 10px 12px rgba(0,0,0,.3))}}
.plane .banner{{transform-origin:100% 50%;animation:flap 2.6s ease-in-out infinite}}
.plane .prop{{transform-origin:688px 77px;animation:spin .12s linear infinite}}
@keyframes flap{{0%,100%{{transform:skewY(-1.6deg) scaleY(1)}}50%{{transform:skewY(1.6deg) scaleY(.96)}}}}
@keyframes spin{{to{{transform:rotate(360deg)}}}}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}
</style></head><body><div class="sky"></div><div class="sun"></div>
{"".join(f'<i class="star" style="left:{(i*53)%100}%;top:{(i*37)%42}%;animation-delay:{(i%7)*.4}s"></i>' for i in range(46))}
<div class="cloud" style="top:30%;width:190px;animation-duration:60s"></div>
<div class="cloud" style="top:42%;width:130px;animation-duration:85s;animation-delay:-30s"></div>
<div class="cloud" style="top:24%;width:240px;animation-duration:110s;animation-delay:-70s"></div>
<div class="text"><h1><b>{title}</b></h1><p>{subtitle}</p><small>{detail}</small></div>
<div class="ship"><svg viewBox="0 0 520 215">
<g class="smoke"><circle cx="238" cy="8" r="9" fill="#fff" opacity=".6"/></g>
<rect x="216" y="14" width="44" height="40" rx="5" fill="#ffc107"/><rect x="216" y="14" width="44" height="9" rx="4" fill="#153a5f"/>
<rect x="300" y="26" width="64" height="26" rx="5" fill="#e9ecef"/><rect x="306" y="32" width="52" height="7" rx="2" fill="#6ea8fe"/>
<rect x="132" y="52" width="220" height="32" rx="7" fill="#fff"/><rect x="92" y="82" width="320" height="32" rx="7" fill="#f1f3f5"/>
<rect x="60" y="114" width="400" height="38" rx="7" fill="#fff"/>
<path d="M20 150 L500 150 L474 196 Q468 204 458 204 L62 204 Q52 204 46 196 Z" fill="#153a5f"/>
<rect x="30" y="160" width="460" height="5" fill="#ffc107"/><path d="M52 198 L468 198 L462 204 L58 204 Z" fill="#dc3545"/>
{_windows()}
<rect x="150" y="104" width="34" height="9" rx="3" fill="#fd7e14"/><rect x="330" y="104" width="34" height="9" rx="3" fill="#fd7e14"/>
</svg></div>
<div class="sea s1">{_wave(8, 26, "#2b6aa3", .75)}</div>
<div class="sea s2">{_wave(8, 34, "#1b4f84", .85)}</div>
<div class="plane" id="plane"><svg viewBox="0 0 720 150">
<g class="banner"><path d="M6 36 Q60 28 120 38 T240 36 T360 38 T440 34 L440 108 Q380 116 320 106 T200 108 T80 106 T6 110 Z" fill="#fbf3e6" stroke="#d9c9ae" stroke-width="2"/>
<text x="224" y="86" text-anchor="middle" fill="#9b1c1c" font-size="31" font-weight="700" font-family="Georgia,'Times New Roman',serif" font-style="italic">Created by Firas Khalfaoui</text></g>
<path d="M440 70 L548 78" stroke="#f3e9d8" stroke-width="2" stroke-dasharray="5 3"/>
<path d="M548 82 L600 74 L690 76 L702 78 L690 84 L610 92 Z" fill="#d62828"/>
<path d="M548 78 L520 52 L540 52 L566 76 Z" fill="#b01e1e"/><path d="M548 86 L522 104 L540 104 L562 88 Z" fill="#b01e1e"/>
<path d="M612 76 L632 60 L660 60 L650 78 Z" fill="#9aa8b8" opacity=".9"/><circle cx="640" cy="66" r="6" fill="#f3d9b5"/>
<path d="M606 70 L600 40 M648 70 L654 40" stroke="#6b1414" stroke-width="3"/><path d="M606 88 L600 112 M648 88 L654 112" stroke="#6b1414" stroke-width="3"/>
<rect x="584" y="34" width="86" height="9" rx="4" fill="#b01e1e"/><rect x="584" y="110" width="86" height="9" rx="4" fill="#b01e1e"/>
<circle cx="672" cy="118" r="9" fill="#2b2b2b"/><circle cx="672" cy="118" r="3.5" fill="#cfd4da"/>
<rect class="prop" x="685" y="54" width="5" height="46" rx="2.5" fill="#222"/><circle cx="688" cy="77" r="4" fill="#d9d9d9"/>
</svg></div>
<div class="sea s3">{_wave(8, 22, "#0f3257", 1)}</div>
<script>
(()=>{{const el=document.getElementById("plane");let x=-el.offsetWidth*0.3,y=0,vx=0.55,vy=0,t=0,mx=-999,my=-999;
addEventListener("mousemove",e=>{{mx=e.clientX;my=e.clientY}});addEventListener("mouseleave",()=>{{mx=my=-999}});
function tick(){{t+=0.016;const w=el.offsetWidth,h=el.offsetHeight,W=innerWidth,r=el.getBoundingClientRect(),cx=x+w*0.78,cy=r.top+h*0.5-y;
const dx=cx-mx,dy=(r.top+h*0.5)-my,d=Math.hypot(dx,dy*1.4);
if(d<170){{const k=(1-d/170);vx+=Math.sign(dx||1)*0.35*k;vy+=Math.sign(dy||1)*0.9*k}}
vx+=(0.55-vx)*0.012;vx=Math.max(-2.5,Math.min(6,vx));vy+=(Math.sin(t*0.7)*8-y)*0.004-vy*0.04;y+=vy;x+=vx;
if(x>W+20)x=-w;if(x<-w-40)x=W;
el.style.transform="translate("+x+"px,"+y+"px) rotate("+(vy*2.2+Math.sin(t*1.3)*1.2)+"deg)";requestAnimationFrame(tick)}}
tick()}})();
</script></body></html>"""


def show() -> None:
    """Scene, then the big Enter button on top of the waves."""
    st.iframe(scene("CruiseOps Graph", "Speed and fuel optimisation for a cruise ship",
                    "MSC Splendida · 28 June to 5 July 2026"), height=HEIGHT)
    _, middle, _ = st.columns([1, 1, 1])
    with middle:
        st.button("Enter the platform", key="enter", type="primary", width="stretch",
                  on_click=lambda: st.session_state.update(entered=True))
    _, left, right, _ = st.columns([2.2, 1, 1, 2.2])
    left.link_button("GitHub", "https://github.com/firas55-maker/cruiseops", key="gh", width="stretch")
    right.link_button("LinkedIn", "https://www.linkedin.com/in/firas-khalfaoui-74a560318/", key="li", width="stretch")
