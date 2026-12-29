"""Test suite for the trial tracker data layer. Fully offline.

Layers:
  1. Parsing        -- well-formed records, phase normalization, URLs,
     multi-intervention / multi-phase handling, date coercion.
  2. Robustness     -- malformed / partial registry records must degrade
     to None fields, never crash (the real API is messy).
  3. Summaries      -- leaderboard ordering, phase mix, readout timeline,
     upcoming-catalyst window edges, headline insights.
  4. API client     -- pagination via nextPageToken and query construction,
     with urlopen mocked (no network in tests).
  5. Scale          -- a generated 5,000-study payload parses and
     summarizes correctly and quickly.

Run: python -m pytest tests/ -q   (or plain `python tests/test_trials.py`)
"""

import io
import json
import sys
import time
import urllib.parse
from datetime import date
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import trials  # noqa: E402
from trials import (  # noqa: E402
    headline_insights,
    parse_studies,
    phase_mix,
    readout_timeline,
    sponsor_leaderboard,
    upcoming_readouts,
)


def make_study(nct="NCT00000001", sponsor="Acme Pharma", sponsor_class="INDUSTRY",
               phases=("PHASE3",), enrollment=800, completion="2027-06-01",
               interventions=(("Drug A", "DRUG"),), status="RECRUITING"):
    return {
        "protocolSection": {
            "identificationModule": {"nctId": nct, "briefTitle": f"Study {nct}"},
            "statusModule": {
                "overallStatus": status,
                "startDateStruct": {"date": "2026-01-15"},
                "primaryCompletionDateStruct": {"date": completion},
            },
            "sponsorCollaboratorsModule": {
                "leadSponsor": {"name": sponsor, "class": sponsor_class}
            },
            "designModule": {"phases": list(phases),
                             "enrollmentInfo": {"count": enrollment}},
            "armsInterventionsModule": {
                "interventions": [{"name": n, "type": t} for n, t in interventions]
            },
            "outcomesModule": {
                "primaryOutcomes": [{"measure": "Change in monthly migraine days"}]
            },
        }
    }


FIXTURE = [
    make_study(),
    make_study(nct="NCT00000002", sponsor="State University",
               sponsor_class="OTHER", phases=("NA",), enrollment=50,
               completion="2028-01-01",
               interventions=(("Device X", "DEVICE"),)),
    make_study(nct="NCT00000003", sponsor="Acme Pharma", phases=("PHASE2", "PHASE3"),
               enrollment=300, completion="2027-03-01",
               interventions=(("Drug B", "DRUG"), ("Placebo", "OTHER"))),
]

# ------------------------------------------------------------------ 1. parsing
def test_parse_basic_fields():
    df = parse_studies(FIXTURE)
    assert len(df) == 3
    row = df[df.nct_id == "NCT00000001"].iloc[0]
    assert row.phase == "Phase 3" and row.sponsor == "Acme Pharma"
    assert row.enrollment == 800
    assert "Drug A" in row.interventions
    assert row.url == "https://clinicaltrials.gov/study/NCT00000001"
    assert row.primary_outcome == "Change in monthly migraine days"


def test_parse_multi_phase_and_multi_intervention():
    df = parse_studies(FIXTURE)
    row = df[df.nct_id == "NCT00000003"].iloc[0]
    assert row.phase == "Phase 2/Phase 3"
    assert "Drug B" in row.interventions and "Placebo" in row.interventions
    assert row.intervention_types == "DRUG, OTHER"


def test_parse_sorts_by_completion_date():
    df = parse_studies(FIXTURE)
    assert list(df.nct_id) == ["NCT00000003", "NCT00000001", "NCT00000002"]


def test_parse_dates_are_datetimes():
    df = parse_studies(FIXTURE)
    assert str(df["primary_completion"].dtype).startswith("datetime64")


# --------------------------------------------------------------- 2. robustness
def test_parse_empty_and_garbage():
    assert parse_studies([]).empty
    df = parse_studies([{}, {"protocolSection": {}}, {"unrelated": 1}])
    assert len(df) == 3  # rows survive, fields are None
    assert df["sponsor"].isna().all()


def test_parse_partial_record_missing_modules():
    study = make_study()
    del study["protocolSection"]["outcomesModule"]
    del study["protocolSection"]["armsInterventionsModule"]
    df = parse_studies([study])
    assert df.iloc[0]["primary_outcome"] is None
    assert df.iloc[0]["interventions"] == ""


def test_parse_bad_dates_coerce_to_nat():
    df = parse_studies([make_study(completion="not-a-date"),
                        make_study(nct="NCT00000009", completion="2027-13-45")])
    assert df["primary_completion"].isna().all()


