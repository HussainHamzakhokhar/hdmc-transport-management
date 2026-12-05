"""Financial calculation utilities — unit-tested."""
from __future__ import annotations

from decimal import Decimal


def net_weight_kg(gross: Decimal, tare: Decimal) -> Decimal:
    if tare > gross:
        raise ValueError("Tare cannot exceed gross")
    if gross < 0:
        raise ValueError("Gross must be >= 0")
    result = gross - tare
    if result <= 0:
        raise ValueError("Net weight must be > 0")
    return result


def net_tons(net_kg: Decimal) -> Decimal:
    return net_kg / Decimal("1000")


def commission_net_fare(gross_fare: Decimal, commission: Decimal) -> Decimal:
    return gross_fare - commission


def net_dumper_payment(
    gross_fare: Decimal, commission: Decimal, fuel: Decimal,
    royalty: Decimal = Decimal("0"), material: Decimal = Decimal("0"),
) -> Decimal:
    """What the adda / dumper owner is paid: the fare minus HDMC's commission
    and everything Jeevay Rana Brothers paid on the dumper's behalf (fuel, royalty, material)."""
    return gross_fare - commission - fuel - royalty - material


def royalty_amount(
    royalty_type: str,
    rate: Decimal | None,
    *,
    net_tons_value: Decimal | None = None,
    custom_amount: Decimal | None = None,
) -> Decimal:
    """Royalty for one trip under a material's configured rule.

    PER_DUMPER / FIXED -> the rate itself; PER_TON -> rate x net tons (needs a
    measurement); CUSTOM -> the amount entered; NONE -> 0. Never a hardcoded
    figure: the rate always comes from the material or the caller."""
    rule = (royalty_type or "CUSTOM").upper()
    if rule == "NONE":
        return Decimal("0")
    if rule == "CUSTOM":
        if custom_amount is None:
            raise ValueError("Custom royalty requires an amount")
        amount = custom_amount
    elif rule == "PER_TON":
        if rate is None or net_tons_value is None:
            raise ValueError("Per-ton royalty requires a rate and a recorded measurement (net tons)")
        amount = (rate * net_tons_value).quantize(Decimal("0.01"))
    elif rule in {"PER_DUMPER", "FIXED"}:
        if rate is None:
            raise ValueError(f"{rule} royalty requires a rate")
        amount = rate
    else:
        raise ValueError(f"Unknown royalty rule {royalty_type}")
    if amount < 0:
        raise ValueError("Royalty cannot be negative")
    return amount


def commission_for_fare(
    commission_type: str,
    gross_fare: Decimal,
    *,
    fixed_amount: Decimal | None = None,
    rate: Decimal | None = None,
) -> Decimal:
    """Commission as a fixed amount or a fraction of the gross fare (0.05 = 5%)."""
    if (commission_type or "").upper() == "PERCENTAGE":
        if rate is None or rate < 0 or rate > 1:
            raise ValueError("Percentage commission needs a rate between 0 and 1")
        amount = (gross_fare * rate).quantize(Decimal("0.01"))
    else:
        amount = fixed_amount if fixed_amount is not None else Decimal("0")
    if amount < 0:
        raise ValueError("Commission cannot be negative")
    if amount > gross_fare:
        raise ValueError("Commission cannot exceed the gross fare")
    return amount


def fare_for_rate(rate: Decimal, rate_unit: str, net_tons_value: Decimal | None) -> Decimal | None:
    """Transporter gross fare from an offer rate: flat per dumper, or per ton
    once the net tons are known (None until then)."""
    if (rate_unit or "PER_DUMPER").upper() == "PER_TON":
        if net_tons_value is None:
            return None
        return (rate * net_tons_value).quantize(Decimal("0.01"))
    return rate


def settlement_status(amount_due: Decimal, amount_paid: Decimal) -> str:
    """PAID / PARTIAL / PENDING for any payable."""
    if amount_paid < 0:
        raise ValueError("Paid amount cannot be negative")
    if amount_due > 0 and amount_paid >= amount_due:
        return "PAID"
    if amount_paid > 0:
        return "PARTIAL"
    return "PENDING"
