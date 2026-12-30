# AI Ads Planner changes

## 0.5.0-rc.1 · Unreleased

- Inspect the dated data alone. Export JSON or CSV with event denominators and CPC range endpoints. Both positive order pairs lack reported spend.
- Both planning commands default to the bundled data. Add `--live` to request a public refresh. Use `--example` on the plan command for an offline check.
- Separate incurred costs, whole-order targets and trial caps. Include fixed fees in settled progress. Distinguish unknown counts and overspend. Accept fractional average lead ratios.
- Install local Python commands from source. Direct script paths still work. The separate browser viewer moved to [tools/adsbench/index.html](tools/adsbench/index.html). The Node CLI remains `review.mjs`. Formula-like text is refused when preparing mapped CSV.
- In benchmark JSON, `trial.clicks_by_then` replaces the old visitors count. The trial projection names the 75th percentile explicitly. The scenario field `published_click_rates_meeting_target_at_this_price` counts hypothetical matches.

## 0.4.2

New English, Traditional Chinese, Simplified Chinese and Japanese guides walk through the same campaign decision.

## 0.4.1

Chat Ads Planner is now AI Ads Planner. Install the complete lslabs-ai-ads-planner folder and keep the earlier chat-ads-planner folder outside active skill directories. This release covers ChatGPT Ads. Existing data and budget calculations are unchanged.

## 0.4.0

Renamed ChatGPT Ads Benchmark to Chat Ads Planner. Use `chat-ads-planner` for new installations. Keep the old folder outside your skills directory if you need to roll back. Existing results remain readable.

## 0.3.0

Add an agent-prepared strategy, matched-source counts, creative tests and a cumulative risk ceiling.

## 0.2.0 · Release candidate

Add a browser comparison with explicit denominators, reusable column mapping, tracking and time-window checks, and PNG or Markdown summaries. Add a command line for repeated CSV reviews.

The optional Python Skill now defaults to the 25 December 2026 data snapshot. Use `--live` for a refresh. Running inputs require both spend and a result count. At a fixed price the scenario now rounds affordable clicks down after fees, counts required whole orders and applies the same test to paired reports. `historical_calculator` keeps the old fractional estimates separate.

[Quick start](README.md) · [How to report a case](CONTRIBUTING.md)
