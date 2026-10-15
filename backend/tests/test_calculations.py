"""Calculation unit tests."""
from decimal import Decimal
import pytest

from app.services.calculation_service import (
    net_weight_kg, net_tons, commission_net_fare, net_dumper_payment,
)


def test_net_weight():
    assert net_weight_kg(Decimal("57610"), Decimal("13505")) == Decimal("44105")


def test_net_tons():
    assert net_tons(Decimal("44105")) == Decimal("44.105")


def test_commission_net_fare():
    assert commission_net_fare(Decimal("20000"), Decimal("1000")) == Decimal("19000")


def test_net_dumper_payment():
    assert net_dumper_payment(Decimal("20000"), Decimal("1000"), Decimal("4000")) == Decimal("15000")


def test_tare_exceeds_gross():
    with pytest.raises(ValueError):
        net_weight_kg(Decimal("100"), Decimal("200"))


# ── Offer-workflow calculations ──────────────────────────────────────────────
from app.services.calculation_service import (  # noqa: E402
    commission_for_fare, fare_for_rate, royalty_amount, settlement_status,
)


def test_spec_measurement_example():
    nw = net_weight_kg(Decimal("57610"), Decimal("13505"))
    assert nw == Decimal("44105")
    assert net_tons(nw) == Decimal("44.105")


def test_royalty_rules_are_configurable_not_hardcoded():
    assert royalty_amount("PER_DUMPER", Decimal("42000")) == Decimal("42000")
    assert royalty_amount("PER_DUMPER", Decimal("38000")) == Decimal("38000")
    assert royalty_amount("FIXED", Decimal("5000")) == Decimal("5000")
    assert royalty_amount("PER_TON", Decimal("900"), net_tons_value=Decimal("44.105")) == Decimal("39694.50")
    assert royalty_amount("CUSTOM", None, custom_amount=Decimal("1234")) == Decimal("1234")
    assert royalty_amount("NONE", None) == Decimal("0")
    with pytest.raises(ValueError):
        royalty_amount("PER_TON", Decimal("900"))  # no measurement yet
    with pytest.raises(ValueError):
        royalty_amount("CUSTOM", None)


def test_commission_fixed_or_percentage():
    assert commission_for_fare("FIXED_AMOUNT", Decimal("85000"), fixed_amount=Decimal("1500")) == Decimal("1500")
    assert commission_for_fare("PERCENTAGE", Decimal("85000"), rate=Decimal("0.05")) == Decimal("4250.00")
    with pytest.raises(ValueError):
        commission_for_fare("FIXED_AMOUNT", Decimal("1000"), fixed_amount=Decimal("2000"))
    with pytest.raises(ValueError):
        commission_for_fare("PERCENTAGE", Decimal("1000"), rate=Decimal("1.5"))


def test_fare_per_dumper_and_per_ton():
    assert fare_for_rate(Decimal("85000"), "PER_DUMPER", None) == Decimal("85000")
    assert fare_for_rate(Decimal("2000"), "PER_TON", None) is None
    assert fare_for_rate(Decimal("2000"), "PER_TON", Decimal("44.105")) == Decimal("88210.00")


def test_settlement_status():
    assert settlement_status(Decimal("100"), Decimal("0")) == "PENDING"
    assert settlement_status(Decimal("100"), Decimal("40")) == "PARTIAL"
    assert settlement_status(Decimal("100"), Decimal("100")) == "PAID"
