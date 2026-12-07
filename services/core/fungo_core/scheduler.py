"""APScheduler wiring. Every run is recorded in job_runs; a failing job never stops the others."""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from typing import Any

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

from .config import cfg
from .db import DB
from .llm import LLMUnavailable
from .settings import Settings

log = logging.getLogger("fungo.jobs")


class Jobs:
    def __init__(self, db: DB, settings: Settings, on_done: Callable[[str], None] | None = None):
        self.db, self.settings = db, settings
        self.on_done = on_done  # told the job name after every run, whatever the outcome
        self.sched = AsyncIOScheduler(timezone=cfg.tz)
        self.funcs: dict[str, Callable[[], Awaitable[Any]]] = {}

    def register(self, name: str, fn: Callable[[], Awaitable[Any]]) -> None:
        self.funcs[name] = fn

    async def run(self, name: str) -> Any:
        run_id = self.db.job_start(name)
        out = None
        try:
            out = await self.funcs[name]()
            self.db.job_end(run_id, "ok")
        except LLMUnavailable as e:
            self.db.job_end(run_id, "skipped", f"model unavailable: {e}")
        except Exception as e:  # noqa: BLE001
            log.exception("job %s failed", name)
            self.db.job_end(run_id, "error", str(e))
        if self.on_done:
            self.on_done(name)
        return out

    def schedule(self) -> None:
        s = self.settings.all()
        p = s["proactive"]
        for j in list(self.sched.get_jobs()):
            j.remove()
        if not self.settings.configured:
            return
        if p["enabled"]:
            self.sched.add_job(self.run, IntervalTrigger(minutes=p["collect_interval_min"]),
                               args=["collect"], id="collect", max_instances=1, coalesce=True)
            self.sched.add_job(self.run, IntervalTrigger(minutes=p["process_interval_min"]),
                               args=["process"], id="process", max_instances=1, coalesce=True)
            h, m = p["digest_time"].split(":")
            self.sched.add_job(self.run, CronTrigger(hour=int(h), minute=int(m)),
                               args=["digest"], id="digest", max_instances=1, coalesce=True)
            self.sched.add_job(self.run, CronTrigger(hour=4, minute=0),
                               args=["preferences"], id="preferences", max_instances=1)
        if s["dreaming"]["enabled"]:
            h, m = s["dreaming"]["time"].split(":")
            self.sched.add_job(self.run, CronTrigger(hour=int(h), minute=int(m)),
                               args=["dream"], id="dream", max_instances=1)
        self.sched.add_job(self.run, IntervalTrigger(minutes=30), args=["reindex"],
                           id="reindex", max_instances=1, coalesce=True)

    def start(self) -> None:
        self.schedule()
        self.sched.start()

    def stop(self) -> None:
        self.sched.shutdown(wait=False)
