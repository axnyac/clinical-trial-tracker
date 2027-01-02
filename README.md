# Clinical trial tracker

I'm Aanya, a sophomore at UC Berkeley (data science, neuroscience, and
public health). I built this to see who is actually running trials in a
given area, what phase they're in, and when results are supposed to come
out. It pulls live data from the ClinicalTrials.gov API every time it
runs, so there's no saved snapshot going stale in the repo.

For migraine on Jan 1, 2027, there were 339 active trials and 64 of
them were industry-sponsored. If you filter down to industry drug trials
that have an actual phase, you get 39. Pfizer had the most with 9, AbbVie
had 7, and 26 of the 39 were in Phase 3. So it's a crowded space and
most of the action is late-stage, which is kind of what I expected.

Breaking those 39 down by mechanism is more interesting. Gepants were
the biggest class with 15 trials, but they came from only 2 sponsors
(Pfizer 9, AbbVie 6), so that class is basically a duopoly. CGRP
monoclonal antibodies had 6 trials, all Phase 3 or 4. Another 15 landed
in "Other / not classified" from 11 different sponsors -- mostly novel
code-named drugs my rules don't recognize yet. So the known classes are
concentrated and late-stage, and the fragmented part is where the new
mechanisms are hiding.

## What it does

- Grabs every active trial for a condition (recruiting, active but not
  recruiting, not yet recruiting, that sort of thing). The API only
  returns so many at a time, so it follows the pagination token until it
  has all of them.
- The registry JSON is nested and annoying to read, so it flattens each
  trial into one row: sponsor, phase, mechanism, status, planned
  enrollment, dates, interventions, primary outcome, and a link back to
  the registry page.
- Shows the most active sponsors, how the trials break down by phase,
  expected primary completions by year, and which trials finish in the
  next 24 months.
- Buckets each trial by mechanism of action (CGRP monoclonal antibodies,
  gepants, ditans, botulinum toxin, devices) using rules on the
  intervention names, and shows trials, sponsor count, and late-stage
  count per class. The rules are migraine-specific and conservative on
  purpose: a -gepant suffix counts as a gepant, but a -mab suffix does
  not automatically mean CGRP, so novel antibodies stay in "Other / not
  classified" instead of inflating a class they might not belong to.
  One label per trial, so the class counts add up to the total.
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

22 tests, all offline (`python -m pytest tests/ -q`, CI runs them on
every push). They cover parsing the registry JSON, records with missing
or messed-up fields, the summary tables, the mechanism rules (including
placebo arms and novel drugs staying unclassified), pagination with a
mocked API response, and a 5,000-study run to make sure nothing falls
over at scale.
