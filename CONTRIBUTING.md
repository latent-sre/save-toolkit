# Contributing

## 1. Set up

Run `uv sync --locked` from the repository root with Python 3.14 or newer. Use the resulting
virtual environment for the commands below.

## 2. Make the change

Follow the [fleet rules](AGENTS.md). Keep change history and review annotations out of agent,
skill, and command instructions.

After editing `agents/` or `skills/`, run
`python scripts/generate_platform_adapters.py --write` and commit the generated files alongside the source.

## 3. Verify in proportion to the change

- **Always before pushing:** `python scripts/gate_a.py` (checks links and generated adapters).
- **Code, tests, hooks, or generator changes:** `python -m pytest -q scripts` (plus `ruff check` and `mypy` for Python in [configured modules](pyproject.toml)).
- **Evals:** follow the [eval change guide](evals/README.md#change-the-evals).

## 4. Open a pull request

Target `main`, summarize user-facing changes in [CHANGELOG.md](CHANGELOG.md) under `[Unreleased]`,
and report what you verified. Maintainers merge.

For a Claude marketplace release, bump [the plugin version](.claude-plugin/plugin.json) and verify
the updated plugin installs cleanly.
