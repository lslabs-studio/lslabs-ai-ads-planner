import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

BASE = Path(__file__).resolve().parents[1] / "skills/lslabs-ai-ads-planner"
sys.path.insert(0, str(BASE / "scripts"))
import strategy


def example():
    return json.loads((BASE / "examples/shop.json").read_bytes())


def plan(**changes):
    spec = example()
    result = subprocess.run([sys.executable, "-B", str(BASE/"scripts/strategy.py"), "-", "--offline"],
                            check=False, input=json.dumps({**spec, **changes}), capture_output=True, text=True, encoding="utf8")
    if result.returncode:
        raise ValueError(result.stderr)
    return json.loads(result.stdout)


class Strategy(unittest.TestCase):
    def test_unknown_tracking_is_not_settled_financial_progress(self):
        for tracking in ("unknown", "off"):
            result = plan(spent=70, events=1, settled=True, tracking=tracking)
            self.assertIsNone(result["progress"])
            self.assertIn("verify_event_tracking", result["allocation"]["gates"])

    def test_default_offline_and_explicit_refresh_fallback(self):
        with patch("urllib.request.urlopen", side_effect=AssertionError("offline")):
            self.assertFalse(strategy.plan(example())["source"]["live"])
        with patch("urllib.request.urlopen", side_effect=OSError("outage")):
            self.assertIn("outage", strategy.plan(example(), offline=False)["source"]["why"])

    def test_progress_includes_actual_fees_instead_of_unspent_budget(self):
        inputs = {"currency": "USD", "budget": 110, "margin": 100, "spent": 70, "events": 1,
                  "settled": True, "tracking": "verified", "availability": "verified", "risk_cap": 110}
        result = plan(**inputs)
        self.assertEqual(result["economics"]["max_blended_cost_per_event"], 100)
        self.assertEqual(result["economics"]["max_media_cost_per_event_at_target"], 55)
        self.assertEqual(result["progress"]["net_contribution"], 30)
        self.assertEqual(result["allocation"]["test"], 40)
        loss = plan(**inputs, fee=30.01)
        self.assertEqual(loss["progress"]["net_contribution"], -0.01)
        self.assertIn("review_cost_above_break_even", loss["allocation"]["gates"])
        over = plan(**{**inputs, "spent": 110.01})
        self.assertEqual(over["allocation"]["overspend"], 0.01)
        self.assertEqual(over["allocation"]["reserve"], 0)
        self.assertEqual(over["allocation"]["test"], 0)
        self.assertIn("budget_exceeded", over["allocation"]["gates"])

    def test_average_leads_per_order_round_up_only_after_multiplication(self):
        inputs = {"kind": "lead", "close": 2.5, "margin": 100, "budget": 210, "tracking": "verified",
                  "availability": "verified", "risk_cap": 100}
        report = plan(**inputs)
        self.assertEqual(report["economics"]["events"], 8)
        self.assertEqual(report["economics"]["max_blended_cost_per_event"], 40)
        self.assertEqual(report["trial"]["events"], 3)
        after = plan(**inputs, spent=50, events=5, settled=True)
        self.assertIsNone(after["progress"]["net_contribution"])
        self.assertIn("verify_downstream_orders", after["allocation"]["gates"])
        for close in (0.8, True, -1):
            with self.assertRaises(ValueError):
                plan(**{**inputs, "close": close})

    def test_copy_can_wrap_but_control_characters_and_empty_text_are_refused(self):
        ideas = example()["ideas"]
        ideas[0]["body"] = "Top line\nSecond line"
        self.assertEqual(plan(ideas=ideas)["groups"][0]["body"], ideas[0]["body"])
        for bad in ["  \n", "text\x00control", "a\x1b[31m", "a" * 801]:
            ideas[0]["body"] = bad
            with self.assertRaises(ValueError):
                plan(ideas=ideas)

    def test_range_only_reports_keep_both_prices_and_uncertainty(self):
        result = plan(kind="lead", close=1, margin=350, budget=1000, currency="INR")
        row = next(row for row in result["scenarios"] if row["id"] == "clueless-company")
        self.assertEqual(row["cpc_range"], [45, 66])
        self.assertIsNone(row["cpc"])
        self.assertEqual(row["clicks_range"], [15, 22])
        self.assertIsNone(row["clicks"])
        report = plan(kind="lead", close=1, margin=10000, budget=10000, currency="INR")
        row = next(row for row in report["scenarios"] if row["id"] == "clueless-company")
        self.assertIsNone(row["covers"])
        self.assertEqual(report["evidence"]["sensitive_to_cpc_range"], 1)

    def test_paired_not_market_proof(self):
        data = plan()
        self.assertEqual(data["evidence"]["paired"], 9)
        self.assertEqual(data["evidence"]["source_urls"], 173)
        self.assertEqual(data["evidence"]["event_sources"], 27)
        self.assertEqual(data["evidence"]["positive_paired"], 2)
        self.assertEqual(data["evidence"]["positive_with_spend"], 0)
        self.assertEqual(data["evidence"]["zero_paired"], 7)
        self.assertEqual(data["evidence"]["same_trade"], 6)
        self.assertEqual(data["evidence"]["click_rates"], 11)
        self.assertEqual(data["evidence"]["matched"], 0)
        self.assertEqual(data["economics"]["orders"], 50)
        self.assertEqual(data["allocation"]["test"], 0)

    def test_balanced(self):
        result = plan(fee=101, spent=229, tracking="verified", settled=True, events=1,
                      availability="verified", risk_cap=5000)
        a = result["allocation"]
        self.assertEqual(a["reserve"] + sum(a["cells"]) + 101 + 229, 30000)
        self.assertLessEqual(a["test"], 5000)
        self.assertGreater(a["test"], 0)

    def test_trial_economics(self):
        example = plan(fee=500, risk_cap=4000, tracking="verified", availability="verified")
        self.assertEqual(example["trial"]["orders"], 8)
        self.assertEqual(example["trial"]["media_limit"], 4000)
        self.assertEqual(example["trial"]["media_ceiling_per_event"], 500)
        self.assertIsNone(plan()["trial"])

    def test_missing_evidence(self):
        self.assertIsNone(plan(margin=None)["economics"])
        self.assertEqual(plan(spent=350, events=None)["allocation"]["test"], 0)
        self.assertEqual(plan(kind="lead", close=4)["economics"]["events"], 200)
        with self.assertRaises(ValueError):
            plan(spent=30001)
