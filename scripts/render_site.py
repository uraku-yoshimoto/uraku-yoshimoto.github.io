"""Render the public website (one simple page per language)."""
from __future__ import annotations

import datetime as dt
import json

import entries as E
import linkcheck
from util import T, esc, fmt_long_date, other, pick

LINK_NAMES = {"google_scholar": "Google Scholar", "orcid": "ORCID", "ssrn": "SSRN",
              "github": "GitHub", "x": "X"}


def names(profile: dict) -> dict:
    fam, giv = profile.get("family_name", {}), profile.get("given_name", {})
    return {
        "en": f"{giv.get('en', '')} {fam.get('en', '')}".strip(),
        "ja": f"{fam.get('ja', '')} {giv.get('ja', '')}".strip(),
        "kana": f"{fam.get('ja-Kana', '')} {giv.get('ja-Kana', '')}".strip(),
    }


def page_urls(cfg: dict) -> dict[str, str]:
    """Public URL of each language's page; empty when no site URL is set."""
    base = (cfg["site"].get("url") or "").rstrip("/")
    return {la: f'{base}/{page_paths(cfg, la)["out"].removesuffix("index.html")}' for la in ("en", "ja")} if base else {}


def alternates(cfg: dict) -> str:
    """Tell search engines that the pages are translations of each other."""
    urls = page_urls(cfg)
    if not urls:
        return ""
    pairs = [*urls.items(), ("x-default", urls[cfg["site"].get("default_lang", "en")])]
    return "\n".join(f'<link rel="alternate" hreflang="{la}" href="{esc(u)}">' for la, u in pairs)


def page_paths(cfg: dict, lang: str) -> dict:
    """Relative paths so the site works from any URL (and from file://)."""
    at_root = lang == cfg["site"].get("default_lang", "en")
    return {"root": "" if at_root else "../",
            "other": f"{other(lang)}/" if at_root else "../",
            "out": "index.html" if at_root else f"{lang}/index.html"}


# ----------------------------------------------------------------------------
# pieces
# ----------------------------------------------------------------------------

def link_list(links: list[tuple[str, str]]) -> str:
    links = [(lab, u) for lab, u in links if u not in linkcheck.DEAD]
    if not links:
        return ""
    a = "".join(f'<a href="{esc(u)}" target="_blank" rel="noopener">{esc(lab)}</a>' for lab, u in links)
    return f'<p class="p-links">{a}</p>'


def figures(imgs: list[dict], title_plain: str, lang: str, root: str) -> str:
    if not imgs:
        return ""
    out = []
    for i, im in enumerate(imgs, 1):
        cap = pick(im.get("caption"), lang)
        alt = cap or f"{title_plain} ({i}/{len(imgs)})"
        dims = f' width="{im["tw"]}" height="{im["th"]}"' if im.get("tw") else ""
        out.append(f'<a class="thumb" href="{root}{im["large"]}" data-cap="{esc(cap)}">'
                   f'<img src="{root}{im["thumb"]}" alt="{esc(alt)}" loading="lazy" decoding="async"{dims}></a>')
    return f'<div class="figs">{"".join(out)}</div>'


def paper_item(p: dict, imgs: list[dict], lang: str, root: str) -> str:
    venue = ", ".join(x for x in (p["venue"], p["year"]) if x)
    return (f'<li class="paper">'
            f'<p class="p-title">{p["title"]}</p>'
            f'<p class="p-authors">{p["authors"]}</p>'
            + (f'<p class="p-venue">{venue}</p>' if venue else "")
            + link_list(p["links"])
            + figures(imgs, p["title_plain"], lang, root)
            + "</li>")


def rows(items: list[tuple[str, str, str]]) -> str:
    """[(when, main, sub)] → a two-column list."""
    lis = "".join(
        f'<li><span class="when">{esc(w)}</span><div><p>{m}</p>'
        + (f'<p class="sub">{s}</p>' if s else "") + "</div></li>"
        for w, m, s in items)
    return f'<ul class="rows">{lis}</ul>'


def talk_item(g: dict, t: dict) -> str:
    """Title once, then one line per occasion: event · date · venue."""
    lis = "".join(
        f'<li><span class="event">{r["event"]}</span>'
        + "".join(f'<span class="at">{x}</span>' for x in (esc(r["month"]), r["venue"]) if x)
        + (f'<span class="tag">{t["invited"]}</span>' if r["invited"] else "") + "</li>"
        for r in g["talks"])
    return f'<li><p class="p-title">{g["title"]}</p><ul class="given">{lis}</ul></li>'


