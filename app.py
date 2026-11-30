"""Chile economic dashboard, English UI, Python 3.12."""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st

from data_pipeline import CENTRAL, INDICATORS, START, csv_text, refresh

st.set_page_config(page_title="Chile | Economic Pulse", page_icon="🇨🇱", layout="wide")
PURPLE = "#4E2A84"
st.markdown("""<style>
:root {--primary-color:#4E2A84;}
.stApp {background:white; color:#292039;}
h1,h2,h3 {color:#4E2A84 !important;}
.block-container {max-width:1450px; padding-top:2rem;}
[data-testid="stSidebar"] {background:#F6F2FA;}
[data-testid="stMetric"] {background:#F7F3FC; border:1px solid #E6DBF3;
border-top:3px solid #4E2A84; border-radius:12px; padding:16px; min-height:138px;}
[data-testid="stMetricValue"] {color:#4E2A84; font-size:2rem;}
[data-testid="stMetricLabel"] {font-weight:600;}
</style>""", unsafe_allow_html=True)


def secret(name, fallback=""):
    try:
        return str(st.secrets.get(name, fallback))
    except (FileNotFoundError, st.errors.StreamlitSecretNotFoundError):
        return fallback


@st.cache_data(ttl=300, show_spinner=False)
def read_snapshot(repository):
    # A public snapshot contains observations only, never an API token.
    if repository:
        try:
            url = f"https://raw.githubusercontent.com/{repository}/main/data/latest.json"
            response = requests.get(url, timeout=20)
            response.raise_for_status()
            result = response.json()
            if result.get("schema_version") == 1:
                return result, None
        except (requests.RequestException, ValueError, AttributeError):
            warning = "Could not read the latest published snapshot. Showing the bundled copy, if available."
    else:
        warning = None
    path = Path(__file__).parent / "data" / "latest.json"
    if path.exists():
        try:
            result = json.loads(path.read_text(encoding="utf-8"))
            if result.get("schema_version") == 1:
                return result, warning
        except (ValueError, AttributeError):
            pass
    return {"indicators": {}}, warning


@st.cache_data(ttl=3600, show_spinner=False)
def live_snapshot(_token, daily_key):
    snapshot, _ = read_snapshot(secret("GITHUB_REPOSITORY"))
    return refresh(_token, snapshot)


def period_label(day, item):
    stamp = pd.Timestamp(day)
    if item["key"] == "gdp":
        return f"{stamp.year} Q{stamp.quarter}"
    if item["key"] in ("inflation", "unemployment", "imacec"):
        text = stamp.strftime("%b %Y")
        return f"3 months ending {text}" if item["key"] == "unemployment" else text
    return stamp.strftime("%d %b %Y")


st.title("Chile | Economic Pulse")
st.markdown("**Eight indicators for business decisions.** Official data, historical context and clear dates.")

with st.sidebar:
    st.header("Your view")
    horizon = st.selectbox("Chart history", ["Since 2001", "Last 10 years", "Last 5 years", "Last year"])
    st.caption("Latest-value cards always show the newest available observation, regardless of chart history.")
    clicked = st.button("Refresh data", width="stretch")
    st.caption("Checks the latest published snapshot. With a private BCCh token configured, it also re-fetches official data.")
    st.divider()
    st.markdown("**Scheduled update: 8:00 a.m. Central Time**")
    st.caption("America/Chicago, including daylight saving. The GitHub schedule must be enabled. Scheduled jobs may start late.")
    st.caption("Observation cutoff: previous calendar day in Central Time. Monthly and quarterly indicators retain their actual reporting periods.")

if clicked:
    read_snapshot.clear()
    live_snapshot.clear()
    st.session_state.pop("last_live_snapshot", None)

snapshot, read_warning = read_snapshot(secret("GITHUB_REPOSITORY"))
st.session_state["published_revision"] = snapshot.get("attempted_at")
token = secret("BCCH_API_TOKEN")
if token:
    try:
        now_ct = datetime.now(CENTRAL)
        # Session opens and the daily 8 a.m. boundary get distinct cache keys.
        bucket = (now_ct - timedelta(hours=8)).date().isoformat()
        with st.spinner("Checking official BCCh data…"):
            snapshot = live_snapshot(token, bucket)
            st.session_state["last_live_snapshot"] = snapshot
    except ValueError as exc:
        st.warning(str(exc))
        snapshot = st.session_state.get("last_live_snapshot", snapshot)
