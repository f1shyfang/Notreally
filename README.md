# NotReal.ly

> **Upload a video. Find out if it's real.**

A multi-modal deepfake detection platform. Drop in a video and a Flask + XGBoost pipeline analyses facial landmarks, container metadata, and (optionally) audio, streaming real progress back to a Next.js 15 dashboard that explains *why* a clip was flagged.

[![Next.js](https://img.shields.io/badge/Next.js-15.5.18-FF5A29?style=flat-square)](https://nextjs.org)
[![React](https://img.shields.io/badge/React-19.1.0-blue?style=flat-square)](https://react.dev)
[![Flask](https://img.shields.io/badge/Flask-Backend-black?style=flat-square)](https://flask.palletsprojects.com)
[![Python](https://img.shields.io/badge/Python-3.10-3776AB?style=flat-square)](https://python.org)
[![TypeScript](https://img.shields.io/badge/TypeScript-5-3178C6?style=flat-square)](https://typescriptlang.org)

**Live demo:** https://notreally.vercel.app/

---

## Demo & Visual Preview

<p align="center">
  <img src="docs/demo.gif" alt="Screen recording of a video being uploaded to NotReal.ly, the progress bar advancing through the facial-analysis stage with a real percentage, and the results dashboard appearing with an authenticity score, summary and feature charts" width="100%">
  <br>
  <sub><b>▶ Upload → live pipeline progress → scored verdict. The progress bar reports real backend work, not a fake animation.</b></sub>
</p>

---

## The Vision

Most deepfake checkers are black boxes: you wait, then you get a number. Worse, most "upload in progress" bars are theatre — a timer pretending to be work. You learn nothing about the verdict and the wait feels arbitrary.

**NotReal.ly** changes the paradigm:

1. **Observable:** Analysis runs in a background worker that writes its real stage and percentage to SQLite. The client polls it, so every pixel of progress corresponds to an actual step — facial analysis, audio, metadata, classification.
2. **Action-capable:** The result isn't a bare score. The dashboard breaks out blink rate, facial jitter, and container metadata so you can see which signals drove the verdict, alongside a plain-language summary.
3. **Bounded and honest:** Frame stride and a frame cap keep long videos from hanging the server, audio analysis is opt-in, and the model is a checked-in XGBoost pickle you can retrain yourself with `train_model.py`.

---

## Architecture

```mermaid
flowchart TD
    subgraph Client ["Client / Frontend"]
        UI["Next.js 15 App Router<br/>FileUpload → LoadingProgress → AnalysisDashboard"]
    end

    subgraph Core ["Core Runtime / Backend"]
        API["Flask API<br/>POST /api/analyze · GET /api/results/&lt;id&gt;"]
        SVC["Background Worker<br/>feature_extractor + predictor"]
        DB[("SQLite<br/>jobs: progress, stage, results_json")]
    end

    subgraph External ["Models / Tools"]
        MOD["XGBoost classifier<br/>model.pkl"]
        TOOLS["MediaPipe Face Mesh · OpenCV · librosa · ffmpeg"]
    end

    UI -->|multipart upload| API
    API -->|insert job, return job_id| DB
    API -->|spawn thread| SVC
    SVC -->|landmarks, frames, MFCC| TOOLS
    TOOLS -->|feature vector| SVC
    SVC -->|predict_proba| MOD
    MOD -->|prob_real / prob_fake| SVC
    SVC -->|write progress + results| DB
    UI -->|poll every ~1s| API
    API -->|status, progress, stage| UI
```

---

## Quick Start

**Prerequisites:** Node.js 18+, Python 3.8+, and FFmpeg on `PATH`.

```bash
# Backend — defaults to port 52513
cd backend
pip install -r requirements.txt
python app.py
```

```bash
# Frontend — http://localhost:3000
cd frontend
npm install
npm run dev
```

The frontend talks to `http://localhost:52513` unless you set `NEXT_PUBLIC_API_BASE_URL` (e.g. in `frontend/.env.local`). The database and uploads directory are created on startup and the model is warmed into memory so the first request is fast.

---

## Analysis Pipeline

`POST /api/analyze` saves the file, creates a job row, and returns a `job_id` immediately. A background thread does the work while the client polls `GET /api/results/<job_id>`.

| Stage | Progress | What happens |
| --- | --- | --- |
| `queued` | 0% | File saved to the uploads directory, job row inserted |
| `analyzing_video` | 5 → 80% | OpenCV decodes frames; MediaPipe Face Mesh extracts landmarks. Eye Aspect Ratio drives blink detection (smoothed, adaptive threshold, refractory period); nose displacement measures facial jitter. `frame_stride=5` and `NOTREALLY_MAX_FRAMES` (default 600) bound the cost |
| `analyzing_audio` | ~82% | Optional, off by default. librosa extracts MFCC mean/std at 16 kHz mono, with an ffmpeg fallback |
| `reading_metadata` | ~90% | ffmpeg probes container format, duration, bitrate, codecs, resolution, fps, audio sample rate |
| `finalizing` | ~95% | Features assembled into a fixed 10-element vector, scored by XGBoost `predict_proba` |
| `completed` | 100% | Score, confidence, probabilities, and a human-readable verdict written to the job row |

## API

| Method | Path | Description |
| --- | --- | --- |
| `POST` | `/api/analyze` | Upload a video (`multipart/form-data`, field `file`). Returns `{ job_id, status, message }` immediately |
| `GET` | `/api/results/<job_id>` | Poll for `{ status, results, progress, stage, filename, created_at }`. `status` is `processing` / `completed` / `failed` |
| `GET` | `/api/health` | Health check |
| `GET` | `/` | Info endpoint listing available routes; used by platform health checks |

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `PORT` | `52513` | Backend listen port (binds `0.0.0.0`) |
| `NOTREALLY_DB_PATH` | `backend/notreally.db` | SQLite database path |
| `NOTREALLY_UPLOAD_DIR` | `uploads` | Upload storage directory |
| `NOTREALLY_MAX_FRAMES` | `600` | Max frames analysed per video |
| `NOTREALLY_ENABLE_AUDIO` | unset (off) | Set `1`/`true` to enable audio analysis |
| `MODEL_PATH` | `backend/model.pkl` | Path to the classifier pickle |
| `NEXT_PUBLIC_API_BASE_URL` | `http://localhost:52513` | Backend base URL, read client-side |

## Data Storage

Jobs live in SQLite (`jobs` table): `id`, `filename`, `filepath`, `status`, `created_at`, `results_json`, `progress`, `stage`. `init_db()` creates the table and migrates databases that predate the `progress`/`stage` columns. Connections use a 30s timeout so the analysis thread and polling requests don't collide on "database is locked".

## Project Layout

```
Notreally/
├── frontend/                 # Next.js App Router
│   └── src/
│       ├── app/              # layout, page, globals.css
│       ├── components/       # FileUpload, LoadingProgress, AnalysisDashboard
│       └── types/
├── backend/
│   ├── app.py                # Flask routes + background analysis worker
│   ├── db.py                 # SQLite job store
│   ├── feature_extractor.py  # MediaPipe + librosa + ffmpeg features
│   ├── predictor.py          # cached model loader + predict_proba
│   ├── train_model.py        # retrains model.pkl
│   ├── model.pkl
│   ├── requirements.txt
│   └── Dockerfile
├── docker-compose.yml
├── render.yaml / coolify.yaml
├── DEPLOY.md
└── README.md
```

## Testing

There is no automated test suite yet — verification is manual: run both services, upload a clip, and confirm the progress stages advance and the dashboard renders a score. See [Future Work](#future-work).

## Deployment

The backend ships with a `Dockerfile`, `docker-compose.yml`, `render.yaml`, and `coolify.yaml`. Full instructions in **[DEPLOY.md](DEPLOY.md)**.

```bash
docker-compose up -d
curl http://localhost:52513/api/health
```

The frontend deploys to Vercel; set `NEXT_PUBLIC_API_BASE_URL` to the deployed backend URL.

## Retraining the Model

```bash
cd backend
# Quotes are needed for the space in the dataset folder name
python train_model.py "DFD_original sequences" DFD_manipulated_sequences
```

This rewrites `backend/model.pkl`.

## Future Work

- [ ] Real-time streaming analysis instead of post-upload batch
- [ ] Batch processing for multiple files
- [ ] User accounts and analysis history
- [ ] CNN / Transformer models alongside the XGBoost baseline
- [ ] Automated test suite (backend pipeline + frontend progress states)
- [ ] Rate limiting and API hardening

## License

Created for educational and hackathon purposes.
