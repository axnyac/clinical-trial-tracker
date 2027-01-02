"""
The Streamlit dashboard. Most of the actual work happens in trials.py,
this file just puts charts and tables around it.

Run:  streamlit run app.py
"""

import plotly.express as px
import streamlit as st

from trials import (
    headline_insights,
    landscape,
    mechanism_landscape,
    phase_mix,
    readout_timeline,
    sponsor_leaderboard,
    upcoming_readouts,
)

st.set_page_config(page_title="Clinical trial tracker", layout="wide")
st.title("Clinical trial tracker")
st.caption(
    "Live data from ClinicalTrials.gov. Who is running trials, what phase "
    "they are in, and when they are supposed to finish. Made by Aanya "
    "Chakraborty at UC Berkeley."
)

with st.sidebar:
    condition = st.selectbox(
        "Condition",
        ["migraine", "schizophrenia", "Alzheimer disease",
         "major depressive disorder", "Parkinson disease"],
    )
    # The dropdown is just the conditions I look at most. Anything
    # ClinicalTrials.gov knows about works in the text box.
    custom = st.text_input("Or type a different condition")
    if custom.strip():
        condition = custom.strip()
    industry_only = st.checkbox("Industry-sponsored only", value=True)
    phased_only = st.checkbox("Drug trials with a phase only (hide NA phase)",
                              value=True)


# Cache for an hour. Fetching takes a few seconds and I do not want
# every checkbox click to hit the API again.
@st.cache_data(ttl=3600, show_spinner="Pulling trials from ClinicalTrials.gov...")
def load(cond: str):
    return landscape(cond)


df = load(condition)
if industry_only:
    df = df[df["sponsor_class"] == "INDUSTRY"]
# "NA" phase usually means it is not a drug trial at all (device,
# behavioral, observational), so it just adds noise to the charts.
if phased_only:
    df = df[df["phase"] != "NA"]

st.subheader(f"{condition.title()}: {len(df)} active trials")
for line in headline_insights(df, condition):
    st.write("•", line)

col1, col2 = st.columns(2)
with col1:
    board = sponsor_leaderboard(df)
    st.plotly_chart(
        px.bar(board, x="trials", y="sponsor", orientation="h",
               title="Sponsors with the most trials",
               hover_data=["planned_enrollment"])
        .update_layout(yaxis={"categoryorder": "total ascending"}),
        use_container_width=True,
    )
with col2:
    st.plotly_chart(
        px.bar(readout_timeline(df), x="year", y="trials",
               title="When trials are supposed to finish, by year"),
        use_container_width=True,
    )

col3, col4 = st.columns(2)
with col3:
    st.plotly_chart(
        px.bar(phase_mix(df), x="phase", y="trials", title="Trials by phase"),
        use_container_width=True,
    )
with col4:
    st.write("**Finishing in the next 24 months**")
    soon = upcoming_readouts(df, months=24)
    st.dataframe(
        soon[["primary_completion", "sponsor", "phase", "enrollment", "nct_id"]],
        hide_index=True, use_container_width=True,
    )

st.subheader("Trials by mechanism of action")
st.caption(
    "Rule-based buckets from intervention names, tuned for migraine: "
    "CGRP monoclonal antibodies, gepants, ditans, botulinum toxin, and "
    "devices. One label per trial, so the counts add up to the total. "
    "'Other / not classified' is mostly novel code-named drugs and older "
    "preventives my rules do not recognize -- it does not mean the "
    "mechanism is unimportant. For conditions other than migraine, "
    "expect most trials to land there."
)
mech = mechanism_landscape(df)
col5, col6 = st.columns(2)
with col5:
    st.plotly_chart(
        px.bar(mech, x="trials", y="mechanism", orientation="h",
               title="Trials per mechanism class",
               hover_data=["sponsors", "planned_enrollment", "phase_3_or_4"])
        .update_layout(yaxis={"categoryorder": "total ascending"}),
        use_container_width=True,
    )
with col6:
    st.dataframe(
        mech, hide_index=True, use_container_width=True,
        column_config={
            "share": st.column_config.NumberColumn("share", format="percent"),
        },
    )

st.subheader("All of the trials")
st.dataframe(
    df[["nct_id", "title", "sponsor", "phase", "mechanism", "status",
        "enrollment", "primary_completion", "interventions",
        "primary_outcome", "url"]],
    hide_index=True, use_container_width=True,
    column_config={"url": st.column_config.LinkColumn("ClinicalTrials.gov")},
)
st.download_button(
    "Download as CSV", df.to_csv(index=False).encode(),
    file_name=f"{condition.replace(' ', '_')}_landscape.csv", mime="text/csv",
)
st.caption(
    "Take this with a grain of salt. Sponsors fill in their own registry "
    "records, completion dates slip all the time, enrollment is the "
    "planned number rather than how many people actually joined, and "
    "phase 'NA' is mostly device, behavioral, and observational studies."
)