if read_warning:
    st.warning(read_warning)

items = snapshot.get("indicators", {})
if not items:
    st.info("Connect official data to activate the dashboard. Add BCCH_API_TOKEN to private Streamlit "
            "Secrets, or run the repository's Refresh Chile data workflow. No sample numbers are displayed.")
else:
    attempted = snapshot.get("attempted_at")
    retrieved = datetime.fromisoformat(attempted).astimezone(CENTRAL).strftime("%d %b %Y, %I:%M %p %Z") if attempted else "Unknown"
    st.caption(f"Last fetch attempt: {retrieved}  ·  Observation dates through: {snapshot.get('cutoff', 'Unknown')}")
    if attempted and datetime.now(timezone.utc) - datetime.fromisoformat(attempted) > timedelta(hours=30):
        st.warning("The data refresh is overdue. Check GitHub Actions or your API token. Last available data remain visible.")
    failures = [item["title"] for item in items.values() if item.get("status") != "ok"]
    if failures:
        st.warning("Refresh incomplete: " + ", ".join(failures) + ". Check the individual source status below.")

for offset in (0, 4):
    for column, spec in zip(st.columns(4), INDICATORS[offset:offset + 4]):
        item = items.get(spec["key"], spec)
        rows = item.get("rows", [])
        with column:
            if rows:
                latest = rows[-1]
                suffix = "%" if item["unit"].startswith("%") else ""
                value = f"{latest['value']:,.2f}{suffix}"
                st.metric(item["title"], value, help=item["unit"] + ". " + item["why"])
                st.caption(period_label(latest["date"], item) + " · " + item["unit"])
                if item.get("status") != "ok":
                    st.caption("⚠ Last successful data; refresh failed")
            else:
                st.metric(spec["title"], "—", help=spec["why"])
                st.caption("Awaiting official data · " + spec["unit"])

st.divider()
years = {"Last 10 years": 10, "Last 5 years": 5, "Last year": 1}
today = datetime.now(CENTRAL).date()
chart_start = max(START, date(today.year - years[horizon], today.month, 1)) if horizon in years else START

