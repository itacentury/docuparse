"""Tests for the Paperless-ngx connection check."""

from typing import Any

import pytest
import requests

from docuparse import paperless_api

_API_HEADERS: dict[str, str] = {"X-Api-Version": "7"}


def _response(status: int, headers: dict[str, str] | None = None) -> requests.Response:
    response = requests.Response()
    response.status_code = status
    response.headers.update(headers or {})
    return response


@pytest.mark.parametrize(
    ("status", "headers", "expected"),
    [
        (200, _API_HEADERS, None),
        (200, {}, "URL does not point to a Paperless-ngx instance"),
        (404, {}, "URL does not point to a Paperless-ngx instance"),
        (401, _API_HEADERS, "API token rejected"),
        (403, _API_HEADERS, "API token lacks permission"),
        (500, {}, "HTTP 500"),
    ],
)
def test_check_paperless_connection_status(
    monkeypatch: pytest.MonkeyPatch,
    status: int,
    headers: dict[str, str],
    expected: str | None,
) -> None:
    calls: list[tuple[str, dict[str, Any]]] = []

    def fake_get(url: str, **kwargs: Any) -> requests.Response:
        calls.append((url, kwargs))
        return _response(status, headers)

    monkeypatch.setattr(paperless_api.requests, "get", fake_get)

    result = paperless_api.check_paperless_connection("https://p.example/", "tok")

    assert result == expected
    url, kwargs = calls[0]
    assert url == "https://p.example/api/profile/"
    assert kwargs["headers"] == {"Authorization": "Token tok"}
    assert kwargs["timeout"] == 5


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (requests.ConnectTimeout(), "no response within 5 s"),
        (requests.ReadTimeout(), "no response within 5 s"),
        (
            requests.exceptions.SSLError(),
            "TLS certificate verification failed",
        ),
        (requests.exceptions.ProxyError(), "proxy connection failed"),
        (requests.ConnectionError(), "server not reachable"),
        (requests.TooManyRedirects("too many redirects"), "too many redirects"),
        (requests.TooManyRedirects(), "TooManyRedirects"),
    ],
)
def test_check_paperless_connection_errors(
    monkeypatch: pytest.MonkeyPatch,
    error: requests.RequestException,
    expected: str,
) -> None:
    def fake_get(_url: str, **_kwargs: Any) -> requests.Response:
        raise error

    monkeypatch.setattr(paperless_api.requests, "get", fake_get)

    assert paperless_api.check_paperless_connection("http://p", "tok") == expected
