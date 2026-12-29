"""Plotly charts. One measure per axis, one hue per meaning."""

from __future__ import annotations

from collections import Counter
from html import escape

import plotly.graph_objects as go
import streamlit as st

from resumeai.models import ScoreComponent
from resumeai.nlp.skills import category_of
from resumeai.workspace import Version
from ui.theme import BLUE, BORDER, INK, MUTED, ORANGE, TRACK

_CONFIG = {"displayModeBar": False, "responsive": True}


def _show(figure: go.Figure, height: int, key: str) -> None:
    figure.update_layout(
        height=height, margin={"l": 4, "r": 44, "t": 6, "b": 4}, paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)", font={"family": "InstrumentSans, Arial, sans-serif", "size": 13, "color": INK},
        hoverlabel={"bgcolor": "#17202f", "font": {"color": "#ffffff", "family": "InstrumentSans, Arial, sans-serif"}},
        barcornerradius=4,
    )  # fmt: skip
    st.plotly_chart(figure, width="stretch", config=_CONFIG, key=key, theme=None)


def percent_bars(rows: list[tuple[str, float, str]], key: str) -> None:
    """Horizontal bars on a 0-100 scale. rows: (label, percent, hover text)."""
    labels = [r[0] for r in rows][::-1]
    values = [round(r[1]) for r in rows][::-1]
    hover = [escape(r[2]) for r in rows][::-1]
    figure = go.Figure()
    figure.add_bar(y=labels, x=[100] * len(rows), orientation="h", marker_color=TRACK, hoverinfo="skip", width=0.34)
    figure.add_bar(
        y=labels, x=values, orientation="h", marker_color=BLUE, width=0.34, customdata=hover,
        hovertemplate="<b>%{y}</b><br>%{customdata}<extra></extra>",
    )  # fmt: skip
    for label, value in zip(labels, values, strict=True):
        figure.add_annotation(x=100, y=label, text=f"{value}%", showarrow=False, xanchor="left", xshift=8)
    figure.update_layout(barmode="overlay", showlegend=False)
    figure.update_xaxes(visible=False, range=[0, 101], fixedrange=True)
    figure.update_yaxes(ticksuffix="  ", fixedrange=True, automargin=True)
    _show(figure, 40 * len(rows) + 14, key)


def component_bars(components: list[ScoreComponent], key: str) -> None:
    percent_bars(
        [(f"{c.label} ({c.weight:.0%})", c.score * 100, c.explanation) for c in components], key
    )


def skill_coverage(found: list[str], missing: list[str], key: str) -> None:
    """Found and missing job skills in each category."""
    have, lack = Counter(map(category_of, found)), Counter(map(category_of, missing))
    order = sorted(set(have) | set(lack), key=lambda c: (have[c] + lack[c], c))
    figure = go.Figure()
    for name, counts, color in (("Found", have, BLUE), ("Missing", lack, ORANGE)):
        figure.add_bar(
            y=order, x=[counts[c] or None for c in order], orientation="h", name=name, marker_color=color, width=0.5,
            marker_line={"color": "#ffffff", "width": 2}, text=[counts[c] or "" for c in order], textposition="inside",
            textangle=0, insidetextanchor="middle", constraintext="none",
            insidetextfont={"color": "#ffffff" if color == BLUE else INK, "size": 12},
            hovertemplate=f"<b>%{{y}}</b><br>{name}: %{{x}}<extra></extra>",
        )  # fmt: skip
    figure.update_layout(
        barmode="stack", legend={"orientation": "h", "y": 1.02, "yanchor": "bottom", "x": 0, "traceorder": "normal"}
    )
    figure.update_xaxes(visible=False, fixedrange=True)
    figure.update_yaxes(ticksuffix="  ", fixedrange=True, automargin=True)
    _show(figure, 36 * len(order) + 52, key)


def history(versions: list[Version], key: str) -> None:
    """Scores across saved versions, both on the same 0-100 scale."""
    labels = [f"v{i}" for i in range(1, len(versions) + 1)]
    names = [escape(v.label) for v in versions]
    series = [
        ("ATS readiness", [v.analysis.ats.score for v in versions], BLUE),
        ("Job match", [v.analysis.match.score if v.analysis.match else None for v in versions], ORANGE),
    ]
    figure = go.Figure()
    for name, values, color in series:
        if any(v is not None for v in values):
            figure.add_scatter(
                x=labels, y=values, name=name, mode="lines+markers", line={"color": color, "width": 2},
                marker={"size": 9, "line": {"color": "#ffffff", "width": 2}}, customdata=names,
                hovertemplate=f"%{{customdata}}<br>{name}: %{{y:.0f}}<extra></extra>",
            )  # fmt: skip
    figure.update_layout(legend={"orientation": "h", "y": 1.02, "yanchor": "bottom", "x": 0}, showlegend=True, hovermode="x unified")
    figure.update_yaxes(range=[0, 105], tickvals=[0, 25, 50, 75, 100], gridcolor=BORDER, zeroline=False, fixedrange=True, tickfont={"color": MUTED}, automargin=True)
    figure.update_xaxes(fixedrange=True, showgrid=False, automargin=True, tickfont={"color": MUTED})
    _show(figure, 290, key)
