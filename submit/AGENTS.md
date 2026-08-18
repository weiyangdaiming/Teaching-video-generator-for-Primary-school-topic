# Repository Guidelines

## Project Structure & Module Organization

This repository is a Python 3.11+ MVP for generating primary-school math teaching videos from lesson plans, slides, narration, audio, subtitles, and video assets.

- `app/` contains source code: `api/` routes, `cli.py` commands, `core/` settings, `db/` SQLModel persistence, `models/` schemas, `providers/` LLM/TTS integrations, `renderers/` PPTX/frame output, `services/` pipeline logic, and `utils/` prompts and validation.
- `tests/` contains pytest coverage for schemas, providers, media, renderers, validation, and end-to-end behavior.
- `examples/` stores sample requests such as `examples/demo_request.json`.
- `templates/` is reserved for prompt/template assets.
- `data/` and `outputs/` are runtime artifacts; avoid committing generated databases, audio, frames, videos, or intermediate slide files.

## Build, Test, and Development Commands

- `python3 -m venv .venv && source .venv/bin/activate` creates a local environment.
- `pip install -e ".[dev]"` installs the package plus pytest, pytest-asyncio, pytest-cov, and ruff.
- `python -m app.cli generate --topic "时分秒"` runs the full pipeline.
- `python -m app.cli create-demo-job` creates a demo job without running it.
- `python -m app.cli run-job --job-id <JOB_ID>` executes an existing job.
- `uvicorn app.main:app --reload --port 8000` starts the API at `/docs`.
- `pytest -v` runs the test suite.
- `ruff check app tests` runs lint checks.

## Coding Style & Naming Conventions

Use 4-space indentation and type hints where helpful. Keep modules focused: provider logic in `app/providers/`, pipeline steps in `app/services/`, contracts in `app/models/schemas.py`, and rendering in `app/renderers/`. Use `snake_case` for functions, variables, files, and test modules; use `PascalCase` for classes and Pydantic models. Ruff targets Python 3.11 with a 100-character line length.

## Testing Guidelines

Tests use pytest with `asyncio_mode = "auto"` and live under `tests/`. Name files `test_<area>.py` and functions `test_<behavior>()`. Add focused tests when changing schemas, providers, renderers, or pipeline behavior. Prefer mock providers; avoid real API keys, network calls, and large generated media artifacts.

## Commit & Pull Request Guidelines

No Git history is present in this checkout, so use concise imperative commits such as `Add vocu provider test` or `Fix subtitle timing`. Pull requests should include the problem, summary, test results, linked issues, and screenshots or sample output paths when slide or video artifacts change.

## Security & Configuration Tips

Copy `.env.example` to `.env` for local settings. Keep API keys out of commits. Use `mock` providers when external LLM or TTS services are unnecessary. Ensure `ffmpeg` and `xelatex` are installed before video or LaTeX-heavy steps.
