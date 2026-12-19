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

- During iteration, run the tests that exercise the affected code, hook, or generator, including
  when editing its tests. Run `ruff check`, `ruff format --check`, and `mypy` for affected Python
  in the [configured modules](pyproject.toml).
- Before pushing, run `python scripts/gate_a.py` to check links and generated adapters. This
  is sufficient for a wording-only edit that preserves behavior.
- For changes covered by the shipped-code and offline eval suites, let PR CI own the full run
  (Gate A, Ruff, Mypy, eval catalog/scenario validation, and `pytest`). Run
  `python -m pytest -q scripts evals/tests evals/work_samples/tests` locally when that suite can
  answer a cross-component question before CI, or CI will not run it on the relevant revision and
  environment. Choose a focused check for risks outside its coverage. Reuse passing evidence while
  its code, inputs, and environment still match.
- For an instruction or handoff that changes behavior, give one realistic request and the
  decision or action that should change. Use an existing example, transcript, or focused
  comparison as evidence. Say what you observed and which effects are still unmeasured.
- For eval changes, follow the [eval change guide](evals/README.md#change-the-evals).

## 4. Open a pull request

Target `main`, summarize user-facing changes in [CHANGELOG.md](CHANGELOG.md) under `[Unreleased]`,
and report what you verified. Maintainers merge.

For a Claude marketplace release, bump [the plugin version](.claude-plugin/plugin.json) and verify
the updated plugin installs cleanly.
