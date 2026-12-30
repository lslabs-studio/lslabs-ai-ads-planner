# Contribute a data correction or calculation check

A small counterexample with a known answer is a valuable contribution. Start with the [settled example](examples/settled.csv). Provide a tiny invented CSV and calculate the expected totals by hand. Include a control with a different currency, missing event, zero result or attribution window. If you add a column mapping, explain the source label, units and retained fields. For a public data correction include a source URL, date and the exact metric that changed.

## Reproduce locally

Use Python 3.10+ and Node.js 22.13+ in the 22.x line or Node.js 24. From the extracted project root, these runtime checks need no dependency installation.

```sh
python -m unittest discover -s tests
node --test "tests/*.test.mjs"
node review.mjs examples/settled.csv --market US --require-results
node scripts/standalone.mjs review-build.html
```

Use new output paths. Open the generated HTML offline. Check both languages, a narrow screen, an invalid input and the corrected case. A visual fix should include before and after evidence. Use only invented data or material you have permission to redistribute.

## Run the development checks

Start in a fresh virtual environment outside the checkout. From the project root, install the development dependencies and build the source archive and wheel.

```sh
python -m pip install "ruff==0.17.6" "build>=1.2,<2"
ruff check --ignore-noqa .
npm ci --ignore-scripts --no-audit
npm test
python -m build
python -m pip install --no-index --find-links dist --pre lslabs-ai-ads-planner
```

`npm test` runs ESLint, duplication checks, Knip, the repository quality gate and the Node suite. A Git checkout with a fetched default branch can also run `node scripts/smell-gate.mjs --base origin/main`. Try all three [installed commands](README.md) from outside the checkout. The Python package includes the data, scripts, example and Skill. The viewer and Node CLI ship with the source tree.

For Python development, use `python -m pip install -e .` in a separate virtual environment. The editable package points at the original Skill directory. Edit the scripts and data there. A normal wheel includes that directory as `lslabs_ads`.

When changing the [snapshot](DATA.md), retain the original URLs, date precision, exchange rates, click-price endpoints and event denominators. Recompute coverage by event and update all four introductory guides together. A new data version must remain distinguishable from a local fallback. Tests use bundled data and simulated transport failures. No account or live page is needed.

## Submit the smallest useful change

Open a case with the current version, exact steps, observed output, desired outcome and a nearby passing control. Keep client materials private. Add a test first, then change the relevant rule. Document any intentional limitation. A pull request should explain which false positives or missed cases it might introduce.

Code contributions use the [MIT license](LICENSE). Read [data attribution](DATA.md) before proposing data changes. [Privacy and responsible reporting](SECURITY.md) · [Back to the product](README.md).
