# env-guard

Compare `.env` against `.env.example` to catch missing, extra, empty, and duplicate environment variables in CI or local dev.

## Features

- Reports **missing**, **empty**, **extra**, and **duplicate** variables without ever printing secret values.
- Parses comments, inline `#` comments, single/double quotes, escaped characters, `export KEY=`, and `=` inside values.
- Double-quoted values may span lines; interior blank lines, indentation and `#` characters are retained. Escaped quotes stay inside the value, and `--fix` preserves the full quoted value. Unterminated quotes retain the existing permissive single-line behavior.
- `--fix` appends missing keys from `.env.example` safely without touching existing values.
- `--strict` mode for CI pipelines (fails on extra, empty, or duplicate keys too).
- `--format json` output for scripts, plus ANSI color output respecting `NO_COLOR` and non-TTY streams.

![env-guard demo](docs/demo.svg)

## Install

```bash
cd projects/env-guard
python -m venv .venv
# On Windows: .venv\Scripts\activate
# On macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
```

## Usage

Run against the included sample files:

```bash
env-guard --env examples/.env --example examples/.env.example
```

Sample output:

```text
Missing keys (2):
  - DATABASE_URL
  - FEATURE_FLAGS
Empty keys (1):
  - API_SECRET
Extra keys (1):
  - LEGACY_TOKEN
```

Auto-append missing keys or output JSON:

```bash
env-guard --env examples/.env --example examples/.env.example --format json
env-guard --fix
env-guard --strict
```

### Exit codes

| Code | Meaning |
|---|---|
| `0` | All required keys are present (and no extra/empty/duplicates if `--strict`). |
| `1` | Missing keys found (or extra/empty/duplicates when `--strict` is enabled). |
| `2` | `.env.example` not found or invalid arguments. |

## Running tests

```bash
pytest -q
```

## Contributing

Contributions are welcome! See [CONTRIBUTING.md](CONTRIBUTING.md) for setup and commit guidelines.

### Good first issues

1. Add `--ignore-extra KEY1,KEY2` to allow known local-only keys even in `--strict` mode.
2. Support multi-line double-quoted values in `parser.py`.
3. Add a `--check-types` annotation convention in `.env.example` comments (e.g. `# @int`, `# @url`).

## Roadmap

- [ ] GitHub Actions pre-commit hook example
- [ ] Support comparing against multiple `.env.*` files at once
- [ ] Optional schema validation file (`env.schema.json`)
