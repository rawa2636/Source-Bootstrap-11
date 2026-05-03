import re
import requests

from logging_config import get_logger

log = get_logger("repo_loader")

REPO_README = "https://raw.githubusercontent.com/zukixa/cool-ai-stuff/main/README.md"
URL_REGEX = re.compile(r"https?://[^\s)\]\"']+")


def load_repo_links() -> list[str]:
    try:
        resp = requests.get(REPO_README, timeout=10)
        resp.raise_for_status()
        text = resp.text
    except Exception as e:
        log.warning("failed to fetch README: %s", e)
        return []

    urls = URL_REGEX.findall(text)
    cleaned = []
    seen = set()
    for u in urls:
        u = u.rstrip(".,;)]>")
        if u in seen:
            continue
        seen.add(u)
        cleaned.append(u)
    return cleaned
