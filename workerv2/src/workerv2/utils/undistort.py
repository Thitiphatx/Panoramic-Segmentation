from pathlib import Path
from typing import Tuple, Union
import cv2
import numpy as np
import yaml


class Undistorter:
    """Handles fisheye image undistortion using OpenCV omnidir calibration parameters."""

    def __init__(self, calib_path: Union[str, Path], focal_factor: float = 0.50):
        self.calib_path = Path(calib_path)
        self.focal_factor = focal_factor
        self.K, self.D, self.xi, self.calib_width, self.calib_height = self._load_calibration(self.calib_path)
        self._map_cache: dict[tuple[int, int, float], tuple[np.ndarray, np.ndarray]] = {}

    @staticmethod
    def _load_calibration(calib_path: Path) -> Tuple[np.ndarray, np.ndarray, np.ndarray, int, int]:
        with open(calib_path, "r", encoding="utf-8") as f:
            lines = f.readlines()

        # Remove OpenCV YAML header (%YAML:1.0)
        config = yaml.safe_load("".join(lines[1:]))

        proj = config["projection_parameters"]
        dist = config["distortion_parameters"]
        mirror = config["mirror_parameters"]

        calib_width = int(config["image_width"])
        calib_height = int(config["image_height"])

        K = np.array([
            [proj["gamma1"], 0, proj["u0"]],
            [0, proj["gamma2"], proj["v0"]],
            [0, 0, 1]
        ], dtype=np.float64)

        D = np.array([
            dist["k1"],
            dist["k2"],
            dist["p1"],
            dist["p2"]
        ], dtype=np.float64)

        xi = np.array([[mirror["xi"]]], dtype=np.float64)

        return K, D, xi, calib_width, calib_height

    def _get_maps(self, width: int, height: int, factor: float) -> tuple[np.ndarray, np.ndarray]:
        cache_key = (width, height, factor)
        cached = self._map_cache.get(cache_key)
        if cached is not None:
            return cached

        # Adjust camera matrix if image resolution differs from calibration resolution
        K = self.K.copy()
        K[0, :] *= width / self.calib_width
        K[1, :] *= height / self.calib_height

        # Create new perspective camera matrix
        Knew = np.array([
            [K[0, 0] * factor, 0, K[0, 2]],
            [0, K[1, 1] * factor, K[1, 2]],
            [0, 0, 1]
        ], dtype=np.float64)

        R = np.eye(3, dtype=np.float64)
        maps = cv2.omnidir.initUndistortRectifyMap(
            K,
            self.D,
            self.xi,
            R,
            Knew,
            (width, height),
            cv2.CV_32FC1,
            cv2.omnidir.RECTIFY_PERSPECTIVE
        )
        self._map_cache[cache_key] = maps
        return maps

    def undistort(self, original_bgr: np.ndarray, focal_factor: float = None) -> np.ndarray:
        factor = focal_factor if focal_factor is not None else self.focal_factor
        height, width = original_bgr.shape[:2]
        map1, map2 = self._get_maps(width, height, factor)

        return cv2.remap(
            original_bgr,
            map1,
            map2,
            interpolation=cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_CONSTANT
        )
