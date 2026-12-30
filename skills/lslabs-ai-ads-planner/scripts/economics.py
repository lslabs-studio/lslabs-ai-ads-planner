"""Shared fixed-fee, whole-order arithmetic for both command-line entry points."""
import math
from decimal import Decimal, InvalidOperation

CENTS = {"TWD": 0, "JPY": 0, "KWD": 3}
LIMIT = 1_000_000_000


def factor(currency):
    return 10 ** CENTS.get(currency, 2)


def decimal(value, name):
    try:
        amount = Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError(f"Invalid {name}") from exc
    if not amount.is_finite() or not 0 <= amount <= LIMIT:
        raise ValueError(f"{name} must be between 0 and {LIMIT}")
    return amount


def units(value, name, scale=1):
    amount = decimal(value, name)
    scaled = amount * scale
    if scaled != int(scaled) or amount != Decimal(int(scaled)) / scale:
        raise ValueError(f"Invalid precision for {name}")
    return int(scaled)


def event_ratio(kind, value):
    """An average may be fractional. Only the final event target is discrete."""
    if value is None:
        return Decimal(1) if kind == "order" else None
    ratio = decimal(value, "close")
    if ratio < 1 or ratio != ratio.quantize(Decimal("0.000001")):
        raise ValueError("Use at least one event per order, with at most six decimal places")
    if kind == "order" and ratio != 1:
        raise ValueError("Each order counts once. Use close only for leads.")
    return ratio


def targets(cost, margin, ratio):
    """Cost and margin use the same units, including already committed fixed fees."""
    orders = math.ceil(Decimal(str(cost)) / Decimal(str(margin)))
    return orders, math.ceil(orders * ratio)


def limits(total, fee, margin, ratio, scale):
    """Inputs are integer minor units. Round caps down to spendable amounts."""
    orders, events = targets(total, margin, ratio)
    return {
        "orders": orders,
        "events": events,
        "max_blended_cost_per_event": int(margin // ratio) / scale,
        "max_media_cost_per_event_at_target": (total - fee) // events / scale,
    }


def progress(cost, events, margin, ratio, kind):
    """A lead count can meet an assumed target without proving any sale."""
    orders, needed = targets(cost, margin, ratio)
    profit = Decimal(str(margin)) * events - cost if kind == "order" else None
    return {
        "cost_to_date": float(cost),
        "orders_needed_to_date": orders,
        "events_needed_to_date": needed,
        "additional_events_to_date": max(0, needed - events),
        "net_contribution": float(profit) if profit is not None else None,
    }
