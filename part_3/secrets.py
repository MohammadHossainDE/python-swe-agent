
import re


SECRET_PATTERNS = [
    r"sk-[A-Za-z0-9_-]{20,}",
    r"sk-or-v1-[A-Za-z0-9_-]{20,}",
    r"AIza[A-Za-z0-9_-]{20,}",
    r"OPENAI_API_KEY\s*=\s*\S+",
    r"OPENROUTER_API_KEY\s*=\s*\S+",
    r"GEMINI_API_KEY\s*=\s*\S+",
    r"GOOGLE_API_KEY\s*=\s*\S+",
    r"api[_-]?key\s*[:=]\s*\S+",
    r"password\s*[:=]\s*\S+",
    r"token\s*[:=]\s*\S+"
]


def redact_secrets(text):
    redacted = text

    for pattern in SECRET_PATTERNS:
        redacted = re.sub(
            pattern,
            "[REDACTED_SECRET]",
            redacted,
            flags=re.IGNORECASE
        )

    return redacted