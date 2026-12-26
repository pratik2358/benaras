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
from html import escape

ROOT = Path(__file__).resolve().parent
SRCS = [ROOT.parent / "site_photos", ROOT.parent / "exports"]
FULL, MID, THUMB = ROOT / "photos", ROOT / "mid", ROOT / "thumbs"
FULL_PX, MID_PX, THUMB_PX = 2400, 1600, 900   # mid: what most laptop screens actually need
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

SIZES = {"full": "(max-width:760px) 92vw, 90vw", "wide": "(max-width:760px) 92vw, 90vw",
         "left": "(max-width:760px) 92vw, 62vw", "right": "(max-width:760px) 92vw, 62vw",
         "portrait": "(max-width:760px) 92vw, 50vw", "pair": "(max-width:760px) 92vw, 46vw",
         "asym": "(max-width:760px) 92vw, 58vw"}

def sizes_for(lay, items, i, hero):
    """The width each photo really shows at (matches selected.html), so browsers fetch the smallest file that's enough."""
    a = items[i]["w"] / items[i]["h"]; sa = sum(e["w"] / e["h"] for e in items)
    tall = all(e["h"] > e["w"] for e in items)
    if hero: w = f"calc((100vh - 250px) * {a:.3f})"
    elif lay in ("full", "wide"): w = f"min(90vw, calc(84vh * {a:.3f}))"
    elif lay in ("left", "right"): w = f"min({40 if tall else 64 * .9:.1f}vw, calc(84vh * {a:.3f}))"
    elif lay == "portrait": w = f"min(50vw, calc(84vh * {a:.3f}))"
    elif lay == "pair": w = f"calc(min(90vw, calc(84vh * {sa:.3f})) * {a / sa:.3f})"
    elif lay == "asym": w = "54vw" if i == 0 else f"min(24vw, calc(50vh * {a:.3f}))"
    else: w = "90vw"
    mobile = "92vw" if not (lay == "pair" and tall) else f"{92 * a / sa:.0f}vw"
    return f"(max-width:760px) {mobile}, {w}"

def build_self(alt):
    """site_photos/self.jpg -> about/self.jpg (1400px) + about/self_s.jpg (800px)."""
    src = next((p for p in (ROOT.parent / "site_photos").glob("*") if p.stem.lower() == "self"), None)
    if not src: return ""
    out = ROOT / "about"; out.mkdir(exist_ok=True)
    big, small = out / "self.jpg", out / "self_s.jpg"
    if not (big.exists() and big.stat().st_mtime >= src.stat().st_mtime):
        with Image.open(src) as im:
            im = ImageOps.exif_transpose(im).convert("RGB")
            for f, px in ((big, 1400), (small, 800)):
                c = im.copy(); c.thumbnail((px, px), Image.LANCZOS)
                c.save(f, "JPEG", quality=82, optimize=True, progressive=True)
    w, h = Image.open(big).size
    sw = Image.open(small).size[0]
    tone = "#%02x%02x%02x" % tuple(int(v * .55) for v in Image.open(small).resize((1, 1)).getpixel((0, 0)))
    return (f'<figure class="me" style="--a:{w/h:.4f};--c:{tone}">'
            f'<img src="about/self_s.jpg" srcset="about/self_s.jpg {sw}w, about/self.jpg {w}w" '
            f'sizes="(max-width:760px) 80vw, 420px" width="{w}" height="{h}" alt="{escape(alt)}" loading="lazy" decoding="async"></figure>')

