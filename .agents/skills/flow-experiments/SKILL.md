---
name: flow-experiments
description: Design or evaluate matched Google Flow ad tests in plain language. Use for Veo versus Omni, hook or format matrices, batch credit estimates, campaign scorecards and creative performance analysis.
---

# Compare Flow creatives

Plan and analyze offline. Only generate if requested, using flow-video for individual jobs and flow-reels for editing. An experiment request alone does not authorize publishing or media spend.

## Build a fair test

1. Define a decision, primary metric, audience, placement and measurement window. For a hook test hold the body, voice, offer and CTA fixed. For a model test match the action, prompt, duration used in the edit, audio track, overlays and cut times. Record any differences, including retakes. If each style has its own script and voice, report results for the whole creative concept.
2. Give each edit an ID. Example for five formats with five Veo hooks each and the first two repeated on Omni, run the bundled script from this skill directory. Run it for the user with an available Python 3 interpreter, passing arguments separately. It works offline. Use a fresh file per platform and audience.

   `python3 scripts/scorecard.py review.csv --formats POV Tabletop Street Screen Story --hooks 5 --paired 2`

   This yields 25 Veo and 10 Omni rows with ten matched pairs. Replace hook numbers with the actual lines in a working copy. In a spreadsheet, format M through O as percentages and P as currency. Use a consistent currency in K. Keep unknown values blank. If formulas import as text, calculate from the counts below.
3. Budget unique source jobs, including shared footage once per model. Example at a verified 3 credits/second, ten 8-second hooks plus fifteen 7-second inserts cost at most 555 credits, with 24 per job. A 600-credit ceiling leaves 45 for authorized repairs. Never assume that quote or any free tier applies to another account. Check readiness, model and current quote first. Respect both the host limit and user caps.
4. Keep a ledger of job ID, edit IDs, model variant, prompt, seconds, quote, submission and local file times, result and QC. Reserve the maximum **before** submitting each job. Count failed and uncertain attempts against the limit unless a refund is confirmed. Start with one approved sample per format. Recover existing files with flow-check. Never duplicate a pending job, change the spending limit or substitute another model to finish a batch.

## Read the result

- Separate first-pass success, retakes, median time from submission to local file and quoted credits per usable edit from ad results. Compare equivalent source jobs. Record queue, account, priority and duration differences.
- Use 3-second views / impressions for early attention, completions / starts for retention, clicks / impressions for CTR and spend / qualified leads for acquisition. Keep zero denominators blank, flag spend without leads, and check that the platform supplies each event. Never substitute a 2-second view for a 3-second view.
- Compare within each pair first, then sum numerators and denominators across the matched subset. Exclude unpaired variants from the model comparison. Keep platforms separate. Shared footage introduces dependence. Flag small samples, uneven delivery and missing tracking. Without live results recommend the next controlled test and leave winner fields blank.
