# CRX Explainer

Ask a question, get an animated explainer video with voice over.

Current status: **ADK research + scene planning**. A question is researched by
a Google ADK agent and turned into a Pydantic-validated scene plan by a second
ADK planner agent. TTS, rendering, and video playback are not wired up yet.

See `PROCEDURE.txt` for the full pipeline plan and `TECH_STACK.txt` for tools.

## Requirements

- Python 3.11+
- [`uv`](https://docs.astral.sh/uv/)
- (later, for rendering) Node 18+, ffmpeg/ffprobe, Remotion

## Setup

```bash
uv sync
```

## Run

```bash
uv run uvicorn app.main:app --reload
```

Then open http://127.0.0.1:8000

## API

| Method | Path                      | Description                                   |
| ------ | ------------------------- | --------------------------------------------- |
| GET    | `/api/health`             | Health check                                  |
| POST   | `/api/ask`                | Accepts `{"question": "..."}`, returns job id |
| GET    | `/api/jobs/{id}`          | Current job status + storyboard               |
| GET    | `/api/jobs/{id}/events`   | SSE stream of progress updates                |
| GET    | `/api/jobs/{id}/manifest` | Final lesson manifest (409 until ready)       |

Example:

```bash
curl -X POST http://127.0.0.1:8000/api/ask \
  -H 'Content-Type: application/json' \
  -d '{"question":"I don'"'"'t understand photosynthesis"}'
```

## Project layout

```
app/
  main.py      FastAPI app, static mount, entrypoint
  config.py    Settings (fps, resolution)
  models.py    Scene / Lesson / Job schema
  store.py     In-memory job store + SSE pub/sub
  pipeline.py  question -> research -> scene plan
  routes.py    API routes
  ai/
    researcher.py  ADK agent: explanation + narration
    planner.py     ADK agent: structured lesson JSON
    tools.py       researcher reference tools
static/        Frontend (ask form, progress, storyboard)
```

## Next steps

1. Add per-scene TTS and measure duration with ffprobe.
2. Build the Remotion `Lesson` composition and render chunks.
3. Stream finished clips to the frontend.
