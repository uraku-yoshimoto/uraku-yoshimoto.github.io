"""Combine three sources into one data set.

1. data/base.json   full records saved earlier (biography, grants, DOIs, ...)
2. researchmap      the public profile and paper-list pages, read politely (three requests per build,
                    only pages robots.txt allows). Best effort: the build works without it.
3. reports.toml     entries added by hand / by an AI assistant
"""
from __future__ import annotations

import datetime as dt
import html
import json
import re
import time
import tomllib
import urllib.request
from pathlib import Path

from util import JST, name_key, stable_hash

SITE = "https://researchmap.jp"
UA = "personal-website-builder/1.0"
LISTS = ("published_papers", "misc", "presentations")
EN_DATE = re.compile(r"^(?:(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z.]*( \d{1,2})?,? )?\d{4}$")
JA = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")

SORT_KEYS = {
    "published_papers": "publication_date", "misc": "publication_date", "books_etc": "publication_date",
    "presentations": "publication_date", "awards": "award_date", "research_projects": "from_date",
    "research_experience": "from_date", "education": "from_date", "teaching_experience": "from_date",
    "association_memberships": "from_date", "academic_contribution": "from_event_date",
}


# ----------------------------------------------------------------------------
# researchmap public pages
# ----------------------------------------------------------------------------

