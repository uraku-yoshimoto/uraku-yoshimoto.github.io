"""Render the CV as print-ready HTML (A4); pdf.py turns it into a PDF."""
from __future__ import annotations

import datetime as dt
import re

import entries as E
from render_site import names
from util import T, esc, fmt_long_date, other, pick

CV_FONTS = ("https://fonts.googleapis.com/css2?family=EB+Garamond:ital,wght@0,400;0,500;0,600;1,400"
            "&family=Noto+Serif+JP:wght@400;500;600&display=swap")

SERIF = '"EB Garamond", "Noto Serif JP", "Noto Serif CJK JP", "Yu Mincho", "Hiragino Mincho ProN", serif'

CSS = """
@page {
  size: A4;
  margin: 18mm 18mm 20mm;
  @bottom-center { content: counter(page) " / " counter(pages); font-family: __FONTS__; font-size: 8.5pt; color: #777; }
  @top-right { content: __RUNNING__; font-family: __FONTS__; font-size: 8.5pt; color: #777; }
}
@page :first { @top-right { content: none; } }
:root {
  --serif: __FONTS__;
  --accent: #7d2c20;
}
* { box-sizing: border-box; }
html { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { margin: 0; font: 10.5pt/1.42 var(--serif); color: #1b1b1b; }
@media screen { body { max-width: 210mm; margin: 24px auto; padding: 18mm; background: #fff; box-shadow: 0 2px 24px rgba(0,0,0,.12); } html { background: #ece9e3; } }
a { color: inherit; text-decoration: none; }
header { display: flex; justify-content: space-between; align-items: flex-end; gap: 12mm;
         padding-bottom: 4mm; border-bottom: 1.2pt solid #1b1b1b; }
h1 { margin: 0; font-size: 24pt; font-weight: 500; letter-spacing: .01em; line-height: 1.05; }
.alt { margin: 1.5mm 0 0; font-size: 11pt; color: #555; letter-spacing: .12em; }
.contact { text-align: right; font-size: 9.2pt; line-height: 1.5; color: #333; }
.positions { margin: 3.5mm 0 0; font-size: 10pt; }
.positions div { margin: .4mm 0; }
.updated { margin: 2.5mm 0 0; text-align: right; font-size: 8.8pt; color: #666; font-style: italic; }
section { margin-top: 6.5mm; }
h2 { margin: 0 0 2.4mm; font-size: 10pt; font-weight: 600; letter-spacing: .16em; text-transform: uppercase;
     color: var(--accent); border-bottom: .5pt solid #bbb; padding-bottom: 1mm; break-after: avoid; }
.row { display: grid; grid-template-columns: 31mm 1fr; gap: 4mm; margin: 0 0 1.9mm; break-inside: avoid; }
html[lang="ja"] .row { grid-template-columns: 37mm 1fr; }
.when { color: #555; font-size: 9.4pt; padding-top: .4mm; font-variant-numeric: tabular-nums; white-space: nowrap; }
html[lang="ja"] .when { font-size: 8.8pt; }
.what i { font-style: italic; }
.what b { font-weight: 600; }
.sub { color: #555; font-size: 9.6pt; }
.tag { font-size: 8pt; letter-spacing: .08em; text-transform: uppercase; color: var(--accent); margin-left: 1.5mm; }
.plain { margin: 0; }
"""


def _quote(title: str, end: str = "") -> str:
    """「和文タイトル」 or “English Title.” (punctuation inside the quotes, as in English style)."""
    title = (title or "").strip()
    if not title:
        return ""
    if re.search(r"[぀-ヿ一-鿿]", title):
        return f"「{title}」"
    if end and title[-1] not in ".?!":
        title += end
    return f"“{title}”"


def _row(when: str, what: str) -> str:
    return f'<div class="row"><div class="when">{esc(when)}</div><div class="what">{what}</div></div>'


def _section(title: str, rows: list[str]) -> str:
    if not rows:
        return ""
    return f'<section><h2>{esc(title)}</h2>{"".join(rows)}</section>'


