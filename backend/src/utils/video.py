"""Encode sequences of RGB PIL images into browser-playable MP4 files."""

import math
from pathlib import Path

import ffmpeg
from PIL import Image


class MP4VideoWriter:
    """Streams PIL RGB frames to an H.264 MP4 file via ffmpeg-python."""

    def __init__(self, output_path: Path, width: int, height: int, fps: float) -> None:
        self.output_path = output_path
        self.width = width
        self.height = height
        self.fps = fps

        # Pad to even dimensions required by yuv420p
        pad_w = math.ceil(width / 2) * 2
        pad_h = math.ceil(height / 2) * 2

        self._process = (
            ffmpeg
            .input(
                "pipe:",
                format="rawvideo",
                pix_fmt="rgb24",
                s=f"{width}x{height}",
                r=fps,
            )
            .filter("pad", pad_w, pad_h)
            .output(
                str(output_path),
                vcodec="libx264",
                pix_fmt="yuv420p",
                movflags="+faststart",
                preset="fast",
                an=None,
            )
            .overwrite_output()
            .run_async(pipe_stdin=True, pipe_stderr=True)
        )

    def write_image(self, image: Image.Image) -> None:
        rgb = image.convert("RGB")
        if rgb.size != (self.width, self.height):
            rgb = rgb.resize((self.width, self.height), Image.Resampling.BILINEAR)
        assert self._process.stdin is not None
        self._process.stdin.write(rgb.tobytes())

    def close(self) -> None:
        if self._process is None:
            return
        # communicate() closes stdin before waiting for ffmpeg. Closing it
        # here first makes subprocess.communicate() try to flush a closed file.
        _, stderr = self._process.communicate()
        returncode = self._process.returncode
        self._process = None
        if returncode != 0:
            raise RuntimeError(f"ffmpeg failed ({returncode}): {stderr.decode('utf-8', 'replace')}")

    def __enter__(self) -> "MP4VideoWriter":
        return self

    def __exit__(self, *args: object) -> None:
        self.close()
