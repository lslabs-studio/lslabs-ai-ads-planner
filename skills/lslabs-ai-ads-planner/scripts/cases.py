"""Filter the dated public ChatGPT Ads dataset. No budget, account or network required."""
import argparse
import csv
import json
import math
import re
import sys
import unicodedata
from datetime import date
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlsplit

SNAPSHOT = Path(__file__).resolve().parent.parent / "data" / "cases.json"
LICENSE = "LS-Labs · CC BY 4.0 · https://creativecommons.org/licenses/by/4.0/"
SOURCE = "https://lslabs.tw/en/chatgpt-ads-calculator/"
KINDS = ("order", "lead", "signup", "action")
MEASURES = ("cpc", "rate", "cpa", "ctr", "spend")


def valid_measure(value):
    return type(value) in (int, float) and 0 <= value <= 1e12 and math.isfinite(value)


def validate_measures(row, rates):
    if row.get("kind") not in (*KINDS, None):
        raise ValueError("unknown campaign event")
    if row.get("rate") is not None and (not row.get("kind") or row.get("rate_base") not in ("click", "visit")):
        raise ValueError("missing rate event or denominator")
    for key in MEASURES:
        value = row[key]
        if value is not None and (not valid_measure(value) or (key in ("rate", "ctr") and value > 1)):
            raise ValueError(f"invalid {key}")
    bounds = row.get("cpc_range")
    if bounds is not None:
        if not isinstance(bounds, list) or len(bounds) != 2 or not all(map(valid_measure, bounds)):
            raise ValueError("invalid CPC range")
        if row["cpc"] is not None or not 0 < bounds[0] <= bounds[1]:
            raise ValueError("ambiguous CPC range")
    if row["cpc"] == 0:
        raise ValueError("invalid CPC")
    money = bool(bounds) or any(row[key] is not None for key in ("cpc", "spend", "cpa"))
    if money and (row.get("currency") not in rates or row["currency"] == "date"):
        raise ValueError("missing conversion rate")


def validate_case(row, rates):
    required = ("name", "url", "id", "published")
    if not isinstance(row, dict) or not all(isinstance(row.get(k), str) and row[k] for k in required):
        raise ValueError("missing campaign fields")
    stamp = row["published"]
    if not re.fullmatch(r"\d{4}-\d{2}(-\d{2})?", stamp):
        raise ValueError("invalid publication date")
    date.fromisoformat(stamp + "-01" if len(stamp) == 7 else stamp)
    link = urlsplit(row["url"])
    if link.scheme not in ("https", "http") or not link.hostname:
        raise ValueError("missing campaign source")
    validate_measures(row, rates)


def validate_source(data):
    rates, rows = data["rates"], data["cases"]
    if not isinstance(rows, list) or not rows:
        raise ValueError("missing campaigns")
    if not isinstance(rates, dict) or rates.get("USD") != 1 or not isinstance(rates.get("date"), str):
        raise ValueError("missing exchange rate table")
    date.fromisoformat(rates["date"])
    for key, value in rates.items():
        if key != "date" and (not re.fullmatch("[A-Z]{3}", key) or not valid_measure(value) or value < 1e-9):
            raise ValueError("bad conversion factor")
    for row in rows:
        validate_case(row, rates)
    if len({row["id"] for row in rows}) != len(rows):
        raise ValueError("repeated campaign ID")
    if not any(row["cpc"] for row in rows):
        raise ValueError("no CPC values")
    for event in ("order", "lead"):
        if not any(row["kind"] == event and row.get("rate_base") == "click" and row["rate"] is not None for row in rows):
            raise ValueError(f"missing {event} rates per click")
    return data


def bundled(path=SNAPSHOT):
    data = json.loads(path.read_text(encoding="utf-8"))
    date.fromisoformat(data["taken"])
    return validate_source(data)


def has_price(row):
    return row["cpc"] is not None or row.get("cpc_range") is not None


def paired(row):
    return row["rate"] is not None and row.get("rate_base") == "click" and has_price(row)


def sources(rows):
    return len({row["url"] for row in rows})


def coverage(rows):
    pairs = [row for row in rows if paired(row)]
    positive = [row for row in pairs if row["rate"] > 0]
    return {
        "reports": len(rows),
        "source_urls": sources(rows),
        "no_measures": sum(not has_price(r) and all(r[k] is None for k in MEASURES) for r in rows),
        "unspecified_kind": sum(r["kind"] is None for r in rows),
        "without_rate": sum(r["rate"] is None for r in rows),
        "with_rate": sum(r["rate"] is not None for r in rows),
        "click_rates": sum(r.get("rate_base") == "click" and r["rate"] is not None for r in rows),
        "range_prices": sum(r.get("cpc_range") is not None for r in rows),
        "paired": len(pairs),
        "paired_sources": sources(pairs),
        "zero_paired": len(pairs) - len(positive),
        "positive_paired": len(positive),
        "positive_with_spend": sum(row["spend"] is not None for row in positive),
    }


def click_bounds(media, row, rates, currency):
    """Use source prices and FX before flooring. Higher CPC means fewer clicks."""
    origin = Decimal(str(rates[row["currency"]]))
    target = Decimal(str(rates[currency]))
    low, high = row.get("cpc_range") or (row["cpc"], row["cpc"])
    return tuple(int(media * origin // (Decimal(str(price)) * target)) for price in (high, low))


def reaches(clicks, rate, target):
    return clicks * Decimal(str(rate)) >= target


def covers(bounds, rate, target):
    """An interval crossing the target has no single yes/no verdict."""
    if target is None:
        return None
    low, high = bounds
    first = reaches(low, rate, target)
    return first if first == reaches(high, rate, target) else None


def market_code(value):
    code = value.upper()
    return "GB" if code == "UK" else code


def select(rows, args):
    return [
        row for row in rows
        if (not args.kind or (row["kind"] or "unknown") == args.kind)
        and (not args.market or market_code(row["market"] or "none") == args.market)
        and (not args.industry or row["industry"] == args.industry)
        and (not args.paired or paired(row))
    ]


def spreadsheet_cell(value):
    if isinstance(value, str):
        for char in unicodedata.normalize("NFKC", value):
            if not char.isspace() and unicodedata.category(char) != "Cf":
                return "'" + value if char in "=+@-" else value
    return value


def write_csv(rows, taken):
    fields = ("id", "name", "sells", "market", "industry", "kind", "by", "published", "currency",
              "cpc", "cpc_low", "cpc_high", "ctr", "rate", "rate_base", "spend", "cpa", "note", "url")
    writer = csv.writer(sys.stdout)
    writer.writerow((*fields, "taken", "license", "source"))
    for row in rows:
        low, high = row.get("cpc_range", (None, None))
        line = {**row, "cpc_low": low, "cpc_high": high}
        writer.writerow([*(spreadsheet_cell(line.get(k)) for k in fields), taken, LICENSE, SOURCE])


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", newline="")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kind", choices=(*KINDS, "unknown"))
    parser.add_argument("--industry", type=str.lower)
    parser.add_argument("--market", type=market_code, help="country code, or none for absent market")
    parser.add_argument("--paired", action="store_true", help="CPC or range plus an event rate per click")
    parser.add_argument("--format", choices=("json", "csv", "summary"), default="json")
    args = parser.parse_args(argv)
    data = bundled()
    rows = select(data["cases"], args)
    if args.format == "csv":
        write_csv(rows, data["taken"])
        return
    report = {"taken": data["taken"], "rates": data["rates"], "license": LICENSE,
              "source": SOURCE, "coverage": coverage(rows)}
    if args.format == "json":
        report["cases"] = rows
    sys.stdout.write(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
