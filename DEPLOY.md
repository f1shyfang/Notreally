# Deployment Guide

This guide covers deploying the NotReal.ly backend. Three deployment paths are
supported and all live in the repo:

- **Docker Compose** (`docker-compose.yml`) — local / self-hosted
- **Coolify** (`coolify.yaml`) — self-hosted PaaS
- **Render.com** (`render.yaml`) — managed cloud

The backend is a Flask app served by gunicorn. Analysis runs **asynchronously**:
`POST /api/analyze` returns a `job_id` immediately and the client polls
`GET /api/results/<job_id>` for progress and the final result.

## Prerequisites

- Docker and Docker Compose (for the Docker path)
- Git (to clone the repository)

## Quick Start (Docker Compose)

1. **Clone the repository**
   ```bash
   git clone <your-repo-url>
   cd Notreally
   ```

2. **Start the backend**
   ```bash
   docker-compose up -d
   ```

3. **Verify it's running**
   ```bash
   curl http://localhost:52513/api/health
   ```
   Expect: `{"status": "healthy", "message": "NotReal.ly API is running"}`

## Management Commands

### Start services
```bash
docker-compose up -d
```

### View logs
```bash
docker-compose logs -f backend
```

### Stop services
```bash
docker-compose down
```

### Rebuild and restart
```bash
docker-compose down
docker-compose up -d --build
```

## Configuration

### Ports

`docker-compose.yml` maps host port **52513** to the container port, which is
driven by the `PORT` env var (default **52513**):

```yaml
ports:
  - "52513:${PORT:-52513}"
```

`app.py` reads `PORT` and defaults to `52513`. The Dockerfile runs gunicorn bound
to `0.0.0.0:${PORT:-52513}`. To change the published port, set `PORT` (it affects
both the gunicorn bind and the host mapping).

> Note: the `backend/requirements.txt` uses **opencv-python-headless** instead of
> `opencv-python`, producing a lighter image with no GUI/X11 dependencies.

### Environment Variables

The backend reads these environment variables (defaults shown):

- `NOTREALLY_DB_PATH=/tmp/notreally.db` — SQLite database path (`db.py`)
- `NOTREALLY_UPLOAD_DIR=/tmp/uploads` — temporary upload directory (`app.py`)
- `PORT=52513` — server port (`app.py`)
- `NOTREALLY_MAX_FRAMES=600` — maximum number of analyzed face frames per video.
  This bounds the MediaPipe frame loop in `feature_extractor.py` so long videos
  don't run for minutes; set `0` to disable the cap. Lower it on small instances.
- `NOTREALLY_ENABLE_AUDIO` — set to `1`/`true`/`yes`/`on` to enable audio
  features (disabled by default; `feature_extractor.py`).

### Audio Features

By default, audio features are **disabled**. To enable with Docker Compose:

1. Edit `docker-compose.yml`
2. Add the environment variable:
   ```yaml
   environment:
     - NOTREALLY_ENABLE_AUDIO=true
   ```
3. Restart: `docker-compose restart`

## Deploying to Coolify

`coolify.yaml` is a Docker-Compose-style descriptor for Coolify. It builds the
`backend` service from `./backend/Dockerfile`, sets `NOTREALLY_DB_PATH`,
`NOTREALLY_UPLOAD_DIR`, and `PORT` (from Coolify's `PORT`), and configures a
container healthcheck against `/`.

To deploy:

1. In Coolify, create a new resource from your Git repository.
2. Point it at `coolify.yaml` (Docker Compose deployment).
3. Set the `PORT` environment variable in the Coolify UI (it is referenced as
   `${PORT}` and has no default in this file, so it must be provided).
4. Add `NOTREALLY_ENABLE_AUDIO` / `NOTREALLY_MAX_FRAMES` if you want non-default
   behaviour.
5. Deploy. Coolify builds the image and runs the gunicorn `CMD` from the
   Dockerfile.

## Deploying to Render.com

`render.yaml` defines a single Render **web service** (`notreally-backend`) on the
Python environment (`env: python`, `plan: free`, `autoDeploy: true`) with
`rootDir: backend`:

- **Build:** `pip install -r requirements.txt`
- **Start:** `gunicorn app:app --bind 0.0.0.0:$PORT --workers 1 --threads 4 --timeout 600`
- **Env vars:** `PYTHON_VERSION=3.10.14`, `NOTREALLY_DB_PATH=/tmp/notreally.db`,
  `NOTREALLY_UPLOAD_DIR=/tmp/uploads`

Render injects `$PORT` automatically. System packages required by OpenCV,
MediaPipe, and ffmpeg are declared in `apt.txt` (`ffmpeg`, `libgl1`,
`libglib2.0-0`, `libsm6`, `libxext6`) and installed by Render's Python buildpack.

To deploy:

1. Connect the repository to Render (or use the `render.yaml` Blueprint).
2. Render reads `render.yaml`, installs `apt.txt` packages, runs the build
   command, and starts gunicorn. With `autoDeploy: true`, pushes redeploy
   automatically.

## Access

- **Backend API**: http://localhost:52513
- **Health Check**: http://localhost:52513/api/health
- **Root / endpoint list**: http://localhost:52513/

API endpoints:

- `GET /api/health` — health probe
- `POST /api/analyze` — submit a video; returns a `job_id` immediately
- `GET /api/results/<job_id>` — poll for progress / final result
- `GET /` — JSON listing of the available endpoints

## Frontend Configuration

Update your frontend's environment variable:

```bash
# For local development
NEXT_PUBLIC_API_BASE_URL=http://localhost:52513

# For production (replace with your host)
NEXT_PUBLIC_API_BASE_URL=https://your-deployment-host
```

## Production Considerations

For production deployment, consider:

1. **Reverse Proxy**: Use nginx or Traefik for HTTPS (Coolify/Render handle TLS
   for you).
2. **Persistence**: `NOTREALLY_DB_PATH` and `NOTREALLY_UPLOAD_DIR` default to
   `/tmp`, which is ephemeral. Point them at a mounted volume if you need data to
   survive restarts.
3. **Frame cap**: Tune `NOTREALLY_MAX_FRAMES` to balance accuracy vs. latency on
   constrained instances.
4. **Monitoring**: Add logging and metrics.
5. **Security**: Firewall rules, container security scanning, rate limiting.

## Troubleshooting

### Container won't start
```bash
docker-compose logs backend
```

### Port already in use
```bash
# Check what's using port 52513
lsof -i :52513
# Or change the published port by setting PORT in docker-compose.yml
```

### Health check failing
The Docker/Coolify healthcheck curls the root `/` route:
```bash
curl -v http://localhost:52513/
# Or the dedicated health endpoint:
curl -v http://localhost:52513/api/health
```

### Analysis seems stuck
Analysis is asynchronous. After `POST /api/analyze`, poll
`GET /api/results/<job_id>` for `progress`/`stage`. Very long videos are bounded
by `NOTREALLY_MAX_FRAMES` (default 600 analyzed face frames).
