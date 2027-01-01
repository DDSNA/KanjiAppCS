"""RQ worker entrypoint: python -m photoindex.workers.runner"""
from __future__ import annotations

from redis import Redis
from rq import Queue, Worker

from ..config.settings import Settings


def main() -> None:
    settings = Settings.from_env()
    conn = Redis.from_url(settings.redis_url)
    queue = Queue("analysis", connection=conn)
    worker = Worker([queue], connection=conn)
    worker.work(with_scheduler=False)


if __name__ == "__main__":
    main()
