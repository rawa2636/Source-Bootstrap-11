from apscheduler.schedulers.background import BackgroundScheduler
from repo_loader import load_repo_links
from registry import build_registry, load_registry, save_registry, mark_checked
from health import check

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
        alive = check(entry["primary"])
        mark_checked(entry, alive)

        if not alive:
            for backup in entry["backup"]:
                if check(backup):
                    entry["primary"] = backup
                    mark_checked(entry, True)
                    changed += 1
                    break

    save_registry(reg)
    print(f"[scheduler] Health sweep complete — {changed} failovers performed")


def start_scheduler() -> None:
    global _scheduler
    _scheduler = BackgroundScheduler()
    _scheduler.add_job(refresh_registry, "interval", hours=1, id="refresh")
    _scheduler.add_job(health_sweep, "interval", seconds=30, id="health_sweep")
    _scheduler.start()
    print("[scheduler] Background scheduler started")