def section(anchor: str, title: str, body: str) -> str:
    return f'<section id="{anchor}"><h2>{esc(title)}</h2>{body}</section>'


def background(sec: dict, profile: dict, lang: str) -> str:
    t = T[lang]
    parts = []

    def add(title, items):
        if items:
            parts.append(f'<h3>{esc(title)}</h3>{rows(items)}')

    add(t["experience"], [(r["period"], r["what"], r["where"])
                          for r in (E.position(it, lang) for it in sec.get("research_experience", []))])
    add(t["education"], [(r["period"], r["what"], r["where"])
                         for r in (E.schooling(it, lang) for it in sec.get("education", []))])
    add(t["degrees"], [(r["period"], r["what"], r["where"])
                       for r in (E.degree(it, lang) for it in profile.get("degrees", []))])
    for key, kind in (("awards", "awards"), ("teaching", "teaching_experience"),
                      ("service", "academic_contribution"), ("memberships", "association_memberships")):
        add(t[key], [(r["period"], r["what"], r["where"])
                     for r in (E.simple(it, lang, kind) for it in sec.get(kind, []))])
    flds = E.fields(sec, lang)
    if flds:
        parts.append(f'<h3>{t["fields"]}</h3><p class="plain">{", ".join(flds)}</p>')
    return "".join(parts)


# ----------------------------------------------------------------------------
# page
# ----------------------------------------------------------------------------

