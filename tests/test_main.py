"""Tests for how main() uses the Paperless startup check."""

import importlib
import sys
import types
from collections.abc import Callable, Iterator

import pytest

import docuparse


@pytest.fixture
def main_mod(monkeypatch: pytest.MonkeyPatch) -> Iterator[types.ModuleType]:
    """Import docuparse.main with the GUI and Claude client stubbed out.

    docuparse.ui pulls in PySide6, which needs libEGL on headless systems, and
    docuparse.claude_api creates an Anthropic client at import time.
    """
    ui_stub = types.ModuleType("docuparse.ui")
    ui_stub.select_pdf_files = lambda: None  # type: ignore[attr-defined]
    claude_stub = types.ModuleType("docuparse.claude_api")
    claude_stub.analyze_bill_pdf = lambda _pdf: None  # type: ignore[attr-defined]

    monkeypatch.setitem(sys.modules, "docuparse.ui", ui_stub)
    monkeypatch.setitem(sys.modules, "docuparse.claude_api", claude_stub)
    monkeypatch.delattr(docuparse, "main", raising=False)
    monkeypatch.delitem(sys.modules, "docuparse.main", raising=False)
    yield importlib.import_module("docuparse.main")
    # The import bound the stubbed module to docuparse.main and sys.modules.
    # monkeypatch only restores earlier values, so drop these by hand.
    vars(docuparse).pop("main", None)
    sys.modules.pop("docuparse.main", None)


def _record_dialog(
    monkeypatch: pytest.MonkeyPatch, main_mod: types.ModuleType
) -> list[bool]:
    called: list[bool] = []

    def fake_select() -> None:
        called.append(True)

    monkeypatch.setattr(main_mod, "select_pdf_files", fake_select)
    return called


def _fail(*_args: object) -> bool:
    raise AssertionError("prompt must not be shown")


_CREDENTIALS: tuple[str, str] = ("https://paperless.example", "token")


@pytest.mark.parametrize(
    ("enabled", "missing", "reason", "confirm", "dialog_opened"),
    [
        (True, ["PAPERLESS_URL"], None, lambda: False, False),
        (True, ["PAPERLESS_URL"], None, lambda: True, True),
        (False, ["PAPERLESS_URL"], None, _fail, True),
        (True, [], None, _fail, True),
        (True, [], "server not reachable", lambda: False, False),
        (True, [], "API token rejected", lambda: True, True),
    ],
    ids=[
        "declined",
        "accepted",
        "upload-disabled",
        "configured",
        "unreachable-declined",
        "unreachable-accepted",
    ],
)
def test_main_startup_check(  # pylint: disable=too-many-arguments
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    main_mod: types.ModuleType,
    enabled: bool,
    missing: list[str],
    reason: str | None,
    confirm: Callable[[], bool],
    dialog_opened: bool,
) -> None:
    called = _record_dialog(monkeypatch, main_mod)
    checked: list[tuple[str, str]] = []

    def fake_check(url: str, token: str) -> str | None:
        checked.append((url, token))
        return reason

    monkeypatch.setattr(main_mod, "PAPERLESS_UPLOAD_ENABLE", enabled)
    monkeypatch.setattr(main_mod, "get_missing_paperless_vars", lambda: missing)
    monkeypatch.setattr(
        main_mod,
        "get_paperless_credentials",
        lambda: None if missing else _CREDENTIALS,
    )
    monkeypatch.setattr(main_mod, "check_paperless_connection", fake_check)
    monkeypatch.setattr(main_mod, "confirm_continue_without_paperless", confirm)

    main_mod.main()

    assert called == ([True] if dialog_opened else [])
    assert checked == ([_CREDENTIALS] if enabled and not missing else [])
    out = capsys.readouterr().out
    assert ("Aborted." in out) is not dialog_opened
    assert ("Paperless-ngx is not configured" in out) is (enabled and bool(missing))
    assert ("cannot be used" in out) is (reason is not None)


def test_main_ctrl_c_during_check(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    main_mod: types.ModuleType,
) -> None:
    called = _record_dialog(monkeypatch, main_mod)

    def fake_check(_url: str, _token: str) -> str | None:
        raise KeyboardInterrupt

    monkeypatch.setattr(main_mod, "PAPERLESS_UPLOAD_ENABLE", True)
    monkeypatch.setattr(main_mod, "get_missing_paperless_vars", lambda: [])
    monkeypatch.setattr(main_mod, "get_paperless_credentials", lambda: _CREDENTIALS)
    monkeypatch.setattr(main_mod, "check_paperless_connection", fake_check)
    monkeypatch.setattr(main_mod, "confirm_continue_without_paperless", _fail)

    main_mod.main()

    assert called == []
    assert "Aborted." in capsys.readouterr().out
