# Contributing

Thanks for helping. This integration can turn a server off, so changes are made carefully.

## Ground rules

- **Power commands need care.** A new command that can stop the server or lose data must be disabled by default.
- **No secrets or personal data** in code, tests, logs, issues or screenshots. Use placeholders such as `192.0.2.10`.
- **Say what you tested.** Servers and XCC firmware versions differ. State your model and firmware.

## Workflow

1. Fork, then branch from `main`: `type/short-description` (for example `fix/fan-speed`).
2. Write the test first. Make the smallest change that makes it pass.
3. Run the checks with Python 3.14:
   ```
   python3 -m venv .venv
   .venv/bin/pip install --no-deps --require-hashes -r requirements-dev.txt
   .venv/bin/ruff check .
   .venv/bin/ruff format --check .
   .venv/bin/python scripts/check_overrides.py
   .venv/bin/python -m pytest
   ```
   `requirements-dev.in` holds the direct dependencies. After changing it, regenerate the lock file:
   ```
   uv pip compile --universal --generate-hashes --strip-extras --python-version 3.14.2 --override requirements-overrides.txt requirements-dev.in -o requirements-dev.txt
   ```
   `requirements-overrides.txt` holds security fixes that Home Assistant has not pinned yet, which is why the install uses `--no-deps`.
   Dependabot recompiles without them, so CI fails until you run the command above on its branch.
4. Update `docs/CHANGELOG.md`.
5. Open a pull request. Squash merge is used. Keep one logical change per pull request.

The tests run against a fake XCC that answers with cleaned data from a real server (`tests/xcc.json`).

## Commits

Conventional Commits: `feat`, `fix`, `docs`, `refactor`, `test`, `chore`. Imperative, lowercase subject.

## Pre-commit (optional)

`pre-commit install` runs `gitleaks` and `ruff` before each commit.

## Releases

Maintainers set the version in `manifest.json` and tag `vX.Y.Z` on `main`. The release workflow checks that they match, runs CI and creates the GitHub release.

## License

By contributing you agree that your contribution is licensed under the MIT License, the license of this project.
