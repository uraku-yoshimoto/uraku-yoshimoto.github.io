"""Turn researchmap items into display-ready pieces (HTML-escaped), shared by the site and the CV."""
from __future__ import annotations

import re

from util import esc, fmt_date, fmt_range, name_key, pick, year_of


def me_keys(profile: dict) -> set[str]:
    fam, giv = profile.get("family_name", {}), profile.get("given_name", {})
    keys = set()
    fe, ge = fam.get("en", ""), giv.get("en", "")
    if fe and ge:
        keys |= {name_key(ge + fe), name_key(fe + ge), name_key(ge[0] + fe), name_key(fe + ge[0])}
    fj, gj = fam.get("ja", ""), giv.get("ja", "")
    if fj and gj:
        keys |= {name_key(fj + gj), name_key(gj + fj)}
    return {k for k in keys if k}


def people(field, lang: str, me: set[str]) -> str:
    names = pick(field, lang) or []
    out = []
    for p in names:
        n = p.get("name", "") if isinstance(p, dict) else str(p)
        out.append(f"<b>{esc(n)}</b>" if name_key(n) in me else esc(n))
    return ", ".join(out)


PRI_DP = "https://www.mof.go.jp/pri/research/discussion_paper/"


def links(it: dict) -> list[tuple[str, str]]:
    """[(label, url)]: PDF only for PRI discussion papers, otherwise one link to the paper's own page."""
    dois = (it.get("identifiers") or {}).get("doi", [])
    urls = [s.get("@id", "") for s in it.get("see_also") or [] if s.get("label") == "url"]
    is_pdf = lambda u: u.lower().split("?")[0].endswith(".pdf")
    for u in urls:
        if is_pdf(u) and u.startswith(PRI_DP) and not it.get("referee"):
            return [("PDF", u)]
    for doi in dois:
        if doi.lower().startswith("10.3386/"):  # NBER's DOIs forward to a PDF that answers 403
            return [("NBER", "https://www.nber.org/papers/" + doi.split("/", 1)[1])]
        return [("DOI", f"https://doi.org/{doi}")]
    return [("Link", u) for u in urls if u and not is_pdf(u)][:1]


def _vol_pages(it: dict, lang: str) -> str:
    vol, num = (it.get("volume") or "").strip(), (it.get("number") or "").strip()
    vn = f"{vol}({num})" if vol and num else (vol or num)
    sp, ep = (it.get("starting_page") or "").strip(), (it.get("ending_page") or "").strip()
    pages = sp if (sp and (not ep or ep == sp)) else (f"{sp}–{ep}" if sp else "")
    return ", ".join(x for x in (vn, pages) if x)


def paper(it: dict, lang: str, me: set[str]) -> dict:
    title = pick(it.get("paper_title"), lang) or pick(it.get("book_title"), lang)
    venue = pick(it.get("publication_name"), lang) or pick(it.get("publisher"), lang)
    detail = _vol_pages(it, lang)
    venue_html = f"<i>{esc(venue)}</i>" if venue else ""
    if detail:
        venue_html += (", " if venue_html else "") + esc(detail)
    return {
        "id": it.get("rm:id", ""),
        "title": esc(title),
        "title_plain": title,
        "authors": people(it.get("authors"), lang, me),
        "venue": venue_html,
        "venue_plain": venue,
        "date": fmt_date(it.get("publication_date", ""), lang),
        "year": year_of(it.get("publication_date", "")),
        "refereed": bool(it.get("referee")),
        "open_access": bool(it.get("rm:is_open_access")),
        "links": links(it),
        "abstract": esc(pick(it.get("description"), lang)),
    }


def book(it: dict, lang: str, me: set[str]) -> dict:
    d = paper(it, lang, me)
    d["venue"] = esc(pick(it.get("publisher"), lang))
    return d


def talk(it: dict, lang: str, me: set[str]) -> dict:
    date = it.get("publication_date") or it.get("from_event_date") or ""
    return {
        "title": esc(pick(it.get("presentation_title"), lang)),
        "event": esc(pick(it.get("event"), lang)),
        "venue": esc(pick(it.get("venue"), lang)),
        "presenters": people(it.get("presenters"), lang, me),
        "date": fmt_date(date, lang, day=True),
        "month": fmt_date(date, lang),
        "year": year_of(date),
        "invited": bool(it.get("invited")),
        "links": links(it),
    }


