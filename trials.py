"""
Clinical trial landscape tracker -- data layer.

Pulls live studies from the ClinicalTrials.gov API v2 (free, no key) and
turns the nested JSON into a tidy table a strategy / BD / commercial team
can actually read: who is running what, in which phase, with how many
patients, reading out when.

Author: Aanya Chakraborty (UC Berkeley) -- portfolio project.
"""

from __future__ import annotations

import json
import urllib.parse
import urllib.request
from datetime import date

import pandas as pd

API = "https://clinicaltrials.gov/api/v2/studies"
ACTIVE_STATUSES = ["RECRUITING", "ACTIVE_NOT_RECRUITING", "NOT_YET_RECRUITING",
                   "ENROLLING_BY_INVITATION"]


def fetch_studies(condition: str, statuses=ACTIVE_STATUSES,
                  page_size: int = 1000) -> list[dict]:
    """Fetch studies for a condition from ClinicalTrials.gov (API v2)."""
    params = {
        "query.cond": condition,
        "filter.overallStatus": ",".join(statuses),
        "pageSize": page_size,
        "countTotal": "true",
        "format": "json",
    }
    studies, token = [], None
    while True:  # API pages at 1,000 studies; follow nextPageToken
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


def _get(d: dict, *keys, default=None):
    for k in keys:
        if not isinstance(d, dict):
            return default
        d = d.get(k, default)
    return d


def parse_studies(studies: list[dict]) -> pd.DataFrame:
    """Flatten ClinicalTrials.gov study JSON into one row per trial."""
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
        phases = design.get("phases") or ["NA"]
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
                "interventions": "; ".join(
                    f"{i.get('name')} ({i.get('type', '').title()})"
                    for i in interventions
                ),
                "intervention_types": ", ".join(
                    sorted({i.get("type", "") for i in interventions if i.get("type")})
                ),
                "primary_outcome": outcomes[0].get("measure") if outcomes else None,
                "url": f"https://clinicaltrials.gov/study/{ident.get('nctId')}",
            }
        )
    df = pd.DataFrame(rows)
    if not df.empty:
        for col in ("start_date", "primary_completion"):
            df[col] = pd.to_datetime(df[col], errors="coerce", format="mixed")
        df = df.sort_values("primary_completion").reset_index(drop=True)
    return df


def landscape(condition: str = "migraine") -> pd.DataFrame:
    """One-call convenience: fetch + parse active trials for a condition."""
    return parse_studies(fetch_studies(condition))


# --------------------------------------------------------------- summaries
def sponsor_leaderboard(df: pd.DataFrame, top: int = 10) -> pd.DataFrame:
    """Trials and total planned enrollment by sponsor (industry first)."""
    out = (
        df.groupby(["sponsor", "sponsor_class"], dropna=False)
        .agg(trials=("nct_id", "count"), planned_enrollment=("enrollment", "sum"))
        .reset_index()
        .sort_values(["trials", "planned_enrollment"], ascending=False)
        .head(top)
    )
    return out


def phase_mix(df: pd.DataFrame) -> pd.DataFrame:
    return df["phase"].value_counts().rename_axis("phase").reset_index(name="trials")


def readout_timeline(df: pd.DataFrame) -> pd.DataFrame:
    """Expected primary completions by year -- the 'when does news hit' view."""
    years = df["primary_completion"].dt.year.dropna().astype(int)
    return years.value_counts().sort_index().rename_axis("year").reset_index(name="trials")


def upcoming_readouts(df: pd.DataFrame, months: int = 24,
                      today: date | None = None) -> pd.DataFrame:
    """Trials completing within the next `months` -- near-term catalysts."""
    today = pd.Timestamp(today or date.today())
    horizon = today + pd.DateOffset(months=months)
    mask = df["primary_completion"].between(today, horizon)
    return df[mask].sort_values("primary_completion")


def headline_insights(df: pd.DataFrame, condition: str) -> list[str]:
    """Auto-generated one-liners, the way you'd open a landscape deck."""
    if df.empty:
        return [f"No active trials found for '{condition}'."]
    industry = df[df["sponsor_class"] == "INDUSTRY"]
    late = df[df["phase"].str.contains("Phase 3|Phase 4", na=False)]
    top = sponsor_leaderboard(df, top=1).iloc[0]
    soon = upcoming_readouts(df, months=24)
    return [
        f"{len(df)} active {condition} trials; {len(industry)} industry-sponsored "
        f"({len(industry) / len(df):.0%}), {len(late)} in Phase 3/4.",
        f"Most active sponsor: {top['sponsor']} with {int(top['trials'])} trials "
        f"and ~{int(top['planned_enrollment']):,} planned patients.",
        f"{len(soon)} trials reach primary completion in the next 24 months -- "
        f"the near-term catalyst window.",
        f"Total planned enrollment across active trials: "
        f"~{int(df['enrollment'].fillna(0).sum()):,} patients.",
    ]


if __name__ == "__main__":
    import sys

    condition = sys.argv[1] if len(sys.argv) > 1 else "migraine"
    df = landscape(condition)
    print(f"\nActive {condition} trials: {len(df)}\n")
    for line in headline_insights(df, condition):
        print(" -", line)
    print("\nTop sponsors:\n", sponsor_leaderboard(df).to_string(index=False))
    print("\nPhase mix:\n", phase_mix(df).to_string(index=False))
    print("\nReadouts by year:\n", readout_timeline(df).to_string(index=False))
