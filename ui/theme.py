"""Styles for our own HTML components. Everything else is themed in config.toml."""

import streamlit as st

INK, MUTED, BORDER, BLUE, ORANGE, TRACK = "#17202f", "#56627a", "#d9e0ea", "#257de0", "#f47230", "#e6ebf2"

CSS = """
<style>
.block-container, [data-testid="stMainBlockContainer"] { max-width: 1160px; padding-top: 3.2rem; }
.st-key-card, [class*="st-key-card_"] { background:#fff; border-color:#d9e0ea; }
.ra * { box-sizing: border-box; }
.ra { color:#17202f; line-height:1.5; font-size:.95rem; }
.ra-side { color:#a9b5cb; font-size:.8rem; line-height:1.5; }
.ra-side b { color:#e4e9f2; font-weight:600; }
.ra-head h1 { font-size:1.95rem; font-weight:650; letter-spacing:-.022em; line-height:1.18; margin:0 0 .35rem; padding:0; color:#17202f; }
.ra-head p { color:#56627a; margin:0; max-width:68ch; font-size:1rem; }
.ra-steps { display:grid; grid-template-columns:repeat(4,1fr); gap:.6rem; margin:.3rem 0 .2rem; padding:0; list-style:none; }
.ra-steps > div { border-top:3px solid #d9e0ea; padding:.5rem 0 0; margin:0; color:#56627a; font-size:.86rem; }
.ra-steps > div b { display:block; color:#17202f; font-size:.93rem; font-weight:600; }
.ra-steps > div.done { border-color:#257de0; }
.ra-steps > div.now { border-color:#84b9f3; }
.ra-score { display:flex; gap:1.15rem; align-items:center; }
.ra-ring { flex:none; width:100px; height:100px; border-radius:50%; display:grid; place-items:center; }
.ra-ring span { width:80px; height:80px; border-radius:50%; background:#fff; display:grid; place-items:center; font-size:1.75rem; font-weight:650; letter-spacing:-.02em; }
.ra-score .t { font-size:.88rem; color:#56627a; }
.ra-score .b { font-size:1.15rem; font-weight:620; margin:.05rem 0 .15rem; }
.ra-score .d { font-size:.86rem; color:#56627a; }
.ra-chip { display:inline-flex; align-items:center; gap:.35rem; border-radius:6px; padding:.1rem .5rem; font-size:.78rem; font-weight:600; white-space:nowrap; }
.ra-chip.good { background:#e2f3e6; color:#0b5c1a; } .ra-chip.warning { background:#fdf1d3; color:#6f4a00; }
.ra-chip.serious { background:#fde7da; color:#8a3608; } .ra-chip.critical { background:#fde4e4; color:#9c1f20; }
.ra-chip.neutral { background:#e9edf4; color:#3c485f; }
.ra-tags { display:flex; flex-wrap:wrap; gap:.4rem; }
.ra-tag { border:1px solid #d9e0ea; background:#fff; border-radius:6px; padding:.16rem .55rem; font-size:.87rem; color:#17202f; }
.ra-tag small { color:#56627a; margin-left:.3rem; }
.ra-tag.have { border-color:#a9d6b2; background:#f1faf3; } .ra-tag.miss { border-style:dashed; border-color:#b9886a; background:#fffaf6; }
.ra-row { display:grid; grid-template-columns:6.6rem 1fr auto; gap:.9rem; padding:.75rem 0; border-top:1px solid #e9edf3; align-items:start; }
.ra-row:first-child { border-top:0; }
.ra-row b { font-weight:600; } .ra-row p { margin:.12rem 0 0; color:#56627a; font-size:.9rem; }
.ra-row p.fix { color:#17202f; } .ra-row .pts { color:#56627a; font-variant-numeric:tabular-nums; font-size:.86rem; white-space:nowrap; }
.ra-quote { background:#f5f7fa; border-radius:6px; padding:.4rem .65rem; margin-top:.4rem; font-size:.88rem; color:#3c485f; }
.ra-list { margin:0; padding-left:1.15rem; } .ra-list li { margin:.4rem 0; }
.ra-fact { display:flex; justify-content:space-between; gap:1rem; padding:.42rem 0; border-top:1px solid #e9edf3; font-size:.91rem; }
.ra-fact:first-child { border-top:0; } .ra-fact span { color:#56627a; } .ra-fact b { font-weight:600; text-align:right; overflow-wrap:anywhere; }
.ra-ba { display:grid; grid-template-columns:1fr 1fr; gap:.7rem; }
.ra-ba div { border-radius:8px; padding:.6rem .8rem; font-size:.93rem; }
.ra-ba small { display:block; font-weight:600; font-size:.76rem; margin-bottom:.15rem; }
.ra-ba .a { background:#f5f7fa; color:#56627a; } .ra-ba .z { background:#eaf3fd; color:#17202f; }
.ra-note { color:#56627a; font-size:.86rem; }
.ra-doc { background:#fff; border:1px solid #d9e0ea; border-radius:8px; padding:1.6rem 1.9rem; max-height:620px; overflow:auto; font-size:.92rem; }
.ra-doc h2 { text-align:center; font-size:1.35rem; margin:0; padding:0; } .ra-doc .c { text-align:center; color:#56627a; font-size:.85rem; }
.ra-doc h3 { font-size:.98rem; border-bottom:1px solid #d9e0ea; margin:1rem 0 .4rem; padding:0 0 .2rem; }
.ra-doc p { margin:.12rem 0; } .ra-doc p.h { font-weight:600; margin-top:.45rem; } .ra-doc p.li { padding-left:1rem; text-indent:-.8rem; }
.ra-diff { font-size:.88rem; border:1px solid #d9e0ea; border-radius:8px; overflow:auto; max-height:520px; background:#fff; }
.ra-diff div { padding:.2rem .8rem .2rem 1.7rem; text-indent:-1rem; } .ra-diff .p { background:#e9f6ec; } .ra-diff .m { background:#fdecec; } .ra-diff .s { color:#56627a; }
.ra-raw { font-family:ui-monospace,Menlo,Consolas,monospace; font-size:.8rem; white-space:pre-wrap; background:#fff; border:1px solid #d9e0ea; border-radius:8px; padding:.9rem; max-height:420px; overflow:auto; }
@media (max-width: 720px) {
  .ra-steps { grid-template-columns:1fr 1fr; } .ra-ba { grid-template-columns:1fr; }
  .ra-row { grid-template-columns:1fr; gap:.3rem; } .ra-head h1 { font-size:1.55rem; } .ra-doc { padding:1rem; }
}
</style>
"""


def apply() -> None:
    st.html(CSS)
