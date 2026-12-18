import pytest

from tokscale_api.utils import (
    echart_number_formatter,
    echart_tooltip_formatter,
    format_cost,
    format_tokens,
)


@pytest.mark.parametrize(
    ("cost", "expected"),
    [
        (0, "$0"),
        (0.02, "$0.02"),
        (0.000123456789, "$0.0001234568"),
        (123.456789123, "$123.4568"),
        (1234.56789123, "$1.234568K"),
        (123456.789, "$123.4568K"),
        (123456789.123, "$123.4568M"),
        (-123.456789123, "$-123.4568"),
    ],
)
def test_format_cost_uses_at_most_seven_significant_digits(cost: float, expected: str) -> None:
    assert format_cost(cost) == expected


@pytest.mark.parametrize(
    ("tokens", "expected"),
    [
        (0, "0"),
        (999, "999"),
        (123456, "123.456K"),
        (123456789, "123.4568M"),
        (1234567890123, "1.234568T"),
    ],
)
def test_format_tokens_uses_at_most_seven_significant_digits(tokens: int, expected: str) -> None:
    assert format_tokens(tokens) == expected


@pytest.mark.parametrize("metric", ["cost", "tokens"])
def test_echart_formatters_use_supported_javascript(metric: str) -> None:
    assert "(value) =>" in echart_number_formatter(metric)
    assert "(params) =>" in echart_tooltip_formatter(metric)
    assert "seriesIndex" in echart_tooltip_formatter(metric, preserve_series_order=True)


def test_echart_formatters_reject_unknown_metric() -> None:
    with pytest.raises(ValueError, match="metric"):
        echart_number_formatter("messages")
