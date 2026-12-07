"""Parser for .env and .env.example files."""

from dataclasses import dataclass, field
from pathlib import Path
import re

_KEY_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


@dataclass
class ParsedEnv:
    values: dict[str, str] = field(default_factory=dict)
    raw_values: dict[str, str] = field(default_factory=dict)
    duplicates: list[str] = field(default_factory=list)


def _strip_inline_comment(raw: str) -> str:
    """Strip an unquoted `# comment` from the right side of a raw value."""
    in_single = False
    in_double = False
    escaped = False
    for idx, ch in enumerate(raw):
        if escaped:
            escaped = False
            continue
        if ch == "\\" and in_double:
            escaped = True
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == "#" and not in_single and not in_double:
            if idx == 0 or raw[idx - 1].isspace():
                return raw[:idx].rstrip()
    return raw.strip()


def _unquote(val: str) -> str:
    if len(val) >= 2 and val[0] == val[-1] and val[0] in ('"', "'"):
        inner = val[1:-1]
        if val[0] == '"':
            inner = (
                inner.replace('\\"', '"')
                .replace("\\n", "\n")
                .replace("\\r", "\r")
                .replace("\\t", "\t")
                .replace("\\\\", "\\")
            )
        return inner
    return val


def _double_quote_closed(raw: str) -> bool:
    """Whether a value starting with a double quote has an unescaped closing quote."""
    escaped = False
    for char in raw[1:]:
        if escaped:
            escaped = False
        elif char == "\\":
            escaped = True
        elif char == '"':
            return True
    return False


def parse_env_text(text: str) -> ParsedEnv:
    """Parse dotenv content, preserving order, tracking duplicates, and handling quotes/exports."""
    parsed = ParsedEnv()
    lines = text.splitlines()
    index = 0
    while index < len(lines):
        line = lines[index]
        index += 1
        stripped = line.lstrip()
        if not stripped or stripped.startswith("#"):
            continue

        if stripped.startswith("export ") or stripped.startswith("export\t"):
            stripped = stripped[6:].lstrip()

        if "=" not in stripped:
            continue

        key_part, val_part = stripped.split("=", 1)
        key = key_part.strip()
        if not _KEY_RE.match(key):
            continue

        raw = val_part.lstrip()
        if raw.startswith('"') and not _double_quote_closed(raw):
            candidate = raw
            end = index
            while end < len(lines):
                candidate += "\n" + lines[end]
                end += 1
                if _double_quote_closed(candidate):
                    raw = candidate
                    index = end
                    break
        cleaned_raw = _strip_inline_comment(raw)
        decoded = _unquote(cleaned_raw)

        if key in parsed.values and key not in parsed.duplicates:
            parsed.duplicates.append(key)
        parsed.values[key] = decoded
        parsed.raw_values[key] = cleaned_raw

    return parsed


def parse_env_file(path: Path) -> ParsedEnv:
    """Read and parse a dotenv file from disk."""
    return parse_env_text(path.read_text(encoding="utf-8"))