def talk_groups(items: list[dict], lang: str, me: set[str], venues: dict) -> list[dict]:
    """Talks with the same title (ignoring case and punctuation) become one entry, newest first."""
    groups: dict[str, dict] = {}
    for it in items:
        r = talk(it, lang, me)
        r["venue"] = r["venue"] or esc(pick(venues.get(it.get("rm:id")), lang))
        key = re.sub(r"[\W_]", "", pick(it.get("presentation_title"), "en")).casefold() or it.get("rm:id", "")
        groups.setdefault(key, {"title": r["title"], "talks": []})["talks"].append(r)
    return list(groups.values())


def grant(it: dict, lang: str, me: set[str]) -> dict:
    scheme = (" " if lang == "ja" else ", ").join(
        x for x in (pick(it.get("system_name"), lang), pick(it.get("category"), lang)) if x)
    ids = (it.get("identifiers") or {}).get("grant_number", [])
    return {
        "title": esc(pick(it.get("research_project_title"), lang)),
        "scheme": esc(scheme),
        "funder": esc(pick(it.get("offer_organization"), lang)),
        "number": esc(", ".join(ids)),
        "period": fmt_range(it.get("from_date", ""), it.get("to_date", ""), lang),
        "investigators": people(it.get("investigators"), lang, me),
    }


def _join(parts: list[str], lang: str) -> str:
    """English: small → large, comma separated. Japanese: large → small, space separated."""
    parts = [p for p in parts if p]
    return " ".join(reversed(parts)) if lang == "ja" else ", ".join(parts)


def position(it: dict, lang: str) -> dict:
    job, section, org = (pick(it.get(k), lang) for k in ("job", "section", "affiliation"))
    return {
        "what": esc(job),
        "where": esc(_join([section, org], lang)),
        "org": pick(it.get("affiliation"), "ja") or pick(it.get("affiliation"), "en"),
        "line": esc(_join([job, section, org], lang)),
        "period": fmt_range(it.get("from_date", ""), it.get("to_date", ""), lang),
        "current": (it.get("to_date") or "").startswith("9999"),
    }


def schooling(it: dict, lang: str) -> dict:
    course, dept, org = (pick(it.get(k), lang) for k in ("course", "department", "affiliation"))
    return {
        "what": esc(_join([course, dept], lang)),
        "where": esc(org),
        "line": esc(_join([course, dept, org], lang)),
        "period": fmt_range(it.get("from_date", ""), it.get("to_date", ""), lang),
    }


def degree(it: dict, lang: str) -> dict:
    return {
        "what": esc(pick(it.get("degree"), lang)),
        "where": esc(pick(it.get("degree_institution"), lang)),
        "period": fmt_date(it.get("degree_date", ""), lang),
    }


def simple(it: dict, lang: str, kind: str) -> dict:
    """Awards, teaching, memberships, service: a label, a place/role and a period."""
    if kind == "awards":
        what = pick(it.get("award_name"), lang)
        where = pick(it.get("association"), lang) or pick(it.get("award_title"), lang)
        period = fmt_date(it.get("award_date", ""), lang)
    elif kind == "teaching_experience":
        what = pick(it.get("subject_name"), lang)
        where = pick(it.get("institution_name"), lang)
        period = fmt_range(it.get("from_date", ""), it.get("to_date", ""), lang)
    elif kind == "association_memberships":
        what = pick(it.get("academic_society_name"), lang)
        where = ""
        period = fmt_range(it.get("from_date", ""), it.get("to_date", ""), lang)
    elif kind == "academic_contribution":
        what = pick(it.get("academic_contribution_title"), lang)
        where = ""
        period = fmt_range(it.get("from_event_date", ""), it.get("to_event_date", ""), lang)
    else:
        what = pick(it.get("title"), lang)
        where, period = "", ""
    return {"what": esc(what), "where": esc(where), "period": period}


def fields(sections: dict, lang: str) -> list[str]:
    out = []
    for it in sections.get("research_areas", []):
        f = pick(it.get("research_field"), lang)
        kw = pick(it.get("research_keyword"), lang)
        if f:
            out.append(esc(f + (f" ({kw})" if kw else "")))
    return out


def interests(sections: dict, lang: str) -> list[str]:
    return [esc(pick(it.get("keyword"), lang)) for it in sections.get("research_interests", [])
            if pick(it.get("keyword"), lang)]


def current_positions(sections: dict, lang: str, profile: dict | None = None) -> list[dict]:
    """Current jobs, in the order of the affiliations on the researchmap profile (main one first)."""
    pos = [p for p in (position(it, lang) for it in sections.get("research_experience", [])) if p["current"]]
    order = [pick(a.get("affiliation"), "ja") or pick(a.get("affiliation"), "en")
             for a in (profile or {}).get("affiliations", [])]

    def rank(p):
        for i, org in enumerate(order):
            if org and p["org"] and (org in p["org"] or p["org"] in org):
                return i
        return len(order)

    return sorted(pos, key=rank)
