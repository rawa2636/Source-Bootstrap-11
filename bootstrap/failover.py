from health import check


def get_active_source(entry: dict) -> str | None:
    if check(entry["primary"]):
        return entry["primary"]

    for backup in entry["backup"]:
        if check(backup):
            entry["primary"] = backup
            return backup

    return None
