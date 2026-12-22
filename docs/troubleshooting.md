# Troubleshooting

Start with `python scripts/check_env.py`. It tests each dependency and prints install commands. Then run `python scripts/selftest.py` to see whether the pipeline works on your machine.

| Problem | What to do |
|---|---|
| `NOT READY: LaTeX` | Install the LaTeX packages for your system, then open a new terminal so `latex` and `dvisvgm` are on your `PATH` |
| `LaTeX file something.sty is missing` | `tlmgr install something`, or on Ubuntu install `texlive-latex-extra` and `texlive-science` |
| Manim fails to install | Cairo and Pango headers are missing. Install the system packages first |
| `No voice chosen yet` | `python scripts/check_env.py --project myproject` |
| The voice sounds robotic | It fell back to espeak. Run `check_env.py --get-voice`, set `tts.provider` to `kokoro` in `explainer.json`, delete `tts.resolved`, then run the gates again |
| The voice download fails | The script prints the two file addresses and the folder to put them in |
| gTTS errors | It needs internet access and can be rate limited. Use Kokoro |
| `this PDF is scanned and OCR failed` | Install Tesseract and set `TESSDATA_PREFIX` to its `tessdata` folder |
| Wrong type detected | Run `ingest.py init` again into a new folder with `--kind paper` or `--kind book` |
| Wrong title | Add `--title "The right title"` to `ingest.py init` |
| No chapters found | The PDF has no outline or clear headings. Try the EPUB, or `--kind paper` |
| An equation image is cut off | `python scripts/ingest.py page myproject 12` renders the whole page |
| A scene used up its retries | Read `build/UNIT/SCENE/FAILED.md`, fix the cause, then run `gates.py` with `--reset` |
| `has not passed the gates` | You edited the scene. Run `gates.py` again, or `render.py --force` to keep your version as it is |
| Rendering is very slow | Use `--quality 720p`, and look for `always_redraw` around heavy objects |
| My shell stops long renders | Add `--scene s01_name` to render one at a time. Finished scenes are skipped next time |

Logs are in `build/UNIT/SCENE/`: `layout.log`, `render.log` and `final.log`.

When you report a bug, include the output of `check_env.py`, the last lines of the relevant log, and the kind of document you used. Please don't attach copyrighted files.