def render(lang: str, data: dict, cfg: dict, updated: dt.date) -> str:
    t = T[lang]
    site = cfg["site"]
    prof, sec = data["profile"], data["sections"]
    me = E.me_keys(prof)
    nm = names(prof)
    name, alt = (nm["en"], nm["ja"]) if lang == "en" else (nm["ja"], nm["en"])
    rm_url = f"https://researchmap.jp/{site['researchmap']}"

    contact = []
    if site.get("url"):
        u = site["url"].rstrip("/")
        contact.append(f'<a href="{esc(u)}/">{esc(u.split("://", 1)[-1])}</a>')
    contact.append(f'<a href="{rm_url}">{esc(rm_url.split("://", 1)[-1])}</a>')
    if site.get("email") and prof.get("contact_point"):
        contact.append(esc(prof["contact_point"]))

    positions = "".join(f'<div>{p["line"]}</div>' for p in E.current_positions(sec, lang, prof))

    def paper_line(p: dict) -> str:
        line = (p["authors"] + ". " if p["authors"] else "") + esc(_quote(p["title_plain"], end="."))
        if p["venue"]:
            line += " " + p["venue"] + "."
        doi = next((u for lab, u in p["links"] if lab == "DOI"), "")
        if doi:
            line += f' <span class="sub">{esc(doi.replace("https://doi.org/", "doi:"))}</span>'
        return line

    pubs = [_row(p["year"], paper_line(p)) for p in (E.paper(it, lang, me) for it in sec.get("published_papers", []))]
    books = [_row(p["year"], paper_line(p)) for p in (E.book(it, lang, me) for it in sec.get("books_etc", []))]
    wps = [_row(p["year"], paper_line(p)) for p in (E.paper(it, lang, me) for it in sec.get("misc", []))]

    talks = []
    for it in sec.get("presentations", []):
        r = E.talk(it, lang, me)
        inv = f'<span class="tag">{t["invited"]}</span>' if r["invited"] else ""
        title = esc(_quote(pick(it.get("presentation_title"), lang), end=","))
        talks.append(_row(r["month"], f'{title} <i>{r["event"]}</i>{inv}'))

    grants = []
    for it in sec.get("research_projects", []):
        g = E.grant(it, lang, me)
        sub = ", ".join(x for x in (g["funder"], g["scheme"], g["number"]) if x)
        grants.append(_row(g["period"], f'{g["title"]}<div class="sub">{sub}</div>'))

    def rows(items, fn):
        out = []
        for it in items:
            r = fn(it)
            what = r.get("line") or ", ".join(x for x in (r["what"], r.get("where", "")) if x)
            out.append(_row(r["period"], what))
        return out

    research = []
    interests = E.interests(sec, lang)
    flds = E.fields(sec, lang)
    if interests:
        research.append(f'<p class="plain"><b>{t["interests"]}:</b> {", ".join(interests)}</p>')
    if flds:
        research.append(f'<p class="plain"><b>{t["fields"]}:</b> {", ".join(flds)}</p>')

    body = "".join([
        _section(t["experience"], rows(sec.get("research_experience", []), lambda it: E.position(it, lang))),
        _section(t["education"], rows(sec.get("education", []), lambda it: E.schooling(it, lang))),
        _section(t["degrees"], rows(prof.get("degrees", []), lambda it: E.degree(it, lang))),
        f'<section><h2>{t["fields"] if lang == "ja" else "Research"}</h2>{"".join(research)}</section>' if research else "",
        _section(t["pubs"], pubs),
        _section(t["books"], books),
        _section(t["wps"], wps),
        _section(t["talks"], talks),
        _section(t["grants"], grants),
        _section(t["awards"], rows(sec.get("awards", []), lambda it: E.simple(it, lang, "awards"))),
        _section(t["teaching"], rows(sec.get("teaching_experience", []),
                                     lambda it: E.simple(it, lang, "teaching_experience"))),
        _section(t["service"], rows(sec.get("academic_contribution", []),
                                    lambda it: E.simple(it, lang, "academic_contribution"))),
        _section(t["memberships"], rows(sec.get("association_memberships", []),
                                        lambda it: E.simple(it, lang, "association_memberships"))),
    ])

    running = '"' + name.replace("\\", "").replace('"', "") + ' — CV"'
    css = CSS.replace("__FONTS__", SERIF).replace("__RUNNING__", running)
    return f"""<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<title>{esc(name)} — CV</title>
<link rel="stylesheet" href="{CV_FONTS}">
<style>{css}</style>
</head>
<body>
<header>
  <div>
    <h1>{esc(name)}</h1>
    <p class="alt" lang="{other(lang)}">{esc(alt)}</p>
  </div>
  <div class="contact">{"<br>".join(contact)}</div>
</header>
<div class="positions">{positions}</div>
<p class="updated">{t['updated']}: {fmt_long_date(updated, lang)}</p>
{body}
</body>
</html>
"""
