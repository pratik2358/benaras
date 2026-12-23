# Benaras

Photo gallery. Live via GitHub Pages.

## Adding photos

1. Drop new exports into `../exports/`.
2. `python3 build.py` — resizes into `photos/` + `thumbs/`, strips metadata (incl. GPS), rewrites `photos.json`.
3. Commit and push.

To hide a photo, add its filename to `exclude.txt` and rebuild.
