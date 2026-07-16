"""Worker: consumes analysis jobs from Redis and executes them."""
from __future__ import annotations

import asyncio
import signal

from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger
from workers.queues.redis_queue import dequeue, open_queue
from workers.tasks.analysis import execute_job

logger = get_logger("worker")


async def main() -> None:
    settings = get_settings()
    configure_logging(settings)
    logger.info("worker.started", env=settings.app_env)

    client = open_queue(str(settings.redis_url))
    stop = asyncio.Event()

    def _shutdown(*_: object) -> None:
        logger.info("worker.shutdown_requested")
        stop.set()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, _shutdown)
        except NotImplementedError:  # pragma: no cover - windows
            pass

    try:
        while not stop.is_set():
            job_id = await dequeue(client, timeout=5)
            if job_id is None:
                continue
            logger.info("worker.job.received", job_id=job_id)
            try:
                await execute_job(job_id)
                logger.info("worker.job.done", job_id=job_id)
            except Exception as exc:  # noqa: BLE001
                logger.exception("worker.job.failed", job_id=job_id, error=str(exc))
    finally:
        await client.aclose()
        logger.info("worker.stopped")


if __name__ == "__main__":
    asyncio.run(main())
