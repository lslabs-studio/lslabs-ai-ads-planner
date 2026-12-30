# Compare like with like

Begin with one reporting period, one level and mutually exclusive campaign rows. Group the data in your source report first. A campaign label should identify a unique slice for a market and currency. The app cannot detect hidden overlap or recover the actual location of a click from a campaign setting.

## Prepare the input

CSV in UTF-8, up to 2 MB, 128 columns and 5,000 rows. Fields use a period as the decimal mark and no currency symbols. Quote commas, line breaks and thousands separators. Double embedded quotes. Header names are lowercased, and spaces or hyphens become underscores.

| Columns | Values |
|---|---|
| `campaign` | A unique local label, up to 240 characters. Replace customer names. |
| `market`, `currency` | Two or three letters for a targeting setting such as ES or ALL, three for currency such as EUR. Validate the codes in your export. |
| `spend`, `clicks` | Nonnegative spend with up to six decimals and a whole click count. Zero clicks contribute spend to the total. |
| `start_date`, `end_date`, `level` | Optional. If dates are included, supply both as YYYY-MM-DD. Use one range and one reporting level for all rows. |
| `event`, `results` | A single `order`, `lead` or `qualified_lead` metric with a whole count. An empty value is unknown. Type 0 only after checking. |
| `conversions` | A combined count forces `mixed` and cannot supply CPA. Do not fill both results and conversions. |
| `tracking` | `on`, `off` or `unknown`. Only use on when the event has been verified. |
| `age_hours` | Hours since the latest eligible exposure in the row. Use the end of the interval as a conservative reference. |
| `click_days`, `view_days` | Actual click window (7, 14, 30) and view window (0, 1). Leave unknown settings blank. |

The five required fields accept common alternatives such as `Campaign name`, `Country`, `Currency`, `Ad spend`, `Clicks` and `活動名稱,市場,幣別,花費,點擊次數`. For custom headers, open **Match columns**. Check the names that will be kept. A missing market or currency must be supplied explicitly. Only the five mapped fields and recognized optional fields survive **Prepare CSV**. Unrecognized date, event or tracking fields need to be renamed first.

**Save mapping** produces a local JSON file containing column names and fixed codes. Apply it to the next matching export with `--map`. Reconfirm fixed codes if the source changes. The [agency mapping](../examples/agency.json) corresponds to [this synthetic report](../examples/agency.csv). Its conversions are mixed and no result cost is calculated.

When preparing a mapped CSV, rename cells beginning with a spreadsheet formula marker such as `=`, `+`, `-` or `@`. Leading whitespace and Unicode formatting characters do not remove the warning. The viewer can still read original campaign labels directly for comparison. Treat every export as private text and inspect it before opening it in a spreadsheet.

## Interpret the comparison

The blended CPC divides all spend in the selected currency by all clicks in that currency. The focus is a subset. The multiplier is focus CPC divided by blended CPC. A zero denominator or no separate scope gives no multiplier. These populations overlap. This comparison does not estimate a causal lift.

A cost per result needs the same event, matching known windows, confirmed tracking and a count on every selected row. The checker waits until `max(click_days, view_days) × 24 + 48` hours have elapsed. This conservative buffer is a review convention based on [OpenAI's measurement guide](https://help.openai.com/en/articles/20001214-measuring-campaign-performance-in-ads-manager). It cannot verify ingestion, conversions, tracking quality or the final report. A settled zero is a comparable count but has no finite cost per result.

## Command line

Use `node review.mjs --help`. A filename or `-` loads your data. Without a file the public example selects ES. With a file, choose `--market ES` for a subset. Supply `--currency EUR` for a mixed-currency input. The browser starts with the first row's currency and lets you change it. No exchange rates are applied to your report.

```sh
node review.mjs examples/settled.csv --market US --require-results
node review.mjs examples/settled.csv --require-results
```

In the fixture the first command returns 0 with USD 40 per order. The second returns 3 because an additional campaign has no tracking. Exit 2 means invalid input. Without `--require-results` a valid CPC-only comparison returns 0. A confirmed zero passes the count check, while its CPA stays blank. `--format template` outputs the full public example. The browser downloads an empty header template. Both accept the same data.

## Before sharing

The private JSON report includes labels, counts, amounts and market codes. The PNG and Markdown summaries omit those details and show only the number of included rows, comparison ratio and limitations. Small groups and ratios can still disclose sensitive information. [Back to the overview](../README.md)
