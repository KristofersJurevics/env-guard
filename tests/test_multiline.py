"""Double-quoted logical values can span physical dotenv lines."""

import json
import pytest
from env_guard.cli import main
from env_guard.checker import fix_env_file
from env_guard.parser import parse_env_file, parse_env_text


@pytest.mark.parametrize("text,expected", [
    ('export KEY="first\n# inside = value\nlast" # outside\nNEXT=yes\n', 'first\n# inside = value\nlast'),
    ('KEY="first\nsay \\"hello\\"\\nlast"\nNEXT=yes\n', 'first\nsay "hello"\nlast'),
    ('KEY=" first  \n\n  last "\nNEXT=yes\n', ' first  \n\n  last '),
    ('KEY="first\r\nlast"\r\nNEXT=yes\r\n', 'first\nlast'),
])
def test_multiline_value_does_not_create_spurious_keys(text, expected):
    parsed = parse_env_text(text)
    assert parsed.values == {"KEY": expected, "NEXT": "yes"}
    assert parsed.duplicates == []


def test_duplicate_after_multiline_is_reported_once():
    parsed = parse_env_text('KEY="first\nKEY=inside\nlast"\nKEY=outside\n')
    assert parsed.values == {"KEY": "outside"}
    assert parsed.duplicates == ["KEY"]


def test_fix_preserves_multiline_raw_value_and_is_idempotent(tmp_path):
    example = tmp_path / ".env.example"
    env = tmp_path / ".env"
    example.write_text('CERT="first\n# not a comment\nlast"\n')
    env.write_text("EXISTING=keep\n")
    assert fix_env_file(env, example) == ["CERT"]
    assert parse_env_file(env).values == {"EXISTING": "keep", "CERT": "first\n# not a comment\nlast"}
    contents = env.read_bytes()
    assert fix_env_file(env, example) == []
    assert env.read_bytes() == contents


def test_unterminated_value_keeps_previous_permissive_single_line_behavior():
    parsed = parse_env_text('KEY="not closed\nNEXT=yes\n')
    assert parsed.values == {"KEY": '"not closed', "NEXT": "yes"}


def test_multiline_secret_not_printed_by_cli(tmp_path, capsys):
    env = tmp_path / ".env"
    example = tmp_path / ".env.example"
    env.write_text('CERT="first-secret\nlooks_like_a_key=secret\nlast-secret"\n')
    example.write_text("CERT=\n")
    assert main(["--env", str(env), "--example", str(example), "--strict", "--format", "json"]) == 0
    output = capsys.readouterr()
    assert json.loads(output.out)["ok"] is True
    assert "secret" not in output.out + output.err
