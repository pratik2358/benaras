# Benaras

Photo gallery. Live via GitHub Pages.

## Adding photos

1. Copy the photos you want on the site into `../site_photos/`. (New files in `../exports/` are not published on their own.)
2. `python3 build.py` — resizes into `photos/` + `thumbs/`, strips metadata (incl. GPS), rewrites `photos.json`.
3. Commit and push.

To hide a photo, add its filename to `exclude.txt` and rebuild.

## Sections

`sections.json` sets the sections, their order, and which photos sit in each. Photos listed under
`features` are shown full width. New photos not listed there go to the end of the last section.
