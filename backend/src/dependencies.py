from fastapi import Depends
from minio import Minio
from redis import Redis
from sqlmodel import Session

from src.core.database import get_session
from src.core.minio import get_minio_client
from src.core.redis import get_redis_client
from src.services.job_service import JobService
from src.services.sequence_service import SequenceService
from src.services.storage_service import StorageService


def get_storage_service(client: Minio = Depends(get_minio_client)) -> StorageService:
    return StorageService(client)


def get_job_service(client: Redis = Depends(get_redis_client)) -> JobService:
    return JobService(client)


def get_sequence_service(
    session: Session = Depends(get_session),
    storage: StorageService = Depends(get_storage_service),
) -> SequenceService:
    return SequenceService(session, storage)
