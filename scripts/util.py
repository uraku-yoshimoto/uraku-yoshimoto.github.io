"""Shared helpers: language picking, date formatting, escaping, UI strings."""
from __future__ import annotations

import datetime as dt
import hashlib
import html
import re

JST = dt.timezone(dt.timedelta(hours=9))
LANGS = ("en", "ja")
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
MONTHS_LONG = ["January", "February", "March", "April", "May", "June", "July",
               "August", "September", "October", "November", "December"]


def esc(s) -> str:
    return html.escape("" if s is None else str(s), quote=True)


def other(lang: str) -> str:
    return "ja" if lang == "en" else "en"


def pick(field, lang: str):
    """Return field[lang] from a researchmap {ja, en} object, falling back to the other language."""
    if field is None:
        return ""
    if isinstance(field, (str, list)):
        return field
    if isinstance(field, dict):
        for k in (lang, other(lang)):
            v = field.get(k)
            if v:
                return v
        for v in field.values():
            if v:
                return v
    return ""


def _parts(s: str):
    m = re.match(r"^(\d{4})(?:-(\d{1,2}))?(?:-(\d{1,2}))?", s or "")
    if not m:
        return None
    y, mo, d = m.groups()
    return int(y), int(mo) if mo else None, int(d) if d else None


def is_present(s: str) -> bool:
    return bool(s) and s.startswith("9999")


def fmt_date(s: str, lang: str, day: bool = False) -> str:
    if not s:
        return ""
    if is_present(s):
        return "Present" if lang == "en" else "現在"
    p = _parts(s)
    if not p:
        return s
    y, m, d = p
    if lang == "en":
        if m and d and day:
            return f"{MONTHS[m - 1]} {d}, {y}"
        return f"{MONTHS[m - 1]} {y}" if m else str(y)
    out = f"{y}年"
    if m:
        out += f"{m}月"
        if d and day:
            out += f"{d}日"
    return out


def fmt_range(a: str, b: str, lang: str) -> str:
    left, right = fmt_date(a, lang), fmt_date(b, lang)
    if left and right and left != right:
        return f"{left} – {right}"
    return left or right


def fmt_long_date(d: dt.date, lang: str) -> str:
    if lang == "en":
        return f"{MONTHS_LONG[d.month - 1]} {d.day}, {d.year}"
    return f"{d.year}年{d.month}月{d.day}日"


def year_of(s: str) -> str:
    p = _parts(s or "")
    return str(p[0]) if p else ""


def stable_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def name_key(s: str) -> str:
    return re.sub(r"[\s,.　・]", "", s or "").lower()


# ----------------------------------------------------------------------------
# UI strings
# ----------------------------------------------------------------------------
T = {
    "en": {
        "lang_name": "English",
        "nav_pubs": "Publications",
        "nav_wps": "Working Papers",
        "nav_talks": "Talks",
        "nav_grants": "Grants",
        "nav_about": "Background",
        "pubs": "Refereed Publications",
        "books": "Books",
        "wps": "Working Papers & Other Writings",
        "talks": "Presentations",
        "grants": "Research Grants",
        "about": "Background",
        "experience": "Employment",
        "education": "Education",
        "degrees": "Degrees",
        "awards": "Awards",
        "teaching": "Teaching",
        "service": "Professional Service",
        "memberships": "Memberships",
        "fields": "Research Fields",
        "interests": "Research Interests",
        "cv": "CV",
        "version": "{} version",
        "cv_pdf": "Download CV (PDF)",
        "cv_updated": "updated",
        "updated": "Last updated",
        "synced": "Sources: researchmap and author updates.",
        "refereed": "Refereed",
        "open_access": "Open access",
        "invited": "Invited",
        "viewer": "Image viewer",
        "close": "Close",
        "prev": "Previous",
        "next": "Next",
        "pi": "Principal investigator",
        "contact": "Contact",
        "vol": "Vol.",
        "no": "No.",
        "pp": "pp.",
        "skip": "Skip to content",
        "web": "Website",
    },
    "ja": {
        "lang_name": "日本語",
        "nav_pubs": "論文",
        "nav_wps": "ワーキングペーパー",
        "nav_talks": "発表",
        "nav_grants": "研究費",
        "nav_about": "経歴",
        "pubs": "査読付き論文",
        "books": "書籍",
        "wps": "ワーキングペーパー・その他",
        "talks": "学会・研究会発表",
        "grants": "競争的研究資金",
        "about": "経歴",
        "experience": "職歴",
        "education": "学歴",
        "degrees": "学位",
        "awards": "受賞",
        "teaching": "担当授業",
        "service": "学術貢献",
        "memberships": "所属学会",
        "fields": "研究分野",
        "interests": "研究キーワード",
        "cv": "CV",
        "version": "{}版",
        "cv_pdf": "CV をダウンロード (PDF)",
        "cv_updated": "更新",
        "updated": "最終更新",
        "synced": "業績データ: researchmap および本人の追記",
        "refereed": "査読あり",
        "open_access": "オープンアクセス",
        "invited": "招待",
        "viewer": "画像ビューア",
        "close": "閉じる",
        "prev": "前へ",
        "next": "次へ",
        "pi": "研究代表者",
        "contact": "連絡先",
        "vol": "",
        "no": "",
        "pp": "",
        "skip": "本文へスキップ",
        "web": "ウェブサイト",
    },
}
