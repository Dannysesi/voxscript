# VoxScript

**Modular AI-Powered Audio Intelligence & Transcription Platform**

VoxScript is an end-to-end audio processing and speech intelligence system built with **Python**, **FastAPI**, **faster-whisper (CTranslate2)**, **FFmpeg / PyAV**, **SQLAlchemy**, and an interactive **Next.js + TypeScript** studio frontend.

Rather than treating Automatic Speech Recognition (ASR) as a black-box HTTP wrapper, VoxScript separates **audio ingestion & security**, **signal preprocessing**, **cached ML inference**, **persistence**, and **client capture** into independent, testable layers designed to scale from local CPU inference to distributed worker pipelines.

---

## Key Engineering Highlights

- **Decoupled AI Engine Architecture:** `AudioService`, `MetadataService`, and `TranscriptionService` have zero dependency on FastAPI request objects. The exact same inference pipeline powers the REST API, the standalone CLI (`scripts/transcribe_cli.py`), and future async workers.
- **Thread-Safe Model Lifecycle & Caching:** Preloads the configured `faster-whisper` model (`base` by default) during FastAPI lifespan startup and caches loaded models per size behind a thread lock to eliminate per-request cold starts.
- **Deterministic Audio Normalization:** Inspects incoming recordings with PyAV and normalizes heterogeneous formats (`.mp3`, `.wav`, `.m4a`, `.flac`, `.ogg`) via FFmpeg to **16 kHz mono 16-bit PCM WAV** before decoding to `float32` waveforms for Whisper inference.
- **Defense-in-Depth Upload Pipeline:** Enforces streaming byte-size limits without buffering oversized files in RAM, sanitizes filenames against path traversal, verifies container magic bytes and decodable audio streams, isolates each job in a unique workspace directory, and guarantees temporary-file cleanup in `finally` blocks.
- **Cross-Browser Live Audio Studio (Next.js):** Built-in Web Audio API recorder (`BrowserWavRecorder`) captures live microphone PCM samples with a real-time frequency-bar visualizer and encodes valid 16-bit RIFF WAV files directly in the browser—avoiding Chrome/Safari `MediaRecorder` codec mismatches—alongside drag-and-drop file upload, click-to-seek timestamped segments, export (`.txt` / `.json`), and persistent transcription history.

---

## System Architecture

### Implemented Phase 1 Pipeline

```mermaid
flowchart TD
    UI["Next.js Studio (Live Mic WAV / File Upload)"] -->|multipart/form-data| API["FastAPI (/api/v1/transcriptions)"]
    API --> VAL["Validation Layer (Extension, Magic Bytes, Stream Probe, Size Limit)"]
    VAL --> TMP["Isolated Per-Job Temp Workspace"]
    TMP --> META["MetadataService (PyAV)"]
    TMP --> PREP["AudioService (FFmpeg -> 16 kHz Mono PCM WAV)"]
    PREP --> ASR["TranscriptionService (Cached faster-whisper / CTranslate2)"]
    ASR --> DB["SQLAlchemy + SQLite History"]
    META --> DB
    DB --> RESP["Structured JSON Response + Guaranteed Temp Cleanup"]
```

### Target Production Evolution

- **Phase 2 (Audio Intelligence):** `pyannote.audio` speaker diarization, word-level timestamps, automatic transcript formatting.
- **Phase 3 (Generative Intelligence):** LLM-powered summarization, meeting notes, action-item extraction, and transcript Q&A.
- **Phase 4 (Music & Evaluation):** Demucs vocal isolation experiments, singing-voice transcription, and automated WER benchmarking across diverse accents and acoustic conditions.

---

## Tech Stack

| Layer | Technology | Purpose |
|---|---|---|
| **API & Validation** | FastAPI, Pydantic v2, Pydantic Settings | Versioned REST endpoints, OpenAPI docs, typed config |
| **ASR Inference** | `faster-whisper` (CTranslate2, `int8` CPU / GPU) | Local speech-to-text across `tiny` → `large-v3` models |
| **Audio Processing** | FFmpeg, PyAV (`av`), Python `wave`, NumPy | Stream probing, metadata extraction, 16 kHz mono resampling |
| **Persistence** | SQLAlchemy 2.0, SQLite (PostgreSQL-ready) | Structured transcript, segment, and metadata history |
| **Frontend Studio** | Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS | Live WAV recording, waveform UI, file upload, segment player |
| **Testing & Packaging** | Pytest, HTTPX TestClient, Docker, Docker Compose | Unit/integration test suite and reproducible container builds |

---

## Project Structure

