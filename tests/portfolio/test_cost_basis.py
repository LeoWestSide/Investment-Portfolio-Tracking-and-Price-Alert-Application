from decimal import Decimal

import pytest

from backend.portfolio.cost_basis import cost_basis_for_holding
from backend.portfolio.models import Holding


@pytest.mark.parametrize(
    ("quantity", "basis", "average", "expected"),
    [
        ("3", "120.50", "40.1666666667", ("120.50", "40.1666666667")),
        ("0", "0", "0", ("0", "0")),
    ],
)
def test_cost_basis_returns_remaining_and_average_basis(quantity, basis, average, expected):
    holding = Holding(
        asset_id="stock:AAPL",
        quantity=Decimal(quantity),
        remaining_cost_basis=Decimal(basis),
        average_cost=Decimal(average),
        currency="USD",
    )

    result = cost_basis_for_holding(holding)

    assert result == tuple(Decimal(value) for value in expected)
