# Repository guide

- Make changes on a task branch. Run relevant checks, commit, and open a PR.
- Bump the package version in every PR. Check the current version on the target branch, then use `uv version --bump patch` for fixes or `uv version --bump minor` for user-facing features and behavior changes. This updates `pyproject.toml` and `uv.lock`. Set `__version__` in `src/ai_session_telegram/__init__.py` to the same version and commit all three files.
- Merge only after the user explicitly approves it.
- Before committing, inspect the staged diff and run the repository's secret scan. Never commit real tokens or token-derived values.
- Local checks: `uv run ruff check .` and `uv run pytest`.

## Map

- [Codebase architecture and runtime contracts](docs/codebase.md)
- [User setup and commands](docs/setup.md)
- [Operational recovery](docs/operations/README.md)
- [Windows compatibility decisions](docs/decisions/windows-compatibility.md)
