# CLAUDE.md

## Third-party data: attribution required (CC BY 4.0)

The digit detector (`training/detect_train.py`, weights served by `server/backend/app/detect.py`)
is trained on public datasets licensed CC BY 4.0. CC BY requires credit to the creator, a link to
the licence, and a note of any changes. Rules for every session:

- Use only datasets whose licence is CC BY 4.0 or more permissive. Check the licence on the
  dataset page before use. If unclear, ask the user.
- Add every dataset that is used to the **Dataset attribution** list in `README.md` in the same
  change that starts using it: title, creator, URL, licence, and what was changed
  (for example "converted to YOLO format, resized, mixed with synthetic scenes").
- Weights trained on these datasets are derived works. Keep the attribution next to any
  documentation that mentions the weights or ships them.
- Never commit dataset images or weights without the attribution entry in place.
- Do not drop or shorten an attribution entry when editing the README.

Do not use Roboflow Universe datasets (user decision). Prefer sources such as Mendeley Data or
Hugging Face, after the licence check above.

Datasets in use or approved:

- YUVA EB (Mendeley Data, doi:10.17632/fnn44p4mj8.1), CC0 1.0, boxes are per digit. Downloaded to
  `data/detect/raw` (git-ignored), converted with `training/import_coco.py`, which maps the Labelbox
  URL file names to the numbered raw photos.
