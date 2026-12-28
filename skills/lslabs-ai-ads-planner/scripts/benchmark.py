#!/usr/bin/env python3
"""Place one business among published ChatGPT ads campaigns. Standard library only.

The main estimates use fixed prices and whole orders. The historical section reproduces
the LS-Labs calculator. Read the bundled snapshot by default, or use --live to refresh
the public page without sending your inputs.
"""
import argparse
import json
import math
import re
import sys
import urllib.request
from datetime import date
from decimal import Decimal
from urllib.parse import urlsplit
from html.parser import HTMLParser
from pathlib import Path

PAGES = {"en": "https://lslabs.tw/en/chatgpt-ads-calculator/", "zh-TW": "https://lslabs.tw/chatgpt-ads-calculator/"}
SNAPSHOT = Path(__file__).resolve().parent.parent / "data" / "cases.json"
SLACK = 1e-9
FEWEST_CASES = 100  # A page with fewer campaigns than this was not read properly.
ENOUGH = 5  # Fewer campaigns than this have no middle worth naming.

# Default event and industry in the case collection. Eligibility is not inferred here.
TRADES = {
    "shop": ("order", "shop"), "restaurant": ("order", None), "beauty": ("order", None), "travel": ("order", "travel"),
    "education": ("lead", "education"), "homeservice": ("lead", "homeservice"), "software": ("lead", "software"),
    "marketing": ("lead", "marketing"), "other": (None, None),
}
RESTRICTED = ("medical", "supplement", "legal", "finance", "single-property", "alcohol-tobacco-lottery")
POLICY = "https://openai.com/policies/ad-policies/"
MINIMUM = {"TWD": 360, "USD": 25, "JPY": 2500}  # Historical scenario floors from the calculator, never a current platform requirement.
CENTS = {"TWD": 0, "JPY": 0}
TELLER = {"own": "the advertiser", "client": "the agency that ran it", "openai": "OpenAI", "study": "a study of many advertisers"}


class Page(HTMLParser):
    """Reads the rates and the campaign rows of the calculator page."""

    def __init__(self):
        super().__init__()
        self.rates, self.cases, self.row = None, [], None
        self.field, self.term = None, ""

    def handle_starttag(self, tag, attrs):
        of = dict(attrs)
        if "data-rates" in of:
            self.rates = json.loads(of["data-rates"])
        if tag == "tbody" and "data-case" in of and "data-when" in of:
            self.row = {"attrs": of, "name": "", "what": "", "facts": {}, "url": "", "range": None}
        if self.row is None:
            return
        if "data-range" in of:
            self.row["range"] = [float(end) for end in of["data-range"].split()]
        if tag == "b" and not self.row["name"]:
            self.field = "name"
        elif tag == "span" and not self.row["what"]:
            self.field = "what"
        elif tag in ("dt", "dd"):
            self.field = tag
            if tag == "dt":
                self.term = ""
        elif tag == "a" and of.get("href", "").startswith("http") and not self.row["url"]:
            self.row["url"] = of["href"]

    def handle_data(self, data):
        if self.row is None or not self.field:
            return
        if self.field == "dt":
            self.term += data
        elif self.field == "dd":
            self.row["facts"][self.term] = self.row["facts"].get(self.term, "") + data
        else:
            self.row[self.field] += data

    def handle_endtag(self, tag):
        if tag in ("b", "span", "dt", "dd"):
            self.field = None
        if tag == "tbody" and self.row:
            self.cases.append(tidy(self.row))
            self.row = None


def tidy(row):
    of = row["attrs"]
    plot = of.get("data-plot", "").split()
    def number(name):
        return float(of[f"data-{name}"]) if f"data-{name}" in of else None

    note = next((text for term, text in row["facts"].items() if term in ("Note", "注意")), "")
    ends = row["range"] if "cpc" in plot else None
    price = number("cpc") if "cpc" in plot else None
    if ends and (len(ends) != 2 or not 0 < ends[0] <= ends[1]):
        raise ValueError("invalid CPC range")
    return {
        "id": of["data-case"], "name": row["name"], "sells": row["what"], "market": of.get("data-market"),
        "industry": of.get("data-industry"), "kind": of.get("data-kind"), "by": of.get("data-by"),
        "published": of.get("data-when"), "currency": of.get("data-currency"),
        # One price, or the middle of a published range on a scale of equal steps.
        "cpc": math.sqrt(ends[0] * ends[1]) if ends else price,
        "ctr": number("ctr") if "ctr" in plot else None, "rate": number("rate") if "rate" in plot else None,
        "spend": number("spend"), "cpa": number("cpa"), "note": note, "url": row["url"],
    }