for offset in range(0, 8, 2):
    for column, spec in zip(st.columns(2, gap="large"), INDICATORS[offset:offset + 2]):
        item = items.get(spec["key"], spec)
        rows = item.get("rows", [])
        with column:
            st.subheader(spec["title"])
            fig = go.Figure()
            frame = pd.DataFrame(rows)
            if not frame.empty:
                frame["date"] = pd.to_datetime(frame["date"])
                frame = frame[frame["date"] >= pd.Timestamp(chart_start)]
                # Reindex regular series to show true gaps; never fill missing observations.
                for segment, group in frame.groupby("segment", sort=False):
                    group = group.sort_values("date").set_index("date")
                    if spec["key"] == "gdp":
                        group = group.reindex(pd.date_range(group.index.min(), group.index.max(), freq="QS"))
                    elif spec["key"] in ("inflation", "unemployment", "imacec") or segment == "Historical":
                        group = group.reindex(pd.date_range(group.index.min(), group.index.max(), freq="MS"))
                    historical = segment == "Historical"
                    fig.add_trace(go.Scatter(x=group.index, y=group["value"],
                        name=("Historical monthly" if spec["key"] == "copper" else "Historical published series") if historical else "Current series",
                        mode="markers" if spec["key"] == "bond" else "lines",
                        connectgaps=False, line=dict(color="#9B7FC1" if historical else PURPLE,
                        width=2.3, dash="dot" if historical else "solid",
                        shape="hv" if spec["key"] == "tpm" else "linear"),
                        marker=dict(color=PURPLE, size=6),
                        hovertemplate="%{x|%d %b %Y}<br>%{y:,.2f} " + spec["unit"] + "<extra>%{fullData.name}</extra>"))
            fig.update_layout(height=310, margin=dict(l=10, r=15, t=10, b=20),
                              paper_bgcolor="white", plot_bgcolor="white", hovermode="x unified",
                              font=dict(color="#42364F", family="Arial"),
                              showlegend=bool(spec.get("history_code")),
                              legend=dict(orientation="h", y=1.18, x=0),
                              yaxis=dict(title=spec["unit"], gridcolor="#EEE7F5", zerolinecolor="#CFC1DF"),
                              xaxis=dict(range=[chart_start, today], showgrid=False, title=None))
            if spec["key"] in ("gdp", "inflation", "imacec"):
                fig.add_hline(y=0, line_width=1, line_color="#B5A4C9")
            if not rows:
                fig.add_annotation(text="Official data not connected yet", x=0.5, y=0.5,
                                   xref="paper", yref="paper", showarrow=False)
            elif frame.empty:
                fig.add_annotation(text="No observations in this chart period", x=0.5, y=0.5,
                                   xref="paper", yref="paper", showarrow=False)
            st.plotly_chart(fig, width="stretch", key=spec["key"], config={"displaylogo": False})
            latest_text = period_label(rows[-1]["date"], spec) if rows else "Unavailable"
            st.caption(f"{spec['unit']} · {spec['frequency']} · Latest observation: {latest_text}")
            st.markdown(f"Source: [{spec['source']}]({spec['source_url']})")
            with st.expander("Definition, coverage & business relevance"):
                st.write(spec["note"])
                st.write(spec["why"])
                if rows:
                    st.write("Available chart observations: " + period_label(rows[0]["date"], spec)
                             + " to " + period_label(rows[-1]["date"], spec))
                st.code(spec["code"], language=None)
                if spec.get("history_code"):
                    st.caption("Historical segment code: " + spec["history_code"])
                if item.get("fetched_at"):
                    st.caption("Last successful download (UTC): " + item["fetched_at"])
                if item.get("error"):
                    st.warning(item["error"])

st.divider()
st.subheader("Take the data with you")
st.caption("Downloads include all available observations since 2001, source codes, original inputs, "
           "growth-rate denominators and refresh status. No interpolation, forecasts or invented observations.")
left, right = st.columns(2)
with left:
    st.download_button("Download observations · CSV", csv_text(snapshot).encode("utf-8-sig"),
                       "chile_economic_indicators.csv", "text/csv", disabled=not bool(items))
with right:
    st.download_button("Download source snapshot · JSON", json.dumps(snapshot, ensure_ascii=False, indent=2),
                       "chile_source_snapshot.json", "application/json", disabled=not bool(items))
with st.expander("How freshness and history work"):
    st.write("The 8 a.m. refresh is a retrieval schedule, not the publication schedule of each indicator. "
             "Daily series exclude dates after yesterday in America/Chicago. Monthly and quarterly data "
             "show the latest published period, which can lag by weeks. Provider revisions can change history. "
             "The snapshot is the latest vintage retrieved, not a guarantee that every value was public yesterday.")
    st.write("Every chart starts in 2001. Blank earlier sections mean that the selected comparable series "
             "did not yet exist. The TPM nominal regime starts in August 2001; unemployment starts in 2010; "
             "the Treasury BTP 10-year auction series starts in 2007. Historical CPI and monthly copper "
             "segments are labelled separately. Indices are not rebased by this app.")
    st.write("Scheduled refreshes run independently of visitors through GitHub Actions. A sleeping Streamlit "
             "app may need to wake up before displaying the newest snapshot. GitHub schedules are best effort "
             "and can be delayed or disabled after repository inactivity.")


@st.fragment(run_every="5m")
def check_published_updates():
    repository = secret("GITHUB_REPOSITORY")
    if repository:
        newest, _ = read_snapshot(repository)
        revision = newest.get("attempted_at")
        if revision and revision != st.session_state.get("published_revision"):
            st.rerun()
    st.caption("While open, this dashboard checks for newly published snapshots every five minutes.")


check_published_updates()
