def format_tokens(tokens: int) -> str:
    if not isinstance(tokens, int):
        raise TypeError("tokens must be an int")
    if tokens == 0:
        return "0"

    absolute = abs(tokens)
    if absolute >= 1_000_000_000_000:
        return f"{format(tokens / 1_000_000_000_000, '.7g')}T"
    if absolute >= 1_000_000_000:
        return f"{format(tokens / 1_000_000_000, '.7g')}B"
    if absolute >= 1_000_000:
        return f"{format(tokens / 1_000_000, '.7g')}M"
    if absolute >= 1_000:
        return f"{format(tokens / 1_000, '.7g')}K"
    return format(tokens, ".7g")


def format_cost(cost: float) -> str:
    if not isinstance(cost, int | float):
        raise TypeError("cost must be an int or float")
    if not cost:
        return "$0"

    absolute = abs(cost)
    if absolute >= 1_000_000:
        return f"${format(cost / 1_000_000, '.7g')}M"
    if absolute >= 1_000:
        return f"${format(cost / 1_000, '.7g')}K"
    return f"${format(cost, '.7g')}"


def echart_number_formatter(metric: str) -> str:
    if metric not in {"cost", "tokens"}:
        raise ValueError("metric must be 'cost' or 'tokens'")
    prefix = "'$' + " if metric == "cost" else ""
    return (
        "(value) => {"
        " const absolute = Math.abs(Number(value));"
        " let scaled = Number(value);"
        " let suffix = '';"
        " if (absolute >= 1000000000000) { scaled /= 1000000000000; suffix = 'T'; }"
        " else if (absolute >= 1000000000) { scaled /= 1000000000; suffix = 'B'; }"
        " else if (absolute >= 1000000) { scaled /= 1000000; suffix = 'M'; }"
        " else if (absolute >= 1000) { scaled /= 1000; suffix = 'K'; }"
        f" return {prefix}(Number(scaled.toPrecision(7)).toString()) + suffix;"
        " }"
    )


def echart_tooltip_formatter(metric: str, preserve_series_order: bool = False) -> str:
    if metric not in {"cost", "tokens"}:
        raise ValueError("metric must be 'cost' or 'tokens'")
    prefix = "'$' + " if metric == "cost" else ""
    return (
        "(params) => {"
        " const formatValue = (value) => {"
        " if (value && typeof value === 'object' && 'rawValue' in value) value = value.rawValue;"
        " else if (Array.isArray(value)) value = value[value.length - 1];"
        " const absolute = Math.abs(Number(value));"
        " let scaled = Number(value);"
        " let suffix = '';"
        " if (absolute >= 1000000000000) { scaled /= 1000000000000; suffix = 'T'; }"
        " else if (absolute >= 1000000000) { scaled /= 1000000000; suffix = 'B'; }"
        " else if (absolute >= 1000000) { scaled /= 1000000; suffix = 'M'; }"
        " else if (absolute >= 1000) { scaled /= 1000; suffix = 'K'; }"
        f" return {prefix}(Number(scaled.toPrecision(7)).toString()) + suffix;"
        " };"
        " const rows = Array.isArray(params) ? params : [params];"
        + (
            " rows.sort((left, right) => (left.seriesIndex ?? 0) - (right.seriesIndex ?? 0));"
            if preserve_series_order
            else ""
        )
        + " const title = rows[0]?.axisValueLabel || rows[0]?.name || '';"
        " return title + '<br/>' + rows.map((row) => row.marker + row.seriesName + ': ' + formatValue(row.value)).join('<br/>');"
        " }"
    )
