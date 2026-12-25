from __future__ import annotations

import logging

from app.config import Settings, get_settings
from app.models.schemas import RunStatus
from app.services import apify, deepseek
from app.services.store import store

logger = logging.getLogger(__name__)


def execute_sales_run(run_id: str, settings: Settings | None = None) -> None:
    """Pipeline: DeepSeek ICP → Apify LinkedIn search (+ optional URL enrich) → DeepSeek score."""
    settings = settings or get_settings()
    run = store.get(run_id)
    if not run:
        return

    store.update(run_id, status=RunStatus.running)
    try:
        brief = deepseek.refine_icp(settings, run.icp)
        logger.info("ICP brief for %s: %s", run_id, str(brief.get("summary", ""))[:120])

        profiles: list = []

        # 1) Optional: enrich pasted LinkedIn URLs
        if run.icp.linkedin_profile_urls:
            profiles.extend(apify.scrape_linkedin_profiles(settings, run.icp.linkedin_profile_urls))

        # 2) Always search LinkedIn people from ICP (HarvestAPI)
        searched = apify.search_linkedin_people(settings, run.icp, brief)
        profiles.extend(searched)

        # Deduplicate by linkedin URL / id
        seen: set[str] = set()
        unique: list = []
        for p in profiles:
            key = str(p.get("linkedinUrl") or p.get("id") or p.get("publicIdentifier") or id(p))
            if key in seen:
                continue
            seen.add(key)
            unique.append(p)

        prospects = deepseek.score_prospects(settings, run.icp, unique)
        store.update(run_id, status=RunStatus.completed, prospects=prospects, error=None)
    except Exception as exc:
        logger.exception("Sales run %s failed", run_id)
        store.update(run_id, status=RunStatus.failed, error=str(exc))
