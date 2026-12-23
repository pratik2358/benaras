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
FOCAL_FIX = {"DSCF7710_1": 100}  # Nikon 100mm f/2.8 on adapter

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

def main():
    excl = {l.strip() for l in (ROOT / "exclude.txt").read_text().splitlines()
            if l.strip() and not l.startswith("#")}
    FULL.mkdir(exist_ok=True); THUMB.mkdir(exist_ok=True)
    # site_photos/ is the curated folder: everything in it is published.
    # exports/ is the original batch: only photos already on the site are kept from it,
    # so new exports don't go live until they are copied into site_photos/.
    published = {e["f"] for e in json.loads((ROOT / "photos.json").read_text())} if (ROOT / "photos.json").exists() else set()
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
    (ROOT / "photos.json").write_text(json.dumps(out, separators=(",", ":")))
    print(f"{len(out)} photos")

if __name__ == "__main__":
    main()
