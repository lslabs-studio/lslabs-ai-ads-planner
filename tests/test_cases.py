import csv
import io
import json
import subprocess
import sys
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[1] / "skills/lslabs-ai-ads-planner"
sys.path.insert(0, str(BASE / "scripts"))
import benchmark
import cases


def catalogue(*args):
    command = [sys.executable, str(BASE / "scripts/cases.py"), *args]
    return subprocess.run(command, check=True, capture_output=True, text=True, encoding="utf-8").stdout


class CampaignData(unittest.TestCase):
    def test_standalone_json_retains_source_and_license_without_the_repository(self):
        snapshot = json.loads(cases.SNAPSHOT.read_text(encoding="utf-8"))
        self.assertEqual(snapshot["license"], cases.LICENSE)
        self.assertEqual(snapshot["source"], cases.SOURCE)

    def test_documented_denominators_match_rows_in_each_category(self):
        data = cases.bundled()
        guide = (BASE.parents[1] / "DATA.md").read_text(encoding="utf-8")
        fields = ("reports", "source_urls", "with_rate", "click_rates", "paired",
                  "zero_paired", "positive_paired", "positive_with_spend")
        for kind in (*cases.KINDS, None):
            counts = cases.coverage([row for row in data["cases"] if row["kind"] == kind])
            line = " | ".join([kind.title() if kind else "Unspecified", *(str(counts[k]) for k in fields)])
            self.assertIn(f"| {line} |", guide.splitlines())

    def test_spreadsheet_exports_leave_plain_labels_unchanged_and_escape_formulas(self):
        for value in ["  =1", "@name", "+1", "-amount", "＝1", "\ufeff＋1", "\u200b=1"]:
            self.assertEqual(cases.spreadsheet_cell(value), "'" + value)
        self.assertEqual(cases.spreadsheet_cell("Coupon + tax"), "Coupon + tax")
        self.assertEqual(cases.spreadsheet_cell(0), 0)

    def test_absent_market_and_unknown_event_are_queryable_separately(self):
        missing = json.loads(catalogue("--market", "none", "--format", "summary"))
        self.assertEqual(missing["coverage"]["reports"], 78)
        british = json.loads(catalogue("--market", "UK", "--format", "summary"))
        self.assertEqual(british["coverage"]["reports"], 3)

    def test_show_sample_size_without_requiring_budget_or_agent(self):
        report = json.loads(catalogue())
        self.assertEqual(report["coverage"]["reports"], 214)
        self.assertEqual(report["coverage"]["source_urls"], 173)
        self.assertEqual(report["coverage"]["no_measures"], 27)
        self.assertEqual(report["coverage"]["without_rate"], 152)
        self.assertEqual(report["coverage"]["unspecified_kind"], 83)
        self.assertEqual(report["coverage"]["range_prices"], 13)
        self.assertEqual(report["taken"], "2026-12-25")
        self.assertEqual(report["rates"]["date"], "2026-12-18")
        self.assertIn("CC BY 4.0", report["license"])

    def test_non_order_events_can_be_filtered_without_inferring_sales(self):
        for kind, total, paired in [("signup", 15, 5), ("action", 21, 6), ("unknown", 83, 0)]:
            self.assertEqual(len(json.loads(catalogue("--kind", kind))["cases"]), total)
            self.assertEqual(len(json.loads(catalogue("--kind", kind, "--paired"))["cases"]), paired)
        selection = json.loads(catalogue("--kind", "order", "--paired", "--industry", "shop"))
        self.assertEqual(len(selection["cases"]), 6)
        self.assertEqual(sum(row["rate"] == 0 for row in selection["cases"]), 4)
        self.assertEqual(json.loads(catalogue("--market", "TW", "--kind", "order", "--paired"))["cases"], [])

    def test_csv_has_source_urls_and_range_endpoints_without_invented_prices(self):
        rows = list(csv.DictReader(io.StringIO(catalogue("--format", "csv"))))
        self.assertEqual(len(rows), 214)
        self.assertEqual(len({row["id"] for row in rows}), 214)
        self.assertTrue(all(row["url"].startswith("http") for row in rows))
        row = next(r for r in rows if r["id"] == "heart-to-thriving-tw")
        self.assertEqual([row["cpc"], row["cpc_low"], row["cpc_high"]], ["", "30", "50"])

    def test_validate_ranges_and_denominators_before_drawing_scenarios(self):
        db, _ = benchmark.load("en", True)
        point = next(r for r in db["cases"] if r["cpc"] and r["rate"] is not None)
        for patch in [{"cpc": None, "cpc_range": [8, 1]}, {"cpc_range": [1, 3]},
                      {"rate_base": "display"}, {"rate_base": None}, {"cpc": 0}]:
            with self.assertRaises(ValueError):
                benchmark.validate_case({**point, **patch}, db["rates"])

    def test_live_parser_preserves_source_ranges_and_denominators(self):
        row = {"attrs": {"data-case": "example", "data-plot": "rate cpc", "data-kind": "lead",
                         "data-rate": "0.01", "data-base": "visit", "data-when": "2026-06-01"},
               "range": [30, 50], "facts": {}, "name": "Store", "what": "", "url": "https://example.org"}
        parsed = benchmark.tidy(row)
        self.assertEqual(parsed["cpc_range"], [30, 50])
        self.assertIsNone(parsed["cpc"])
        self.assertEqual(parsed["rate_base"], "visit")
