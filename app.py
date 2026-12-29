"""
Streamlit UI for the clinical trial landscape tracker.

Run:  streamlit run app.py
Data: ClinicalTrials.gov API v2, fetched live.
"""

import plotly.express as px
import streamlit as st

from trials import (
    headline_insights,
    landscape,
    phase_mix,
    readout_timeline,
    sponsor_leaderboard,
    upcoming_readouts,
)

st.set_page_config(page_title="Clinical Trial Landscape Tracker", layout="wide")
st.title("Clinical trial landscape tracker")
st.caption(
    "Live from ClinicalTrials.gov: who is running what, in which phase, "
    "reading out when. Built by Aanya Chakraborty, UC Berkeley."
)

with st.sidebar:
    condition = st.selectbox(
        "Therapeutic area",
        ["migraine", "schizophrenia", "Alzheimer disease",
         "major depressive disorder", "Parkinson disease"],
    )
    custom = st.text_input("…or type any condition")
    if custom.strip():
        condition = custom.strip()
    industry_only = st.checkbox("Industry-sponsored only", value=True)
    phased_only = st.checkbox("Phased drug trials only (exclude NA phase)",
                              value=True)


@st.cache_data(ttl=3600, show_spinner="Fetching live trials…")
def load(cond: str):
    return landscape(cond)


df = load(condition)
if industry_only:
    df = df[df["sponsor_class"] == "INDUSTRY"]
if phased_only:
    df = df[df["phase"] != "NA"]

st.subheader(f"{condition.title()}: {len(df)} active trials in view")
for line in headline_insights(df, condition):
    st.write("•", line)

col1, col2 = st.columns(2)
with col1:
    board = sponsor_leaderboard(df)
    st.plotly_chart(
        px.bar(board, x="trials", y="sponsor", orientation="h",
               title="Most active sponsors",
               hover_data=["planned_enrollment"])
        .update_layout(yaxis={"categoryorder": "total ascending"}),
        use_container_width=True,
    )
with col2:
    st.plotly_chart(
        px.bar(readout_timeline(df), x="year", y="trials",
               title="Expected primary completions by year"),
        use_container_width=True,
    )

col3, col4 = st.columns(2)
with col3:
    st.plotly_chart(
        px.bar(phase_mix(df), x="phase", y="trials", title="Phase mix"),
        use_container_width=True,
    )
with col4:
    st.write("**Near-term catalysts (primary completion ≤24 months)**")
    soon = upcoming_readouts(df, months=24)
    st.dataframe(
        soon[["primary_completion", "sponsor", "phase", "enrollment", "nct_id"]],
        hide_index=True, use_container_width=True,
    )

st.subheader("All trials in view")
st.dataframe(
    df[["nct_id", "title", "sponsor", "phase", "status", "enrollment",
        "primary_completion", "interventions", "primary_outcome", "url"]],
    hide_index=True, use_container_width=True,
    column_config={"url": st.column_config.LinkColumn("ClinicalTrials.gov")},
)
st.download_button(
    "Download CSV", df.to_csv(index=False).encode(),
    file_name=f"{condition.replace(' ', '_')}_landscape.csv", mime="text/csv",
)
st.caption(
    "Caveats: registry data is sponsor-reported; completion dates slip, "
    "enrollment is planned (not actual), and phase 'NA' covers device / "
    "behavioral / observational studies."
)
