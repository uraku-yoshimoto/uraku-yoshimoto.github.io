"""Print an HTML file to PDF with headless Chrome / Edge / Chromium."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

CANDIDATES = [
    os.environ.get("CHROME_PATH", ""),
    "google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
]


def find_browser() -> str | None:
    for c in CANDIDATES:
        if not c:
            continue
        p = shutil.which(c) or (c if Path(c).exists() else None)
        if p:
            return p
    return None


def html_to_pdf(html: Path, pdf: Path) -> bool:
    browser = find_browser()
    if not browser:
        print("  ! no Chrome/Edge/Chromium found: skipping PDF (set CHROME_PATH to enable)")
        return False
    with tempfile.TemporaryDirectory() as profile:
        cmd = [
            browser, "--headless=new", "--disable-gpu", "--no-first-run", "--hide-scrollbars",
            f"--user-data-dir={profile}",
            "--no-pdf-header-footer",
            "--run-all-compositor-stages-before-draw",
            "--virtual-time-budget=20000",  # give web fonts time to load
            f"--print-to-pdf={pdf}",
            html.resolve().as_uri(),
        ]
        if sys.platform.startswith("linux"):
            cmd.insert(1, "--no-sandbox")  # needed on CI runners; the page is our own trusted HTML
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    if res.returncode != 0 or not pdf.exists() or pdf.stat().st_size == 0:
        print(f"  ! PDF failed for {html.name}:\n{res.stderr[-2000:]}")
        return False
    return True
