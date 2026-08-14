from tokscale_api.ui.data_validation import parse_contribution_data


def test_parse_contribution_data_accepts_export() -> None:
    data, error = parse_contribution_data(
        '{"meta":{"generatedAt":"2024-01-15T10:30:00Z","version":"1.2.0",'
        '"dateRange":{"start":"2024-01-01","end":"2024-01-15"}},'
        '"summary":{"totalTokens":0,"totalCost":0,"totalDays":0,"activeDays":0,'
        '"averagePerDay":0,"maxCostInSingleDay":0,"clients":[],"models":[]},'
        '"years":[],"contributions":[]}',
    )

    assert error is None
    assert data is not None
    assert data.summary.total_tokens == 0


def test_parse_contribution_data_reports_malformed_json() -> None:
    data, error = parse_contribution_data("{not-json")

    assert data is None
    assert error is not None
    assert error.startswith("Invalid JSON:")


def test_parse_contribution_data_reports_invalid_schema() -> None:
    data, error = parse_contribution_data("{}")

    assert data is None
    assert error is not None
    assert error.startswith("Invalid contribution data:")
