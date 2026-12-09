from minio import Minio
from io import BytesIO
from src.core.config import settings
from src.utils import paths


class StorageService:
    def __init__(self, client: Minio, bucket: str = settings.s3_bucket) -> None:
        self._client = client
        self._bucket = bucket

    def relative_object_path(self, path: str) -> str:
        return paths.relative_object_path(path, self._bucket)

    def get_resource_info(self, path: str):
        object_path = paths.validate_resource_path(path, self._bucket)
        return self._client.stat_object(self._bucket, object_path)

    def get_resource(self, path: str, offset: int = 0, length: int = 0):
        object_path = paths.validate_resource_path(path, self._bucket)
        return self._client.get_object(
            self._bucket,
            object_path,
            offset=offset,
            length=length,
        )
    def put_resource(self, path: str, data: BytesIO, length: int, content_type: str):
        object_path = paths.validate_resource_path(path, self._bucket)
        return self._client.put_object(
            self._bucket,
            object_path,
            data,
            length,
            content_type
        )
