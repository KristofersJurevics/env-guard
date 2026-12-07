"""An extra-key allowlist does not suppress other strict checks or leak values."""

import json
import pytest
from env_guard.cli import main


@pytest.mark.parametrize("flags", [
    ["--ignore-extra", "LOCAL, DEBUG"],
    ["--ignore-extra", "LOCAL", "--ignore-extra", "DEBUG"],
])
def test_ignored_extras_pass_strict_and_disappear_from_report(tmp_path, capsys, flags):
    env = tmp_path / ".env"
    example = tmp_path / ".env.example"
    env.write_text("REQUIRED=secret-value\nLOCAL=private-value\nDEBUG=1\n")
    example.write_text("REQUIRED=\n")
    assert main(["--env", str(env), "--example", str(example), "--strict", "--format", "json", *flags]) == 0
    output = capsys.readouterr()
    result = json.loads(output.out)
    assert result["extra"] == [] and result["ok"] is True
    assert "secret-value" not in output.out + output.err
    assert "private-value" not in output.out + output.err


@pytest.mark.parametrize("text,expected", [
    ("LOCAL=ok\n", {"missing": ["REQUIRED"]}),
    ("REQUIRED=\nLOCAL=ok\n", {"empty": ["REQUIRED"]}),
    ("REQUIRED=x\nLOCAL=x\nLOCAL=y\n", {"duplicates": ["LOCAL"]}),
    ("REQUIRED=x\nLOCAL=x\nOTHER=y\n", {"extra": ["OTHER"]}),
])
def test_ignore_extra_preserves_other_failures(tmp_path, capsys, text, expected):
    env = tmp_path / ".env"
    example = tmp_path / ".env.example"
    env.write_text(text)
    example.write_text("REQUIRED=\n")
    assert main(["--env", str(env), "--example", str(example), "--strict", "--format", "json",
                 "--ignore-extra", "LOCAL,REQUIRED"]) == 1
    result = json.loads(capsys.readouterr().out)
    assert result["ok"] is False
    for category, keys in expected.items():
        assert result[category] == keys


def test_allowlist_is_case_sensitive_and_text_report_uses_it(tmp_path, capsys):
    env = tmp_path / ".env"
    example = tmp_path / ".env.example"
    env.write_text("REQUIRED=x\nLOCAL=y\n")
    example.write_text("REQUIRED=\n")
    args = ["--env", str(env), "--example", str(example), "--strict", "--no-color"]
    assert main([*args, "--ignore-extra", "local"]) == 1
    assert "LOCAL" in capsys.readouterr().out
    assert main([*args, "--ignore-extra", " , LOCAL, "]) == 0
    assert "LOCAL" not in capsys.readouterr().out
