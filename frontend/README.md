# NotReal.ly — Frontend

This is the Next.js (App Router) frontend for **NotReal.ly**, a deepfake-detection platform. It provides a drag-and-drop video upload, a two-phase progress experience (a real upload percentage while bytes are sent, then a live backend-reported analysis percentage and pipeline stage), and an interactive results dashboard that visualizes the authenticity score and the underlying detection features.

## Getting Started

### Prerequisites

- Node.js 18+
- A running backend API (see [Backend connection](#backend-connection)). Defaults to `http://localhost:52513`.

### Install and run

```bash
npm install
npm run dev
```

Then open [http://localhost:3000](http://localhost:3000).

### npm scripts

| Script          | Command                  | Description                                   |
| --------------- | ------------------------ | --------------------------------------------- |
| `npm run dev`   | `next dev --turbopack`   | Start the dev server (Turbopack) on port 3000 |
| `npm run build` | `next build --turbopack` | Production build                              |
| `npm run start` | `next start`             | Serve the production build                    |
| `npm run lint`  | `eslint`                 | Lint the project                              |

## Environment variables

| Variable                   | Description                  | Default                  |
| -------------------------- | ---------------------------- | ------------------------ |
| `NEXT_PUBLIC_API_BASE_URL` | Base URL of the backend API. | `http://localhost:52513` |

There is no committed `.env` file. For local development the code falls back to `http://localhost:52513` when the variable is unset. In production (Vercel), set `NEXT_PUBLIC_API_BASE_URL` to the deployed backend URL. Because the value is read on the client, it must be prefixed with `NEXT_PUBLIC_`.

## Project structure

```
src/
├── app/
│   ├── layout.tsx        # Root layout, fonts, page metadata
│   ├── page.tsx          # Home page: orchestrates upload → progress → dashboard
│   └── globals.css       # Global styles (Tailwind)
├── components/
│   ├── FileUpload.tsx        # Drag-and-drop / file-picker upload, POST + polling
│   ├── LoadingProgress.tsx   # Two-phase progress bar (upload % then analysis %/stage)
│   └── AnalysisDashboard.tsx # Results UI + Recharts visualizations (lazy-loaded)
└── types/
    └── analysis.ts       # AnalysisResult / UploadResponse type definitions
```

`page.tsx` is a client component that holds the app state and switches between three views: `FileUpload` (idle), `LoadingProgress` (while analyzing), and `AnalysisDashboard` (once results arrive).

## Tech stack

- **Next.js 15.5.x** (App Router, Turbopack) — `next@15.5.18`
- **React 19** — `react@19.1.0` / `react-dom@19.1.0`
- **TypeScript 5**
- **Tailwind CSS 4** (`@tailwindcss/postcss`)
- **Recharts 3** (`recharts@^3.2.0`) — bar and pie charts in the dashboard
- **Axios** (`axios@^1.11.0`) — HTTP client with upload-progress events
- **Lucide React** (`lucide-react@^0.543.0`) — icons

## Backend connection

The frontend talks to the backend over two endpoints, both relative to `NEXT_PUBLIC_API_BASE_URL`:

1. **Upload** — `FileUpload.tsx` POSTs the selected video as `multipart/form-data` to `POST /api/analyze`. Axios `onUploadProgress` drives the real upload percentage (phase `uploading`). The response returns a `job_id`.
2. **Poll for progress/results** — the client then polls `GET /api/results/<job_id>` once per second. While `status` is `processing`, the backend reports a live `progress` percentage and a `stage` key (e.g. `analyzing_video`, `analyzing_audio`, `reading_metadata`, `finalizing`), which `LoadingProgress` renders as the analysis-phase bar and label. Polling stops when `status` becomes `completed` (results are rendered) or `failed` (an error is shown).
3. **Render** — the completed `AnalysisResult` is passed to `AnalysisDashboard`, which displays the authenticity score, confidence, a summary, and Recharts visualizations of the detection features (blink rate, facial jitter, audio MFCC variance).

The result/response shapes are defined in `src/types/analysis.ts`.

### Lazy-loaded charts

`AnalysisDashboard` (and therefore Recharts, a large dependency) is loaded with `next/dynamic` (`ssr: false`) in `page.tsx`. This keeps Recharts out of the initial page bundle so the first load stays fast; it is fetched only once an analysis completes and the dashboard needs to render.

## Build and deploy

```bash
npm run build
npm run start   # to serve locally
```

The frontend is deployed on **Vercel** and is live at **https://notreally.vercel.app/**. Set `NEXT_PUBLIC_API_BASE_URL` in the Vercel project's environment variables to point at the production backend.
