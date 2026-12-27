"""Build the website and CV from data/base.json, researchmap and reports.toml.

    python scripts/build.py            # build _site/ (with CV PDFs)
    python scripts/build.py --offline  # do not read researchmap
    python scripts/build.py --no-pdf   # skip the PDF step
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import shutil
import sys
import tomllib
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import entries  # noqa: E402
import images  # noqa: E402
import linkcheck  # noqa: E402
import pdf  # noqa: E402
import render_cv  # noqa: E402
import render_site  # noqa: E402
import researchmap  # noqa: E402
from util import esc, LANGS, pick, stable_hash  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def decide_updated(cfg: dict, digest: str) -> dt.date:
    """Date the CV content last changed: kept while the content equals the live site's, else today."""
    url = (cfg["site"].get("url") or "").rstrip("/")
    if url:
        try:
            req = urllib.request.Request(f"{url}/meta.json", headers={"Cache-Control": "no-cache"})
            with urllib.request.urlopen(req, timeout=20) as r:
                prev = json.loads(r.read().decode("utf-8"))
            if prev.get("hash") == digest and prev.get("updated"):
                return dt.date.fromisoformat(prev["updated"])
        except Exception as e:  # first deploy, offline, ...
            print(f"  (no previous meta.json: {e.__class__.__name__})")
    return researchmap.today()


def write_paper_list(data: dict, imgs: dict) -> Path:
    """images/papers.md: every paper with its researchmap ID and how many images it has."""
    kinds = [("published_papers", "査読付き論文"), ("books_etc", "書籍"), ("misc", "WP・その他")]
    lines = ["# 論文 ID と画像の一覧(ビルドのたびに自動生成)", "",
             "`images/<ID>/` フォルダに PNG などを入れると、その論文の下に表示されます(何枚でも可)。", "",
             "| 画像 | ID | 種類 | 年 | タイトル |", "|---|---|---|---|---|"]
    for kind, label in kinds:
        for it in data["sections"].get(kind, []):
            rid = it.get("rm:id", "")
            title = (pick(it.get("paper_title"), "en") or pick(it.get("book_title"), "en")).replace("|", "/")
            n = len(imgs.get(rid, []))
            lines.append(f"| {n or '—'} | {rid} | {label} | {(it.get('publication_date') or '')[:4]} | {title} |")
    path = ROOT / "images" / "papers.md"
    path.parent.mkdir(exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true", help="do not read researchmap")
    ap.add_argument("--no-pdf", action="store_true", help="skip CV PDF generation")
    ap.add_argument("--out", default="_site")
    args = ap.parse_args()

    cfg = tomllib.loads((ROOT / "config.toml").read_text(encoding="utf-8"))
    print("data …")
    data, found, alias = researchmap.load(ROOT, cfg, args.offline)
    digest = researchmap.content_hash(data)
    updated = decide_updated(cfg, digest)
    out = ROOT / args.out
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    counts = {k: len(v) for k, v in data["sections"].items()}
    print(f"  {counts}")
    print(f"  content last changed: {updated.isoformat()}")

    if not args.offline:
        print("links …")
        linkcheck.run({u for kind in ("published_papers", "books_etc", "misc")
                       for it in data["sections"].get(kind, []) for _, u in entries.links(it)})

    print("images …")
    pics = images.discover(ROOT)
    for rid, rm_id in alias.items():  # reported first, on researchmap later: keep its images
        if rid in pics:
            pics.setdefault(rm_id, []).extend(pics.pop(rid))
    imgs = images.publish(pics, out)
    print(f"  {sum(len(v) for v in imgs.values())} image(s) for {len(imgs)} paper(s)")

    print("pages …")
    shutil.copytree(ROOT / "assets", out / "assets")
    # version tag on CSS/JS URLs so browsers pick up style changes right away
    cfg["_asset_v"] = stable_hash("".join(
        (ROOT / "assets" / f).read_text(encoding="utf-8") for f in ("style.css", "site.js")))[:10]
    for lang in LANGS:
        rel, html = render_site.render(lang, data, imgs, cfg, updated)
        dest = out / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(html, encoding="utf-8")
        print(f"  {rel}")

    print("CV …")
    cv_dir = out / "cv"
    cv_dir.mkdir()
    for lang in LANGS:
        html_path = cv_dir / f"cv-{lang}.html"
        html_path.write_text(render_cv.render(lang, data, cfg, updated), encoding="utf-8")
        if not args.no_pdf:
            ok = pdf.html_to_pdf(html_path, cv_dir / f"cv-{lang}.pdf")
            print(f"  cv-{lang}.pdf {'ok' if ok else 'FAILED'}")
            if not ok and os.environ.get("CI"):
                raise SystemExit("CV PDF generation failed")

    (out / "meta.json").write_text(json.dumps({"hash": digest, "updated": updated.isoformat()}), encoding="utf-8")
    (out / "found.json").write_text(json.dumps(found, ensure_ascii=False), encoding="utf-8")
    urls = render_site.page_urls(cfg)
    if urls:  # for search engines
        locs = "".join(f"<url><loc>{esc(u)}</loc><lastmod>{updated.isoformat()}</lastmod></url>\n"
                       for u in urls.values())
        (out / "sitemap.xml").write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{locs}</urlset>\n', encoding="utf-8")
        base = cfg["site"]["url"].rstrip("/")
        (out / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {base}/sitemap.xml\n", encoding="utf-8")
    (out / ".nojekyll").write_text("", encoding="utf-8")

    listing = write_paper_list(data, imgs)
    print(f"done → {out}")
    print(f"  paper IDs and image counts: {listing.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
