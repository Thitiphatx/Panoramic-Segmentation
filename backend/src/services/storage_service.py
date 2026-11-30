from pathlib import PurePosixPath
import uuid

from minio import Minio
from minio.error import S3Error
from redis import Redis

from src.utils import paths


class StorageService:
    bucket = paths.S3_BUCKET
    raw_path = paths.RAW_ROOT
    result_path = paths.RESULT_ROOT

    def __init__(self, client: Minio, redis_client: Redis) -> None:
        self._client = client
        self._redis = redis_client

    def get_client(self) -> Minio:
        return self._client

    def relative_object_path(self, path: str) -> str:
        return paths.relative_object_path(path, self.bucket)

    def get_resource_info(self, path: str):
        object_path = paths.validate_resource_path(path, self.bucket)
        return self.get_client().stat_object(self.bucket, object_path)

    def get_resource(self, path: str, offset: int = 0, length: int = 0):
        object_path = paths.validate_resource_path(path, self.bucket)
        return self.get_client().get_object(
            self.bucket,
            object_path,
            offset=offset,
            length=length,
        )

    def object_exists(self, object_path: str) -> bool:
        try:
            self.get_client().stat_object(self.bucket, object_path)
            return True
        except S3Error as exc:
            if exc.code in {"NoSuchKey", "NoSuchBucket", "NotFound"}:
                return False
            raise

    def get_object_bytes(self, object_path: str) -> bytes:
        response = self.get_client().get_object(self.bucket, object_path)
        try:
            return response.read()
        finally:
            response.close()
            response.release_conn()

    def upload_file(self, object_path: str, file_path: str, content_type: str) -> None:
        self.get_client().fput_object(
            self.bucket,
            object_path,
            file_path,
            content_type=content_type,
        )

    def list_sequence_ids(self) -> list[str]:
        """List sequence folders under raw/."""
        prefix = f"{self.raw_path}/"
        objects = self.get_client().list_objects(self.bucket, prefix=prefix, recursive=False)
        return sorted(
            obj.object_name.removeprefix(prefix).strip("/")
            for obj in objects
            if obj.is_dir
        )

    def list_image_ids(self, sequence_id: str, camera_id: str = "00") -> list[str]:
        """List image ids (PNG file stems) in a sequence camera's image folder."""
        prefix = paths.camera_images_prefix(sequence_id, camera_id)
        objects = self.get_client().list_objects(self.bucket, prefix=prefix, recursive=False)
        return sorted(
            PurePosixPath(obj.object_name).stem
            for obj in objects
            if not obj.is_dir and obj.object_name.lower().endswith(".png")
        )

    def get_first_timestamp(self, sequence_id: str, camera_id: str = "00") -> str:
        """Read the first timestamp line for a sequence."""
        timestamps = self.get_timestamps(sequence_id, camera_id)
        return timestamps[0] if timestamps else ""

    def get_timestamps(self, sequence_id: str, camera_id: str = "00") -> list[str]:
        """Read all timestamp lines for a sequence in frame order if present."""
        for object_name in paths.timestamp_candidates(sequence_id, camera_id):
            try:
                raw = self.get_object_bytes(object_name)
            except S3Error as exc:
                if exc.code in {"NoSuchKey", "NoSuchBucket"}:
                    continue
                raise
            return [line.strip() for line in raw.decode("utf-8-sig").splitlines() if line.strip()]
        return []

    def get_gps_metadata(self, sequence_id: str, image_id: str) -> dict[str, float | int | str]:
        """Read GPS, motion, and receiver metadata from a KITTI-360 OXTS record."""
        object_name = f"{self.poses_root}/{sequence_id}/oxts/data/{image_id}.txt"
        response = self.get_client().get_object(self.bucket, object_name)
        try:
            values = [float(value) for value in response.read().decode("utf-8").split()]
        finally:
            response.close()
            response.release_conn()

        field_names = (
            "lat", "lon", "alt", "roll", "pitch", "yaw", "vn", "ve", "vf", "vl",
            "vu", "ax", "ay", "az", "af", "al", "au", "wx", "wy", "wz", "wf",
            "wl", "wu", "pos_accuracy", "vel_accuracy", "navstat", "numsats", "posmode",
            "velmode", "orimode",
        )
        if len(values) < len(field_names):
            raise ValueError(
                f"Invalid OXTS record for {sequence_id}/{image_id}: "
                f"expected {len(field_names)} values, got {len(values)}"
            )

        gps_metadata: dict[str, float | int | str] = {
            name: value for name, value in zip(field_names[:25], values[:25])
        }
        gps_metadata.update(
            {name: int(value) for name, value in zip(field_names[25:], values[25:30])}
        )
        gps_metadata["address"] = ""
        return gps_metadata