def render_selected(grouped):
    """Write index.html (Selected Work) from selected.html + selected.json, reusing photos/ and thumbs/."""
    from html import escape
    cfg = json.loads((ROOT / "selected.json").read_text())
    arch, n = {}, 0
    for sec in grouped["sections"]:
        for e in sec["items"]:
            n += 1; arch[e["f"]] = dict(e, n=n, sec=sec["title"])
    rows, data, k = [], [], 0
    for row in cfg["rows"]:
        items = [arch.get(x.lower() + ".jpg") for x in row["photos"]]
        missing = [x for x, e in zip(row["photos"], items) if e is None]
        if missing: print("selected.json: not on the site, skipped:", ", ".join(missing))
        items = [e for e in items if e]
        if not items: continue
        lay = row["layout"]
        tall = all(e["h"] > e["w"] for e in items)
        cls = ["row", lay] + (["hero"] if not rows else []) + (["tall"] if tall and lay in ("left", "right", "pair") else []) + (["break"] if row.get("gap") == "break" else [])
        style = f' style="--sa:{sum(e["w"] / e["h"] for e in items):.4f}"' if lay == "pair" else ""
        html = [f'<div class="{" ".join(cls)}"{style}>']
        for ii, e in enumerate(items):
            stem = e["f"][:-4].upper()
            sz = sizes_for(lay, items, ii, not rows)
            alt = cfg.get("alt", {}).get(stem, f"Benaras, {e['sec']}")
            tw, th = Image.open(THUMB / e["f"]).size
            mw, mh = Image.open(MID / e["f"]).size
            srcset = f'thumbs/{e["f"]} {tw}w, mid/{e["f"]} {mw}w, photos/{e["f"]} {e["w"]}w'
            first = k == 0
            load = 'fetchpriority="high"' if first else ('' if k < 3 else 'loading="lazy"')
            with Image.open(THUMB / e["f"]) as t:          # photo's average tone, shown while it loads
                r_, g_, b_ = t.convert("RGB").resize((1, 1), Image.BOX).getpixel((0, 0))
            tone = f"#{int(r_ * .55):02x}{int(g_ * .55):02x}{int(b_ * .55):02x}"
            html.append(f'  <a class="ph" href="photos/{e["f"]}" data-i="{k}" style="--a:{e["w"] / e["h"]:.4f};--c:{tone}" aria-label="View larger: {escape(alt)}">'
                        f'<img src="thumbs/{e["f"]}" data-srcset="{srcset}" data-sizes="{sz}" '
                        f'width="{e["w"]}" height="{e["h"]}" alt="{escape(alt)}" {load} decoding="async"></a>')
            data.append({"f": e["f"], "x": e["x"], "n": e["n"], "sec": e["sec"], "alt": alt})
            if first:
                preload = f'<link rel="preload" as="image" href="thumbs/{e["f"]}" fetchpriority="high">'
            k += 1
        html.append("</div>")
        rows.append("\n".join(html))
    page = (ROOT / "selected.html").read_text()
    page = page.replace("<!--ESSAY-->", "\n".join(rows)).replace("<!--PRELOAD-->", preload)
    page = page.replace("<!--STATEMENT-->", "".join(f"<p>{escape(x)}</p>" for x in cfg.get("statement", [])))
    page = page.replace("<!--ABOUT-->", "".join(f"<p>{escape(x)}</p>" for x in cfg.get("about", [])))
    page = page.replace("<!--SELF-->", build_self(cfg.get("self_alt", "Pratik Karmakar")))
    c = cfg.get("contact", {})
    links = []
    if c.get("email"): links.append(f'<a class="label" href="mailto:{escape(c["email"])}">Email</a>')
    if c.get("instagram"):
        h = c["instagram"].lstrip("@")
        links.append(f'<a class="label" href="https://www.instagram.com/{escape(h)}/" rel="me noopener">Instagram &nbsp;@{escape(h)}</a>')
    page = page.replace("<!--CONTACT-->", f'  <p class="contact">{"".join(links)}</p>' if links else "")
    page = page.replace("<!--DATA-->", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))
    (ROOT / "index.html").write_text(page)
    print(f"Selected Work: {k} photographs")

def main():
    excl = {l.strip() for l in (ROOT / "exclude.txt").read_text().splitlines()
            if l.strip() and not l.startswith("#")}
    FULL.mkdir(exist_ok=True); MID.mkdir(exist_ok=True); THUMB.mkdir(exist_ok=True)
    # site_photos/ is the curated folder: everything in it is published.
    # exports/ is the original batch: only photos already on the site are kept from it,
    # so new exports don't go live until they are copied into site_photos/.
    published = published_names()
    picked = {}
    for d in SRCS:
        if not d.is_dir(): continue
        for p in d.iterdir():
            if p.suffix.lower() not in (".jpg", ".jpeg") or p.name in excl: continue
            if p.stem.lower() == "self": continue  # portrait for the About block, not the archive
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
            mid = MID / name
            if not (mid.exists() and mid.stat().st_mtime >= p.stat().st_mtime):
                m = ImageOps.exif_transpose(im).convert("RGB"); m.thumbnail((MID_PX, MID_PX), Image.LANCZOS)
                m.save(mid, "JPEG", quality=82, optimize=True, progressive=True)
            w, h = Image.open(full).size
        out.append({"f": name, "w": w, "h": h, "x": info})
    for d in (FULL, MID, THUMB):  # drop images whose source was removed or excluded
        for q in d.glob("*.jpg"):
            if q.name not in keep: q.unlink(); print("removed", q.name)
    grouped = group(out)
    (ROOT / "photos.json").write_text(json.dumps(grouped, separators=(",", ":")))
    print(f"{len(out)} photos")
    render_selected(grouped)

if __name__ == "__main__":
    main()
