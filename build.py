#!/usr/bin/env python3
"""Build the gallery from ../exports.

Run:  python3 build.py
Resizes every JPG in ../exports (minus exclude.txt) into photos/ and thumbs/,
strips metadata (incl. GPS), and writes photos.json. Already-built images are skipped.
"""
import json, os, sys
from pathlib import Path
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent
SRC = ROOT.parent / "exports"
FULL, THUMB = ROOT / "photos", ROOT / "thumbs"
FULL_PX, THUMB_PX = 2400, 900

def exif_info(im):
    ex = im.getexif()
    sub = ex.get_ifd(0x8769)
    def r(v):
        try: return float(v)
        except Exception: return None
    t = r(sub.get(0x829A)); f = r(sub.get(0x829D)); fl = r(sub.get(0x920A)); iso = sub.get(0x8827)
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
    srcs = sorted(p for p in SRC.iterdir() if p.suffix.lower() in (".jpg", ".jpeg") and p.name not in excl)
    keep, out = set(), []
    for p in srcs:
        name = p.stem.lower() + ".jpg"; keep.add(name)
        full, thumb = FULL / name, THUMB / name
        with Image.open(p) as im:
            info = exif_info(im)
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
