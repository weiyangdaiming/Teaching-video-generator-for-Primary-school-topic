# Math Video Generator

An end-to-end MVP for generating primary-school math teaching videos. The system turns a topic into a lesson plan, Beamer slides, narration, TTS audio, subtitles, rendered frames, and a final MP4 video.

## Features

- Generate structured lesson plans as JSON and Markdown.
- Generate Beamer LaTeX slide scripts and compile them to PDF.
- Render PDF pages into PNG video frames.
- Generate per-slide narration scripts.
- Synthesize narration audio with DeepSeek + vocu.ai, OpenAI, or mock providers.
- Generate SRT subtitles.
- Compose final MP4 teaching videos with ffmpeg.
- Support CLI and REST API workflows.
- Save all intermediate artifacts for debugging and reruns.
- Resume a job from a specific pipeline step.
- Package the project as a Windows desktop application.

## Tech Stack

| Area | Technology |
| --- | --- |
| Language | Python 3.11+ |
| API | FastAPI |
| Validation | Pydantic v2 |
| Database | SQLite + SQLModel |
| Slides | LaTeX Beamer, python-pptx |
| Rendering | PyMuPDF, Pillow |
| Video | ffmpeg |
| LLM | DeepSeek, OpenAI, Mock |
| TTS | vocu.ai, OpenAI, Mock |
| CLI | Click |
| Tests | pytest |

## Project Structure

```text
app/
  api/          FastAPI routes
  core/         settings and runtime configuration
  db/           SQLModel database models and engine
  models/       Pydantic schemas
  providers/    LLM and TTS providers
  renderers/    PPTX and frame rendering helpers
  services/     pipeline, subtitle, LaTeX, and video services
  utils/        prompts, parsing, and math validation
  cli.py        command-line entry point
  main.py       FastAPI entry point
  windows_app.py Windows desktop GUI entry point
examples/       sample API requests
tests/          pytest test suite
packaging/      Windows packaging scripts
data/           runtime SQLite database
outputs/        generated artifacts
```

## Requirements

- Python 3.11 or newer
- ffmpeg
- XeLaTeX, for example TeX Live or MacTeX
- A Chinese-capable system font
- Optional API keys for DeepSeek, OpenAI, or vocu.ai

macOS examples:

```bash
brew install ffmpeg
brew install --cask mactex
```

Ubuntu examples:

```bash
sudo apt install ffmpeg texlive-xetex texlive-lang-chinese
```

## Setup With venv

From the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

Check the active Python:

```bash
which python
python --version
```

## Configuration

Create a local environment file:

```bash
cp .env.example .env
```

For the real DeepSeek + vocu.ai workflow:

```env
LLM_PROVIDER=deepseek
TTS_PROVIDER=vocu

DEEPSEEK_API_KEY=your-deepseek-key
VOCU_API_KEY=your-vocu-key
VOCU_BASE_URL=https://v1.vocu.ai
VOCU_VOICE_ID=
```

`VOCU_VOICE_ID` may be left empty. The app will automatically choose the first available voice from the vocu.ai account.

For offline testing:

```env
LLM_PROVIDER=mock
TTS_PROVIDER=mock
```

Runtime files are written to:

```text
data/mathvideo.db
outputs/<job_id>/
```

## CLI Usage

Generate a full video:

```bash
python -m app.cli generate --topic "时分秒" --num-slides 12
```

Create a demo job without running it:

```bash
python -m app.cli create-demo-job
```

Run an existing job:

```bash
python -m app.cli run-job --job-id <JOB_ID>
```

Rerun from a specific step:

```bash
python -m app.cli rerun --job-id <JOB_ID> --from-step synthesize_audio
```

List jobs:

```bash
python -m app.cli list-jobs
```

## API Usage

Start the API server:

```bash
uvicorn app.main:app --reload --port 8001
```

Open the interactive API docs:

```text
http://127.0.0.1:8001/docs
```

Create a job:

```bash
curl -X POST http://127.0.0.1:8001/api/jobs \
  -H "Content-Type: application/json" \
  -d @examples/demo_request.json
```

Run the job:

```bash
curl -X POST http://127.0.0.1:8001/api/jobs/<JOB_ID>/run
```

Check job status:

```bash
curl http://127.0.0.1:8001/api/jobs/<JOB_ID>
```

List generated artifacts:

```bash
curl http://127.0.0.1:8001/api/jobs/<JOB_ID>/artifacts
```

Rerun from a step:

```bash
curl -X POST http://127.0.0.1:8001/api/jobs/<JOB_ID>/rerun \
  -H "Content-Type: application/json" \
  -d '{"from_step":"synthesize_audio"}'
```

## Pipeline Steps

The full pipeline runs these steps:

1. `search_knowledge`
2. `plan_lesson`
3. `generate_latex`
4. `compile_pdf`
5. `pdf_to_frames`
6. `generate_narration`
7. `synthesize_audio`
8. `compose_video`

If a job fails, rerun from the failed step instead of starting over.

## Output Artifacts

Each job writes artifacts to `outputs/<job_id>/`:

```text
knowledge.json / knowledge.md
lesson_plan.json / lesson_plan.md
slides.tex
slides.pdf
slides.json
narration.json
audio/page_*.mp3
frames/slide_*.png
subtitles.srt
final_video.mp4
manifest.json
```

`manifest.json` records the main paths for API and debugging workflows.

## Windows Desktop Packaging

Build the Windows desktop app from PowerShell on Windows:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\packaging\windows\build_windows.ps1
```

The executable is generated at:

```text
dist\MathVideoGenerator\MathVideoGenerator.exe
```

The packaged app reads `.env` from the executable directory and writes runtime data to:

```text
dist\MathVideoGenerator\data\
dist\MathVideoGenerator\outputs\
```

## Testing

Run the full test suite:

```bash
pytest -q
```

Run specific tests:

```bash
pytest tests/test_providers.py -q
pytest tests/test_e2e.py -q
```

Run lint checks:

```bash
ruff check app tests
```

## Notes and Limitations

- Real DeepSeek and vocu.ai runs require network access and valid API keys.
- vocu.ai TTS may occasionally return transient 5xx errors or incomplete downloads; the provider includes retries and safe partial-file handling.
- Mock providers are intended for local smoke tests and do not generate real instructional content or speech.
- LaTeX output depends on installed fonts and XeLaTeX availability.
- ffmpeg is required for final MP4 composition.
- Subtitles are generated from narration timing and audio durations; exact alignment may vary.

## Development Tips

- Use mock providers when testing the pipeline structure.
- Use `rerun --from-step synthesize_audio` when only TTS or video composition needs to be retried.
- Check `outputs/<job_id>/slides.log` when PDF generation fails.
- Check `outputs/<job_id>/manifest.json` to inspect generated artifact paths.
- Keep API keys in `.env`; do not commit secrets.
