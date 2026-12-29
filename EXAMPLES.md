# Campaign reports and budget examples

[Back to the project](README.md)

## Optional report viewer

![Campaign CSV review showing the overall and Spain-targeted click costs](docs/preview.png)

### Try the public case

Extract the ZIP and open [tools/adsbench/index.html](tools/adsbench/index.html). This separate viewer compares existing reports. Switch between Spain and all campaigns. In [Zoopa’s published experiment](https://zoopa.es/en/geo-ai-visibility/chatgpt-ads-experiment-1124-euros/), the campaign without country limits accounted for 5,338 of 5,966 clicks. Spain-targeted rows spent €807.63 on 628 clicks. The split is by targeting setting. Actual visitor locations and causal impact remain unknown.

**Import CSV** to try your own report. Match renamed columns, review the prepared rows and select a market. The file stays in this tab. No API, login or account connection.

```csv
campaign,market,currency,spend,clicks
Local,ES,EUR,210.00,150
International,ALL,EUR,100.00,1000
```

Use one period, level and currency at a time. Remove totals and overlapping rows. The tool divides total spend by total clicks. It keeps unknown, untracked, pending, mixed and confirmed zero outcomes separate. [See what can and cannot be compared](docs/report.md).

## Repeat last week's comparison

With Node.js 22.13+ or 24, save a column mapping once and apply it to another file. Both examples below run in the extracted folder without installing anything.

```sh
node review.mjs examples/agency.csv --map examples/agency.json --market ES
node review.mjs examples/settled.csv --market US --require-results
```

The second fixture has USD 200 spend, 100 clicks and 5 confirmed orders in the selected group. It reports USD 2 per click and USD 40 per order. Remove the market filter and a row with tracking off blocks the result comparison. Use **Preview summary** for a PNG or Markdown note without campaign labels, market names or currency amounts. Review the ratio before posting.

## Compare an idea with published cases

The [benchmark command](skills/lslabs-ai-ads-planner/SKILL.md) uses a dated snapshot of 214 campaign reports. Use Python 3.10+ from the root or copy the entire `skills/lslabs-ai-ads-planner` directory into your Skill host.

```sh
python skills/lslabs-ai-ads-planner/scripts/benchmark.py --trade shop --market TW --currency TWD --budget 30000 --margin 600
```

This scenario needs **50 whole orders**. Of 13 reports giving an order rate, 11 use clicks as the denominator and nine of those also give a click cost. **0 of those 9** cover the scenario threshold. This small, self-selected sample spans trades and markets. It cannot predict a new campaign or tell you to spend. Check the [data dates and license](DATA.md).

For a boundary case, use `--trade shop --budget 256 --margin 180 --cpc 2.56 --rate 1.5%`. At a fixed click cost the budget buys 100 clicks. The expected 1.5 orders fall short of the two whole orders needed (2%). One of nine paired reports clears this threshold at its own price and rate. Each calculation uses the original click price and the snapshot exchange rates before rounding down. The displayed minimum percentage rounds up so it can be reused. Only `historical_calculator` uses the original fractional target.

The benchmark command defaults to offline. Explicit `--live` reads the public calculator and reports any fallback. Using an AI host may send your prompt to that host. No tool in this project changes bids or budgets.

Build the one-file browser tool with `node scripts/standalone.mjs comparison.html`. [Tests](CONTRIBUTING.md) · [Data handling](SECURITY.md) · [Changes](CHANGELOG.md) · [MIT code](LICENSE) · [CC BY 4.0 data](DATA.md) · [LS-Labs calculator](https://lslabs.tw/en/chatgpt-ads-calculator/)
