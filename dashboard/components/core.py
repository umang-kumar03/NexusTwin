"""Shared dashboard plumbing: platform singleton, theme, KPI cards, chart helpers."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT / "src", ROOT):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from omnitwin.data_engineering.loader import load_enterprise_data
from omnitwin.digital_twin.scenario import ScenarioConfig
from omnitwin.platform import OmniTwinPlatform
from omnitwin.portfolio import PortfolioPlatform

# Validated categorical order (dataviz reference palette, dark-surface steps) - fixed, never cycled.
SERIES = ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23", "#9887ef", "#eb6263"]
STATUS = {"good": "#0aac23", "warning": "#fbb315", "serious": "#f18a59", "critical": "#dc3c3d"}
SEVERITY_COLOR = {
    "LOW": STATUS["good"],
    "MEDIUM": STATUS["warning"],
    "HIGH": STATUS["serious"],
    "CRITICAL": STATUS["critical"],
}
SEVERITY_ICON = {"LOW": "🟢", "MEDIUM": "🟡", "HIGH": "🟠", "CRITICAL": "🔴"}
SEQ_BLUE = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]

CSS = """
<style>
.block-container {padding-top: 1.6rem; max-width: 1400px;}
.ot-brand {font-weight: 800; font-size: 1.35rem; letter-spacing: .02em;}
.ot-brand span {color: #338ced;}
.ot-card {border: 1px solid rgba(128,128,128,.25); border-radius: 12px; padding: 14px 16px;
          background: rgba(128,128,128,.06); height: 100%;}
.ot-card .lbl {font-size: .78rem; opacity: .75; text-transform: uppercase; letter-spacing: .04em;}
.ot-card .val {font-size: 1.55rem; font-weight: 700; margin-top: 2px;}
.ot-card .sub {font-size: .78rem; opacity: .75; margin-top: 2px;}
.ot-badge {display:inline-block; font-size:.7rem; padding:2px 8px; border-radius:999px;
           border:1px solid rgba(128,128,128,.35); opacity:.85; margin-right:6px;}
.ot-msg {border-left: 3px solid #338ced; padding: 6px 12px; margin: 6px 0; background: rgba(128,128,128,.06);
         border-radius: 6px;}
.ot-msg.objection {border-left-color: #f18a59;} .ot-msg.decision {border-left-color: #0aac23;}
.ot-msg.governance_check, .ot-msg.approval_request {border-left-color: #9887ef;}
.ot-msg.error {border-left-color: #dc3c3d;}
</style>
"""


@st.cache_resource(show_spinner=False)
def _enterprise_data(source: str):
    return load_enterprise_data(source=source)


@st.cache_resource(show_spinner="Loading NexusTwin (data, models, governance store)...")
def _enterprise_platform(source: str, workspace: str) -> OmniTwinPlatform:
    location = ROOT / "artifacts" / source
    if workspace:
        location = ROOT / "artifacts" / "identities" / workspace / source
    p = OmniTwinPlatform(data=_enterprise_data(source), artifacts_dir=location)
    p.ensure_database()
    if not workspace and not p.registry.index:
        p.train_models(early_warning_histories=80)
    return p


@st.cache_resource(show_spinner=False)
def _portfolio_data():
    return load_enterprise_data(source="synthetic", n_orders=8000, seed=42)


def is_portfolio() -> bool:
    return st.session_state.get("_nexustwin_portfolio", False)


def get_platform() -> OmniTwinPlatform:
    if is_portfolio():
        if "_portfolio_platform" not in st.session_state:
            st.session_state["_portfolio_platform"] = PortfolioPlatform(_portfolio_data())
        return st.session_state["_portfolio_platform"]
    return _enterprise_platform(
        st.session_state.get("enterprise_source", "synthetic"), st.session_state.get("identity_workspace", "")
    )


def page_header(title: str, subtitle: str = "", provenance: list[str] | None = None) -> None:
    st.markdown(CSS, unsafe_allow_html=True)
    st.markdown(f"## {title}")
    if subtitle:
        st.caption(subtitle)
    if provenance:
        st.markdown("".join(f"<span class='ot-badge'>{p}</span>" for p in provenance), unsafe_allow_html=True)


def kpi_card(col, label: str, value: str, sub: str = "", help_text: str = "") -> None:
    col.markdown(
        f"<div class='ot-card' title='{help_text}'><div class='lbl'>{label}</div>"
        f"<div class='val'>{value}</div><div class='sub'>{sub}</div></div>",
        unsafe_allow_html=True,
    )


def money(x: float) -> str:
    a = abs(x)
    s = f"{a / 1e6:.2f}M" if a >= 1e6 else f"{a / 1e3:.1f}k" if a >= 1e3 else f"{a:.0f}"
    return ("-" if x < 0 else "") + "R$ " + s


def pct(x: float, d: int = 1) -> str:
    return f"{x:.{d}%}"


def style(fig: go.Figure, title: str = "", height: int = 340, legend: bool = True) -> go.Figure:
    fig.update_layout(
        title=dict(text=title, x=0, font=dict(size=14)),
        height=height,
        margin=dict(l=10, r=10, t=40 if title else 10, b=10),
        hovermode="x unified",
        showlegend=legend,
        legend=dict(orientation="h", y=-0.2),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
    )
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(gridcolor="rgba(128,128,128,.18)", zeroline=False)
    return fig


def show(fig: go.Figure) -> None:
    st.plotly_chart(fig, width="stretch", theme="streamlit")


def band_chart(x, mean, lo, hi, name: str, color: str = SERIES[0], title: str = "", hist=None) -> go.Figure:
    fig = go.Figure()
    if hist is not None:
        fig.add_trace(go.Scatter(x=hist.index, y=hist.values, name="actual", line=dict(color="#9c9c9c", width=1.5)))
    fig.add_trace(
        go.Scatter(
            x=list(x) + list(x)[::-1],
            y=list(hi) + list(lo)[::-1],
            fill="toself",
            fillcolor="rgba(51,140,237,.18)",
            line=dict(width=0),
            name="P10-P90 band",
            hoverinfo="skip",
        )
    )
    fig.add_trace(go.Scatter(x=x, y=mean, name=name, line=dict(color=color, width=2)))
    return style(fig, title)


def baseline_mc(horizon: int = 90, runs: int = 40):
    return get_platform().simulate(ScenarioConfig(name="baseline", horizon_days=horizon), runs)


def table_toggle(df: pd.DataFrame, label: str = "Show data table") -> None:
    with st.expander(label):
        st.dataframe(df, width="stretch")
