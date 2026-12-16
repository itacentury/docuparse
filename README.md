# Docuparse

[![CI](https://github.com/itacentury/docuparse/actions/workflows/ci.yml/badge.svg)](https://github.com/itacentury/docuparse/actions/workflows/ci.yml)

AI-powered bill parser that extracts structured data from PDF receipts using Claude and optionally uploads them to Paperless-ngx.

## Requirements

- Python 3.12+
- [uv](https://docs.astral.sh/uv/)
- [Anthropic API Key](https://console.anthropic.com/)
- (Optional) Paperless-ngx instance — without one, docuparse warns at startup unless `PAPERLESS_UPLOAD_ENABLE=0` is set

## Installation

```bash
uv sync
```

## Configuration

Create a `.env` file in the directory you run docuparse from (or one of its parent directories, e.g. the project root):

```env
ANTHROPIC_API_KEY=your-api-key

# Optional: Paperless-ngx integration (or set PAPERLESS_UPLOAD_ENABLE=0)
PAPERLESS_URL=https://your-paperless-instance.com
PAPERLESS_API_TOKEN=your-paperless-token
```

Instead of a `.env` file, the Paperless variables can also be set as permanent environment variables:

> **Prefer the `.env` file** (make sure it is not committed; docuparse's own `.gitignore` covers it). The commands below put the token in plain text into your shell history (e.g. PowerShell's `ConsoleHost_history.txt`) or into dotfiles, which are often synced to Git repositories.

- **Windows (PowerShell):**
  ```powershell
  [Environment]::SetEnvironmentVariable("PAPERLESS_URL", "https://your-paperless-instance.com", "User")
  [Environment]::SetEnvironmentVariable("PAPERLESS_API_TOKEN", "your-paperless-token", "User")
  ```
  Then open a new terminal.
- **bash / zsh (Linux, macOS):** add to `~/.bashrc` or `~/.zshrc`, depending on your shell:
  ```bash
  export PAPERLESS_URL="https://your-paperless-instance.com"
  export PAPERLESS_API_TOKEN="your-paperless-token"
  ```
  Then run `source ~/.bashrc` (or `~/.zshrc`).
- **fish:**
  ```fish
  set -Ux PAPERLESS_URL "https://your-paperless-instance.com"
  set -Ux PAPERLESS_API_TOKEN "your-paperless-token"
  ```

The startup warning shows the commands for your shell (detected from `$SHELL`).

The API token can be found in Paperless-ngx under *Profile → API Auth Token*.

The Paperless upload is enabled by default. If `PAPERLESS_URL` or `PAPERLESS_API_TOKEN` is missing, docuparse warns at startup, shows these instructions and asks `Continue without Paperless upload? [Y/n]`. Pressing Enter continues without uploading; `n` quits.

If both are set, docuparse also checks at startup that the server is reachable and accepts the token. If it doesn't, docuparse says why (e.g. `server not reachable`, `API token rejected`, `access denied (HTTP 403)`) and asks the same question. The check does not confirm that the token's user may add documents; give that user the "Document: Add" permission.

The connection check needs Paperless-ngx 2.1 or newer. Older versions lack `/api/profile/` and are reported as `URL does not point to a Paperless-ngx instance`.

If you don't use Paperless-ngx, set `PAPERLESS_UPLOAD_ENABLE=0` in your `.env` or environment to disable the upload and skip the startup check.

## Usage

```bash
uv run docuparse
```

Or run as module:

```bash
uv run python -m docuparse
```

A file dialog opens to select PDF bills. The extracted data is saved to `~/Downloads/bills-YYYY-MM-DD.json`.

## Development

```bash
uv sync
```

The `dev` dependency group is installed automatically.

Lint and format:

```bash
uv run ruff check docuparse/
uv run ruff format docuparse/
```

Type checking:

```bash
uv run mypy docuparse/
```

Run tests:

```bash
uv run pytest
```
