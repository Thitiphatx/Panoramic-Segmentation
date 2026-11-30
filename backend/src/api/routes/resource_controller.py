from collections.abc import Iterator

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import StreamingResponse
from minio.error import S3Error

from src.dependencies import get_storage_service
from src.services.storage_service import StorageService

router = APIRouter(tags=["resource"])


def _parse_byte_range(range_header: str, size: int) -> tuple[int, int] | None:
    unit, separator, range_value = range_header.partition("=")
    if separator != "=" or unit.strip().lower() != "bytes" or "," in range_value:
        return None

    start_text, separator, end_text = range_value.strip().partition("-")
    if separator != "-":
        return None

    try:
        if not start_text:
            suffix_length = int(end_text)
            if suffix_length <= 0 or size <= 0:
                return None
            return max(size - suffix_length, 0), size - 1

        start = int(start_text)
        if start < 0 or start >= size:
            return None
        end = size - 1 if not end_text else min(int(end_text), size - 1)
        if end < start:
            return None
        return start, end
    except ValueError:
        return None


@router.get("/resource/{object_path:path}")
def get_resource(
    object_path: str,
    request: Request,
    storage: StorageService = Depends(get_storage_service),
):
    try:
        resource_info = storage.get_resource_info(object_path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid resource path") from exc
    except S3Error as exc:
        status_code = 404 if exc.code in {"NoSuchKey", "NoSuchBucket"} else 502
        raise HTTPException(status_code=status_code, detail="Resource unavailable") from exc

    size = resource_info.size
    content_type = next(
        (
            value
            for key, value in (resource_info.metadata or {}).items()
            if key.lower() == "content-type"
        ),
        "application/octet-stream",
    )
    range_header = request.headers.get("range")
    status_code = 200
    headers = {"Accept-Ranges": "bytes", "Content-Length": str(size)}
    offset = 0
    length = 0

    if range_header:
        byte_range = _parse_byte_range(range_header, size)
        if byte_range is None:
            return Response(
                status_code=416,
                headers={
                    "Accept-Ranges": "bytes",
                    "Content-Range": f"bytes */{size}",
                    "Content-Length": "0",
                },
            )
        offset, end = byte_range
        length = end - offset + 1
        status_code = 206
        headers["Content-Range"] = f"bytes {offset}-{end}/{size}"
        headers["Content-Length"] = str(length)

    try:
        response = storage.get_resource(object_path, offset=offset, length=length)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid resource path") from exc
    except S3Error as exc:
        status_code = 404 if exc.code in {"NoSuchKey", "NoSuchBucket"} else 502
        raise HTTPException(status_code=status_code, detail="Resource unavailable") from exc

    def stream() -> Iterator[bytes]:
        try:
            for chunk in response.stream(32 * 1024):
                yield chunk
        finally:
            response.close()
            response.release_conn()

    return StreamingResponse(
        stream(),
        status_code=status_code,
        media_type=content_type,
        headers=headers,
    )
