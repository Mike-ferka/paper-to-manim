# Example: a short book on state estimation

`book.md` was written for testing. Two of its chapters are finished here.

- `chapter-2.mp4` and its transcript: the stitched result, narrated with Kokoro
- `ch02/`, `ch04/`: concepts, storyboard and scenes
- `glossary.json`: note that `gain` and `xhat` list both chapters and keep one color
- `shared.py`: the bell curve drawn by both chapters

To rebuild it, from the repository root:

```bash
python scripts/ingest.py init examples/state-estimation-book/book.md demo --kind book
python scripts/check_env.py --project demo
python scripts/ingest.py extract demo --units 2,4
for c in ch02 ch04; do cp -r examples/state-estimation-book/$c/* demo/units/$c-*/; done
cp examples/state-estimation-book/{glossary.json,shared.py} demo/
python -c "import sys; sys.path.insert(0, 'scripts'); from pathlib import Path; import glossary; glossary.write_theme(Path('demo'))"
python scripts/gates.py demo --unit 2,4
python scripts/render.py demo --units 2,4 --quality 720p
```
