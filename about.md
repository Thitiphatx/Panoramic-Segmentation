# About Panoramic Segmentation

Panoramic Segmentation is a full-stack system for indexing KITTI-360 driving sequences, undistorting fisheye camera streams, running SegFormer semantic segmentation, and inspecting synchronized multi-camera video alongside per-frame GPS telemetry and class coverage.

## Repository Structure

```text
panoramic-segmentation/
├── about.md               # Architecture, data flow, and storage contract
├── AGENTS.md              # Repository conventions and build rules
├── docker-compose.yml     # Silo (MinIO/S3), Redis, Postgres, worker, backend
├── backend/               # FastAPI REST/WebSocket API + HTTP byte-range S3 proxy
│   └── src/
│       ├── main.py        # FastAPI app, lifespan DB init, CORS, uvicorn entry point
│       ├── dependencies.py# Dependency injection providers
│       ├── api/           # Route controllers (sequence, segment, job, resource)
│       ├── core/          # App settings, DB engine, MinIO & Redis client factories
│       ├── models/        # SQLModel table definitions (Sequence)
│       ├── schemas/       # Typed Pydantic API request/response models
│       ├── services/      # JobService, SequenceService, StorageService
│       └── utils/         # S3 path normalization and validation
├── worker/                # External GPU/CPU job worker for storage sync & segmentation
│   └── src/worker/
│       ├── main.py        # Queue poll loop and job dispatcher
│       ├── config.py      # Worker environment settings
│       ├── core/          # Redis, MinIO, and Postgres client constructors
│       ├── models/        # SQLModel Sequence table
│       ├── schemas/       # Typed Redis job hash schema (JobHash)
│       ├── services/      # JobQueue/JobTracker, ModelRegistry, StorageSyncService, SegmentationService
│       └── utils/         # Paths, FrameCache, OXTS & geocoding, masks, undistort, MP4 writer
└── frontend/              # React + TypeScript + Vite + Tailwind UI
    └── src/
        ├── constants/     # Camera definitions, playback rates, Cityscapes palette helpers
        ├── hooks/         # Global shared hooks (useJobQueue over single /job/ws socket)
        ├── layouts/       # Shared workspace layout and floating job queue
        ├── lib/           # Axios client, WebSocket client, toast bus, resource URL builder
        ├── pages/         # Home (sequence library) and Sequence Detail (3-cam player + telemetry)
        ├── services/      # Typed API helpers (sequenceApi, segmentApi, jobApi)
        ├── types/         # Shared TypeScript interfaces and API response types
        └── utils/         # Date, duration, coordinate, and badge formatters
```

## Architecture & Data Flow

### 1. Storage Sync (`type = "storage"`)
1. The frontend calls `POST /api/job` (`{"job_type": "storage"}`), which creates a `job:{id}` hash in Redis with `status = "Queued"`.
2. `worker` claims the job (`status = "Running"`) and runs `StorageSyncService`:
   - Discovers sequences under `raw/` in MinIO (`pano-segment` bucket) across cameras `00` (`data_rect`), `02` (`data_rgb`), and `03` (`data_rgb`).
   - Fingerprints raw frames, timestamps, and OXTS files to skip unchanged cameras.
   - Undistorts fisheye cameras `02` and `03` using bundled OpenCV omnidir calibration files (`image_02.yaml`, `image_03.yaml`) and encodes browser-playable H.264 `raw.mp4` for each camera.
   - Resolves a human-readable `address` from the preview frame's OXTS `(lat, lon)` via reverse geocoding **once per sequence** (cached in `Sequence.info["address"]` and skipped on subsequent syncs when `oxts_fingerprint` is unchanged).
   - Upserts the `Sequence` row in PostgreSQL (`id`, `status`, `preview`, `info`).

### 2. Segmentation (`type = "segment"`)
1. The user selects a model (`segformer-b0-cityscapes` … `segformer-b5-cityscapes`) on a sequence detail page, calling `POST /api/job` (`{"job_type": "segment", "sequence_id": "...", "model_id": "..."}`).
2. `worker` claims the job, marks the sequence `Processing`, and runs `SegmentationService`:
   - Reads each camera's `raw.mp4` frame-by-frame and runs SegFormer inference (`ModelRegistry`).
   - Saves each predicted mask (`uint8` PNG) and frame metadata (`JSON`) atomically to `worker/cache/` (`FrameCache`) so interrupted runs resume from the last finished frame.
   - In a second streaming pass, renders colorized segmentation masks into `result.mp4` and pairs every frame with its video timestamp, OXTS GPS/IMU record, and class coverage into `timestamps.json`.
   - Uploads `result.mp4` and `timestamps.json` to MinIO, updates `Sequence.status = "Segmented"` and `Sequence.info`, marks the job `Completed`, and clears the frame cache.

### 3. Backend Streaming & Frontend Playback
- `backend` exposes REST endpoints (`/api/sequence`, `/api/segment/models`, `/api/job`), WebSocket job updates (`/api/job/ws`), and an HTTP `Range`-capable MinIO proxy (`/resource/{object_path}`).
- `frontend` uses a single shared `/api/job/ws` WebSocket via `useJobQueue()` (`src/hooks/use-job-queue.ts`).
- On the Sequence Detail page, `MultiCameraPlayerSection` streams up to 6 synchronized videos (`raw.mp4` + overlaid `result.mp4` for cameras `00`, `02`, `03`) under one unified playback controller, and `FrameDetailSection` matches the active playback timestamp to `timestamps.json` to display GPS coordinates and class coverage.

## Storage Contracts

### PostgreSQL (`sequence` table)
- `id` (`str`, primary key): KITTI-360 sequence ID.
- `status` (`"Not Segmented" | "Processing" | "Segmented"`).
- `preview` (`str`): Bucket-relative path to camera `00` preview frame.
- `info` (`JSONB`): `{ frame_count, duration, fps, date, address, model_id, timestamp_fingerprint, oxts_fingerprint, cameras: { "00"|"02"|"03": { raw_video, result_video, timestamps, frame_count, frame_ids, source_fingerprint, undistorted } } }`.

### Redis (`job:{id}` hash)
Shared fields between `backend` and `worker`:
- `status`: `"Queued" | "Running" | "Cancelling" | "Completed" | "Cancelled" | "Failed"`
- `type`: `"storage" | "segment"`
- `sequence_id`, `model_id` (for `segment` jobs)
- `completed`, `total` (frame counts; `progress` percentage is derived on read)
- `current_sequence`, `current_camera`, `current_frame`
- `error` (populated only when `status = "Failed"`)
- `created_at`, `updated_at`, `started_at`, `finished_at`

### MinIO (`pano-segment` bucket)
- Raw camera frames: `raw/<sequence_id>/image_<camera_id>/(data_rect|data_rgb)/<frame_id>.png`
- Raw telemetry & timestamps: `raw/<sequence_id>/oxts/data/<frame_id>.txt`, `raw/<sequence_id>/(image_<camera_id>|oxts)/timestamps.txt`
- Processed videos & metadata: `result/<sequence_id>/image_<camera_id>/(raw.mp4|result.mp4|timestamps.json)`
