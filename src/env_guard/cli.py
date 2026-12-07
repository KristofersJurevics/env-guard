"""CLI entry point for env-guard."""

import argparse
import json
import os
import sys
from pathlib import Path

from .checker import CheckReport, compare_envs, fix_env_file
from .parser import ParsedEnv, parse_env_file

RED = "\033[31m"
YELLOW = "\033[33m"
GREEN = "\033[32m"
CYAN = "\033[36m"
RESET = "\033[0m"


def _use_color(no_color_flag: bool) -> bool:
    if no_color_flag or os.environ.get("NO_COLOR"):
        return False
    return sys.stdout.isatty()


def _paint(text: str, code: str, enabled: bool) -> str:
    return f"{code}{text}{RESET}" if enabled else text


def format_text_report(report: CheckReport, color: bool) -> str:
    """Format report with key names only (never values)."""
    sections: list[str] = []
    if report.missing:
        header = _paint(f"Missing keys ({len(report.missing)}):", RED, color)
        items = "\n".join(f"  - {k}" for k in report.missing)
        sections.append(f"{header}\n{items}")
    if report.empty:
        header = _paint(f"Empty keys ({len(report.empty)}):", YELLOW, color)
        items = "\n".join(f"  - {k}" for k in report.empty)
        sections.append(f"{header}\n{items}")
    if report.extra:
        header = _paint(f"Extra keys ({len(report.extra)}):", CYAN, color)
        items = "\n".join(f"  - {k}" for k in report.extra)
        sections.append(f"{header}\n{items}")
    if report.duplicates:
        header = _paint(f"Duplicate keys ({len(report.duplicates)}):", YELLOW, color)
        items = "\n".join(f"  - {k}" for k in report.duplicates)
        sections.append(f"{header}\n{items}")

    if not sections:
        return _paint("All environment variables match.", GREEN, color)
    return "\n".join(sections)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="env-guard",
        description="Compare .env against .env.example without exposing secret values.",
    )
    parser.add_argument("--env", default=".env", help="Path to .env file (default: .env).")
    parser.add_argument("--example", default=".env.example", help="Path to .env.example file (default: .env.example).")
    parser.add_argument("--fix", action="store_true", help="Append missing keys from example to .env.")
    parser.add_argument("--ignore-extra", action="append", default=[], metavar="KEY1,KEY2",
                        help="Allow listed extra keys (repeatable; other strict checks still apply).")
    parser.add_argument("--strict", action="store_true", help="Exit non-zero on extra, empty, or duplicate keys too.")
    parser.add_argument("--format", choices=["text", "json"], default="text", help="Output format (default: text).")
    parser.add_argument("--no-color", action="store_true", help="Disable ANSI color output.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    env_path = Path(args.env)
    example_path = Path(args.example)

    if not example_path.is_file():
        print(f"Error: Example file not found: {example_path}", file=sys.stderr)
        return 2

    added: list[str] = []
    if args.fix:
        added = fix_env_file(env_path, example_path)

    if env_path.is_file():
        env_parsed = parse_env_file(env_path)
    elif env_path.exists():
        print(f"Error: Env path is not a file: {env_path}", file=sys.stderr)
        return 2
    else:
        env_parsed = ParsedEnv()

    example_parsed = parse_env_file(example_path)
    report = compare_envs(env_parsed, example_parsed)
    ignored_extra = {key.strip() for group in args.ignore_extra for key in group.split(",") if key.strip()}
    report.extra = [key for key in report.extra if key not in ignored_extra]

    if args.format == "json":
        payload = {
            "missing": report.missing,
            "extra": report.extra,
            "empty": report.empty,
            "duplicates": report.duplicates,
            "added": added,
            "ok": not report.has_errors(strict=args.strict),
        }
        print(json.dumps(payload, indent=2))
    else:
        color = _use_color(args.no_color)
        if added:
            print(_paint(f"Appended {len(added)} missing key(s): {', '.join(added)}", GREEN, color))
        print(format_text_report(report, color))

    return 1 if report.has_errors(strict=args.strict) else 0


if __name__ == "__main__":
    sys.exit(main())
