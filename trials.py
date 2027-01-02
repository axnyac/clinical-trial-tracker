"""
Data layer for the trial tracker.

Pulls studies from the ClinicalTrials.gov API (v2, free, no key needed)
and turns the nested JSON into a normal table: who is running what, what
phase it is in, how many patients they plan to enroll, and when it is
supposed to finish.

Aanya Chakraborty, UC Berkeley.
"""

from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request
from datetime import date

import pandas as pd

API = "https://clinicaltrials.gov/api/v2/studies"
ACTIVE_STATUSES = ["RECRUITING", "ACTIVE_NOT_RECRUITING", "NOT_YET_RECRUITING",
                   "ENROLLING_BY_INVITATION"]


def fetch_studies(condition: str, statuses=ACTIVE_STATUSES,
                  page_size: int = 1000) -> list[dict]:
    """Get every study for a condition from ClinicalTrials.gov."""
    params = {
        "query.cond": condition,
        "filter.overallStatus": ",".join(statuses),
        "pageSize": page_size,
        "countTotal": "true",
        "format": "json",
    }
    studies, token = [], None
    # The API caps each response at 1,000 studies and hands back a
    # nextPageToken if there are more. Migraine fits in one page, but
    # something like "cancer" definitely does not, so keep going until
    # the token runs out.
    while True:
        if token:
            params["pageToken"] = token
        url = f"{API}?{urllib.parse.urlencode(params)}"
        req = urllib.request.Request(url, headers={"User-Agent": "trial-tracker/1.0"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            payload = json.loads(resp.read())
        studies.extend(payload.get("studies", []))
        token = payload.get("nextPageToken")
        if not token:
            return studies


# Mechanism-of-action classes. These rules are deliberately migraine-
# specific and deliberately conservative: I would rather a novel drug
# land in "Other / not classified" than guess its mechanism from a code
# name like EVO756. The one suffix I trust is -gepant, because that
# suffix is the class (small-molecule CGRP receptor antagonists). I do
# NOT use -mab the same way: plenty of antibodies in migraine are not
# CGRP antibodies, so only the four named CGRP mAbs count.
_MECHANISM_NAMES = {
    "CGRP monoclonal antibody": [
        "erenumab", "fremanezumab", "galcanezumab", "eptinezumab",
        "aimovig", "ajovy", "emgality", "vyepti",
    ],
    "Gepant (CGRP antagonist)": [
        "rimegepant", "ubrogepant", "atogepant", "zavegepant",
        "nurtec", "ubrelvy", "qulipta", "zavzpret", "bhv-3000", "bhv3000",
    ],
    "Ditan (5-HT1F agonist)": ["lasmiditan", "reyvow"],
    "Botulinum toxin": [
        "botulinum", "onabotulinum", "incobotulinum", "abobotulinum",
        "botox", "xeomin",
    ],
}
# Comparator arms are not the experimental mechanism. "Placebo-Matching
# Ubrogepant" would otherwise classify a trial by its placebo.
_COMPARATOR_PREFIXES = ("placebo", "matching placebo", "standard of care",
                        "sham", "usual care")


def classify_mechanism(interventions: str,
                       intervention_types: str = "") -> str:
    """Bucket one trial by mechanism, from its intervention names.

    One label per trial, so the counts add up to the number of trials.
    A head-to-head between two classes gets "Multiple classes" instead
    of being counted twice. Anything the rules do not recognize --
    novel code-named drugs, older preventives, behavioral studies --
    is "Other / not classified", which says more about my rules than
    about the drug.
    """
    segments = [s.strip() for s in (interventions or "").split(";")
                if s.strip()]
    active = [s for s in segments
              if not s.lower().startswith(_COMPARATOR_PREFIXES)]
    text = " ".join(active).lower()

    classes = set()
    for label, names in _MECHANISM_NAMES.items():
        if any(name in text for name in names):
            classes.add(label)
    # The -gepant / -ditan suffixes are class-defining, so a future
    # drug I have never heard of still lands in the right bucket.
    if re.search(r"\b\w*gepant\b", text):
        classes.add("Gepant (CGRP antagonist)")
    if re.search(r"\b\w*ditan\b", text):
        classes.add("Ditan (5-HT1F agonist)")
    # Devices are identified by the registry's intervention type, not
    # by name -- device names are too varied to list. A sham-only
    # segment was already dropped above, so a sham-controlled device
    # trial still counts through its active device arm.
    if any(s.lower().endswith("(device)") for s in active) or (
            not segments and "DEVICE" in (intervention_types or "")):
        classes.add("Device / neuromodulation")

    if len(classes) > 1:
        return "Multiple classes"
    if classes:
        return classes.pop()
    return "Other / not classified"


def _get(d: dict, *keys, default=None):
    # Registry records are missing fields all the time. This walks down
    # nested dicts and gives back the default instead of crashing.
    for k in keys:
        if not isinstance(d, dict):
            return default
        d = d.get(k, default)
    return d


def parse_studies(studies: list[dict]) -> pd.DataFrame:
    """Turn the nested study JSON into one row per trial."""
    rows = []
    for s in studies:
        p = s.get("protocolSection", {})
        ident = p.get("identificationModule", {})
        status = p.get("statusModule", {})
        sponsor = _get(p, "sponsorCollaboratorsModule", "leadSponsor", default={}) or {}
        design = p.get("designModule", {})
        interventions = _get(p, "armsInterventionsModule", "interventions",
                             default=[]) or []
        outcomes = _get(p, "outcomesModule", "primaryOutcomes", default=[]) or []
        # No phases listed usually means it is not a drug trial (device,
        # behavioral, observational). I label those "NA" so they are easy
        # to filter out later instead of silently dropping them here.
        phases = design.get("phases") or ["NA"]
        interventions_str = "; ".join(
            f"{i.get('name')} ({i.get('type', '').title()})"
            for i in interventions
        )
        intervention_types_str = ", ".join(
            sorted({i.get("type", "") for i in interventions if i.get("type")})
        )
        rows.append(
            {
                "nct_id": ident.get("nctId"),
                "title": ident.get("briefTitle"),
                "sponsor": sponsor.get("name"),
                "sponsor_class": sponsor.get("class"),  # INDUSTRY / OTHER / NIH...
                "phase": "/".join(phases).replace("PHASE", "Phase "),
                "status": status.get("overallStatus"),
                "enrollment": _get(design, "enrollmentInfo", "count"),
                "start_date": _get(status, "startDateStruct", "date"),
                "primary_completion": _get(status, "primaryCompletionDateStruct", "date"),
                "interventions": interventions_str,
                "intervention_types": intervention_types_str,
                "mechanism": classify_mechanism(
                    interventions_str, intervention_types_str),
                # Only keeping the first primary outcome. Some trials list
                # several, but the first one is usually the main one and
                # joining them all makes the table unreadable.
                "primary_outcome": outcomes[0].get("measure") if outcomes else None,
                "url": f"https://clinicaltrials.gov/study/{ident.get('nctId')}",
            }
        )
    df = pd.DataFrame(rows)
    if not df.empty:
        # Dates come back as "2027-03", "2027-03-15", sometimes just
        # "2027". format="mixed" handles all of those, and anything it
        # still cannot parse becomes NaT instead of an error.
        for col in ("start_date", "primary_completion"):
            df[col] = pd.to_datetime(df[col], errors="coerce", format="mixed")
        df = df.sort_values("primary_completion").reset_index(drop=True)
    return df


def landscape(condition: str = "migraine") -> pd.DataFrame:
    """Fetch and parse in one step. This is what the app calls."""
    return parse_studies(fetch_studies(condition))


# Summary tables the dashboard charts are built from.
def sponsor_leaderboard(df: pd.DataFrame, top: int = 10) -> pd.DataFrame:
    """How many trials each sponsor has, plus their planned enrollment."""
    out = (
        df.groupby(["sponsor", "sponsor_class"], dropna=False)
        .agg(trials=("nct_id", "count"), planned_enrollment=("enrollment", "sum"))
        .reset_index()
        .sort_values(["trials", "planned_enrollment"], ascending=False)
        .head(top)
    )
    return out


def phase_mix(df: pd.DataFrame) -> pd.DataFrame:
    """Just a count of trials per phase."""
    return df["phase"].value_counts().rename_axis("phase").reset_index(name="trials")


def mechanism_landscape(df: pd.DataFrame) -> pd.DataFrame:
    """Trials per mechanism class, with sponsor spread and late-stage count.

    Sponsor count matters as much as trial count here: 15 gepant trials
    from 2 sponsors is a duopoly, 15 from 10 sponsors is a gold rush,
    and those mean different things competitively.
    """
    cols = ["mechanism", "trials", "share", "sponsors",
            "planned_enrollment", "phase_3_or_4"]
    if df.empty:
        return pd.DataFrame(columns=cols)
    work = df.copy()
    if "mechanism" not in work.columns:
        # Older snapshots (or a CSV someone hands back) may not have
        # the column yet. Recompute it rather than crashing.
        work["mechanism"] = [
            classify_mechanism(i, t) for i, t in zip(
                work.get("interventions", ""), work.get("intervention_types", ""))
        ]
    work["late"] = work["phase"].str.contains("Phase 3|Phase 4", na=False)
    out = (
        work.groupby("mechanism")
        .agg(trials=("nct_id", "count"), sponsors=("sponsor", "nunique"),
             planned_enrollment=("enrollment", "sum"),
             phase_3_or_4=("late", "sum"))
        .reset_index()
    )
    out["share"] = out["trials"] / len(work)
    out = out.sort_values(["trials", "mechanism"],
                          ascending=[False, True]).reset_index(drop=True)
    return out[cols]


def readout_timeline(df: pd.DataFrame) -> pd.DataFrame:
    """Primary completions grouped by year."""
    years = df["primary_completion"].dt.year.dropna().astype(int)
    return years.value_counts().sort_index().rename_axis("year").reset_index(name="trials")


def upcoming_readouts(df: pd.DataFrame, months: int = 24,
                      today: date | None = None) -> pd.DataFrame:
    """Trials finishing within the next `months` months.

    24 months is the default because that is roughly the window where a
    readout could actually change what a company does next. Anything
    further out is mostly a guess anyway, since dates slip.
    """
    today = pd.Timestamp(today or date.today())
    horizon = today + pd.DateOffset(months=months)
    mask = df["primary_completion"].between(today, horizon)
    return df[mask].sort_values("primary_completion")


def headline_insights(df: pd.DataFrame, condition: str) -> list[str]:
    """A few summary lines for the top of the dashboard."""
    if df.empty:
        return [f"No active trials found for '{condition}'."]
    industry = df[df["sponsor_class"] == "INDUSTRY"]
    late = df[df["phase"].str.contains("Phase 3|Phase 4", na=False)]
    top = sponsor_leaderboard(df, top=1).iloc[0]
    soon = upcoming_readouts(df, months=24)
    return [
        f"There are {len(df)} active {condition} trials. "
        f"{len(industry)} are industry-sponsored "
        f"({len(industry) / len(df):.0%}) and {len(late)} are in Phase 3 or 4.",
        f"{top['sponsor']} has the most, with {int(top['trials'])} trials "
        f"and about {int(top['planned_enrollment']):,} planned patients.",
        f"{len(soon)} of them are supposed to finish in the next 24 months.",
        f"Planned enrollment adds up to about "
        f"{int(df['enrollment'].fillna(0).sum()):,} patients across all of "
        f"them, though a few records have weirdly huge numbers in there.",
    ]


if __name__ == "__main__":
    import sys

    condition = sys.argv[1] if len(sys.argv) > 1 else "migraine"
    df = landscape(condition)
    print(f"\nActive {condition} trials: {len(df)}\n")
    for line in headline_insights(df, condition):
        print(" -", line)
    print("\nSponsors with the most trials:\n", sponsor_leaderboard(df).to_string(index=False))
    print("\nTrials by phase:\n", phase_mix(df).to_string(index=False))
    print("\nTrials by mechanism (migraine rules; 'Other' is unclassified, "
          "not unimportant):\n",
          mechanism_landscape(df).to_string(index=False))
    print("\nFinishing by year:\n", readout_timeline(df).to_string(index=False))
