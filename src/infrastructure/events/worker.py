"""Supervised process for durable EduNova integration-event delivery."""

import logging
import os
import signal
import threading

from src.infrastructure.config.settings import Settings
from src.presentation.api.container import ApplicationContainer

logger = logging.getLogger("edunova.integration_worker")


def run_worker(
    container: ApplicationContainer,
    *,
    poll_interval_seconds: float = 2.0,
    batch_size: int = 100,
    stop_event: threading.Event | None = None,
) -> None:
    if not 0.1 <= poll_interval_seconds <= 300:
        raise ValueError("Worker polling interval must be between 0.1 and 300 seconds.")
    if not 1 <= batch_size <= 1000:
        raise ValueError("Worker batch size must be between 1 and 1000.")
    stopping = stop_event or threading.Event()
    logger.info("Integration worker started (batch=%s, poll=%ss).", batch_size, poll_interval_seconds)
    while not stopping.is_set():
        processed = container.dispatch_integration_events(batch_size)
        if processed:
            logger.info("Integration worker attempted %s event(s).", processed)
        else:
            stopping.wait(poll_interval_seconds)
    logger.info("Integration worker stopped.")


def main() -> None:
    logging.basicConfig(
        level=os.getenv("EDUNOVA_INTEGRATION_WORKER_LOG_LEVEL", "INFO").upper(),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    settings = Settings.from_environment()
    if settings.database_path == ":memory:":
        raise RuntimeError("The integration worker requires a persistent shared database.")
    poll_interval = float(os.getenv("EDUNOVA_INTEGRATION_WORKER_POLL_SECONDS", "2"))
    batch_size = int(os.getenv("EDUNOVA_INTEGRATION_WORKER_BATCH_SIZE", "100"))
    container = ApplicationContainer(settings=settings)
    stop_event = threading.Event()

    def request_stop(signum, frame) -> None:
        logger.info("Received shutdown signal %s.", signum)
        stop_event.set()

    signal.signal(signal.SIGINT, request_stop)
    signal.signal(signal.SIGTERM, request_stop)
    run_worker(
        container,
        poll_interval_seconds=poll_interval,
        batch_size=batch_size,
        stop_event=stop_event,
    )


if __name__ == "__main__":
    main()
