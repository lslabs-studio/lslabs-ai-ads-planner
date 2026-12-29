import contextlib
import io
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "skills" / "lslabs-ai-ads-planner" / "scripts"))
import benchmark

SHOP = ["--trade", "shop", "--currency", "TWD", "--budget", "30000", "--margin", "600", "--offline"]


def run(*argv):
    # main() sets the encoding of the real stdout, which a StringIO lacks.
    out = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
    with contextlib.redirect_stdout(out):
        benchmark.main(list(argv))
    out.seek(0)
    return json.loads(out.read())


def refused(*argv):
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        try:
            benchmark.read(list(argv))
        except SystemExit:
            return err.getvalue()
    return None


class Benchmark(unittest.TestCase):
    def test_stop_amount_is_the_first_spendable_unit_that_triggers_the_rule(self):
        for trade, close, margin, currency, results, before, trigger in [
            ("shop", "1", "100", "USD", "6", "1457.06", "1457.07"),
            ("education", "3.5", "100", "USD", "0", "85.71", "85.72"),
            ("education", "3.5", "500", "TWD", "0", "428", "429"),
            ("shop", "1", "10.20", "USD", "0", "30.59", "30.60"),
            ("shop", "1", "10.001", "KWD", "0", "30.002", "30.003"),
        ]:
            with self.subTest(currency=currency, trigger=trigger):
                args = ["--trade", trade, "--close", close, "--currency", currency,
                        "--budget", "5000", "--margin", margin, "--results", results]
                report = run(*args, "--spent", before)
                event = "order" if trade == "shop" else "lead"
                self.assertEqual(report["running"]["state"], "behind")
                self.assertEqual(report["running"][f"stop_at_unless_another_{event}_comes"], float(trigger))
                self.assertEqual(run(*args, "--spent", trigger)["running"]["state"], "stop")
                if results == "0":
                    self.assertEqual(report["trial"][f"stop_if_no_{event}_after_spending"], float(trigger))

    def test_missing_exact_market_code_does_not_rule_out_a_regional_report(self):
        report = run("--trade", "marketing", "--market", "ES", "--budget", "1000", "--margin", "500", "--close", "5")
        self.assertIn("exact", report["market_note"])
        self.assertIn("region", report["market_note"])
        self.assertNotIn("Check the country code", report["market_note"])

    def test_one_cent_loss_cannot_disappear_inside_a_rounded_average(self):
        result = run("--trade", "shop", "--budget", "1000000000", "--margin", "1",
                     "--spent", "999999999.01", "--results", "999999999")
        self.assertEqual(result["running"]["net_contribution"], -0.01)
        self.assertEqual(result["running"]["state"], "behind")
        leads = run("--trade", "software", "--close", "3", "--budget", "500", "--margin", "101", "--currency", "TWD")
        self.assertEqual(leads["where_you_land"]["one_lead_may_cost_in_ads"], 33)

    def test_ranged_click_price_cannot_win_on_a_single_midpoint(self):
        report = run("--trade", "software", "--close", "1", "--budget", "10000", "--margin", "10000", "--currency", "INR")
        self.assertEqual(report["where_you_land"]["sensitive_to_cpc_range"], ["clueless-company"])

    def test_actual_cost_uses_contribution_instead_of_the_full_budget_target(self):
        args = ["--trade", "shop", "--budget", "110", "--margin", "100", "--spent", "70", "--results", "1"]
        report = run(*args)
        unit = report["where_you_land"]
        self.assertEqual(unit["one_order_may_cost_in_ads"], 100)
        self.assertEqual(unit["max_blended_cost_per_event"], 100)
        self.assertEqual(unit["max_media_cost_per_event_at_target"], 55)
        self.assertEqual(report["running"]["state"], "ahead")
        self.assertEqual(report["running"]["net_contribution"], 30)
        self.assertEqual(run(*args, "--fee", "30")["running"]["net_contribution"], 0)
        losing = run(*args, "--fee", "30.01")["running"]
        self.assertEqual(losing["net_contribution"], -0.01)
        self.assertEqual(losing["state"], "behind")
        exceeded = run(*args, "--spent", "110.01")["running"]
        self.assertEqual(exceeded["overspend"], 0.01)
        self.assertEqual(exceeded["ad_budget_left"], 0)
        self.assertEqual(exceeded["state"], "budget exceeded")

    def test_stop_guard_uses_the_upper_tail_only_once_it_can_bind(self):
        with patch.object(benchmark, "most_plausible", side_effect=AssertionError("unused bound")):
            self.assertEqual([benchmark.stop_line(n, 1) for n in range(6)], [3, 5, 7, 9, 11, 13])
        self.assertAlmostEqual(benchmark.stop_line(6, 1), 14.5706188703)
        args = ["--trade", "shop", "--budget", "5000", "--margin", "100", "--results", "6"]
        self.assertEqual(run(*args, "--spent", "1457.06")["running"]["state"], "behind")
        self.assertEqual(run(*args, "--spent", "1457.07")["running"]["state"], "stop")

    def test_no_order_scenario_mixes_visits_with_click_denominators(self):
        result = run(*SHOP)
        self.assertEqual(result["published_figures"]["order_rate"]["count"], 11)
        self.assertEqual(result["published_figures"]["cost_per_click_TWD"]["count"], 144)
        self.assertEqual(result["coverage"]["positive_paired"], 2)
        self.assertEqual(result["coverage"]["positive_with_spend"], 0)

    def test_money_precision_and_close_validation_match_the_brief(self):
        for flags in [("--fee", "1.5"), ("--margin", "0.4"), ("--close", "2")]:
            self.assertTrue(refused(*SHOP, *flags))
        self.assertTrue(refused("--trade", "education", "--budget", "10", "--margin", "1", "--close", "0.8"))

    def test_default_never_needs_the_network_even_when_a_connection_exists(self):
        with patch("benchmark.urllib.request.urlopen", side_effect=AssertionError("offline")):
            got = run(*SHOP[:-1])
        self.assertFalse(got["source"]["live"])
        self.assertEqual(got["source"]["snapshot_taken"], "2026-12-25")
        self.assertIn("assumptions", got)

    def test_running_inputs_are_paired_and_reject_nonfinite_or_ambiguous_numbers(self):
        for extra in (
            ("--spent", "1"), ("--results", "0"), ("--spent", "nan", "--results", "0"),
            ("--fee", "5,2"), ("--budget", "0.001"), ("--cpc", "1e-325"), ("--rate", "2%%"),
            ("--results", "1", "--spent", "0"), ("--show", "-5"), ("--show", "500"),
            ("--fee", "29999.999"), ("--margin", "1,2,3"),
        ):
            self.assertTrue(refused(*SHOP, *extra), extra)

    def test_local_copy_is_usable_and_duplicate_or_invalid_snapshots_are_not(self):
        data, _ = benchmark.load("en", True)
        benchmark.validate_source(data)
        for patch_row in ({"rate": float("nan")}, {"currency": "XYZ", "cpc": 4},
                          {"id": data["cases"][1]["id"]}, {"url": "not a URL"}):
            with self.assertRaises(ValueError):
                benchmark.validate_source({**data, "cases": [{**data["cases"][0], **patch_row}] + data["cases"][1:]})
        with self.assertRaises(ValueError):
            benchmark.validate_source({**data, "rates": {**data["rates"], "USD": 0}})

    def test_live_refresh_errors_are_visible_and_fall_back_to_a_dated_copy(self):
        with patch("benchmark.urllib.request.urlopen", side_effect=OSError("temporary outage")):
            got = run(*SHOP[:-1], "--live")
        self.assertFalse(got["source"]["live"])
        self.assertIn("outage", got["source"]["why"])
        self.assertTrue(refused(*SHOP, "--live"))

    def test_refresh_requires_at_least_the_bundled_scope_and_currency_coverage(self):
        data, _ = benchmark.load("en", True)
        rates = {**data["rates"]}
        del rates["TWD"]
        rows = [dict(row, currency="USD") if row["currency"] == "TWD" else row for row in data["cases"]]
        for updated in ({"cases": rows, "rates": rates}, {**data, "cases": data["cases"][:-1]},
                        {**data, "rates": {**data["rates"], "date": "2025-10-01"}}):
            with patch("benchmark.urllib.request.urlopen", return_value=io.BytesIO(b"<html>")), \
                    patch("benchmark.parse", return_value=updated):
                selected, source = benchmark.load("en", False)
            self.assertFalse(source["live"])
            self.assertIn("TWD", selected["rates"])
            self.assertEqual(selected["cases"], data["cases"])


    def test_small_budgets_do_not_round_a_required_fractional_order_down(self):
        got = run(*SHOP, "--budget", "800", "--margin", "600", "--cpc", "100", "--rate", "18%")
        self.assertEqual(got["scenarios"]["your_price"]["whole_orders_needed"], 2)
        self.assertFalse(got["scenarios"]["your_price"]["whole_orders_covered_at_your_rate"])

    def test_fixed_prices_never_buy_more_clicks_than_the_media_budget(self):
        for budget, price, clicks in [("100", "170", 0), ("150", "60", 2), ("0.30", "0.10", 3)]:
            with self.subTest(budget=budget):
                row = run("--trade", "shop", "--budget", budget, "--margin", "100", "--cpc", price, "--rate", "50%")
                view = row["scenarios"]["your_price"]
                self.assertEqual(view["clicks"], clicks)
                self.assertEqual(view["pays_back_at_your_rate"], clicks == 3)
                self.assertEqual(view["whole_orders_covered_at_your_rate"], clicks == 3)
        self.assertTrue(refused(*SHOP, "--fee", "29999.994"))

    def test_one_break_even_definition_for_price_rate_and_published_cases(self):
        args = ["--trade", "shop", "--budget", "256", "--margin", "180", "--cpc", "2.56"]
        row = run(*args, "--rate", "1.5%")
        view = row["scenarios"]["your_price"]
        self.assertEqual(view["clicks"], 100)
        self.assertEqual(view["orders_at_your_rate"], 1.5)
        self.assertEqual(view["orders_needed"], 2)
        self.assertEqual(view["result_rate_needed"], "2%")
        self.assertFalse(view["pays_back_at_your_rate"])
        self.assertEqual(row["where_you_land"]["published_campaigns_that_would_pay_back_for_you"], "1 of 9")
        self.assertEqual(row["historical_calculator"]["scenarios"]["your_price"]["fractional_target"], 1.5)
        self.assertTrue(run(*args, "--rate", "2%")["scenarios"]["your_price"]["pays_back_at_your_rate"])

    def test_whole_clicks_are_floored_before_an_fx_rate_is_rounded(self):
        for args, expected in [
            (["--trade", "shop", "--currency", "USD", "--budget", "110700", "--margin", "165"], "2 of 9"),
            (["--trade", "education", "--currency", "SGD", "--budget", "18065.25",
              "--margin", "18065.25", "--close", "1"], "23 of 34"),
        ]:
            with self.subTest(args=args):
                result = run(*args)["where_you_land"]
                self.assertEqual(result["published_campaigns_that_would_pay_back_for_you"], expected)

    def test_the_displayed_minimum_rate_is_sufficient_when_reused(self):
        args = ["--trade", "shop", "--budget", "100", "--margin", "100", "--cpc", "30", "--rate"]
        row = run(*args, "33.33333333%")["scenarios"]["your_price"]
        self.assertFalse(row["pays_back_at_your_rate"])
        self.assertTrue(run(*args, row["result_rate_needed"])["scenarios"]["your_price"]["pays_back_at_your_rate"])

    def test_small_costs_and_rates_are_visible(self):
        row = run("--trade", "shop", "--budget", "500", "--margin", "250", "--cpc", "0.001", "--rate", "0.0004%")
        view = row["scenarios"]["your_price"]
        self.assertEqual(view["cost_per_click"], 0.001)
        self.assertEqual(view["result_rate_needed"], "0.0004%")
        self.assertTrue(view["pays_back_at_your_rate"])

    def test_close_rate_scales_whole_orders_and_fees_change_clicks_only(self):
        row = run("--trade", "education", "--budget", "110", "--fee", "10", "--margin", "100",
                  "--close", "2.5", "--cpc", "20", "--rate", "100%", "--spent", "10", "--results", "1")
        view = row["scenarios"]["your_price"]
        self.assertEqual(view["clicks"], 5)
        self.assertEqual(view["whole_orders_needed"], 2)
        self.assertEqual(view["leads_needed"], 5)
        self.assertEqual(row["running"]["leads_needed_to_pay_back"], 5)
        self.assertTrue(view["pays_back_at_your_rate"])

    def test_policy_check_does_not_invent_country_rules(self):
        info = run("--trade", "medical")
        self.assertIn("policy", info["restricted"].lower())
        self.assertNotIn("US", info["restricted"])

    def test_a_shop_gets_a_place_and_a_stopping_point(self):
        got = run(*SHOP)
        self.assertEqual(got["trial"]["stop_if_no_order_after_spending"], 1800)
        self.assertEqual(got["scenarios"]["middle_click"]["orders_needed"], 50)
        self.assertFalse(got["source"]["live"])

    def test_a_restricted_trade_gets_no_figures(self):
        self.assertEqual(set(run("--trade", "medical")), {"restricted", "check_the_current_policy"})

    def test_missing_facts_are_asked_for(self):
        self.assertIn("margin", refused("--trade", "shop", "--budget", "1000"))
        self.assertIn("close", refused("--trade", "education", "--budget", "1000", "--margin", "50"))
        self.assertIn("kind", refused("--trade", "other", "--budget", "1000", "--margin", "50"))

    def test_a_bare_2_is_not_taken_for_a_rate(self):
        self.assertIn("2%", refused(*SHOP, "--rate", "2"))

    def test_more_profit_never_makes_fewer_campaigns_pay_back(self):
        wins = [int(run(*SHOP[:7], str(margin), "--offline")["where_you_land"]["published_campaigns_that_would_pay_back_for_you"].split()[0]) for margin in (300, 3000, 9000, 25000)]
        self.assertEqual(wins, sorted(wins))

    def test_a_running_campaign_is_read(self):
        self.assertEqual(run(*SHOP, "--spent", "1800", "--results", "0")["running"]["state"], "stop")
        self.assertEqual(run(*SHOP, "--spent", "1500", "--results", "10")["running"]["state"], "grow")

    def test_nobody_is_told_to_spend_more_than_there_is(self):
        got = run("--trade", "marketing", "--market", "UK", "--currency", "GBP", "--budget", "3000", "--fee", "500", "--margin", "4000", "--close", "5", "--spent", "900", "--results", "2", "--offline")
        self.assertEqual(got["running"]["stop_at_unless_another_lead_comes"], 2500)
        self.assertEqual(got["running"]["leads_when_the_budget_ends_at_this_pace"], 5.6)
        self.assertNotIn("market_note", got)
        self.assertEqual(got["closest_campaigns"][0]["market"], "GB")

    def test_an_unknown_market_is_pointed_out(self):
        self.assertIn("ZZ", run(*SHOP, "--market", "ZZ")["market_note"])

    def test_a_broken_page_is_not_trusted(self):
        with self.assertRaises(ValueError):
            benchmark.parse("<html><form data-rates='{}'></form></html>")


if __name__ == "__main__":
    unittest.main()
