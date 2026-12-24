#!/usr/bin/env python3
"""Build the gallery.

Run:  python3 build.py
Publishes every JPG in ../site_photos, plus the original batch from ../exports that is
already on the site (minus exclude.txt). Resizes into photos/ and thumbs/,
strips metadata (incl. GPS), and writes photos.json. Already-built images are skipped.
"""
import json, os, sys
from pathlib import Path
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent
SRCS = [ROOT.parent / "site_photos", ROOT.parent / "exports"]
FULL, THUMB = ROOT / "photos", ROOT / "thumbs"
FULL_PX, THUMB_PX = 2400, 900
# Manual lenses the camera can't read: filename stem -> real focal length (mm)
FOCAL_FIX = {s: 100 for s in ("DSCF7710_1", "DSCF8143_1", "DSCF8149_1", "DSCF8162_1", "DSCF8191_1")}  # Nikon 100mm f/2.8 on adapter

def exif_info(im, focal=None):
    ex = im.getexif()
    sub = ex.get_ifd(0x8769)
    def r(v):
        try: return float(v)
        except Exception: return None
    t = r(sub.get(0x829A)); f = r(sub.get(0x829D)); fl = r(sub.get(0x920A)); iso = sub.get(0x8827)
    fl = focal or fl
    parts = []
    if fl: parts.append(f"{fl:g}mm")
    if f: parts.append(f"f/{f:g}")
    if t: parts.append(f"1/{round(1/t)}s" if t < 1 else f"{t:g}s")
    if iso: parts.append(f"ISO {iso}")
    return " · ".join(parts)

def published_names():
    f = ROOT / "photos.json"
    if not f.exists(): return set()
    d = json.loads(f.read_text())
    if isinstance(d, list): return {e["f"] for e in d}
    return {e["f"] for sec in d["sections"] for e in sec["items"]}

def group(photos):
    """Arrange photos into the sections defined in sections.json."""
    cfg = json.loads((ROOT / "sections.json").read_text())["sections"]
    by = {p["f"]: p for p in photos}
    used, secs = set(), []
    for sec in cfg:
        feats = {x.lower() + ".jpg" for x in sec.get("features", [])}
        items = []
        for x in sec["photos"]:
            n = x.lower() + ".jpg"
            if n in by and n not in used:
                used.add(n); items.append(dict(by[n], feature=n in feats) if n in feats else by[n])
        secs.append({"title": sec["title"], "note": sec.get("note", ""), "items": items})
    rest = [p for p in photos if p["f"] not in used]
    if rest:
        print("not in sections.json, added to last section:", ", ".join(p["f"] for p in rest))
        secs[-1]["items"] += rest
    return {"sections": [s for s in secs if s["items"]]}

def main():
    excl = {l.strip() for l in (ROOT / "exclude.txt").read_text().splitlines()
            if l.strip() and not l.startswith("#")}
    FULL.mkdir(exist_ok=True); THUMB.mkdir(exist_ok=True)
    # site_photos/ is the curated folder: everything in it is published.
    # exports/ is the original batch: only photos already on the site are kept from it,
    # so new exports don't go live until they are copied into site_photos/.
    published = published_names()
    picked = {}
    for d in SRCS:
        if not d.is_dir(): continue
        for p in d.iterdir():
            if p.suffix.lower() not in (".jpg", ".jpeg") or p.name in excl: continue
            if d.name == "exports" and p.stem.lower() + ".jpg" not in published: continue
            picked.setdefault(p.stem.lower(), p)
    srcs = sorted(picked.values(), key=lambda p: p.name.lower())
    keep, out = set(), []
    for p in srcs:
        name = p.stem.lower() + ".jpg"; keep.add(name)
        full, thumb = FULL / name, THUMB / name
        with Image.open(p) as im:
            info = exif_info(im, FOCAL_FIX.get(p.stem))
            if not (full.exists() and thumb.exists() and full.stat().st_mtime >= p.stat().st_mtime):
                im = ImageOps.exif_transpose(im).convert("RGB")
                big = im.copy(); big.thumbnail((FULL_PX, FULL_PX), Image.LANCZOS)
                big.save(full, "JPEG", quality=84, optimize=True, progressive=True)
                sm = im.copy(); sm.thumbnail((THUMB_PX, THUMB_PX), Image.LANCZOS)
                sm.save(thumb, "JPEG", quality=78, optimize=True, progressive=True)
                print("built", name)
            w, h = Image.open(full).size
        out.append({"f": name, "w": w, "h": h, "x": info})
    for d in (FULL, THUMB):  # drop images whose source was removed or excluded
        for q in d.glob("*.jpg"):
            if q.name not in keep: q.unlink(); print("removed", q.name)
    (ROOT / "photos.json").write_text(json.dumps(group(out), separators=(",", ":")))
    print(f"{len(out)} photos")

if __name__ == "__main__":
    main()
