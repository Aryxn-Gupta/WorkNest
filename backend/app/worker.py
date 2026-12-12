"""Standalone background worker loop for Docker Compose / production."""

import logging
import time

from app.database import SessionLocal
from app.services import job_service

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("taskops.worker")


def run_once() -> dict[str, int]:
    with SessionLocal() as db:
        reminders = job_service.enqueue_deadline_reminders(db)
        summary = job_service.process_pending_jobs(db)
        summary["reminders_enqueued"] = reminders
        return summary


def main() -> None:
    logger.info("TaskOps background worker started.")
    while True:
        try:
            summary = run_once()
            if summary["processed"] or summary["reminders_enqueued"]:
                logger.info("Worker cycle summary: %s", summary)
        except Exception:
            logger.exception("Worker cycle failed")
        time.sleep(10)


if __name__ == "__main__":
    main()