def render(lang: str, data: dict, imgs: dict, cfg: dict, updated: dt.date) -> tuple[str, str]:
    t = T[lang]
    site = cfg["site"]
    prof, sec = data["profile"], data["sections"]
    me = E.me_keys(prof)
    nm = names(prof)
    paths = page_paths(cfg, lang)
    root = paths["root"]
    rm_url = f"https://researchmap.jp/{site['researchmap']}"
    name, alt_name = (nm["en"], nm["ja"]) if lang == "en" else (nm["ja"], nm["en"])
    positions = E.current_positions(sec, lang, prof)

    # --- header -----------------------------------------------------------------
    photo = ""
    if site.get("photo"):
        photo = f'<img class="photo" src="{root}assets/{esc(site["photo"])}" alt="{esc(name)}">'
    pos_html = "".join(f"<li>{p['line']}</li>" for p in positions)
    bio = (pick(cfg.get("bio", {}), lang) or "").strip()
    ext = [(LINK_NAMES[k], v) for k, v in cfg.get("links", {}).items() if v and k in LINK_NAMES]
    links = [f'<a href="{root}cv/cv-{lang}.pdf">CV (PDF)</a>']
    links += [f'<a href="{esc(u)}" target="_blank" rel="noopener">{esc(n)}</a>'
              for n, u in [("researchmap", rm_url)] + ext]
    if site.get("email") and prof.get("contact_point"):
        e = esc(prof["contact_point"])
        links.append(f'<a href="mailto:{e}">{e}</a>')
    interests = E.interests(sec, lang)

    header = (
        f'<header class="top">'
        f'<div class="intro">{photo}<div>'
        f'<ul class="positions">{pos_html}</ul>'
        f'<h1>{esc(name)}</h1>'
        f'<p class="alt" lang="{other(lang)}">{esc(alt_name)}</p>'
        f'</div></div>'
        + (f'<p class="bio">{esc(bio)}</p>' if bio else "")
        + f'<p class="links">{"".join(links)}</p>'
        + (f'<p class="interests"><span>{t["interests"]}:</span> {", ".join(interests)}</p>' if interests else "")
        + f'<p class="cv-note">{t["cv"]} {t["cv_updated"]}: {fmt_long_date(updated, lang)}'
        f' · <a href="{root}cv/cv-{other(lang)}.pdf">{T[other(lang)]["lang_name"]} CV</a></p>'
        + "</header>"
    )

    # --- sections -----------------------------------------------------------------
    body, nav = [], []

    def add(anchor, title, nav_label, html):
        body.append(section(anchor, title, html))
        nav.append((anchor, nav_label))

    # working-paper versions shown as links under the journal version
    wps = {it.get("rm:id"): it for it in sec.get("misc", [])}
    journal_ids = {it.get("rm:id") for it in sec.get("published_papers", [])}
    versions = {j: w for j, w in cfg.get("versions", {}).items() if j in journal_ids and w in wps}

    def item(maker, it):
        p, pics = maker(it, lang, me), imgs.get(it.get("rm:id"), [])
        wp = versions.get(it.get("rm:id"))
        if wp:
            p["links"] = p["links"] + [(t["version"].format("WP" if lab in ("PDF", "Link", "DOI") else lab), u)
                                       for lab, u in E.links(wps[wp])]
            pics = pics + imgs.get(wp, [])
        return paper_item(p, pics, lang, root)

    for kind, anchor, title_key, nav_key, maker in (
            ("published_papers", "publications", "pubs", "nav_pubs", E.paper),
            ("books_etc", "books", "books", "books", E.book),
            ("misc", "working-papers", "wps", "nav_wps", E.paper)):
        items = [it for it in sec.get(kind, []) if kind != "misc" or it.get("rm:id") not in versions.values()]
        if items:
            lis = "".join(item(maker, it) for it in items)
            add(anchor, t[title_key], t[nav_key], f'<ol class="papers">{lis}</ol>')

    talks = E.talk_groups(sec.get("presentations", []), lang, me, cfg.get("venues", {}))
    if talks:
        add("talks", t["talks"], t["nav_talks"],
            f'<ol class="papers talks">{"".join(talk_item(g, t) for g in talks)}</ol>')
    grants = [E.grant(it, lang, me) for it in sec.get("research_projects", [])]
    if grants:
        add("grants", t["grants"], t["nav_grants"],
            rows([(g["period"], g["title"], ", ".join(x for x in (g["funder"], g["scheme"], g["number"]) if x))
                  for g in grants]))
    add("background", t["about"], t["nav_about"], background(sec, prof, lang))

    nav_html = "".join(f'<a href="#{a}">{esc(label)}</a>' for a, label in nav)

    # --- head -----------------------------------------------------------------------
    pos_text = "; ".join(p["line"] for p in positions)
    desc = esc(f"{name} — {pos_text}" if pos_text else name)
    site_url = (site.get("url") or "").rstrip("/")
    canonical = f'{site_url}/{"" if paths["out"] == "index.html" else lang + "/"}' if site_url else ""
    person = {
        "@context": "https://schema.org", "@type": "Person",
        "name": nm["en"], "alternateName": [nm["ja"]],
        "jobTitle": [p["what"] for p in E.current_positions(sec, "en", prof)],
        "affiliation": [{"@type": "Organization", "name": pick(a.get("affiliation"), "en")}
                        for a in prof.get("affiliations", [])],
        "sameAs": [rm_url] + [u for _, u in ext],
    }
    if site_url:
        person["url"] = site_url + "/"
    note = esc(pick(cfg.get("image_note", {}), lang))

    html = f"""<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(name)}</title>
<meta name="description" content="{desc}">
<meta property="og:type" content="profile">
<meta property="og:title" content="{esc(name)}">
<meta property="og:description" content="{desc}">
{f'<link rel="canonical" href="{esc(canonical)}">' if canonical else ''}
{alternates(cfg)}
<meta name="color-scheme" content="only light">
<link rel="icon" href="{root}assets/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="{root}assets/style.css?v={cfg.get('_asset_v', '')}">
<script type="application/ld+json">{json.dumps(person, ensure_ascii=False)}</script>
</head>
<body>
<div class="page">
<p class="lang"><a href="{paths['other']}" hreflang="{other(lang)}" lang="{other(lang)}">{T[other(lang)]['lang_name']}</a></p>
{header}
<nav class="toc" aria-label="Sections">{nav_html}</nav>
<main>
{''.join(body)}
</main>
<footer>
  <p>{t['updated']}: {fmt_long_date(updated, lang)} · {t['synced']}</p>
  {f'<p>{note}</p>' if note else ''}
  <p>© {dt.date.today().year} {esc(nm['en'])}</p>
</footer>
</div>
<dialog class="lb" aria-label="{t['viewer']}">
  <figure><img alt=""><figcaption><span class="lb-cap"></span><span class="lb-count"></span></figcaption></figure>
  <button class="lb-btn lb-prev" type="button" aria-label="{t['prev']}">&#8249;</button>
  <button class="lb-btn lb-next" type="button" aria-label="{t['next']}">&#8250;</button>
  <button class="lb-btn lb-close" type="button" aria-label="{t['close']}">&times;</button>
</dialog>
<script src="{root}assets/site.js?v={cfg.get('_asset_v', '')}" defer></script>
</body>
</html>
"""
    return paths["out"], html
