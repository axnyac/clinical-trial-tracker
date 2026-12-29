# Clinical trial landscape tracker

A live competitive-landscape dashboard for a therapeutic area, built by
**Aanya Chakraborty** (UC Berkeley — Data Science, Neuroscience, Public
Health). Data comes from the **ClinicalTrials.gov API v2** at runtime — no
scraping, no stale snapshot.

**Migraine snapshot (Dec 28, 2026):** 340 active trials, 64
industry-sponsored. Filtering to industry phased drug trials leaves 39,
led by Pfizer (9) and AbbVie (7), with 26 in Phase 3 — a mature, crowded
market where differentiation, not first entry, is the game.

## What it does

- Fetches all active trials (recruiting / active / not-yet-recruiting) for
  any condition, with API pagination.
- Flattens the nested registry JSON into a tidy table: sponsor, phase,
  status, planned enrollment, start/primary-completion dates, interventions,
  primary outcome, and a link back to the registry record.
- **Sponsor leaderboard** (trials + planned enrollment), **phase mix**,
  **readout timeline** by year, and **near-term catalysts** (primary
  completion within 24 months).
- Auto-generated headline insights, CSV export, and filters for
  industry-only / phased-drug-only views.
- Companion to my migraine HEOR cost-effectiveness model: this tracker maps
  *who is competing*; the HEOR model asks *what the winner is worth*.

## Run it

```bash
pip install -r requirements.txt
streamlit run app.py          # dashboard
python trials.py migraine     # CLI summary for any condition
python tests/test_trials.py   # offline tests
```

## Caveats (the part that matters in an interview)

- Registry data is sponsor-reported: completion dates slip and enrollment
  is *planned*, not actual. One migraine registry study lists 212,880
  planned patients — a reminder to sanity-check outliers before quoting
  totals.
- Phase "NA" (243 of 340 migraine trials) is mostly device, behavioral, and
  observational work. The industry/phased filter is what turns a registry
  dump into a competitive landscape.
- A trial's existence ≠ a viable product: no efficacy, safety, or
  commercial data here. Next step: join FDA approval / label data and
  flag mechanism-of-action clusters (e.g. CGRP vs. gepants vs. devices).

## Resume bullets

- Built a live clinical-trial landscape tracker (Python, Streamlit,
  ClinicalTrials.gov API) covering sponsor activity, phase mix, planned
  enrollment, and 24-month readout catalysts for any therapeutic area.
- Analyzed the migraine pipeline (340 active trials; 39 industry phased
  drug trials led by Pfizer/AbbVie) and paired it with a HEOR
  cost-effectiveness model to connect competitive dynamics to value.
