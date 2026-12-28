import json
import subprocess
import sys
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[1] / "skills/lslabs-ai-ads-planner"


def plan(**changes):
    spec = json.loads((BASE / "examples/shop.json").read_bytes())
    result = subprocess.run([sys.executable, "-B", str(BASE/"scripts/strategy.py"), "-", "--offline"],
                            input=json.dumps({**spec, **changes}), capture_output=True, text=True, encoding="utf8")
    if result.returncode:
        raise ValueError(result.stderr)
    return json.loads(result.stdout)


class Strategy(unittest.TestCase):
    def test_paired_not_market_proof(self):
        data = plan()
        self.assertEqual(data["evidence"]["paired"], 9)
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
