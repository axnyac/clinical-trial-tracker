"""Offline tests for parsing/summaries. Run: python tests/test_trials.py"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from trials import (  # noqa: E402
    headline_insights,
    parse_studies,
    phase_mix,
    sponsor_leaderboard,
    upcoming_readouts,
)

FIXTURE = [
    {
        "protocolSection": {
            "identificationModule": {"nctId": "NCT00000001", "briefTitle": "Drug A in migraine"},
            "statusModule": {
                "overallStatus": "RECRUITING",
                "startDateStruct": {"date": "2026-01-15"},
                "primaryCompletionDateStruct": {"date": "2027-06-01"},
            },
            "sponsorCollaboratorsModule": {
                "leadSponsor": {"name": "Acme Pharma", "class": "INDUSTRY"}
            },
            "designModule": {"phases": ["PHASE3"], "enrollmentInfo": {"count": 800}},
            "armsInterventionsModule": {
                "interventions": [{"name": "Drug A", "type": "DRUG"}]
            },
            "outcomesModule": {
                "primaryOutcomes": [{"measure": "Change in monthly migraine days"}]
            },
        }
    },
    {
        "protocolSection": {
            "identificationModule": {"nctId": "NCT00000002", "briefTitle": "Device study"},
            "statusModule": {"overallStatus": "RECRUITING"},
            "sponsorCollaboratorsModule": {
                "leadSponsor": {"name": "State University", "class": "OTHER"}
            },
            "designModule": {"phases": ["NA"], "enrollmentInfo": {"count": 50}},
        }
    },
]


def test_parse():
    df = parse_studies(FIXTURE)
    assert len(df) == 2
    row = df[df.nct_id == "NCT00000001"].iloc[0]
    assert row.phase == "Phase 3" and row.sponsor == "Acme Pharma"
    assert row.enrollment == 800
    assert "Drug A" in row.interventions
    assert row.url.endswith("NCT00000001")


def test_summaries():
    df = parse_studies(FIXTURE)
    assert sponsor_leaderboard(df).iloc[0]["trials"] == 1
    assert set(phase_mix(df)["phase"]) == {"Phase 3", "NA"}
    soon = upcoming_readouts(df, months=24, today=__import__("datetime").date(2026, 12, 28))
    assert list(soon.nct_id) == ["NCT00000001"]
    assert headline_insights(df, "migraine")


def test_empty():
    assert parse_studies([]).empty
    assert "No active" in headline_insights(parse_studies([]), "x")[0]


if __name__ == "__main__":
    for name, fn in sorted(dict(globals()).items()):
        if name.startswith("test_"):
            fn()
            print(f"PASS {name}")
    print("All tests passed.")
