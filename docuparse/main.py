"""Main application logic for docuparse."""

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import requests

from .claude_api import analyze_bill_pdf
from .config import (
    EXPORT_JSON_PATH,
    PAPERLESS_TOTAL_ID,
    PAPERLESS_UPLOAD_ENABLE,
)
from .paperless_api import check_paperless_connection, upload_to_paperless
from .paperless_setup import (
    confirm_continue_without_paperless,
    get_missing_paperless_vars,
    get_paperless_credentials,
    print_paperless_connection_failure,
    print_paperless_setup_instructions,
    warn_if_unknown_upload_enable,
)
from .ui import select_pdf_files
from .utils import parse_json_from_markdown
from .validators import validate_bill_total


def convert_date_to_iso8601(date_str: str | None) -> str | None:
    """Convert various date formats to ISO 8601 datetime format."""
    if not date_str:
        return None

    try:
        # Try parsing as YYYY-MM-DD first
        if "-" in date_str:
            dt = datetime.strptime(date_str, "%Y-%m-%d")
        # Try DD.MM.YYYY or DD.MM.YY format
        elif "." in date_str:
            parts = date_str.split(".")
            # Check if year is 2 or 4 digits
            if len(parts[2]) == 4:
                dt = datetime.strptime(date_str, "%d.%m.%Y")
            else:
                dt = datetime.strptime(date_str, "%d.%m.%y")
        else:
            dt = datetime.strptime(date_str, "%Y%m%d")

        # Format as ISO 8601 with midnight time
        return dt.strftime("%Y-%m-%dT00:00:00Z")
    except ValueError:
        print(f"  ⚠ Could not parse date '{date_str}'.")
        return None


def upload_bills_to_paperless(
    valid_pdfs: list[str],
    valid_bills: list[dict[str, Any]],
    credentials: tuple[str, str] | None,
) -> tuple[int, int] | None:
    """Upload PDF bills to Paperless-ngx.

    credentials is (url, token) from the startup check, or None to skip.
    Return (success, failed) counts or None if skipped.
    """
    if not valid_bills:
        print("\n⚠ No valid bills. Skipping upload.")
        return None

    # The user was already warned at startup; the statistics show "skipped".
    if credentials is None:
        return None
    paperless_url, paperless_token = credentials

    if len(valid_pdfs) != len(valid_bills):
        print("\n⚠ PDFs and bills lists have different lengths. Skipping upload.")
        return None

    print("\n📤 Uploading to Paperless-ngx...", end="")

    uploaded: int = 0
    failed: int = 0

    for pdf, bill in zip(valid_pdfs, valid_bills):
        try:
            title: str = f"{bill.get('store', 'Bill')}"
            total_price: float = bill.get("total", 0.0)
            created_datetime: str | None = convert_date_to_iso8601(bill.get("date"))

            upload_to_paperless(
                pdf_path=pdf,
                token=paperless_token,
                paperless_url=paperless_url,
                title=title,
                created=created_datetime,
                custom_fields={PAPERLESS_TOTAL_ID: total_price},
            )

            print(".", end="")
            uploaded += 1

        except requests.HTTPError as e:
            print(f"\n  ⚠ Upload failed: {e}")
            failed += 1
            if hasattr(e, "response") and e.response is not None:
                try:
                    error_details = e.response.json()
                    print(f"    Details: {error_details}")
                except (ValueError, KeyError):
                    print(f"    Response: {e.response.text}")
        except requests.RequestException as e:
            print(f"\n  ⚠ Upload failed: {e}")
            failed += 1
        except FileNotFoundError as e:
            print(f"\n  ⚠ File not found: {e}")
            failed += 1

    print(" Done")
    return (uploaded, failed)


def validate_bill(bill_data: dict[str, Any]) -> dict[str, bool | float | str] | None:
    """Validate bill total. Return None on error, otherwise the result object."""
    result: dict[str, bool | float | str] | None = validate_bill_total(bill_data)

    if result is None:
        print("  ⚠ Validation failed.")
        return None

    return result


def print_bill(validation_result: dict[str, bool | float | str]) -> None:
    """Print bill validation result."""
    print(f"  {validation_result['message']}")

    if validation_result["valid"]:
        return

    print(f"    Calculated: {validation_result['calculated_sum']}€")
    print(f"    Declared:   {validation_result['declared_total']}€")
    print(f"    Difference: {validation_result['difference']}€")
    print("  ⚠ Price mismatch - data may be incorrect.")


