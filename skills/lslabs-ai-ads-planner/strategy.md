# Campaign brief and calculations

Start with [shop.json](examples/shop.json). Use Python 3.10+ from the Skill directory. Choose a new output folder.

```sh
python scripts/strategy.py --example --out rehearsal
python scripts/strategy.py my-brief.json
```

The example needs 50 extra orders to recover TWD 30,000 at TWD 600 per order. Its allocation is `hold`. No local case in the bundled data pairs a click price with an ecommerce order rate in Taiwan.

## Input

- Set `offer`, a two-letter `market`, a `trade` from [the Skill guide](SKILL.md), `currency` and `kind` (`order` or `lead`). The event is explicit in the brief. Choose a three-letter currency code with a rate in the selected data.
- `budget` covers the full campaign, including `fee` and media already `spent`. The fixed fee is committed in full. Use zero only for a known zero. Use whole units for TWD and JPY, up to three decimals for KWD, two for other supported currencies. Each amount is at most one billion currency units.
- `margin` is contribution per order before ads, after non-ad variable costs. For leads, `close` is the average leads required per order, at least 1 with up to six decimals. For example 2.5 means five leads for two orders. Use null for an unknown margin or lead ratio. An order requires one event.
- `risk_cap` is an explicit cumulative limit on media exposure including past media spend. Use null if unknown. `availability` and `tracking` should be `verified` only with confirmed account, policy and market access and a tracking test for this event. Otherwise use `unknown`. For past spend include `events`, an integer between zero and one billion or null for unmeasured. Set `settled` to true only after verifying event identity, attribution windows and processing delay.
- Each of two to four `ideas` has a distinct `intent`, context `hint`, `headline`, `body`, `landing`, supporting `evidence` and an `exclude` example for reviewers. Use nonempty text up to 800 characters per field. Only the body permits line breaks. Review claims, landing pages and any platform limits separately.

## Three different cost questions

| Question | Calculation |
|---|---|
| What would recover a cost? | Round cost divided by margin up to whole orders. Multiply by leads per order when applicable, then round up to whole events. |
| How much can one event contribute? | Margin divided by events per order. Display the blended cost ceiling rounded down to the currency unit of account. |
| What can be paid for media at the full target? | Divide budget less fixed fees by the whole-event target. Round down to the smallest currency unit. |

For USD 110 budget and USD 100 margin, the full target is two orders at USD 55 media each. One settled order after USD 70 spend contributes **USD 30 after costs** when the fee is zero. With a USD 30.01 fixed fee that same order leaves a USD 0.01 shortfall. A lead count can meet an assumed target while actual sales remain unknown. Net contribution therefore stays null for leads.

`progress` uses settled results and the cost already incurred. `economics` uses the original budget. `trial` includes the fee, past spend and the proposed additional test. If allowed, the test amount is the smaller of remaining budget and unused risk limit. It is divided equally across ideas, with residual minor units assigned in input order. This is a comparison ceiling. The tool neither predicts delivery nor allocates money in an account.

Missing checks, an unresolved result, ongoing lead verification, a cost shortfall or an exhausted limit keep the trial on hold. Overspend remains visible as a separate amount. Reserve and test stay nonnegative.

## Optional benchmark model

Fixed-price scenarios floor the clicks affordable after fees. Only rates per click can pair with CPC. For a range, both endpoints must reach the target. If only one endpoint does, the result is uncertain. We report source URLs separately because reports can share a source. The `historical_calculator` section illustrates older rounding, fractional targets and geometric midpoint rules on the selected sample.

The benchmark's `trial` and `running` labels are separate from the brief's risk checks. They assume a constant event rate per unit of cost and independent Poisson counts. With `n` events the upper stop multiple is the smaller of `3 + 2n` and the one-sided 99% Poisson upper mean. The linear bound always wins through five events. At six the upper mean is about 14.5706. The first media threshold also uses historical floors of USD 25, TWD 360, JPY 2,500 or the USD equivalent in another currency. They are calculator assumptions only.

The displayed media stop threshold rounds up to the first currency unit that triggers the rule after deducting fees. For six orders at USD 100 contribution with no fees this is USD 1,457.07. The budget can end first. Budget exhaustion takes precedence in the label. The legacy field `one_order_may_cost_in_ads` (or its lead equivalent) is an alias for `max_blended_cost_per_event`, including fees.

The illustrative `grow` label requires at least three events and coverage at the one-sided lower mean using a 0.2% tail. Above 1,000 events the code uses square-root approximations. Repeated checks and changing campaign conditions invalidate a simple fixed-sample interpretation. These labels have no demonstrated predictive accuracy or platform authority.
