"""Startup check for the Paperless-ngx configuration."""

import os
import platform
from pathlib import Path

from . import config

URL_VAR: str = "PAPERLESS_URL"
TOKEN_VAR: str = "PAPERLESS_API_TOKEN"

_PLACEHOLDERS: dict[str, str] = {
    URL_VAR: "https://your-paperless-instance.com",
    TOKEN_VAR: "your-paperless-token",
}


def _current_values() -> dict[str, str | None]:
    """Return the configured value of each Paperless variable."""
    return {URL_VAR: config.PAPERLESS_URL, TOKEN_VAR: config.PAPERLESS_TOKEN}


def _invalid_reason(var: str, value: str | None) -> str | None:
    """Return why a Paperless variable is invalid, or None if it is valid."""
    # config._env() already strips values. Stripping again on purpose keeps this
    # check correct on its own (tests set unstripped values directly).
    if value is None or not value.strip():
        return "not set"
    value = value.strip()
    if value == _PLACEHOLDERS[var]:
        return "still the example value"
    if var == URL_VAR and not value.lower().startswith(("http://", "https://")):
        return "must start with http:// or https://"
    return None


def warn_if_unknown_upload_enable() -> None:
    """Warn if PAPERLESS_UPLOAD_ENABLE has a value that is neither on nor off."""
    raw: str = config.PAPERLESS_UPLOAD_ENABLE_RAW
    if not config.is_known_upload_enable(raw):
        print(f"⚠ Unknown PAPERLESS_UPLOAD_ENABLE={raw!r}, treating as enabled.")


def get_missing_paperless_vars() -> list[str]:
    """Return the names of Paperless environment variables that are unset or invalid."""
    return [
        var
        for var, value in _current_values().items()
        if _invalid_reason(var, value) is not None
    ]


def get_paperless_credentials() -> tuple[str, str] | None:
    """Return (url, token) if Paperless is configured correctly, otherwise None."""
    url: str | None = config.PAPERLESS_URL
    token: str | None = config.PAPERLESS_TOKEN
    if url is None or token is None or get_missing_paperless_vars():
        return None
    return url, token


def _os_specific_instructions(missing: list[str]) -> list[str]:
    """Build setup instructions for permanent environment variables.

    On Windows this is PowerShell; elsewhere the user's shell is taken from
    $SHELL, falling back to the platform default (zsh on macOS, bash otherwise).
    """
    system: str = platform.system()

    lines: list[str]
    if system == "Windows":
        lines = ["  Option B: Set user environment variables (PowerShell):"]
        lines += [
            f'    [Environment]::SetEnvironmentVariable("{var}", '
            f'"{_PLACEHOLDERS[var]}", "User")'
            for var in missing
        ]
        lines.append("    Then open a new terminal.")
        return lines

    shell: str = Path(os.environ.get("SHELL", "")).name
    if shell not in {"bash", "zsh", "fish"}:
        shell = "zsh" if system == "Darwin" else "bash"

    if shell == "fish":
        lines = ["  Option B: Set universal variables (fish):"]
        lines += [f'    set -Ux {var} "{_PLACEHOLDERS[var]}"' for var in missing]
        lines.append("    They apply to new and running fish sessions.")
        return lines

    rc_file: str = f"~/.{shell}rc"
    lines = [f"  Option B: Add to {rc_file} ({shell}):"]
    lines += [f'    export {var}="{_PLACEHOLDERS[var]}"' for var in missing]
    lines.append(f"    Then run: source {rc_file}")
    return lines


def print_paperless_setup_instructions(missing: list[str]) -> None:
    """Print a warning listing missing variables and how to set them."""
    print("⚠ Paperless-ngx is not configured. Bills will NOT be uploaded.")
    print("  Missing or invalid:")
    values: dict[str, str | None] = _current_values()
    for var in missing:
        reason: str | None = _invalid_reason(var, values.get(var))
        print(f"    {var}: {reason}" if reason else f"    {var}")
    print()
    print("  Option A: Add to (or create) a .env file in the directory you run")
    print("  docuparse from (or a parent directory):")
    for var in missing:
        print(f"    {var}={_PLACEHOLDERS[var]}")
    print()
    for line in _os_specific_instructions(missing):
        print(line)
    print()
    print("  Prefer Option A, and make sure the .env file is not committed")
    print("  (docuparse's own .gitignore covers it). With Option B the token is")
    print("  stored in plain text in your shell history or rc file (dotfiles are")
    print("  often synced to Git repositories).\n")
    print("  The API token can be found in Paperless-ngx under")
    print("  Profile → API Auth Token.")
    print("  To disable the upload and this check, set PAPERLESS_UPLOAD_ENABLE=0")
    print("  (in .env or as an environment variable).\n")


def print_paperless_connection_failure(reason: str) -> None:
    """Print why the connection check failed and what to check."""
    # Reasons from exception texts may already end in punctuation.
    reason = reason.strip()
    if not reason.endswith((".", "!", "?")):
        reason += "."
    print(f"⚠ Paperless-ngx at {config.PAPERLESS_URL} cannot be used: {reason}")
    print("  Bills will NOT be uploaded.")
    print("  Check PAPERLESS_URL and PAPERLESS_API_TOKEN, or set")
    print("  PAPERLESS_UPLOAD_ENABLE=0 to disable the upload.\n")


def confirm_continue_without_paperless() -> bool:
    """Ask whether to continue without uploading.

    Enter or y/yes continues; n, Ctrl+C or Ctrl+D (EOF) aborts.
    """
    try:
        answer: str = input("Continue without Paperless upload? [Y/n]: ")
    except (EOFError, KeyboardInterrupt):
        print()
        return False
    return answer.strip().lower() in {"", "y", "yes"}