def test_summaries_survive_missing_enrollment():
    df = parse_studies([make_study(enrollment=None),
                        make_study(nct="NCT00000009", enrollment=100)])
    board = sponsor_leaderboard(df)
    assert board.iloc[0]["planned_enrollment"] == 100
    assert headline_insights(df, "migraine")  # does not crash


# ---------------------------------------------------------------- 3. summaries
def test_sponsor_leaderboard_ordering_and_aggregation():
    df = parse_studies(FIXTURE)
    board = sponsor_leaderboard(df)
    assert board.iloc[0]["sponsor"] == "Acme Pharma"
    assert board.iloc[0]["trials"] == 2
    assert board.iloc[0]["planned_enrollment"] == 1100


def test_phase_mix_counts():
    mix = phase_mix(parse_studies(FIXTURE)).set_index("phase")["trials"]
    assert mix["Phase 3"] == 1 and mix["NA"] == 1
    assert mix.sum() == 3


def test_readout_timeline_by_year():
    timeline = readout_timeline(parse_studies(FIXTURE))
    counts = dict(zip(timeline.year, timeline.trials))
    assert counts == {2027: 2, 2028: 1}
    assert list(timeline.year) == sorted(timeline.year)


def test_upcoming_readouts_window_edges():
    df = parse_studies(FIXTURE)
    soon = upcoming_readouts(df, months=12, today=date(2026, 12, 28))
    assert list(soon.nct_id) == ["NCT00000003", "NCT00000001"]
    # The 24-month window also captures the Jan 2028 completion.
    assert len(upcoming_readouts(df, months=24, today=date(2026, 12, 28))) == 3
    # A window that ends before every completion returns nothing.
    assert upcoming_readouts(df, months=1, today=date(2026, 1, 1)).empty
    # Past completions are excluded.
    assert upcoming_readouts(df, months=24, today=date(2029, 1, 1)).empty


def test_headline_insights_content():
    lines = headline_insights(parse_studies(FIXTURE), "migraine")
    joined = " ".join(lines)
    assert "3 active migraine trials" in joined
    assert "Acme Pharma" in joined
    assert "No active" in headline_insights(parse_studies([]), "x")[0]


# ----------------------------------------------------------------- 4. API client
class _FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def test_fetch_paginates_until_no_token():
    pages = [
        {"studies": [make_study(nct="NCT00000001")], "nextPageToken": "tok2"},
        {"studies": [make_study(nct="NCT00000002")]},
    ]
    calls = []

    def fake_urlopen(req, timeout=None):
        calls.append(req.full_url)
        return _FakeResponse(json.dumps(pages[len(calls) - 1]).encode())

    with patch.object(trials.urllib.request, "urlopen", fake_urlopen):
        studies = trials.fetch_studies("migraine")
    assert len(studies) == 2 and len(calls) == 2
    assert "pageToken=tok2" in calls[1]
    query = urllib.parse.parse_qs(urllib.parse.urlparse(calls[0]).query)
    assert query["query.cond"] == ["migraine"]
    assert "RECRUITING" in query["filter.overallStatus"][0]


def test_fetch_single_page_no_token():
    payload = {"studies": [make_study()]}
    with patch.object(trials.urllib.request, "urlopen",
                      lambda req, timeout=None: _FakeResponse(
                          json.dumps(payload).encode())):
        assert len(trials.fetch_studies("schizophrenia")) == 1


# --------------------------------------------------------------------- 5. scale
def test_scale_five_thousand_studies():
    studies = [
        make_study(nct=f"NCT{i:08d}", sponsor=f"Sponsor {i % 50}",
                   phases=(f"PHASE{1 + i % 4}",), enrollment=100 + i % 900,
                   completion=f"{2027 + i % 4}-06-01")
        for i in range(5000)
    ]
    start = time.time()
    df = parse_studies(studies)
    board = sponsor_leaderboard(df)
    assert len(df) == 5000
    assert board["trials"].sum() <= 5000
    assert phase_mix(df)["trials"].sum() == 5000
    assert readout_timeline(df)["trials"].sum() == 5000
    assert time.time() - start < 10  # generous bound; typically <1s


if __name__ == "__main__":
    failures = 0
    for name, fn in sorted(dict(globals()).items()):
        if name.startswith("test_"):
            try:
                fn()
                print(f"PASS {name}")
            except AssertionError as exc:
                failures += 1
                print(f"FAIL {name}: {exc}")
    print(f"\n{failures} failure(s).")
    raise SystemExit(1 if failures else 0)
