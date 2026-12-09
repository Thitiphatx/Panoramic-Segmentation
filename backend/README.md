# Backend API

The backend provides the FastAPI REST and WebSocket API plus an HTTP `Range`-capable proxy for streaming raw/result videos, preview images, and `timestamps.json` from MinIO/S3. Heavy processing (video encoding, undistortion, and SegFormer inference) runs asynchronously in `worker/`.

## Source Layout

```text
backend/
├── pyproject.toml
├── README.md
└── src/
    ├── __init__.py
    ├── main.py                      # FastAPI app, lifespan DB init, CORS, uvicorn entry point
    ├── dependencies.py              # FastAPI dependency factories
    ├── api/
    │   ├── router.py                # Mounts all route controllers
    │   └── routes/
    │       ├── job_controller.py    # GET/POST/DELETE /api/job and WS /api/job/ws
    │       ├── resource_controller.py # GET /resource/{object_path} with byte-range streaming
    │       ├── segment_controller.py  # GET /api/segment/models
    │       └── sequence_controller.py # GET /api/sequence and /api/sequence/{sequence_id}
    ├── core/
    │   ├── config.py                # App-level reusable settings (CORS, S3 bucket, models)
    │   ├── database.py              # SQLAlchemy/SQLModel engine, session provider, init_db()
    │   ├── minio.py                 # Cached MinIO client factory
    │   └── redis.py                 # Cached Redis client factory
    ├── models/
    │   └── sequence.py              # SQLModel Sequence table
    ├── schemas/
    │   ├── core.py                  # Shared ApiResponse[T] envelope
    │   ├── job.py                   # JobResponse, JobList, JobCreatedResponse, RequestPostJob
    │   ├── segment.py               # SegmentModel, SegmentModelList
    │   └── sequence.py              # SequenceResponse, SequenceInfo, SequenceCameraInfo
    ├── services/
    │   ├── job_service.py           # Redis job creation, listing, stale cleanup, cancellation
    │   ├── sequence_service.py      # Postgres sequence queries and response mapping
    │   └── storage_service.py       # Read-only S3/MinIO stat and object streaming
    └── utils/
        └── paths.py                 # Bucket-relative normalization and path validation
```

## Run the API

From `backend/`, run:

```bash
uv sync
uv run fastapi dev src/main.py --host 0.0.0.0 --port 8000
```

The interactive API docs are available at `/docs` and health checks at `/` or `/health`.

## Environment Variables

- `CORS_ORIGINS`: comma-separated allowed origins (default `http://localhost:5173`).
- `S3_BUCKET`: MinIO/S3 bucket name (default `pano-segment`).
- `S3_ENDPOINT`, `S3_ACCESS_KEY`, `S3_SECRET_KEY`, `S3_USE_SSL`: MinIO/S3 client settings.
- `REDIS_HOST`, `REDIS_PORT`, `REDIS_USERNAME`, `REDIS_PASSWORD`: Redis connection settings.
- `DATABASE_URL` or `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`: PostgreSQL connection settings.
