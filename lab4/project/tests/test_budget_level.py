"""Unit tests for warning and over-budget thresholds in integer cents."""

import pytest

from app.models.validation import MAX_INTEGER
from app.storage.budget_alerts import budget_level

LARGE_BUDGET = 9_000_000_000_000_000_000
LARGE_WARNING_THRESHOLD = 7_200_000_000_000_000_000


@pytest.mark.parametrize(
    ("expense", "budget", "expected"),
    [
        pytest.param(8_000, None, "none", id="budget-unset"),
        pytest.param(8_000, 0, "none", id="budget-zero"),
        pytest.param(0, 10_000, "none", id="no-expenses"),
        pytest.param(7_999, 10_000, "none", id="one-cent-below-warning"),
        pytest.param(8_000, 10_000, "warning", id="exactly-eighty-percent"),
        pytest.param(9_999, 10_000, "warning", id="one-cent-below-budget"),
        pytest.param(10_000, 10_000, "warning", id="exactly-budget"),
        pytest.param(10_001, 10_000, "over", id="one-cent-over-budget"),
        pytest.param(8_000, 10_001, "none", id="below-fractional-warning-threshold"),
        pytest.param(8_001, 10_001, "warning", id="first-cent-over-fractional-threshold"),
        pytest.param(
            LARGE_WARNING_THRESHOLD - 1, LARGE_BUDGET, "none", id="large-budget-below-warning",
        ),
        pytest.param(
            LARGE_WARNING_THRESHOLD, LARGE_BUDGET, "warning", id="large-budget-exact-warning",
        ),
        pytest.param(
            MAX_INTEGER + 1, MAX_INTEGER, "over", id="aggregate-above-single-entry-limit",
        ),
    ],
)
def test_budget_level(expense, budget, expected):
    assert budget_level(expense, budget) == expected
