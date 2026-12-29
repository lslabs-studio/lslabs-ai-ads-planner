#!/usr/bin/env python3
"""Place one business among published ChatGPT ads campaigns. Standard library only.

Use whole orders and the published CPC or both endpoints of a price range. The historical
section retains older rounding rules. Read the bundled snapshot by default, or use --live to refresh
the public page without sending your inputs.
"""
import argparse
import json
import math
import re
import sys
import urllib.request
from decimal import Decimal
from html.parser import HTMLParser

if __package__:
    from . import cases, economics
else:
    import cases
    import economics

# Preserve the source-validation entry points used by callers of the original scripts.
SNAPSHOT = cases.SNAPSHOT
validate_source = cases.validate_source
validate_case = cases.validate_case
PAGES = {"en": cases.SOURCE, "zh-TW": "https://lslabs.tw/chatgpt-ads-calculator/"}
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
CENTS = economics.CENTS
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
        "cpc": price, "cpc_range": ends,
        "ctr": number("ctr") if "ctr" in plot else None, "rate": number("rate") if "rate" in plot else None,
        "rate_base": of.get("data-base") if "rate" in plot else None,
        "spend": number("spend"), "cpa": number("cpa"), "note": note, "url": row["url"],
    }


def parse(html):
    page = Page()
    page.feed(html)
    if not page.rates or len(page.cases) < FEWEST_CASES:
        raise ValueError(f"the page gave {len(page.cases)} campaigns")
    return validate_source({"rates": page.rates, "cases": page.cases})


def load(lang, offline):
    snapshot = cases.bundled(SNAPSHOT)
    problem = "bundled snapshot"
    if not offline:
        try:
            request = urllib.request.Request(PAGES[lang], headers={"User-Agent": "lslabs-ai-ads-planner"})
            with urllib.request.urlopen(request, timeout=15) as answer:
                page = answer.read(8_000_001)
                if len(page) > 8_000_000:
                    raise ValueError("unexpectedly large response")
                found = parse(page.decode("utf-8"))
                if snapshot["rates"].keys() - found["rates"].keys():
                    raise ValueError("public table omits bundled currencies")
                if len(found["cases"]) < len(snapshot["cases"]) or found["rates"]["date"] < snapshot["rates"]["date"]:
                    raise ValueError("public table is shorter or FX is older than the bundled snapshot")
            return found, {"live": True, "page": PAGES[lang]}
        except (OSError, ValueError, TypeError, KeyError, OverflowError) as error:
            problem = str(error)
    return snapshot, {"live": False, "why": problem, "snapshot_taken": snapshot["taken"], "page": cases.SOURCE}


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
    # For 0–5 events the historical linear guard is always tighter than the 99% bound.
    linear = 3 + 2 * orders
    return (linear if orders < 6 else min(linear, most_plausible(orders))) * worth


def media_trigger(ask, count, floor):
    """Return the first minor-unit spend that meets the model's all-in threshold."""
    multiple = Decimal(str(stop_line(count, 1)))
    all_in = multiple * Decimal(str(ask.margin)) / Decimal(str(ask.close))
    media = max(floor, all_in - Decimal(str(ask.fee)))
    scale = economics.factor(ask.currency)
    return Decimal(math.ceil(media * scale)) / scale


def plan(ask, cpc, unit):
    budget, fee, margin, close = ask.budget, ask.fee, ask.margin, ask.close
    media = round(budget - fee, 2)
    clicks = math.floor(media / cpc + 0.5)
    raw = max((budget - unit / 2) / margin, 1) * close
    need = math.ceil(raw * 10 - SLACK) / 10 if raw < 10 else math.ceil(raw - SLACK)
    return {"media": media, "clicks": clicks, "need": need, "need_rate": need / clicks if clicks else math.inf, "worth": margin / close * media / budget}