def _get(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8")


def _text(fragment: str) -> str:
    return re.sub(r"[ \t\r\n]+", " ", html.unescape(re.sub(r"<[^>]+>", " ", fragment))).strip(" \xa0")


def _iso(text: str) -> str:
    # the whole text must be a date (or range): "2026年度○○学会" is an event name
    m = re.fullmatch(r"(\d{4})年(?:(\d{1,2})月)?(?:(\d{1,2})日)?(?:\s*[-–~〜].*)?", text.strip())
    return "-".join(p if len(p) == 4 else p.zfill(2) for p in m.groups() if p) if m else ""


def _parse_list(page: str, kind: str) -> tuple[list[dict], int]:
    """Items of one section, and the total the page says there are."""
    start = page.find(f'id="{kind}"')
    if start < 0:
        return [], -1
    end = page.find("rm-cv-panel-heading", start + 1)
    block = page[start:end if end > 0 else len(page)]
    badge = re.search(r"rm-cv-header-badge\">\s*(\d+)", block)
    items = []
    for li in re.split(r'<li class="list-group-item', block)[1:]:
        link = re.search(rf'/{kind}/(\d+)"[^>]*rm-cv-list-title[^>]*>(.*?)</a>', li, re.S)
        if not link:
            continue
        author = re.search(r'rm-cv-list-author">(.*?)</div>\s*<div>(.*?)</div>', li, re.S)
        names, detail = author.groups() if author else ("", "")
        labels = [_text(x) for x in re.findall(r'rm-cv-list-label">(.*?)</span>', detail, re.S)]
        detail = html.unescape(re.sub(r"<span.*?</span>", "", detail, flags=re.S))
        segs = [re.sub(r"\s+", " ", s).strip(" ,") for s in detail.split("\xa0")]
        items.append({"id": link[1], "title": _text(link[2]), "authors": _text(names),
                      "segs": [s for s in segs if s], "labels": labels})
    return items, int(badge[1]) if badge else -1


def _record(kind: str, ja: dict, en: dict | None) -> dict:
    """One page entry in the same shape as the saved records."""
    segs = list(ja["segs"])
    date = next((_iso(s) for s in segs if _iso(s)), "")
    segs = [s for s in segs if not _iso(s)]
    en_segs = [s for s in en["segs"] if not EN_DATE.match(s)] if en else []

    def both(a: str, b: str) -> dict:
        if not a:
            return {}
        if b and not JA.search(b):  # both pages answered: keep what each of them shows
            return {"ja": a, "en": b}
        return {"ja" if JA.search(a) else "en": a}

    venue = both(segs[0] if segs else "", en_segs[0] if en_segs else "")
    title = both(ja["title"], en["title"] if en else "")
    rec = {"rm:id": ja["id"], "publication_date": date}
    names = {}
    for src in (ja, en or {}):
        if src.get("authors"):
            lang = "ja" if JA.search(src["authors"]) else "en"
            names[lang] = [{"name": n.strip()} for n in src["authors"].split(",") if n.strip()]
    if kind == "presentations":
        rec.update({"presentation_title": title, "event": venue, "presenters": names,
                    "invited": any("招待" in x for x in ja["labels"])})
        return rec
    rec.update({"paper_title": title, "publication_name": venue, "authors": names,
                "referee": any("査読" in x for x in ja["labels"])})
    rest = " ".join(segs[1:])
    pages = re.search(r"(?:^|\s)(\d+)[-–](\d+)$", rest)
    if pages:
        rec["starting_page"], rec["ending_page"] = pages.groups()
        rest = rest[:pages.start()].strip()
    m = re.match(r"^(.*?)\s*\((.*)\)$", rest)
    vol, num = m.groups() if m else (rest, "")
    if vol:
        rec["volume"] = vol
    if num:
        rec["number"] = num
    return rec


def read_pages(permalink: str) -> dict:
    """{kind: {items: [...], complete: bool}} from the public pages."""
    ja = _get(f"{SITE}/{permalink}?lang=ja")
    time.sleep(2)
    en = _get(f"{SITE}/{permalink}?lang=en")
    time.sleep(2)
    papers = _get(f"{SITE}/{permalink}/published_papers?lang=ja&limit=100")
    out = {}
    for kind in LISTS:
        items, total = _parse_list(papers if kind == "published_papers" else ja, kind)
        if total < 0 and not items:
            continue
        en_items = {x["id"]: x for x in _parse_list(en, kind)[0]}
        out[kind] = {"items": [_record(kind, x, en_items.get(x["id"])) for x in items],
                     "complete": 0 < total == len(items)}
    if not out:
        raise ValueError("no publication lists found (page layout changed?)")
    return out


def online(cfg: dict) -> dict:
    """Today's researchmap lists; if unreachable, the ones published with the site last time."""
    try:
        found = read_pages(cfg["site"]["researchmap"])
        print("  researchmap: " + ", ".join(f"{k} {len(v['items'])}" for k, v in found.items()))
        return found
    except Exception as e:
        print(f"::warning::researchmap could not be read ({e.__class__.__name__}: {e})")
    url = (cfg["site"].get("url") or "").rstrip("/")
    try:
        found = json.loads(_get(f"{url}/found.json")) if url else {}
        print("  using the lists from the live site")
        return found
    except Exception:
        print("  using saved data only")
        return {}


def merge_online(sections: dict, found: dict) -> None:
    for kind, lst in found.items():
        have = {it.get("rm:id"): it for it in sections.setdefault(kind, [])}
        for new in lst["items"]:
            old = have.get(new["rm:id"])
            if old is None:
                sections[kind].append(new)
                print(f"  new on researchmap: {kind} {new['rm:id']}")
                continue
            for k, v in new.items():  # details such as DOIs exist only in the saved record: keep them
                if isinstance(v, dict) and k not in ("authors", "presenters"):
                    old[k] = {**(old.get(k) or {}), **v}
                elif k in ("publication_date", "volume", "number", "starting_page", "ending_page") and v:
                    old[k] = v
                elif k in ("referee", "invited") and v:
                    old[k] = v
        if lst["complete"]:  # deleted or made private on researchmap
            ids = {x["rm:id"] for x in lst["items"]}
            sections[kind] = [it for it in sections[kind] if it.get("rm:id") in ids]


# ----------------------------------------------------------------------------
# reports.toml
# ----------------------------------------------------------------------------

REPORT_KINDS = {
    "paper": ("published_papers", {"title", "authors", "journal", "date"}),
    "dp": ("misc", {"title", "authors", "series", "date"}),
    "talk": ("presentations", {"title", "event", "date"}),
    "award": ("awards", {"title", "date"}),
    "grant": ("research_projects", {"title", "funder", "from", "to"}),
    "position": ("research_experience", {"job", "affiliation", "from"}),
}
OPTIONAL = {"id", "volume", "number", "pages", "doi", "url", "refereed", "invited", "section", "to",
            "scheme", "grant_number", "venue"}


def _lang(v) -> dict:
    if isinstance(v, dict):
        return v
    return {"ja" if JA.search(v) else "en": v}


def _people(v) -> dict:
    if isinstance(v, dict):
        return {k: [{"name": n} for n in names] for k, names in v.items()}
    return {"ja" if JA.search("".join(v)) else "en": [{"name": n} for n in v]}


def _report_record(kind: str, r: dict) -> dict:
    title = _lang(r["title"]) if "title" in r else {}
    rec: dict = {"rm:id": str(r.get("id", ""))}
    if r.get("doi"):
        rec["identifiers"] = {"doi": [re.sub(r"^(https?://(dx\.)?doi\.org/|doi:)", "", r["doi"])]}
    if r.get("url"):
        rec["see_also"] = [{"label": "url", "@id": r["url"]}]
    if kind in ("paper", "dp"):
        rec.update({"paper_title": title, "authors": _people(r["authors"]), "publication_date": r["date"],
                    "publication_name": _lang(r["journal" if kind == "paper" else "series"]),
                    "referee": r.get("refereed", kind == "paper"),
                    "volume": str(r.get("volume", "")), "number": str(r.get("number", ""))})
        first, _, last = str(r.get("pages", "")).replace("–", "-").partition("-")
        rec.update({"starting_page": first, "ending_page": last})
    elif kind == "talk":
        rec.update({"presentation_title": title, "event": _lang(r["event"]),
                    "publication_date": r["date"], "invited": r.get("invited", False)})
        if r.get("venue"):
            rec["venue"] = _lang(r["venue"])
    elif kind == "award":
        rec.update({"award_name": title, "award_date": r["date"]})
    elif kind == "grant":
        rec.update({"research_project_title": title, "offer_organization": _lang(r["funder"]),
                    "system_name": _lang(r.get("scheme", "")), "from_date": r["from"], "to_date": r["to"]})
        if r.get("grant_number"):
            rec["identifiers"] = {"grant_number": [str(r["grant_number"])]}
    elif kind == "position":
        rec.update({"job": _lang(r["job"]), "affiliation": _lang(r["affiliation"]),
                    "section": _lang(r.get("section", "")), "from_date": r["from"],
                    "to_date": r.get("to") or "9999"})
    return rec


def _same(kind: str, a: dict, b: dict) -> bool:
    field = {"paper": "paper_title", "dp": "paper_title", "talk": "presentation_title"}.get(kind)
    if not field:
        return False
    titles = [{name_key(t) for t in (x.get(field) or {}).values() if t} for x in (a, b)]
    if not titles[0] & titles[1]:
        return False
    if kind == "talk":  # the same talk is given at several events
        d1, d2 = a.get("publication_date", ""), b.get("publication_date", "")
        n = min(len(d1), len(d2))
        return d1[:n] == d2[:n]
    if kind == "dp":  # the same paper may appear in two DP series
        series = [{name_key(t) for t in (x.get("publication_name") or {}).values()} for x in (a, b)]
        return bool(series[0] & series[1])
    return True


def merge_reports(sections: dict, path: Path) -> dict[str, str]:
    """Add reported entries. Returns {report id: researchmap id} for those researchmap now has too."""
    alias: dict[str, str] = {}
    if not path.exists():
        return alias
    try:
        table = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as e:
        raise SystemExit(f"reports.toml の書式エラー: {e}")
    unknown = set(table) - set(REPORT_KINDS)
    if unknown:
        raise SystemExit(f"reports.toml: 知らない種類です: {', '.join(sorted(unknown))}")
    added = 0
    for kind, (section, required) in REPORT_KINDS.items():
        for n, r in enumerate(table.get(kind, []), 1):
            where = f"reports.toml の {n} 番目の [[{kind}]]"
            if missing := required - set(r):
                raise SystemExit(f"{where}: 項目が足りません: {', '.join(sorted(missing))}")
            if extra := set(r) - required - OPTIONAL:
                raise SystemExit(f"{where}: 知らない項目です: {', '.join(sorted(extra))}")
            for k in ("date", "from", "to"):
                if r.get(k) and not re.fullmatch(r"\d{4}(-(0[1-9]|1[0-2])(-([0-2]\d|3[01]))?)?", str(r[k])):
                    raise SystemExit(f'{where}: {k} は "2026-10-17" か "2026-10" の形で書いてください: {r[k]}')
                if r.get(k):
                    r[k] = str(r[k])
            rec = _report_record(kind, r)
            items = sections.setdefault(section, [])
            twin = next((it for it in items if _same(kind, it, rec)), None)
            if twin is None:
                items.append(rec)
                added += 1
                continue
            for k, v in rec.items():  # already listed: only fill in what is missing
                if k == "rm:id":
                    if v and twin.get(k) and v != twin[k]:
                        alias[v] = twin[k]
                elif isinstance(v, dict):
                    twin[k] = {**v, **(twin.get(k) or {})}
                elif v and not twin.get(k):
                    twin[k] = v
    print(f"  reports.toml: {added} added")
    return alias


# ----------------------------------------------------------------------------

def load(root: Path, cfg: dict, offline: bool = False) -> tuple[dict, dict, dict]:
    """(data, researchmap lists, image id aliases)"""
    data = json.loads((root / "data" / "base.json").read_text(encoding="utf-8"))
    found = {} if offline else online(cfg)
    merge_online(data["sections"], found)
    alias = merge_reports(data["sections"], root / "reports.toml")
    for kind, items in data["sections"].items():
        key = SORT_KEYS.get(kind)
        if key:
            items.sort(key=lambda it: it.get(key) or "", reverse=True)
    if cfg["site"].get("email"):
        data["profile"]["contact_point"] = cfg["site"]["email"]
    return data, found, alias


def content_hash(data: dict) -> str:
    return stable_hash(json.dumps(data, ensure_ascii=False, sort_keys=True))


def today() -> dt.date:
    return dt.datetime.now(JST).date()
