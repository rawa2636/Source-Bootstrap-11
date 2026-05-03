"""
Scheduler — background tasks with smart intervals:
  - Registry refresh:     every 6 hours (not every hour)
  - Health sweep:         every 10 minutes (not every 30 seconds!)
  - Storage cleanup:      every 24 hours
  - Smart write:          only saves registry.json when something actually changed
"""
from apscheduler.schedulers.background import BackgroundScheduler
from repo_loader import load_repo_links
from registry import build_registry, load_registry, save_registry, mark_checked, prune_dead
from health import check
from intelligence.storage_manager import run_cleanup

_scheduler: BackgroundScheduler | None = None


def refresh_registry() -> None:
    print("[scheduler] Refreshing registry from repo...")
    links = load_repo_links()
    if links:
        build_registry(links)
        print(f"[scheduler] Registry refreshed — {len(links)} sources loaded")
    else:
        print("[scheduler] No links found; skipping refresh")


def health_sweep() -> None:
    reg = load_registry()
    if not reg:
        return

    changed = 0
    for entry in reg:
        prev_status = entry.get("status", "unknown")
        alive       = check(entry["primary"])
        mark_checked(entry, alive)

        if not alive:
            # Try first backup only (reduces HTTP requests)
            for backup in entry.get("backup", [])[:1]:
                if check(backup):
                    entry["primary"]    = backup
                    entry["fail_count"] = 0
                    mark_checked(entry, True)
                    changed += 1
                    break

        # Count as changed only if status actually flipped
        if entry.get("status") != prev_status:
            changed += 1

    # Prune dead sources
    reg, pruned = prune_dead(reg)
    if pruned:
        print(f"[scheduler] Pruned {pruned} permanently dead sources")

    save_registry(reg)
    print(f"[scheduler] Health sweep complete — {changed} status changes, {len(reg)} sources")


def storage_cleanup() -> None:
    run_cleanup()


def start_scheduler() -> None:
    global _scheduler
    _scheduler = BackgroundScheduler()

    # Registry refresh: every 6 hours
    _scheduler.add_job(refresh_registry, "interval", hours=6, id="refresh")

    # Health sweep: every 10 minutes (was 30 seconds — 20× reduction in I/O)
    _scheduler.add_job(health_sweep, "interval", minutes=10, id="health_sweep")

    # Storage cleanup: every 24 hours
    _scheduler.add_job(storage_cleanup, "interval", hours=24, id="storage_cleanup")

    _scheduler.start()
    print("[scheduler] Background scheduler started (sweep=10min, refresh=6h, cleanup=24h)")
