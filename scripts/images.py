"""Collect the images attached to each paper and write web-sized copies into the site.

    images/<researchmap ID>/*.png   any number of images per paper (shown in file-name order)
    images/<researchmap ID>.png     a single image is fine too
    images.toml                     optional captions
"""
from __future__ import annotations

import tomllib
from pathlib import Path

EXTS = (".png", ".jpg", ".jpeg", ".webp", ".avif", ".gif")
THUMB_H, LARGE = 360, 2400  # thumbnail height (shown at ~120px, sharp on hi-dpi) / long side of the full view

try:
    from PIL import Image, ImageOps
except ImportError:  # Pillow is optional: without it the original files are copied as they are.
    Image = None


def _caption(v) -> dict:
    if isinstance(v, dict):
        return {k: str(x) for k, x in v.items() if x}
    return {"en": str(v), "ja": str(v)} if v else {}


def discover(root: Path) -> dict[str, list[dict]]:
    """{researchmap id: [{src: Path, caption: {en, ja}}]}"""
    folder = root / "images"
    found: dict[str, list[dict]] = {}
    if folder.is_dir():
        for entry in sorted(folder.iterdir()):
            if entry.is_dir():
                files = sorted(f for f in entry.iterdir() if f.suffix.lower() in EXTS)
                if files:
                    found[entry.name] = [{"src": f, "caption": {}} for f in files]
            elif entry.suffix.lower() in EXTS:
                found.setdefault(entry.stem, []).insert(0, {"src": entry, "caption": {}})

    conf = root / "images.toml"
    if conf.exists():
        table = tomllib.loads(conf.read_text(encoding="utf-8"))
        for rid, captions in table.items():
            if not isinstance(captions, dict):
                continue
            for img in found.get(str(rid), []):
                if img["src"].name in captions:
                    img["caption"] = _caption(captions[img["src"].name])
            unknown = set(captions) - {img["src"].name for img in found.get(str(rid), [])}
            for name in sorted(unknown):
                print(f"  ! images.toml: images/{rid}/{name} not found")
    return found


def publish(found: dict[str, list[dict]], out: Path) -> dict[str, list[dict]]:
    """Write images to out/img/<id>/ and return {id: [{thumb, large, w, h, tw, th, caption}]}."""
    done: dict[str, list[dict]] = {}
    for rid, imgs in found.items():
        dest = out / "img" / rid
        dest.mkdir(parents=True, exist_ok=True)
        done[rid] = []
        for i, img in enumerate(imgs, 1):
            rec = _convert(img["src"], dest, f"{i:02d}", f"img/{rid}")
            rec["caption"] = img["caption"]
            done[rid].append(rec)
    return done


def _looks_like_chart(im) -> bool:
    """Charts and diagrams have few colours: keep them lossless so lines and text stay crisp."""
    small = im.convert("RGB")
    small.thumbnail((256, 256))
    return small.getcolors(maxcolors=4096) is not None  # None means "more colours than that"


def _convert(src: Path, dest: Path, stem: str, url_dir: str) -> dict:
    if Image is None:
        import shutil
        name = f"{stem}{src.suffix.lower()}"
        shutil.copy2(src, dest / name)
        url = f"{url_dir}/{name}"
        return {"thumb": url, "large": url, "w": 0, "h": 0, "tw": 0, "th": 0}
    with Image.open(src) as im:
        im = ImageOps.exif_transpose(im)
        if im.mode not in ("RGB", "RGBA"):
            im = im.convert("RGBA" if "transparency" in im.info or im.mode in ("LA", "P") else "RGB")
        lossless = _looks_like_chart(im)
        opts = {"lossless": True, "quality": 90, "method": 6} if lossless else {"quality": 86, "method": 6}

        large = im.copy()
        large.thumbnail((LARGE, LARGE), Image.LANCZOS)
        large.save(dest / f"{stem}.webp", "WEBP", **opts)

        thumb = im.copy()
        thumb.thumbnail((THUMB_H * 3, THUMB_H), Image.LANCZOS)
        thumb.save(dest / f"{stem}-t.webp", "WEBP", **opts)
        return {"thumb": f"{url_dir}/{stem}-t.webp", "large": f"{url_dir}/{stem}.webp",
                "w": large.width, "h": large.height, "tw": thumb.width, "th": thumb.height}