def save_bills_to_json(data: list[dict[str, Any]]) -> None:
    """Save extracted items to a JSON file."""
    if not data:
        print("\n⚠ No valid bills. Skipping JSON export.")
        return

    filename: str = f"bills-{datetime.now().date()}.json"
    filepath: Path = EXPORT_JSON_PATH / filename
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, sort_keys=False)


def rename_failed_pdf(pdf: str) -> None:
    """Rename a PDF by appending '_failed' to its stem."""
    pdf_path: Path = Path(pdf)
    new_file: Path = pdf_path.parent / f"{pdf_path.stem}_failed.pdf"
    try:
        pdf_path.rename(new_file)
    except OSError as e:
        print(f"  ⚠ Could not rename: {e}")


def print_statistics(
    valid_count: int,
    skipped_count: int,
    total_count: int,
    failed_count: int,
    upload_result: tuple[int, int] | None,
) -> None:
    """Print summary statistics for processed bills."""
    print("\n" + "=" * 50)
    print("📊 STATISTICS")
    print("=" * 50)
    print(f"  ✓ Valid bills:    {valid_count} of {total_count}")
    print(f"  ✗ Failed bills:   {failed_count}")
    print(f"  ⏭ Skipped bills:  {skipped_count}")

    if upload_result is None:
        print("  ☁ Upload:        skipped")
    else:
        uploaded, upload_failed = upload_result
        print(f"  ☁ Uploaded:      {uploaded} of {valid_count}")
        if upload_failed > 0:
            print(f"  ⚠ Upload errors: {upload_failed}")


def _ask_continue_without_paperless() -> tuple[bool, None]:
    """Ask whether to go on without upload; return (continue, no credentials)."""
    proceed: bool = confirm_continue_without_paperless()
    if proceed:
        print()
    return proceed, None


def _paperless_startup_check() -> tuple[bool, tuple[str, str] | None]:
    """Check the Paperless configuration and connection before any work.

    Return (continue, credentials). credentials is None when the upload is
    disabled, not configured or the server cannot be used.
    """
    if not PAPERLESS_UPLOAD_ENABLE:
        return True, None

    missing: list[str] = get_missing_paperless_vars()
    credentials: tuple[str, str] | None = get_paperless_credentials()
    if missing or credentials is None:
        print_paperless_setup_instructions(missing)
        return _ask_continue_without_paperless()

    print("🔌 Checking Paperless-ngx connection...", end="", flush=True)
    # The timeout does not cover DNS resolution, so this can take longer;
    # treat Ctrl+C like declining the prompt instead of printing a traceback.
    try:
        reason: str | None = check_paperless_connection(*credentials)
    except KeyboardInterrupt:
        print()
        return False, None
    if reason is None:
        print(" OK\n")
        return True, credentials

    print()
    print_paperless_connection_failure(reason)
    return _ask_continue_without_paperless()


def main() -> None:
    """Run docuparse."""
    print("=== DOCUPARSE ===\n")

    warn_if_unknown_upload_enable()
    proceed, credentials = _paperless_startup_check()
    if not proceed:
        print("Aborted.")
        return

    pdfs: list[str] | None = select_pdf_files()
    if not pdfs:
        print("⚠ No files selected.")
        return

    valid_bills: list[dict[str, Any]] = []
    valid_pdfs: list[str] = []
    failed_count: int = 0
    skipped_count: int = 0

    for pdf in pdfs:
        print(f"\n📄 Analyzing: {pdf}")

        if Path(pdf).stem.endswith("_failed"):
            skipped_count += 1
            print("  ⏭ Skipping: already marked as failed.")
            continue

        response: str | None = analyze_bill_pdf(pdf)

        if response is None:
            failed_count += 1
            rename_failed_pdf(pdf)
            continue

        try:
            bill_data: dict[str, Any] = parse_json_from_markdown(response)
        except (json.JSONDecodeError, ValueError):
            failed_count += 1
            rename_failed_pdf(pdf)
            continue

        print(json.dumps(bill_data, indent=2, ensure_ascii=False))

        result: dict[str, bool | float | str] | None = validate_bill(bill_data)

        if result is None:
            failed_count += 1
            rename_failed_pdf(pdf)
            continue

        print_bill(result)

        if not result["valid"]:
            failed_count += 1
            rename_failed_pdf(pdf)
            continue

        valid_bills.append(bill_data)
        valid_pdfs.append(pdf)

    save_bills_to_json(valid_bills)
    upload_result: tuple[int, int] | None = upload_bills_to_paperless(
        valid_pdfs, valid_bills, credentials
    )
    print_statistics(
        len(valid_bills), skipped_count, len(pdfs), failed_count, upload_result
    )


if __name__ == "__main__":
    main()
