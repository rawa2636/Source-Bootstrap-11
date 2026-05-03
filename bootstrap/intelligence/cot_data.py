"""
CFTC Commitments of Traders — Gold positioning.

Pulls the legacy futures-only weekly report directly from cftc.gov
(no key, no quota), parses the GOLD line, and exposes net positioning
for large speculators and commercials.
"""

import os
import sys
import time
from typing import Optional

import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from atomic_json import read_json, write_json  # noqa: E402
from logging_config import get_logger  # noqa: E402

log = get_logger("cot_data")

_BASE = os.path.dirname(os.path.dirname(__file__))
CACHE_FILE = os.path.join(_BASE, "data", "cot_cache.json")

COT_URL = "https://www.cftc.gov/dea/newcot/deafut.txt"
COT_TIMEOUT = 8
COT_TTL = 6 * 3600

GOLD_KEY = "GOLD - COMMODITY EXCHANGE INC."


def _load_cache() -> dict:
    data = read_json(CACHE_FILE, default={})
    return data if isinstance(data, dict) else {}


def _save_cache(cache: dict) -> None:
    write_json(CACHE_FILE, cache)


def _split_csv_line(line: str) -> list[str]:
    out, buf, in_quote = [], [], False
    for ch in line:
        if ch == '"':
            in_quote = not in_quote
            continue
        if ch == "," and not in_quote:
            out.append("".join(buf).strip())
            buf = []
        else:
            buf.append(ch)
    out.append("".join(buf).strip())
    return out


def _parse_gold_line(line: str) -> Optional[dict]:
    fields = _split_csv_line(line)
    if len(fields) < 16 or not fields[0].startswith(GOLD_KEY):
        return None
    try:
        report_date = fields[2]
        oi          = int(fields[7])
        nc_long     = int(fields[8])
        nc_short    = int(fields[9])
        nc_spread   = int(fields[10])
        comm_long   = int(fields[11])
        comm_short  = int(fields[12])
        nonrep_long  = int(fields[15]) if len(fields) > 15 else 0
        nonrep_short = int(fields[16]) if len(fields) > 16 else 0
    except (ValueError, IndexError):
        return None

    spec_net = nc_long - nc_short
    comm_net = comm_long - comm_short
    spec_long_share = nc_long / oi if oi > 0 else 0.0
    spec_short_share = nc_short / oi if oi > 0 else 0.0

    if spec_net > 0:
        if spec_long_share > 0.55:
            tilt, tilt_strength = "EXTREME_LONG", min(1.0, spec_long_share / 0.65)
        elif spec_long_share > 0.40:
            tilt, tilt_strength = "NET_LONG", spec_long_share
        else:
            tilt, tilt_strength = "MILD_LONG", spec_long_share
    elif spec_net < 0:
        if spec_short_share > 0.30:
            tilt, tilt_strength = "EXTREME_SHORT", min(1.0, spec_short_share / 0.40)
        else:
            tilt, tilt_strength = "NET_SHORT", spec_short_share
    else:
        tilt, tilt_strength = "BALANCED", 0.0

    return {
        "report_date": report_date,
        "open_interest": oi,
        "large_specs": {
            "long": nc_long,
            "short": nc_short,
            "spread": nc_spread,
            "net": spec_net,
            "long_share_oi": round(spec_long_share, 4),
            "short_share_oi": round(spec_short_share, 4),
        },
        "commercials": {
            "long": comm_long,
            "short": comm_short,
            "net": comm_net,
        },
        "non_reportable": {
            "long": nonrep_long,
            "short": nonrep_short,
            "net": nonrep_long - nonrep_short,
        },
        "speculator_tilt": tilt,
        "speculator_tilt_strength": round(tilt_strength, 4),
        "interpretation": _interpret(tilt, spec_net, comm_long - comm_short),
    }


def _interpret(tilt: str, spec_net: int, comm_net: int) -> str:
    if tilt == "EXTREME_LONG":
        return "Crowded long — historically a topping condition; reversal risk elevated"
    if tilt == "EXTREME_SHORT":
        return "Crowded short — historically a bottoming condition; squeeze risk elevated"
    if tilt == "NET_LONG":
        return "Specs net long but not extreme — trend-friendly"
    if tilt == "NET_SHORT":
        return "Specs net short — capitulation watch"
    if tilt == "MILD_LONG":
        return "Mild long bias — neutral-to-bullish"
    return "Balanced positioning"


def fetch_gold_cot() -> Optional[dict]:
    cache = _load_cache()
    entry = cache.get("gold")
    now = time.time()
    if entry and now - entry.get("ts", 0) < COT_TTL and entry.get("payload"):
        return entry["payload"]

    try:
        resp = requests.get(COT_URL, timeout=COT_TIMEOUT)
        if resp.status_code != 200:
            log.warning("cftc returned status=%s", resp.status_code)
            return entry.get("payload") if entry else None
        text = resp.text
    except Exception as e:
        log.warning("cftc fetch failed: %s", e)
        return entry.get("payload") if entry else None

    parsed = None
    for line in text.splitlines():
        if line.startswith(f'"{GOLD_KEY}'):
            parsed = _parse_gold_line(line)
            if parsed:
                break

    if parsed:
        cache["gold"] = {"ts": now, "payload": parsed}
        _save_cache(cache)
        return parsed
    return entry.get("payload") if entry else None
