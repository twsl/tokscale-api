from types import SimpleNamespace

import pytest

from tokscale_api.ui.app import _validate_favicon_url


@pytest.mark.parametrize(
    ("url", "response", "expected"),
    [
        (
            "https://example.com/favicon.ico",
            SimpleNamespace(is_success=True, headers={"content-type": "image/x-icon"}),
            "https://example.com/favicon.ico",
        ),
        (
            "https://example.com/favicon.ico",
            SimpleNamespace(is_success=False, headers={"content-type": "text/html"}),
            None,
        ),
    ],
)
def test_validate_favicon_url(
    monkeypatch: pytest.MonkeyPatch,
    url: str,
    response: SimpleNamespace,
    expected: str | None,
) -> None:
    monkeypatch.setattr("tokscale_api.ui.app.httpx2.head", lambda *args, **kwargs: response)

    assert _validate_favicon_url(url) == expected


def test_validate_favicon_url_returns_none_for_missing_url() -> None:
    assert _validate_favicon_url(None) is None
