"""
Claude API integration for PDF bill analysis
"""

import base64
import os

import anthropic

from .config import CLAUDE_MAX_TOKENS, CLAUDE_MODEL, EXTRACTION_PROMPT

client: anthropic.Anthropic = anthropic.Anthropic(
    api_key=os.environ.get("ANTHROPIC_API_KEY")
)


def analyze_bill_pdf(pdf_path: str) -> str | None:
    """Analyze a bill PDF using Claude AI to extract structured data.
    Returns the raw response text from Claude or None.
    """
    with open(pdf_path, "rb") as pdf_file:
        pdf_data: str = base64.standard_b64encode(pdf_file.read()).decode("utf-8")

    message: anthropic.types.Message = client.messages.create(
        model=CLAUDE_MODEL,
        max_tokens=CLAUDE_MAX_TOKENS,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "document",
                        "source": {
                            "type": "base64",
                            "media_type": "application/pdf",
                            "data": pdf_data,
                        },
                    },
                    {"type": "text", "text": EXTRACTION_PROMPT},
                ],
            }
        ],
    )

    if message.stop_reason in ("max_tokens", "refusal"):
        return None

    # Thinking blocks precede the answer, so search for the first text block.
    text: str | None = next(
        (block.text for block in message.content if block.type == "text"), None
    )

    if text is None or text == "error":
        return None

    return text
