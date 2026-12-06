"""Tests for env-guard."""

import json
from pathlib import Path

from env_guard.checker import compare_envs, fix_env_file
from env_guard.cli import main
from env_guard.parser import parse_env_text


def test_parser_handles_comments_quotes_exports_and_duplicates():
    text = """
    # Full line comment
    export FOO=bar # inline comment
    BAR="hello # not comment"
    BAZ='single quoted \\n literal'
    ESCAPED="line1\\n\\"quoted\\""
    CONN=postgres://user:pass@host/db?ssl=true
    EMPTY_ONE=
    EMPTY_TWO=""
    DUP=first
    DUP=second
    INVALID LINE WITHOUT EQUALS
    9BAD_KEY=nope
    """
    parsed = parse_env_text(text)
    assert parsed.values["FOO"] == "bar"
    assert parsed.values["BAR"] == "hello # not comment"
    assert parsed.values["BAZ"] == "single quoted \\n literal"
    assert parsed.values["ESCAPED"] == 'line1\n"quoted"'
    assert parsed.values["CONN"] == "postgres://user:pass@host/db?ssl=true"
    assert parsed.values["EMPTY_ONE"] == ""
    assert parsed.values["EMPTY_TWO"] == ""
    assert parsed.values["DUP"] == "second"
    assert parsed.duplicates == ["DUP"]
    assert "9BAD_KEY" not in parsed.values


def test_compare_reports_all_categories():
    example = parse_env_text("A=1\nB=2\nC=3\n")
    env = parse_env_text("A=1\nB=\nEXTRA=9\nA=2\n")
    report = compare_envs(env, example)
    assert report.missing == ["C"]
    assert report.extra == ["EXTRA"]
    assert report.empty == ["B"]
    assert report.duplicates == ["A"]
    assert report.has_errors(strict=False) is True


def test_exit_codes_normal_strict_and_missing_example(tmp_path: Path):
    ex = tmp_path / ".env.example"
    env = tmp_path / ".env"
    ex.write_text("KEY_A=1\nKEY_B=2\n", encoding="utf-8")

    # Missing KEY_B -> exit 1
    env.write_text("KEY_A=ok\n", encoding="utf-8")
    assert main(["--env", str(env), "--example", str(ex)]) == 1

    # All required keys present, but extra & empty -> 0 normally, 1 with --strict
    env.write_text("KEY_A=ok\nKEY_B=\nEXTRA_KEY=val\n", encoding="utf-8")
    assert main(["--env", str(env), "--example", str(ex)]) == 0
    assert main(["--env", str(env), "--example", str(ex), "--strict"]) == 1

    # Missing example -> exit 2
    assert main(["--env", str(env), "--example", str(tmp_path / "nope.example")]) == 2


def test_fix_appends_missing_and_is_idempotent(tmp_path: Path):
    ex = tmp_path / ".env.example"
    env = tmp_path / ".env"
    ex.write_text("PORT=8080\nSECRET=\nHOST=\"localhost\"\n", encoding="utf-8")
    # No trailing newline on purpose
    env.write_text("PORT=3000", encoding="utf-8")

    added_first = fix_env_file(env, ex)
    assert added_first == ["SECRET", "HOST"]
    content = env.read_text(encoding="utf-8")
    assert content.startswith("PORT=3000\n")
    assert "SECRET=\n" in content
    assert 'HOST="localhost"\n' in content

    # Running fix again must do nothing and keep existing values intact
    added_second = fix_env_file(env, ex)
    assert added_second == []
    assert env.read_text(encoding="utf-8") == content


def test_json_output_and_no_secret_leakage(tmp_path: Path, capsys):
    ex = tmp_path / ".env.example"
    env = tmp_path / ".env"
    secret = "super_secret_token_do_not_leak"
    ex.write_text("API_KEY=\nEMPTY_KEY=\nMISSING_VAR=default_val\n", encoding="utf-8")
    env.write_text(f"API_KEY={secret}\nEXTRA_KEY={secret}\nEMPTY_KEY=\n", encoding="utf-8")

    code = main(["--env", str(env), "--example", str(ex), "--format", "json"])
    assert code == 1
    out = capsys.readouterr()
    assert secret not in out.out
    assert secret not in out.err
    data = json.loads(out.out)
    assert data["missing"] == ["MISSING_VAR"]
    assert data["extra"] == ["EXTRA_KEY"]
    assert data["empty"] == ["EMPTY_KEY"]
    assert data["ok"] is False


def test_no_color_env_disables_ansi(tmp_path: Path, monkeypatch, capsys):
    monkeypatch.setenv("NO_COLOR", "1")
    ex = tmp_path / ".env.example"
    env = tmp_path / ".env"
    ex.write_text("REQ=1\n", encoding="utf-8")
    env.write_text("", encoding="utf-8")

    code = main(["--env", str(env), "--example", str(ex)])
    assert code == 1
    stdout = capsys.readouterr().out
    assert "\033[" not in stdout
    assert "REQ" in stdout
