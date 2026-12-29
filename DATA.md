# Public ChatGPT Ads reports

The [JSON snapshot](skills/lslabs-ai-ads-planner/data/cases.json) is a dated selection by LS-Labs from its [public calculator](https://lslabs.tw/en/chatgpt-ads-calculator/). It was captured on **2026-12-25**. The newest publication is dated 2026-12-19. Exchange rates are dated 2026-12-18. There is no update schedule or guaranteed live feed.

## What can be compared

A pair requires a CPC value or range and an event rate **per click** in the same row. The final column requires a positive rate and reported spend within that subset.

| Event | Reports | Source URLs | Any rate | Rate per click | Pairs | Zero | Positive | Positive with spend |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Order | 30 | 27 | 13 | 11 | 9 | 7 | 2 | 0 |
| Lead | 65 | 54 | 36 | 35 | 34 | 11 | 23 | 21 |
| Signup | 15 | 14 | 5 | 5 | 5 | 1 | 4 | 4 |
| Action | 21 | 19 | 8 | 6 | 6 | 0 | 6 | 5 |
| Unspecified | 83 | 68 | 0 | 0 | 0 | 0 | 0 | 0 |

Across all 214 rows there are 173 distinct source URLs. A URL may cover several events. 152 rows have no published rate. 27 lack all five measures. They remain discoverable with their source links. Among the nine order pairs, six report ecommerce, four of those six have a zero rate and none names Taiwan. Only six of the seven zero-rate order pairs report spend. These are selected reports with different audiences, windows and attribution practices. A zero in a report cannot establish that a channel fails.

## Use the data alone

Read the JSON directly or run the standard-library script with Python 3.10+ from the project root. It never contacts a network service.

```sh
python skills/lslabs-ai-ads-planner/scripts/cases.py --format summary
python skills/lslabs-ai-ads-planner/scripts/cases.py --kind order --paired --industry shop
python skills/lslabs-ai-ads-planner/scripts/cases.py --market none --kind unknown --format summary
python skills/lslabs-ai-ads-planner/scripts/cases.py --kind action --format csv
```

Filters combine. Omit filters for the full set. `--market UK` matches GB. Use `none` for reports with no named market. `--kind` accepts `order`, `lead`, `signup`, `action` and `unknown`. The last three have no automatic order value. The CLI writes UTF-8 to standard output. For spreadsheet use, save CSV through a UTF-8 preserving shell or editor. The CSV writer prefixes formula-like text with an apostrophe. The JSON preserves the normalized text and exchange-rate table.

Market filters use exact source codes. A country may still appear in a regional group's notes. For instance, the Zoopa rows discussing Spain are coded `EU` in this collection. The separate CSV demonstration uses `ES` for a campaign's Spain targeting setting. Searching the collection for `ES` alone will miss these rows.

## How to read a row

- Follow `id` and `url` to the original report. `published` retains the supplied day or month. `by` records the source category. Check `note` before comparing `industry` or `market`. These fields describe reported targeting and context.
- `cpc`, `cpa` and `spend` are in the row's currency. The snapshot has 144 point click prices and 13 quoted intervals. We retain both original endpoints (`cpcLow` and `cpcHigh` in the source collection, `data-range` in the public table) in `cpc_range`, and leave `cpc` empty for ranges. For example, `heart-to-thriving-tw` reports TWD 30–50. The CSV exposes `cpc_low` and `cpc_high`.
- `ctr` and `rate` are fractions. Keep the event (`kind`) and denominator (`rate_base`) together. The chart supplies 57 rates per click and five per visit. A missing or null metric means unavailable for this comparison. Zero is a reported value.
- `rates` gives units of each currency per USD. Convert a price by dividing by the source rate and multiplying by the destination rate. The analysis uses both endpoints before flooring affordable clicks. A result that changes across the interval is indeterminate. Only the historical comparison uses the geometric midpoint, the square root of the product of the endpoints.

## Reuse

Credit **LS-Labs**, link the [source](https://lslabs.tw/en/chatgpt-ads-calculator/) and [CC BY 4.0 license](https://creativecommons.org/licenses/by/4.0/), and identify changes when redistributing the data. Rights in linked reports remain with their owners. The independent [code](LICENSE) uses the MIT license.

The [CSV viewer](tools/adsbench/index.html) opens with four rows reconstructed from [Zoopa’s published experiment](https://zoopa.es/en/geo-ai-visibility/chatgpt-ads-experiment-1124-euros/). Labels are shortened and targeting is coded ES or ALL. Tracking and attribution remain unknown. The [agency](examples/agency.csv) and [settled](examples/settled.csv) fixtures are synthetic.
