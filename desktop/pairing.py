"""Read the same non-empty ASCII pairing code for each transport."""
from pathlib import Path


def validate_code(value: str) -> str:
    if not value or not value.isascii() or not value.isprintable() or "|" in value:
        raise ValueError("Invalid pairing code")
    return value


def read_code(path: str) -> str:
    return validate_code(Path(path).read_text(encoding="ascii").strip())
