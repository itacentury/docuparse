"""Tests for the Paperless startup configuration check."""

import builtins

import pytest

from docuparse import config, paperless_setup


@pytest.mark.parametrize(
    ("url", "token", "expected"),
    [
        ("https://paperless.example", "token", []),
        (None, "token", ["PAPERLESS_URL"]),
        ("https://paperless.example", None, ["PAPERLESS_API_TOKEN"]),
        (None, None, ["PAPERLESS_URL", "PAPERLESS_API_TOKEN"]),
        ("", "", ["PAPERLESS_URL", "PAPERLESS_API_TOKEN"]),
        ("  ", "  ", ["PAPERLESS_URL", "PAPERLESS_API_TOKEN"]),
        ("http://paperless.local", "token", []),
        ("paperless.local", "token", ["PAPERLESS_URL"]),
        (
            "https://your-paperless-instance.com",
            "your-paperless-token",
            ["PAPERLESS_URL", "PAPERLESS_API_TOKEN"],
        ),
    ],
)
def test_get_missing_paperless_vars(
    monkeypatch: pytest.MonkeyPatch,
    url: str | None,
    token: str | None,
    expected: list[str],
) -> None:
    monkeypatch.setattr(config, "PAPERLESS_URL", url)
    monkeypatch.setattr(config, "PAPERLESS_TOKEN", token)
    assert paperless_setup.get_missing_paperless_vars() == expected


@pytest.mark.parametrize(
    ("url", "token", "expected"),
    [
        ("https://paperless.example", "token", ("https://paperless.example", "token")),
        (None, "token", None),
        ("paperless.local", "token", None),
        ("https://paperless.example", "your-paperless-token", None),
    ],
)
def test_get_paperless_credentials(
    monkeypatch: pytest.MonkeyPatch,
    url: str | None,
    token: str | None,
    expected: tuple[str, str] | None,
) -> None:
    monkeypatch.setattr(config, "PAPERLESS_URL", url)
    monkeypatch.setattr(config, "PAPERLESS_TOKEN", token)
    assert paperless_setup.get_paperless_credentials() == expected


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        ("y", True),
        ("Yes", True),
        ("", True),
        ("  ", True),
        ("n", False),
        ("No", False),
        ("j", False),
        ("maybe", False),
    ],
)
def test_confirm_continue_answers(
    monkeypatch: pytest.MonkeyPatch, answer: str, expected: bool
) -> None:
    monkeypatch.setattr(builtins, "input", lambda _prompt: answer)
    assert paperless_setup.confirm_continue_without_paperless() is expected


@pytest.mark.parametrize("exc", [EOFError, KeyboardInterrupt])
def test_confirm_continue_aborts_on_interrupt(
    monkeypatch: pytest.MonkeyPatch, exc: type[BaseException]
) -> None:
    def raise_exc(_prompt: str) -> str:
        raise exc

    monkeypatch.setattr(builtins, "input", raise_exc)
    assert paperless_setup.confirm_continue_without_paperless() is False


@pytest.mark.parametrize(
    ("system", "shell", "expected_snippet"),
    [
        ("Windows", "", '[Environment]::SetEnvironmentVariable("PAPERLESS_URL"'),
        ("Linux", "/bin/bash", "source ~/.bashrc"),
        ("Linux", "/usr/bin/zsh", "source ~/.zshrc"),
        ("Darwin", "/bin/bash", "source ~/.bashrc"),
        ("Linux", "/usr/bin/fish", "set -Ux PAPERLESS_URL"),
        ("Linux", "", "source ~/.bashrc"),
        ("Darwin", "", "source ~/.zshrc"),
        ("Linux", "/bin/tcsh", "source ~/.bashrc"),
    ],
)
def test_instructions_match_shell(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    system: str,
    shell: str,
    expected_snippet: str,
) -> None:
    monkeypatch.setattr(paperless_setup.platform, "system", lambda: system)
    monkeypatch.setenv("SHELL", shell)
    paperless_setup.print_paperless_setup_instructions(["PAPERLESS_URL"])
    out = capsys.readouterr().out
    assert expected_snippet in out
    assert "PAPERLESS_URL=" in out  # .env option is always shown
    assert "Prefer Option A" in out  # token storage warning is always shown


def test_instructions_only_list_missing_vars(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(paperless_setup.platform, "system", lambda: "Linux")
    paperless_setup.print_paperless_setup_instructions(["PAPERLESS_API_TOKEN"])
    out = capsys.readouterr().out
    assert "PAPERLESS_API_TOKEN" in out
    assert "PAPERLESS_URL" not in out


@pytest.mark.parametrize(
    ("url", "reason"),
    [
        ("paperless.local", "PAPERLESS_URL: must start with http:// or https://"),
        (None, "PAPERLESS_URL: not set"),
        ("https://your-paperless-instance.com", "PAPERLESS_URL: still the example"),
    ],
)
def test_instructions_say_why_var_is_invalid(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    url: str | None,
    reason: str,
) -> None:
    monkeypatch.setattr(config, "PAPERLESS_URL", url)
    paperless_setup.print_paperless_setup_instructions(["PAPERLESS_URL"])
    assert reason in capsys.readouterr().out


@pytest.mark.parametrize(
    ("raw", "expected"),
    [(None, None), ("", None), ("   ", None), ("  value \n", "value")],
)
def test_env_strips_values(
    monkeypatch: pytest.MonkeyPatch, raw: str | None, expected: str | None
) -> None:
    if raw is None:
        monkeypatch.delenv("DOCUPARSE_TEST_VAR", raising=False)
    else:
        monkeypatch.setenv("DOCUPARSE_TEST_VAR", raw)
    assert config._env("DOCUPARSE_TEST_VAR") == expected


_UPLOAD_ENABLE_CASES: list[tuple[str, bool, bool]] = [
    ("", True, False),
    ("1", True, False),
    (" Yes ", True, False),
    ("False", False, False),
    ("OFF", False, False),
    ("0", False, False),
    ("disabled", True, True),
    ("none", True, True),
]


@pytest.mark.parametrize(
    ("raw", "enabled"), [(raw, enabled) for raw, enabled, _ in _UPLOAD_ENABLE_CASES]
)
def test_parse_upload_enable(
    capsys: pytest.CaptureFixture[str], raw: str, enabled: bool
) -> None:
    assert config._parse_upload_enable(raw) is enabled
    assert capsys.readouterr().out == ""  # parsing at import time never prints


@pytest.mark.parametrize(
    ("raw", "warns"), [(raw, warns) for raw, _, warns in _UPLOAD_ENABLE_CASES]
)
def test_warn_if_unknown_upload_enable(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    raw: str,
    warns: bool,
) -> None:
    monkeypatch.setattr(config, "PAPERLESS_UPLOAD_ENABLE_RAW", raw)
    paperless_setup.warn_if_unknown_upload_enable()
    assert ("Unknown PAPERLESS_UPLOAD_ENABLE" in capsys.readouterr().out) is warns


@pytest.mark.parametrize("reason", ["no route", "no route.", "  no route. "])
def test_connection_failure_punctuation(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], reason: str
) -> None:
    monkeypatch.setattr(config, "PAPERLESS_URL", "https://p.example")
    paperless_setup.print_paperless_connection_failure(reason)
    first_line = capsys.readouterr().out.splitlines()[0]
    assert first_line.endswith(": no route.")
