# Clinical trial tracker

I'm Aanya, a sophomore at UC Berkeley (data science, neuroscience, and
public health). I built this to see who is actually running trials in a
given area, what phase they're in, and when results are supposed to come
out. It pulls live data from the ClinicalTrials.gov API every time it
runs, so there's no saved snapshot going stale in the repo.

For migraine on Dec 28, 2026, there were 340 active trials and 64 of
them were industry-sponsored. If you filter down to industry drug trials
that have an actual phase, you get 39. Pfizer had the most with 9, AbbVie
had 7, and 26 of the 39 were in Phase 3. So it's a crowded space and
most of the action is late-stage, which is kind of what I expected.

## What it does

- Grabs every active trial for a condition (recruiting, active but not
  recruiting, not yet recruiting, that sort of thing). The API only
  returns so many at a time, so it follows the pagination token until it
  has all of them.
- The registry JSON is nested and annoying to read, so it flattens each
  trial into one row: sponsor, phase, status, planned enrollment, dates,
  interventions, primary outcome, and a link back to the registry page.
- Shows the most active sponsors, how the trials break down by phase,
  expected primary completions by year, and which trials finish in the
  next 24 months.
- You can filter to industry-sponsored trials only, or drop the ones with
  no phase (those are mostly device, behavioral, or observational
  studies). There's also a CSV download.
- This goes with my migraine HEOR model. This one is about who the
  competitors are, that one is about whether a treatment is worth its
  price.

One caveat: this is all sponsor-reported registry data. Completion dates
slip, enrollment numbers are planned rather than actual, and sometimes a
record is just wrong. I wouldn't make a real decision off this alone.

## Run it

```bash
pip install -r requirements.txt
streamlit run app.py          # dashboard
python trials.py migraine     # quick summary in the terminal
python tests/test_trials.py   # offline tests
```

## Testing

16 tests, all offline (`python -m pytest tests/ -q`, CI runs them on
every push). They cover parsing the registry JSON, records with missing
or messed-up fields, the summary tables, pagination with a mocked API
response, and a 5,000-study run to make sure nothing falls over at scale.
