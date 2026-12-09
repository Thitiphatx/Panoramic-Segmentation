"""Segmentation worker."""


def main() -> None:
    from worker.main import main as run_worker

    run_worker()


__all__ = ["main"]
