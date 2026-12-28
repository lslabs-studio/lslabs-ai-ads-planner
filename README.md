# AI Ads Planner

**English** · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md)

**How many orders would pay for your first ChatGPT Ads campaign?**

Give your AI agent a product, a budget and what you earn per order. Get two ads, a break-even target and a decision on what to test first.

## Try it on your business

Open this folder in Claude Code or Codex with **Python 3.10+**. Start with one message.

> I sell repairable commuter bags in Taiwan. My ad budget is NT$30,000. Each order leaves NT$600 before ads, with no other fees. Write two ChatGPT ads. Should I run them?

### What comes back

**50 extra orders to break even.** Keep the budget in reserve until you can track a paid order and set a limit for the first test.

| When someone asks… | Try this headline | Send them to |
|---|---|---|
| “Which bag will last through years of commuting?” | A commuter bag you can repair | Repair terms and eligible parts |
| “The zipper broke. Should I replace my bag?” | Replacing a work bag? | Bag comparison and repair options |

**Why wait?** Of 214 public reports in the sample, nine pair a click cost with an order rate. None covers ecommerce in Taiwan. A small test with a spending cap can answer what the published cases leave open.

## Run the numbers

```sh
python -B -X utf8 skills/lslabs-ai-ads-planner/scripts/strategy.py skills/lslabs-ai-ads-planner/examples/shop.json --offline --out trial
```

Read the decision in `trial/plan.txt`. Share the case counts in `trial/share.md`. Omit `--offline` to check for fresh data.

## Come back after the first orders

Give your agent the spend, fees and settled orders. Ask how many more sales the test needs and when to stop.

[How the math works](skills/lslabs-ai-ads-planner/strategy.md) · [Public data](DATA.md) · [More examples](EXAMPLES.md) · [Contribute](CONTRIBUTING.md) · [MIT](LICENSE) · [LS-Labs](https://lslabs.tw/en/)
