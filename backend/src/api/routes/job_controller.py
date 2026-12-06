import asyncio
import json

from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect

from src.core.config import settings
from src.dependencies import get_job_service
from src.schemas.core import ApiResponse
from src.schemas.job import JobCreatedResponse, JobList, RequestPostJob
from src.services.job_service import JobService

router = APIRouter(prefix="/api/job", tags=["job"])


@router.websocket("/ws")
async def stream_jobs(
    websocket: WebSocket,
    service: JobService = Depends(get_job_service),
) -> None:
    await websocket.accept()
    previous_snapshot = ""
    try:
        while True:
            jobs = [job.model_dump(mode="json") for job in service.list_jobs()]
            snapshot = json.dumps(jobs, sort_keys=True)
            if snapshot != previous_snapshot:
                await websocket.send_text(snapshot)
                previous_snapshot = snapshot
            await asyncio.sleep(1)
    except WebSocketDisconnect:
        return


@router.get("", response_model=ApiResponse[JobList])
def list_jobs(service: JobService = Depends(get_job_service)) -> ApiResponse[JobList]:
    return ApiResponse(success=True, data=JobList(jobs=service.list_jobs()))


@router.delete("/{job_id}", status_code=204)
def cancel_job(
    job_id: str,
    service: JobService = Depends(get_job_service),
) -> None:
    result = service.cancel_job(job_id)
    if result == "not_found":
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")
    if result == "already_terminal":
        raise HTTPException(status_code=409, detail=f"Job {job_id} has already finished")


@router.post("", response_model=ApiResponse[JobCreatedResponse], status_code=202)
def post_job(
    request: RequestPostJob,
    service: JobService = Depends(get_job_service),
) -> ApiResponse[JobCreatedResponse]:
    if request.job_type == "segment":
        if not request.model_id or not request.sequence_id:
            raise HTTPException(status_code=400, detail="model_id and sequence_id are required")

        available = {model.model_id for model in settings.available_models}
        if request.model_id not in available:
            raise HTTPException(status_code=400, detail=f"Unsupported model_id: {request.model_id}")

    job_id = service.create_job(request)
    return ApiResponse(success=True, data=JobCreatedResponse(job_id=job_id))
