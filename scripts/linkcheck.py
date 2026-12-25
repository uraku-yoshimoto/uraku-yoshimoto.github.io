"""Find paper links that do not open, so that the page leaves their buttons out.

Checked again on every build: a button comes back by itself once its site works again. A 403 or a
timeout counts as open, because many publishers refuse automated visits but let people in.
"""
from __future__ import annotations

import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

DEAD: set[str] = set()


def _broken(url: str) -> str:
    """Reason the link does not open, or ''."""
    reason = ""
    for attempt in range(2):
        if attempt:
            time.sleep(4)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (link check)"})
            with urllib.request.urlopen(req, timeout=15):
                return ""
        except urllib.error.HTTPError as e:
            if e.code not in (404, 410) and e.code < 500:
                return ""
            reason = str(e.code)
        except Exception as e:
            print(f"  could not check {url} ({e.__class__.__name__}); kept")
            return ""
    return reason


def run(urls: set[str]) -> None:
    DEAD.clear()
    ordered = sorted(urls)
    with ThreadPoolExecutor(6) as pool:
        for url, why in zip(ordered, pool.map(_broken, ordered)):
            if why:
                DEAD.add(url)
                print(f"::warning::link hidden ({why}): {url}")
    print(f"  {len(ordered)} checked, {len(DEAD)} hidden")