```text
VoxScript/
├── app/
│   ├── main.py                      # FastAPI app factory, lifespan preloading, CORS & error handlers
│   ├── api/
│   │   ├── dependencies.py          # Scoped DB sessions and shared service providers
│   │   └── routes/
│   │       ├── health.py            # GET /api/v1/health
│   │       └── transcription.py     # POST/GET /api/v1/transcriptions
│   ├── core/
│   │   ├── config.py                # Environment-driven Settings & format/model allowlists
│   │   └── exceptions.py            # Framework-agnostic domain exceptions
│   ├── models/
│   │   └── transcription.py         # SQLAlchemy ORM model & DB session helpers
│   ├── schemas/
│   │   └── transcription.py         # Pydantic response & metadata contracts
│   ├── services/
│   │   ├── audio_service.py         # FFmpeg preprocessing (16 kHz mono PCM WAV)
│   │   ├── metadata_service.py      # PyAV technical metadata extraction
│   │   └── transcription_service.py # Thread-safe cached faster-whisper engine
│   └── utils/
│       ├── file_handler.py          # Isolated temp job dirs, size-bounded streaming, cleanup
│       └── validators.py            # Filename sanitization, magic-byte & stream validation
├── frontend/                        # Interactive Next.js + TypeScript Audio Studio
│   ├── app/                         # App Router pages & layout
│   ├── components/                  # AudioCapturePanel, TranscriptViewer, HistorySidebar, HeaderBar
│   └── lib/                         # Typed API client, BrowserWavRecorder, formatters
├── scripts/
│   └── transcribe_cli.py            # Standalone CLI runner reusing core services
├── tests/
│   ├── conftest.py                  # Synthetic PCM WAV fixtures
│   ├── test_audio.py                # Validation, metadata, file lifecycle & FFmpeg tests
│   ├── test_transcription.py        # Model caching, parameter validation & formatting tests
│   └── test_api.py                  # FastAPI end-to-end endpoint, CORS & error-handling tests
├── .env.example
├── requirements.txt
├── Dockerfile
└── docker-compose.yml
```

---

## Quickstart

### Prerequisites

- **Python 3.11+** (tested on 3.12)
- **Node.js 20+** and **npm** (for the Next.js Studio)
- **FFmpeg** (uses system `ffmpeg` if installed, or automatically falls back to bundled `imageio-ffmpeg`)

### 1. Start the Backend API

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env

uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

> **Tip:** By default (`PRELOAD_WHISPER_MODEL=true`), VoxScript preloads the `base` Whisper model on startup. Set `PRELOAD_WHISPER_MODEL=false` in `.env` for instant startup with lazy loading on first request. If Hugging Face Xet storage is blocked in your network, prefix the command with `HF_HUB_DISABLE_XET=1`.

### 2. Start the Interactive Next.js Studio

In a second terminal:

```bash
cd frontend
cp .env.example .env.local
npm install
npm run dev
```

Open **`http://localhost:3000`** to:
- **Record Live Audio** from your microphone with real-time waveform bars and instant playback.
- **Upload Audio Files** (`.mp3`, `.wav`, `.m4a`, `.flac`, `.ogg`) via drag-and-drop.
- **Inspect Transcripts** with click-to-seek timestamped segments, full-text view, search filtering, `.txt`/`.json` export, and persistent history.

### 3. Standalone CLI Usage

```bash
python scripts/transcribe_cli.py path/to/recording.wav --language en --model-size base
```

### 4. Docker Deployment

```bash
docker compose up --build
```

---

## API Reference

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/v1/health` | Service health, default model, and preload readiness |
| `POST` | `/api/v1/transcriptions` | Upload audio (`file`, optional `language`, `model_size`, `task`) and transcribe |
| `GET` | `/api/v1/transcriptions` | List stored transcriptions (`limit`, `offset`) |
| `GET` | `/api/v1/transcriptions/{id}` | Retrieve a stored transcription and its audio metadata |

Interactive OpenAPI documentation is served at `http://localhost:8000/docs`.

<details>
<summary>Example: Upload &amp; Transcribe via <code>curl</code></summary>

```bash
curl -X POST http://localhost:8000/api/v1/transcriptions \
  -F "file=@sample.wav" \
  -F "language=en" \
  -F "model_size=base"
```

```json
{
  "id": "transcription_42b5034a13c8493e",
  "status": "completed",
  "filename": "sample.wav",
  "language": "en",
  "language_probability": 1.0,
  "duration": 1.936,
  "transcript": "Hello, welcome to VoxScript.",
  "segments": [
    {
      "start": 0.0,
      "end": 2.0,
      "text": "Hello, welcome to VoxScript."
    }
  ],
  "model_size": "base",
  "task": "transcribe",
  "processing_time_seconds": 1.803,
  "audio_metadata": {
    "duration": 1.936,
    "sample_rate": 22050,
    "channels": 1,
    "codec": "pcm_s16le",
    "format_name": "wav",
    "bit_rate": 353122,
    "file_size_bytes": 85454
  },
  "created_at": "2026-12-07T12:33:32.275236"
}
```

</details>

---

## Testing & Verification

Run the backend unit & integration suite:

```bash
source .venv/bin/activate
pytest -v
```

Run frontend static checks and production build:

```bash
cd frontend
npx tsc --noEmit && npm run lint && npm run build
```
