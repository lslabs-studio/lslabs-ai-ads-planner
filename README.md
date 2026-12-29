# AI Ads Planner

**English** · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md)

**How much evidence is there for ChatGPT Ads in your market?** Check the [public campaign data](skills/lslabs-ai-ads-planner/data/cases.json) first. Then use your own costs and settled results to calculate how many orders would cover the spend.

The 2026-12-25 snapshot contains **214 reports from 173 source URLs**. Only **9** pair a click price with an order rate per click. Seven report zero. Both positive cases lack spend. Six of the nine cover ecommerce, none in Taiwan. These reports cannot forecast your return. [Inspect the denominators and sources](DATA.md).

## Try it offline

From the extracted project use Python 3.10+ with the standard library. The first command counts comparable reports. The second runs an invented Taiwan shop brief in a new folder.

```sh
python skills/lslabs-ai-ads-planner/scripts/cases.py --kind order --paired --format summary
python skills/lslabs-ai-ads-planner/scripts/strategy.py --example --out trial
```

**The sample needs 50 orders** to cover NT$30,000 at NT$600 contribution per order. Open `trial/plan.txt` to see the `hold` decision. Eligibility, tracking and a trial spending limit remain unconfirmed. Replace [the example](skills/lslabs-ai-ads-planner/examples/shop.json) with your own inputs. Keep `evidence.json` private.

## Install the commands

In a fresh virtual environment run the first line at the project root. Installation may fetch build tools. Run the remaining commands from any directory in that environment.

```sh
python -m pip install .
lslabs-ads-cases --kind signup --format csv
lslabs-ads-plan --example
lslabs-ads-benchmark --trade shop --budget 110 --margin 100 --spent 70 --results 1
```

In the last example one settled order contributes **USD 30 after advertising costs**. The unspent budget is USD 40. Spending the full USD 110 would require two orders to break even. [See how fees, leads and stop thresholds work](skills/lslabs-ai-ads-planner/strategy.md).

Only `--live` on the plan or benchmark commands requests the public LS-Labs page. Neither connects to an ad account. For ad drafts an optional AI host can follow [the Skill](skills/lslabs-ai-ads-planner/SKILL.md). The scripts check supplied data and copy.

**Already have a campaign CSV?** Open [the separate CSV viewer](tools/adsbench/index.html) locally after extracting the ZIP. It compares reports in English or Traditional Chinese. [See examples and the optional Node CLI](EXAMPLES.md).

[MIT code](LICENSE) · [CC BY 4.0 data](DATA.md) · [Privacy](SECURITY.md) · [Contributing](CONTRIBUTING.md)
