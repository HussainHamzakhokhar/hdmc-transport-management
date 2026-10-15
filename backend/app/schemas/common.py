"""Shared field types for Pydantic schemas."""
from decimal import Decimal
from typing import Annotated

from pydantic import PlainSerializer

# Pydantic v2 serializes a bare Decimal field to JSON as a *string*
# (e.g. "18000.00") to avoid float precision loss — correct for
# preserving precision, but it silently breaks every frontend call site
# that does arithmetic assuming a JSON number (`0 + "18000.00"` is string
# concatenation in JS, not addition, which is exactly what produced the
# "RsNaN" totals). Every money/weight field should use this alias instead
# of bare `Decimal` so the API keeps Decimal precision server-side while
# still emitting a real JSON number on the wire.
Money = Annotated[Decimal, PlainSerializer(lambda v: float(v), return_type=float, when_used="json")]
