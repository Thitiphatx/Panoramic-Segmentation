# Segmentation Worker

`worker` scans Redis `job:{id}` hashes for queued work and dispatches by `type` (`storage` or `segment`). Storage sync encodes cameras `00`, `02`, and `03` as `raw.mp4` (undistorting fisheye cameras `02` and `03` with bundled calibration files), reverse-geocodes each sequence's preview coordinate once, and upserts sequence metadata in PostgreSQL. Segmentation reads each camera's `raw.mp4`, runs SegFormer inference with atomic disk frame caching, and uploads `result.mp4` and `timestamps.json` to MinIO.

## Run

From this directory, install dependencies and start the worker:

```bash
uv sync
uv run worker
```

The local model directory should contain `b0` through `b5`, each with its Hugging Face config, processor config, and weights. By default it uses `src/worker/data/segforme-cityscapes-1024-1024`.

## Configuration

Required database values are either `DATABASE_URL` or all of `POSTGRES_HOST`, `POSTGRES_DB`, `POSTGRES_USER`, and `POSTGRES_PASSWORD`.

| Variable | Default | Purpose |
| --- | --- | --- |
| `REDIS_HOST` | `localhost` | Redis server |
| `REDIS_PORT` | `6379` | Redis port |
| `REDIS_USERNAME` | unset | Optional Redis ACL username |
| `REDIS_PASSWORD` | `redis-dev-password` | Redis password |
| `REDIS_RETRY_SECONDS` | `5` | Delay before retrying unavailable Redis |
| `WORKER_POLL_SECONDS` | `2` | Queue polling interval |
| `S3_ENDPOINT` | `localhost:9000` | MinIO/S3 endpoint |
| `S3_ACCESS_KEY` | `minioadmin` | Object storage access key |
| `S3_SECRET_KEY` | `minioadmin` | Object storage secret |
| `S3_USE_SSL` | `false` | Enable HTTPS for object storage |
| `S3_BUCKET` | `pano-segment` | Bucket containing raw and result objects |
| `MODEL_DIR` | bundled model directory | Parent directory containing `b0` … `b5` |
| `CALIBRATION_DIR` | bundled calibration directory | Directory containing `image_02.yaml` and `image_03.yaml` |
| `WORKER_CACHE_DIR` | `/workspace/cache` | Persistent local cache for per-frame segmentation results |
| `VIDEO_FPS` | `10` | Frame rate used for `raw.mp4` and `result.mp4` |
| `GEOCODE_ENABLED` | `true` | Resolve sequence `address` once from preview OXTS coordinates |
| `GEOCODE_TIMEOUT_SECONDS` | `5` | Timeout for Nominatim reverse-geocoding requests |
| `LOG_LEVEL` | `INFO` | Python log level |

Jobs use the statuses `Queued`, `Running`, `Cancelling`, `Completed`, `Cancelled`, and `Failed`. Cancellation is checked between frames via `status == "Cancelling"`. On startup, interrupted `Running` jobs are requeued automatically, `Cancelling` jobs are marked `Cancelled`, and terminal job hashes expire after five minutes.
