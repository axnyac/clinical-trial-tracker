# Clinical trial tracker — product notes

I'm Aanya. I built the first version of this on Dec 28, 2026. This page is
me writing down what it's for, who it's for, and what I'd build next, the
way a product manager would. The code is the proof I can build it. This is
the proof I thought about why.

## The problem

If you're doing business development, market access, or consulting work in
pharma, one of the first questions is always: who else is working on this,
how far along are they, and when do we find out if it worked?

That information is public. It's all on ClinicalTrials.gov. But the registry
is built for looking up one trial at a time, not for seeing a whole
competitive landscape. So people end up clicking through hundreds of records
by hand, or paying for a database subscription to get a view that should
take thirty seconds.

## Who it's for

- A BD or strategy analyst scoping a therapeutic area before a meeting
- A consultant starting a new client project who needs the landscape fast
- A student or researcher who wants to know which companies are actually
  active in an area, not just who talks about it

Not for patients looking for a trial to join. The registry already does
that better, and getting that wrong has real consequences.

## What it does today

Search a condition, get every active trial from the live ClinicalTrials.gov
API, flattened into one row per trial. Then: most active sponsors, phase
breakdown, expected primary completions by year, and the trials finishing
in the next 24 months. Filter to industry-sponsored only, or to trials with
an actual phase. CSV download if you want to take it into Excel.

Example, migraine on Dec 28, 2026: 340 active trials, 64 industry-sponsored,
39 industry drug trials with a phase. Pfizer led with 9, AbbVie had 7, and
26 of the 39 were Phase 3. Crowded, late-stage. That one paragraph is the
product working.

## How I'd know it's working

I don't have real users yet, so these are the numbers I'd watch, not
numbers I have:

- Time to first insight: search to "here's who matters" in under a minute
- Return use: does someone come back for a second condition?
- Export rate: CSV downloads per session, because that means it fed into
  real work
- Trust: do people click through to the registry page to verify? Some
  verification is healthy. Verifying everything means the summaries aren't
  earning trust yet.

## What I'd build next, in order

1. **Saved watchlists with change alerts.** The landscape question isn't
   one-time. A new Phase 3 start or a completion date slipping by a year is
   the actual news. This turns a lookup tool into a habit.
2. **Sponsor comparison view.** Pick two companies, see their pipelines in
   the area side by side. This is the slide people actually make.
3. **Readout calendar export.** Upcoming primary completions as a calendar
   feed, so catalysts land where people already plan.
4. **Better sponsor cleanup.** Registry sponsor names are messy ("Pfizer"
   vs subsidiaries). Normalizing them makes the leaderboard honest.

What I'm deliberately not building: patient matching, efficacy predictions,
or anything that reads results data. The registry's completion dates slip
and enrollment is planned, not actual. I'd rather be a trustworthy map of
who's doing what than a shaky oracle.

## Risks and honest limits

- All data is sponsor-reported. Records can be stale or wrong.
- "Active" status lags reality; a trial can be dead before the registry
  says so.
- Big pharma already pays for Citeline/IQVIA-type tools. The wedge here is
  speed, price (free), and being good enough for the first pass — not
  replacing those databases for a team that lives in them.

## Why I built it

My other project is a HEOR model asking whether a migraine treatment is
worth its price. This one asks who the competitors are. Together they're
the two halves of how I think about pharma: the science landscape and the
value story. I want to build products in healthcare, and this is me
practicing in public.