def judge(cost, events, worth, limit, shortfall):
    if cost >= limit:
        return "stop"
    if shortfall:
        return "behind"
    if events >= 3 and float(cost) / least_plausible(events) <= worth:
        return "grow"
    return "ahead"


def quantile(values, share):
    place = (len(values) - 1) * share
    below = math.floor(place)
    above = min(below + 1, len(values) - 1)
    return values[below] + (values[above] - values[below]) * (place - below)


# --- the answer --------------------------------------------------------------------------------

def money(value, currency):
    if 0 < abs(value) < 0.01:
        return value
    return round(value, CENTS.get(currency, 2) if value >= 100 else max(2, CENTS.get(currency, 2)))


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
    """Model labels use all costs. Compare the fixed fee once, even early in the run."""
    media = net_media(ask)
    spent = Decimal(str(ask.spent))
    fee = Decimal(str(ask.fee))
    cost = spent + fee
    worth = base["worth"]
    limit = media_trigger(ask, ask.results, first)
    current = economics.progress(cost, ask.results, ask.margin, Decimal(str(ask.close)), kind)
    state = judge(cost, ask.results, worth, limit + fee, current["additional_events_to_date"])
    if spent >= media:
        state = "budget exceeded" if spent > media else "budget spent"
    elif not spent:
        state = "not started"
    return {
        "state": state, "too_early_to_call_it_a_success": ask.results < 3,
        **current,
        f"stop_at_unless_another_{kind}_comes": float(min(limit, media)),
        "ad_budget_left": float(max(0, media - spent)),
        "overspend": float(max(0, spent - media)),
        f"paid_per_{kind}": money(ask.spent / ask.results, currency) if ask.results else None,
        f"{kind}s_when_the_budget_ends_at_this_pace": round(ask.results * float(media) / ask.spent, 1) if ask.spent else None,
        f"{kind}s_needed_to_pay_back": base["need"],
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
    if case.get("cpc_range"):
        keep[f"cost_per_click_range_{currency}"] = [money(into(p, case["currency"]), currency) for p in case["cpc_range"]]
    if case["rate"] is not None:
        keep[f"{case['kind']}_rate"] = percent(case["rate"])
        keep["rate_base"] = case["rate_base"]
    if case["spend"]:
        keep[f"ad_spend_{currency}"] = money(into(case["spend"], case["currency"]), currency)
    return keep


def net_media(ask):
    return Decimal(str(ask.budget)) - Decimal(str(ask.fee))


def fixed_price(ask):
    """Budget includes fees. Only net media buys clicks, gross budget must be recovered."""
    ratio = Decimal(str(ask.close))
    scale = economics.factor(ask.currency)
    amounts = (economics.units(getattr(ask, key), key, scale) for key in ("budget", "fee", "margin"))
    limits = economics.limits(*amounts, ratio, scale)
    return {
        **limits, "media": net_media(ask), "need": limits["events"],
        "worth": float(Decimal(str(ask.margin)) / ratio),
    }


def affordable(media, price):
    return int(Decimal(str(media)) // Decimal(str(price)))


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


def show_scenario(ask, base, cpc, alike):
    clicks = affordable(base["media"], cpc)
    events = base["need"]
    reached = sum(cases.reaches(clicks, case["rate"], events) for case in alike)
    view = {
        "cost_per_click": cpc, "clicks": clicks, f"{ask.kind}s_needed": events,
        "whole_orders_needed": base["orders"], "event_count_for_whole_orders": events,
        "result_rate_needed": threshold_rate(events, clicks),
        "published_click_rates_meeting_target_at_this_price": f"{reached} of {len(alike)}",
    }
    if ask.rate is not None:
        covered = cases.reaches(clicks, ask.rate, events)
        view[f"{ask.kind}s_at_your_rate"] = float(clicks * Decimal(str(ask.rate)))
        view["pays_back_at_your_rate"] = covered
        view["whole_orders_covered_at_your_rate"] = covered
    return view


def historical(ask, looks, both, into):
    def price(row):
        value = row["cpc"] or math.sqrt(math.prod(row["cpc_range"]))
        return into(value, row["currency"])

    unit = 10 ** -CENTS.get(ask.currency, 2)
    plans = {name: plan(ask, cpc, unit) for name, cpc in looks.items()}
    values = next(iter(plans.values()))
    price_limit = values["media"] / values["need"]
    old = sum(row["rate"] * price_limit >= price(row) - SLACK for row in both)
    return {
        "method": "Legacy comparison only. Nearest click, fractional targets and geometric midpoints for CPC ranges.",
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


def matched_price_results(rows, base, rates, currency):
    wins, uncertain = [], []
    for row in rows:
        bounds = cases.click_bounds(base["media"], row, rates, currency)
        result = cases.covers(bounds, row["rate"], base["need"])
        if result:
            wins.append(row)
        elif result is None:
            uncertain.append(row["id"])
    return wins, uncertain


def compare_pairs(base, rows, wins, uncertain, selection):
    kind, industry, shares = selection
    ordered = sorted(wins, key=lambda row: row["industry"] != industry)
    same = sum(row["industry"] == industry for row in rows)
    same_wins = sum(row["industry"] == industry for row in wins)
    return {
        f"one_{kind}_may_cost_in_ads": base["max_blended_cost_per_event"],
        "max_blended_cost_per_event": base["max_blended_cost_per_event"],
        "max_media_cost_per_event_at_target": base["max_media_cost_per_event_at_target"],
        "published_campaigns_that_would_pay_back_for_you": f"{len(wins)} of {len(rows)}",
        "sensitive_to_cpc_range": uncertain,
        "reading": "These counts replay reported prices and rates. They do not estimate a chance of success.",
        "the_ones_that_would": [{"name": row["name"], "trade": row["industry"], "url": row["url"]}
                               for row in one_each(ordered)[:3]],
        "of_them_in_the_same_trade": f"{same_wins} of {same}" if industry else None,
        f"campaigns_without_a_single_{kind}": f"{sum(rate == 0 for rate in shares)} of {len(shares)}",
        "compared_with": f"{len(shares)} {kind} rates per click across trades and markets. {len(rows)} include a click price or range.",
    }


def closest(ask, rows, into, industry):
    def near(row):
        return (not cases.has_price(row) and row["rate"] is None, row["industry"] != industry,
                row["kind"] != ask.kind or row["rate"] is None, row["market"] != ask.market)

    relevant = [row for row in rows if (industry and row["industry"] == industry) or row["market"] == ask.market
                or (row["kind"] == ask.kind and row["rate"] is not None)]
    ranked = sorted(sorted(relevant, key=lambda row: row["published"], reverse=True), key=near)
    return [brief(row, into, ask.currency) for row in one_each(ranked)[:ask.show]]


def trial(ask, base, first, price, shares):
    kind, media = ask.kind, base["media"]
    fits = first <= media
    later = {n: media_trigger(ask, n, first) for n in (1, 2, 3)}
    clicks = affordable(min(first, media), price)
    upper = round(clicks * quantile(shares, 0.75), 1) if len(shares) >= ENOUGH else None
    return {
        f"stop_if_no_{kind}_after_spending": float(first) if fits else None, "fits_the_budget": fits,
        "click_price_assumption": price,
        "clicks_by_then": clicks, f"{kind}s_at_75th_percentile_rate": upper,
        "then_stop_at": {f"{n} {kind}{'s' if n > 1 else ''}": float(line) if line <= media else "the budget ends first"
                         for n, line in later.items()} if fits else None,
    }


def answer(ask, found):
    rates, rows, currency = found["rates"], found["cases"], ask.currency

    def into(value, of):
        return value if of == currency else value / rates[of] * rates[currency]

    kind, industry = ask.kind, TRADES[ask.trade][1]
    paid = [(row, into(row["cpc"], row["currency"])) for row in rows if row["cpc"]]
    selected = [row for row in rows if row["kind"] == kind]
    alike = [row for row in selected if row.get("rate_base") == "click" and row["rate"] is not None]
    shares = sorted(row["rate"] for row in alike)
    both = [row for row in alike if cases.paired(row)]
    looks = click_prices(ask, paid)
    base = fixed_price(ask)
    wins, uncertain = matched_price_results(both, base, rates, currency)
    floor = MINIMUM.get(currency, 25 * Decimal(str(rates[currency])))
    first = media_trigger(ask, 0, floor)
    usual = ask.cpc or looks.get(f"middle_click_in_{ask.market}", looks.get("middle_click"))
    out = {
        "assumptions": {
            "comparison": "Case prices and click rates are scenarios. Reporting windows, markets and tracking can differ.",
            "trial": "Historical floors and stop labels are illustrative. They are not current platform rules.",
            "counts": "Floor clicks after fees. Round orders up, multiply by leads per order, then round leads up.",
            "costs": f"one_{kind}_may_cost_in_ads is the blended ceiling including fees. The media-only ceiling uses the full target.",
            "ranges": "Price quartiles use point prices. A range counts as covering only when both endpoints cover.",
            "running": "Only use settled results. A lead is not an order. The model cannot authorize spending.",
        },
        "coverage": cases.coverage(selected),
        "where_you_land": compare_pairs(base, both, wins, uncertain, (kind, industry, shares)),
        "scenarios": {name: show_scenario(ask, base, price, alike) for name, price in looks.items()},
        "historical_calculator": historical(ask, looks, both, into),
        "trial": trial(ask, base, first, usual, shares),
        "published_figures": {
            f"cost_per_click_{currency}": spread([price for _, price in paid], lambda value: money(value, currency)),
            f"{kind}_rate": spread(shares, percent),
        },
        "closest_campaigns": closest(ask, rows, into, industry),
    }
    if ask.market:
        local = [price for row, price in paid if row["market"] == ask.market]
        out["published_figures"][f"cost_per_click_in_{ask.market}"] = spread(local, lambda value: money(value, currency))
        if all(row["market"] != ask.market for row in rows):
            out["market_note"] = f"No exact market code {ask.market} in this sample. Broader regional groups and notes may mention it."
    if ask.spent is not None:
        out["running"] = running(ask, base, first, kind, currency)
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
    ask.add_argument("--market", type=cases.market_code, help="two-letter country code, such as TW")
    ask.add_argument("--budget", type=above_zero, help="total, fees included")
    ask.add_argument("--fee", type=amount, default=0, help="agency fee and tax inside the budget")
    ask.add_argument("--margin", type=above_zero, help="profit on one order before advertising, not its price")
    ask.add_argument("--close", type=above_zero, help="inquiries it takes to win one order")
    ask.add_argument("--cpc", type=above_zero, help="cost per click, if the reader has one")
    ask.add_argument("--rate", type=share, help="share of clicks resulting in an order or inquiry")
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
    got.kind = got.kind or TRADES[got.trade][0]
    missing = [name for name in ("kind", "budget", "margin") if not getattr(got, name)] + (["close"] if got.kind == "lead" and not got.close else [])
    if missing:
        ask.error("ask the reader for: " + ", ".join(missing))
    try:
        got.close = float(economics.event_ratio(got.kind, got.close))
        for key in ("budget", "margin", "fee", "spent"):
            if getattr(got, key) is not None:
                economics.units(getattr(got, key), key, economics.factor(got.currency))
    except ValueError as error:
        ask.error(str(error))
    if not 0 <= got.fee < got.budget:
        ask.error("the fee has to be smaller than the budget")
    if net_media(got) < Decimal(1) / economics.factor(got.currency):
        ask.error("net ad spend must cover one minor currency unit")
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
