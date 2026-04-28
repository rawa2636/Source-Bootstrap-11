import requests
import re

REPO_RAW = "https://raw.githubusercontent.com/zebbern/no-cost-ai/main/README.md"

URL_REGEX = r"(https?://[^\s)<>'\"]+)"

def load_repo_links() -> list[str]:
    try:
        resp = requests.get(REPO_RAW, timeout=10)
        resp.raise_for_status()
        text = resp.text
    except Exception as e:
        print(f"[repo_loader] Failed to fetch README: {e}")
        return []

    links = re.findall(URL_REGEX, text)

    clean = []
    for link in links:
        link = link.strip().rstrip(")")
        if (
            len(link) > 10
            and "github.com/zebbern/no-cost-ai" not in link
            and link.startswith("http")
        ):
            clean.append(link)

    return list(set(clean))
