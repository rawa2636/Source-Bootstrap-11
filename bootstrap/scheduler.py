from concurrent.futures import ThreadPoolExecutor, as_completed
from apscheduler.schedulers.background import BackgroundScheduler

from repo_loader import load_repo_links
from registry import build_registry, load_registry, save_registry, mark_checked, prune_dead
from health import check
from intelligence.model_pool import select_best_models
from logging_config import get_logger

log = get_logger("scheduler")
_scheduler: BackgroundScheduler | None = None


def refresh_registry() -> None:
    log.info("refreshing registry from repo")
    links = load_repo_links()
    if links:
        build_registry(links)
        log.info("registry refreshed — %d sources loaded", len(links))
    else:
        log.warning("no links found; skipping refresh")


def health_sweep() -> None:
    reg = load_registry()
    if not reg:
        return

    def _check_entry(entry: dict) -> tuple[dict, bool]:
        return entry, check(entry["primary"])

    changed = 0
    results = []

    with ThreadPoolExecutor(max_workers=20) as pool:
        futures = {pool.submit(_check_entry, e): e for e in reg}
        try:
            for future in as_completed(futures, timeout=60):
                try:
                    entry, alive = future.result()
                    results.append((entry, alive))
                except Exception:
                    pass
        except TimeoutError:
            for fut, entry in futures.items():
                if fut.done():
                    try:
                        e, alive = fut.result()
                        results.append((e, alive))
                    except Exception:
                        pass

    for entry, alive in results:
        mark_checked(entry, alive)
        if not alive and entry.get("backup"):
            for backup in entry["backup"][:3]:
                try:
                    if check(backup):
                        entry["primary"] = backup
                        mark_checked(entry, True)
                        changed += 1
                        break
                except Exception:
                    pass

    reg, pruned = prune_dead(reg)
    if pruned:
        log.info("pruned %d permanently dead sources", pruned)

    save_registry(reg)
    log.info("health sweep complete — %d failovers performed", changed)


def refresh_model_pool_primary() -> None:
    try:
        select_best_models(k=3)
    except Exception as e:
        log.error("model_pool primary refresh error: %s", e)


def refresh_model_pool_backup() -> None:
    try:
        select_best_models(k=2)
    except Exception as e:
        log.error("model_pool backup refresh error: %s", e)


def start_scheduler() -> None:
    global _scheduler
    _scheduler = BackgroundScheduler()
    _scheduler.add_job(
        refresh_registry,
        "interval",
        hours=1,
        id="refresh",
        max_instances=1,
        misfire_grace_time=60,
    )
    _scheduler.add_job(
        health_sweep,
        "interval",
        minutes=5,
        id="health_sweep",
        max_instances=1,
        misfire_grace_time=120,
    )
    _scheduler.add_job(
        refresh_model_pool_primary,
        "cron",
        hour=0, minute=0,
        id="model_pool_primary",
        max_instances=1,
        misfire_grace_time=300,
    )
    _scheduler.add_job(
        refresh_model_pool_backup,
        "interval",
        hours=6,
        id="model_pool_backup",
        max_instances=1,
        misfire_grace_time=300,
    )
    _scheduler.start()
    log.info("background scheduler started")
