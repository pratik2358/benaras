# Benaras

Photographs by Pratik Karmakar. Live via GitHub Pages.

- `/` — **Selected Work**: a curated sequence (`index.html`, generated).
- `/archive/` — **Full Archive**: every photograph in six chapters (`archive/index.html`).

Both pages use the same images: `photos/` (2400px), `mid/` (1600px) and `thumbs/` (900px). Browsers pick the smallest one that is sharp enough for the screen.

## Adding photos

1. Copy photos into `../site_photos/`.
2. `python3 build.py` — resizes into `photos/` + `thumbs/`, strips metadata (incl. GPS),
   rewrites `photos.json` (archive) and `index.html` (Selected Work).
3. Commit and push.

To hide a photo, add its filename to `exclude.txt` and rebuild.

## Editing

- `sections.json` — archive chapters, order, and full-width features.
- `selected.json` — Selected Work sequence and layout of each row, plus alt text.
- `selected.html` — Selected Work template. Edit this, not `index.html`.