def valid_measure(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and 0 <= value <= 1e12


def validate_case(row, rates):
    if not isinstance(row, dict) or not all(isinstance(row.get(k), str) and row[k] for k in ("name", "url", "id", "published")):
        raise ValueError("missing campaign fields")
    stamp = row["published"]
    if not re.fullmatch(r"\d{4}-\d{2}(-\d{2})?", stamp):
        raise ValueError("invalid publication date")
    date.fromisoformat(stamp + "-01" if len(stamp) == 7 else stamp)
    link = urlsplit(row["url"])
    if link.scheme not in ("https", "http") or not link.hostname:
        raise ValueError("missing campaign source")
    if any(row.get(k) is not None for k in ("cpc", "spend", "cpa")) and row.get("currency") not in rates:
        raise ValueError("missing conversion rate")
    for key in ("cpc", "rate", "cpa", "ctr", "spend"):
        number = row.get(key)
        if number is not None and (not valid_measure(number) or (key in ("rate", "ctr") and number > 1)):
            raise ValueError(f"invalid {key}")


def validate_source(data):
    rates, cases = data["rates"], data["cases"]
    if not isinstance(cases, list) or len(cases) < FEWEST_CASES:
        raise ValueError("too few campaigns")
    if not isinstance(rates, dict) or "USD" not in rates or not isinstance(rates.get("date"), str):
        raise ValueError("missing exchange rate table")
    date.fromisoformat(rates["date"])
    for key, value in rates.items():
        if key != "date" and (not valid_measure(value) or value < 1e-9):
            raise ValueError("bad conversion factor")
    for case in cases:
        validate_case(case, rates)
    if len({case["id"] for case in cases}) != len(cases):
        raise ValueError("repeated campaign ID")
    if not any(case["cpc"] for case in cases):
        raise ValueError("no CPC values")
    for event in ("order", "lead"):
        if not any(c["kind"] == event and c["rate"] is not None for c in cases):
            raise ValueError(f"missing {event} rates")
    return data


def parse(html):
    page = Page()
    page.feed(html)
    if not page.rates or len(page.cases) < FEWEST_CASES:
        raise ValueError(f"the page gave {len(page.cases)} campaigns")
    return validate_source({"rates": page.rates, "cases": page.cases})


def load(lang, offline):
    problem = "bundled snapshot"
    if not offline:
        try:
            request = urllib.request.Request(PAGES[lang], headers={"User-Agent": "lslabs-ai-ads-planner"})
            with urllib.request.urlopen(request, timeout=15) as answer:
                page = answer.read(8_000_001)
                if len(page) > 8_000_000:
                    raise ValueError("unexpectedly large response")
                found = parse(page.decode("utf-8"))
            return found, {"live": True, "page": PAGES[lang]}
        except (OSError, ValueError, TypeError, KeyError, OverflowError) as error:
            problem = str(error)
    found = validate_source(json.loads(SNAPSHOT.read_text(encoding="utf-8")))
    return found, {"live": False, "why": problem, "snapshot_taken": found["taken"], "page": PAGES[lang]}


# --- the calculator's arithmetic ---------------------------------------------------------------

def at_most(orders, mean):
    term, total = -mean, math.exp(-mean)
    for i in range(1, orders + 1):
        term += math.log(mean) - math.log(i)
        total += math.exp(term)
    return min(1.0, total)


def turning(low, high, below):
    for _ in range(60):
        middle = (low + high) / 2
        if below(middle):
            low = middle
        else:
            high = middle
    return high


def least_plausible(orders):
    if orders > 1000:
        return orders - 2.878 * math.sqrt(orders)
    return turning(0, orders, lambda mean: 1 - at_most(orders - 1, mean) < 0.002)


def most_plausible(orders):
    if orders > 1000:
        return orders + 2.326 * math.sqrt(orders) + 2.5
    return turning(orders, 2 * orders + 9, lambda mean: at_most(orders, mean) > 0.01)


def stop_line(orders, worth):
    return min(3 + 2 * orders, most_plausible(orders)) * worth


def plan(ask, cpc, unit):
    budget, fee, margin, close = ask.budget, ask.fee, ask.margin, ask.close
    media = round(budget - fee, 2)
    clicks = math.floor(media / cpc + 0.5)
    raw = max((budget - unit / 2) / margin, 1) * close
    need = math.ceil(raw * 10 - SLACK) / 10 if raw < 10 else math.ceil(raw - SLACK)
    return {"media": media, "clicks": clicks, "need": need, "need_rate": need / clicks if clicks else math.inf, "worth": margin / close * media / budget}


def judge(spent, orders, worth, limit):
    if spent >= limit - SLACK:
        return "stop"
    if orders >= 3 and spent / least_plausible(orders) <= worth:
        return "grow"
    return "ahead" if orders and spent / orders <= worth + SLACK else "behind"


def quantile(values, share):
    place = (len(values) - 1) * share
    below = math.floor(place)
    above = min(below + 1, len(values) - 1)
    return values[below] + (values[above] - values[below]) * (place - below)


# --- the answer --------------------------------------------------------------------------------

def money(value, currency):
    if 0 < abs(value) < 0.01:
        return value
    return round(value, 0 if value >= 100 and CENTS.get(currency, 2) == 0 else 2)


def percent(share):
    return f"{share * 100:.10g}%"


def spread(values, show):
    values = sorted(values)
    if not values:
        return {"count": 0}
    if len(values) < ENOUGH:
        return {"count": len(values), "lowest": show(values[0]), "highest": show(values[-1])}
    return {"count": len(values), "lower_quarter": show(quantile(values, 0.25)), "middle": show(quantile(values, 0.5)), "upper_quarter": show(quantile(values, 0.75))}


def running(ask, base, first, kind, currency):
    """What the money spent so far says. `spent` is ad spend only, like the prices of a click."""
    media, worth, limit = base["media"], base["worth"], max(first, stop_line(ask.results, base["worth"]))
    state = "budget spent" if ask.spent >= media - SLACK else judge(ask.spent, ask.results, worth, limit)
    return {
        "state": state, "too_early_to_call_it_a_success": ask.results < 3,
        f"stop_at_unless_another_{kind}_comes": money(min(limit, media), currency), "ad_budget_left": money(max(0, media - ask.spent), currency),
        f"paid_per_{kind}": money(ask.spent / ask.results, currency) if ask.results else None,
        f"{kind}s_when_the_budget_ends_at_this_pace": round(ask.results * media / ask.spent, 1) if ask.spent else None, f"{kind}s_needed_to_pay_back": base["need"],
    }


def one_each(cases):
    """One campaign from each source, the first of them."""
    seen = {}
    for case in cases:
        seen.setdefault(case["url"], case)
    return list(seen.values())


def brief(case, into, currency):
    keep = {key: case[key] for key in ("name", "sells", "market", "industry", "published", "by", "note", "url") if case[key] and case[key] != "none"}
    keep["by"] = TELLER.get(case["by"], case["by"])
    if case["cpc"]:
        keep[f"cost_per_click_{currency}"] = money(into(case["cpc"], case["currency"]), currency)
    if case["rate"] is not None:
        keep[f"{case['kind']}_rate"] = percent(case["rate"])
    if case["spend"]:
        keep[f"ad_spend_{currency}"] = money(into(case["spend"], case["currency"]), currency)
    return keep


def net_media(ask):
    return Decimal(str(ask.budget)) - Decimal(str(ask.fee))


def fixed_price(ask):
    """Budget includes fees. Only net media buys clicks, gross budget must be recovered."""
    orders = math.ceil(Decimal(str(ask.budget)) / Decimal(str(ask.margin)))
    events = math.ceil(orders * Decimal(str(ask.close)))
    media = net_media(ask)
    return {
        "media": media, "orders": orders, "need": events,
        "worth": float(media) / events,
    }


def affordable(media, price):
    return int(Decimal(str(media)) // Decimal(str(price)))


def case_clicks(media, case, rates, currency):
    """Use the source price. A rounded converted CPC can lose a whole click at a boundary."""
    origin = Decimal(str(rates[case["currency"]]))
    target = Decimal(str(rates[currency]))
    cost = Decimal(str(case["cpc"]))
    return int((media * origin) // (cost * target))


def threshold_rate(events, clicks):
    if not clicks:
        return "no affordable click"
    if events > clicks:
        return "more than one result per click"
    # Display a sufficient rate even for a recurring decimal. Use more places for tiny rates.
    digits = max(8, len(str(clicks)) - len(str(events)) + 2)
    scale = 10 ** digits
    whole = (events * 100 * scale + clicks - 1) // clicks
    return f"{whole // scale}.{whole % scale:0{digits}d}".rstrip("0").rstrip(".") + "%"


def reaches(clicks, rate, target):
    return clicks * Decimal(str(rate)) >= target


def show_scenario(ask, base, cpc, alike):
    clicks = affordable(base["media"], cpc)
    events = base["need"]
    reached = sum(reaches(clicks, case["rate"], events) for case in alike)
    view = {
        "cost_per_click": cpc, "clicks": clicks, f"{ask.kind}s_needed": events,
        "whole_orders_needed": base["orders"], "event_count_for_whole_orders": events,
        "result_rate_needed": threshold_rate(events, clicks),
        "published_campaigns_that_reached_it": f"{reached} of {len(alike)}",
    }
    if ask.rate is not None:
        covered = reaches(clicks, ask.rate, events)
        view[f"{ask.kind}s_at_your_rate"] = float(clicks * Decimal(str(ask.rate)))
        view["pays_back_at_your_rate"] = covered
        view["whole_orders_covered_at_your_rate"] = covered
    return view


def historical(ask, looks, both):
    unit = 10 ** -CENTS.get(ask.currency, 2)
    plans = {name: plan(ask, cpc, unit) for name, cpc in looks.items()}
    values = next(iter(plans.values()))
    price_limit = values["media"] / values["need"]
    old = sum(row["rate"] * price_limit >= price - SLACK for row, price in both)
    return {
        "method": "Legacy comparison only. Nearest click, fractional targets and continuous price assumptions.",
        "scenarios": {name: {"rounded_clicks": row["clicks"], "fractional_target": row["need"]}
                      for name, row in plans.items()},
        "cases_meeting_legacy_target": f"{old} of {len(both)}",
    }


def click_prices(ask, paid):
    if ask.cpc:
        return {"your_price": ask.cpc}
    prices = sorted(price for _, price in paid)
    looks = {name: quantile(prices, share) for name, share in
             (("cheap_click", 0.25), ("middle_click", 0.5), ("dear_click", 0.75))}
    near = sorted(price for case, price in paid if case["market"] == ask.market)
    if len(near) >= ENOUGH:
        looks[f"middle_click_in_{ask.market}"] = quantile(near, 0.5)
    return looks


def answer(ask, found):
    rates, cases, currency = found["rates"], found["cases"], ask.currency
    def into(value, of):
        return value if of == currency else value / rates[of] * rates[currency]

    kind, industry = ask.kind or TRADES[ask.trade][0], TRADES[ask.trade][1]
    paid = [(case, into(case["cpc"], case["currency"])) for case in cases if case["cpc"]]
    prices = sorted(price for _, price in paid)
    alike = [case for case in cases if case["kind"] == kind and case["rate"] is not None]
    looks = click_prices(ask, paid)
    base = fixed_price(ask)
    scenarios = {name: show_scenario(ask, base, price, alike) for name, price in looks.items()}
    both = [(case, into(case["cpc"], case["currency"])) for case in alike if case["cpc"]]
    wins = [case for case, _ in both
            if reaches(case_clicks(base["media"], case, rates, currency), case["rate"], base["need"])]
    base["media"] = float(base["media"])
    first = max(MINIMUM.get(currency, into(25, "USD")), stop_line(0, base["worth"]))
    fits = first <= base["media"] + SLACK
    later = {n: max(first, stop_line(n, base["worth"])) for n in (1, 2, 3)}
    shares = sorted(case["rate"] for case in alike)
    usual = ask.cpc or looks.get(f"middle_click_in_{ask.market}", looks.get("middle_click"))
    visitors = affordable(min(first, base["media"]), usual)
    out = {
        "assumptions": {
            "comparison": "Published scenarios only. Reporting windows, markets, and tracking can differ.",
            "trial": "The historical calculator uses trial floors and model-based labels. Verify current terms separately.",
            "counts": "Fixed price per click. Round clicks down after fees. Round orders up against the total budget, then round required leads up.",
            "interpretation": "A rate gives an expected count. Meeting a whole-order target does not guarantee any sales.",
            "legacy": "Only historical_calculator uses the old rounded and fractional assumptions.",
            "running": "Labels describe a scenario, not a spending instruction. Only use settled results from one event.",
        },
        "where_you_land": {
            f"one_{kind}_may_cost_in_ads": money(base["worth"], currency),
            "published_campaigns_that_would_pay_back_for_you": f"{len(wins)} of {len(both)}",
            "reading": "too few campaigns to judge" if len(both) < ENOUGH else "none" if not wins else "a minority" if len(wins) * 2 < len(both) else "half or more",
            "the_ones_that_would": [{"name": case["name"], "trade": case["industry"], "url": case["url"]} for case in one_each(sorted(wins, key=lambda case: case["industry"] != industry))[:3]],
            "of_them_in_the_same_trade": f"{sum(case['industry'] == industry for case in wins)} of {sum(case['industry'] == industry for case, _ in both)}" if industry else None,
            f"campaigns_without_a_single_{kind}": f"{sum(share == 0 for share in shares)} of {len(shares)}",
            "compared_with": f"every published campaign that counts {kind}s, in all trades and countries. {len(shares)} give a rate, {len(both)} of them a click price too.",
        },
        "scenarios": scenarios,
        "historical_calculator": historical(ask, looks, both),
        "trial": {
            f"stop_if_no_{kind}_after_spending": money(first, currency) if fits else None, "fits_the_budget": fits,
            "visitors_by_then": visitors, f"{kind}s_by_then_at_a_good_published_rate": round(visitors * quantile(shares, 0.75), 1),
            "then_stop_at": {f"{n} {kind}{'s' if n > 1 else ''}": money(line, currency) if line <= base["media"] else "the budget ends first" for n, line in later.items()} if fits else None,
        },
        "published_figures": {
            f"cost_per_click_{currency}": spread(prices, lambda value: money(value, currency)),
            f"{kind}_rate": spread(shares, percent),
        },
    }
    if ask.market:
        out["published_figures"][f"cost_per_click_in_{ask.market}"] = spread([price for case, price in paid if case["market"] == ask.market], lambda value: money(value, currency))
        if all(case["market"] != ask.market for case in cases):
            out["market_note"] = f"No campaign names the market {ask.market}. Check that it is a two-letter code, such as GB, DE or TW; EU covers several countries in Europe."
    if ask.spent is not None:
        out["running"] = running(ask, base, first, kind, currency)
    # A campaign with figures to compare comes before one without, then trade, then country.
    def near(case):
        return (case["cpc"] is None and case["rate"] is None, case["industry"] != industry,
                case["kind"] != kind or case["rate"] is None, case["market"] != ask.market)

    relevant = [case for case in cases if (industry and case["industry"] == industry) or case["market"] == ask.market or case in alike]
    ranked = sorted(sorted(relevant, key=lambda case: case["published"], reverse=True), key=near)
    out["closest_campaigns"] = [brief(case, into, currency) for case in one_each(ranked)[:ask.show]]
    return out


def share(text):
    if not re.fullmatch(r"(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)%?", text):
        raise argparse.ArgumentTypeError("write a percentage as 2% or 0.02")
    value = Decimal(text.removesuffix("%")) / (100 if text.endswith("%") else 1)
    if not 0 <= value <= 1:
        raise argparse.ArgumentTypeError("write a percentage as 2% or 0.02")
    return value


def amount(text):
    if not re.fullmatch(r"(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\.[0-9]{1,6})?", text):
        raise argparse.ArgumentTypeError("use a decimal point and up to six decimal digits")
    value = float(text.replace(",", ""))
    if not 0 <= value <= 1e9:
        raise argparse.ArgumentTypeError("use an amount from 0 to 1,000,000,000")
    return value


def above_zero(text):
    value = amount(text)
    if not (0 < value <= 1e9):
        raise argparse.ArgumentTypeError("must be above 0, digits only")
    return value


def read(argv):
    ask = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ask.add_argument("--trade", required=True, choices=[*TRADES, *RESTRICTED])
    ask.add_argument("--kind", choices=["order", "lead"], help="what the ad should bring; needed for --trade other")
    ask.add_argument("--currency", default="USD", type=str.upper)
    ask.add_argument("--market", type=str.upper, help="two-letter country code, such as TW")
    ask.add_argument("--budget", type=above_zero, help="total, fees included")
    ask.add_argument("--fee", type=amount, default=0, help="agency fee and tax inside the budget")
    ask.add_argument("--margin", type=above_zero, help="profit on one order before advertising, not its price")
    ask.add_argument("--close", type=above_zero, help="inquiries it takes to win one order")
    ask.add_argument("--cpc", type=above_zero, help="cost per click, if the reader has one")
    ask.add_argument("--rate", type=share, help="share of visitors who order or inquire, if known")
    ask.add_argument("--spent", type=amount, help="for a running campaign: ad spend so far, without agency fees")
    ask.add_argument("--results", type=int, help="orders or inquiries so far")
    ask.add_argument("--show", type=int, default=5)
    ask.add_argument("--lang", choices=[*PAGES], default="en")
    mode = ask.add_mutually_exclusive_group()
    mode.add_argument("--offline", action="store_true", help="use the bundled snapshot (default)")
    mode.add_argument("--live", action="store_true", help="refresh published cases from the public calculator")
    got = ask.parse_args(argv)
    got.offline = not got.live
    if got.trade in RESTRICTED:
        return got
    got.market = {"UK": "GB"}.get(got.market, got.market)
    got.kind = got.kind or TRADES[got.trade][0]
    missing = [name for name in ("kind", "budget", "margin") if not getattr(got, name)] + (["close"] if got.kind == "lead" and not got.close else [])
    if missing:
        ask.error("ask the reader for: " + ", ".join(missing))
    if got.kind == "order":
        got.close = 1
    if not 0 <= got.fee < got.budget:
        ask.error("the fee has to be smaller than the budget")
    if net_media(got) < Decimal("0.01"):
        ask.error("net ad spend must be at least 0.01")
    if (got.results is None) != (got.spent is None):
        ask.error("supply --spent and --results together, including an explicit 0 when confirmed")
    if got.results is not None and (not 0 <= got.results <= 1_000_000_000 or (got.results and not got.spent)):
        ask.error("check the result count and the associated ad spend")
    if got.close < 1 or not 0 <= got.show <= 30:
        ask.error("--close starts at 1 and --show accepts 0 to 30")
    if got.market and not re.fullmatch("[A-Z]{2}", got.market):
        ask.error("use a two-letter --market code")
    return got


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ask = read(argv)
    if ask.trade in RESTRICTED:
        out = {"restricted": "Eligibility for this category needs a current policy check. No estimate provided.",
               "check_the_current_policy": POLICY}
    else:
        found, source = load(ask.lang, ask.offline)
        if ask.currency not in found["rates"] or ask.currency == "DATE":
            sys.exit("unknown currency; use one of: " + ", ".join(code for code in found["rates"] if code != "date"))
        out = {**answer(ask, found), "source": {**source, "campaigns": len(found["cases"]), "newest_published": max(case["published"] for case in found["cases"]), "exchange_rates_from": found["rates"]["date"], "licence": "CC BY 4.0, LS-Labs"}}
    sys.stdout.write(json.dumps(out, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
