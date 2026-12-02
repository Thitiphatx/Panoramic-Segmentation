# Segmentation worker v2

`workerv2` scans Redis `job:{id}` hashes for queued work and dispatches by the
job's `type` (`storage` or `segment`). Storage sync encodes cameras 00, 02, and 03
as `raw.mp4`, undistorting cameras 02 and 03 with the bundled calibration files,
then updates sequence metadata in PostgreSQL. Segmentation reads each camera's
`raw.mp4`, extracts frames for SegFormer inference, and saves a `result.mp4` and
`timestamps.json` with GPS and class coverage data. Each inferred mask and its
frame metadata are written to disk immediately. If a worker stops, a later run
for the same sequence and model reuses valid cached frames and infers only the
missing ones. The cache is removed after all camera results are uploaded and the
sequence is marked segmented.

## Run

From this directory, install the package and start the worker:

```bash
uv sync
uv run workerv2
```

The local model directory should contain `b0` through `b5`, each with its
Hugging Face config, processor config, and weights. By default it uses
`src/workerv2/data/segforme-cityscapes-1024-1024`.

## Configuration

Required database values are either `DATABASE_URL` or all of
`POSTGRES_HOST`, `POSTGRES_DB`, `POSTGRES_USER`, and `POSTGRES_PASSWORD`.

| Variable | Default | Purpose |
| --- | --- | --- |
| `REDIS_HOST` | `localhost` | Redis server |
| `REDIS_PORT` | `6379` | Redis port |
| `REDIS_USERNAME` | unset | Optional Redis ACL username |
| `REDIS_PASSWORD` | `redis-dev-password` | Redis password |
| `REDIS_RETRY_SECONDS` | `5` | Delay before retrying unavailable Redis |
| `WORKER_POLL_SECONDS` | `2` | Queue blocking poll timeout |
| `S3_ENDPOINT` | `localhost:9000` | MinIO/S3 endpoint |
| `S3_ACCESS_KEY` | `minioadmin` | Object storage access key |
| `S3_SECRET_KEY` | `minioadmin` | Object storage secret |
| `S3_USE_SSL` | `false` | Enable HTTPS for object storage |
| `S3_BUCKET` | `panoramic-segmentation` | Bucket containing raw and result images |
| `MODEL_DIR` | bundled model directory | Parent directory containing `b0` … `b5` |
| `WORKER_CACHE_DIR` | `/workspace/cache` | Persistent local cache for per-frame segmentation results |
| `WORKER_SKIP_EXISTING` | `false` | Skip frames with an existing result for the requested model |
| `LOG_LEVEL` | `INFO` | Python log level |

Jobs use the frontend statuses `Queued`, `Running`, `Cancelling`, `Completed`,
`Cancelled`, and `Failed`, and report frame progress and skipped frame counts
in their Redis hash. A cancel request is checked between frames. On startup,
interrupted running jobs are requeued automatically (or cancelled when
requested), and terminal job hashes expire after five minutes. Docker Compose
mounts
`./worker_cache` at `/workspace/cache`; keep this directory on persistent local
storage so cached frames survive worker container restarts. Cache data remains
available for failed or cancelled jobs and is cleared after successful output.
