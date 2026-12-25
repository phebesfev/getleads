"""In-memory run store (no Supabase / no DB required)."""

from __future__ import annotations

from datetime import datetime, timezone
from threading import Lock
from typing import Optional
from uuid import uuid4

from app.models.schemas import IcpInput, Prospect, RunStatus, SalesRun

class RunStore:
    def __init__(self) -> None:
        self._runs: dict[str, SalesRun] = {}
        self._lock = Lock()

    def create(self, icp: IcpInput, name: Optional[str] = None) -> SalesRun:
        now = datetime.now(timezone.utc)
        run = SalesRun(
            id=str(uuid4()),
            name=name or f"{icp.company_name} - {now.strftime('%Y-%m-%d %H:%M')}",
            status=RunStatus.pending,
            icp=icp,
            prospects=[],
            created_at=now,
            updated_at=now,
        )
        with self._lock:
            self._runs[run.id] = run
        return run

    def get(self, run_id: str) -> Optional[SalesRun]:
        with self._lock:
            return self._runs.get(run_id)

    def list(self) -> list[SalesRun]:
        with self._lock:
            return sorted(self._runs.values(), key=lambda r: r.created_at, reverse=True)

    def update(
        self,
        run_id: str,
        *,
        status: Optional[RunStatus] = None,
        prospects: Optional[list[Prospect]] = None,
        error: Optional[str] = None,
    ) -> Optional[SalesRun]:
        with self._lock:
            run = self._runs.get(run_id)
            if not run:
                return None
            data = run.model_dump()
            if status is not None:
                data["status"] = status
            if prospects is not None:
                data["prospects"] = prospects
            if error is not None:
                data["error"] = error
            data["updated_at"] = datetime.now(timezone.utc)
            updated = SalesRun(**data)
            self._runs[run_id] = updated
            return updated

store = RunStore()
