# paper-to-manim

**Give an AI agent a research paper or a book. Get back a narrated, 3Blue1Brown-style explainer video, plus the Manim source to edit it.**

![A straight-line tracker sails past a turning aircraft, then a Kalman filter follows it](docs/media/tracker.gif)

`paper-to-manim` is an [agent skill](https://docs.claude.com/en/docs/agents-and-tools/agent-skills/overview): a set of instructions (`SKILL.md`) and Python scripts. The agent reads the document, picks the ideas worth animating, writes the script and writes the [Manim Community](https://www.manim.community/) scenes. The scripts do the exact work: parsing, color bookkeeping, checking and rendering.

| Uncertainty as a cloud | Every future the pilot might choose |
|---|---|
| ![Kalman filter covariance leaning, growing and being squeezed](docs/media/cloud.gif) | ![A fan of possible future paths](docs/media/fan.gif) |

*Clips from a 7-minute video the skill made from a scanned 1970 paper. They are sped up and silent here. To hear the narration, play [`chapter-2.mp4`](examples/state-estimation-book/chapter-2.mp4).*

## What it does

- **Reads PDF, EPUB, Markdown and plain text**, including two-column papers and scanned PDFs (through OCR).
- **Tells papers from books.** Papers split by section. Books split by chapter, and you choose which chapters to make.
- **Keeps notation consistent.** A glossary gives each symbol one color for the whole book, so `K` in Chapter 4 looks like `K` in Chapter 2.
- **Narrates with a natural voice**, free and offline ([Kokoro](https://github.com/thewh1teagle/kokoro-onnx)). gTTS, Piper, system voices, OpenAI, Azure and ElevenLabs are also supported.
- **Checks every scene through four gates** before the final render, and hands the exact error back to the agent for up to five retries.
- **Exports everything:** one MP4 per scene, one stitched MP4, subtitles, a transcript, and standalone Python source.

## Quick start

### 1. Install the skill

For Claude Code, clone it into your skills folder:

```bash
git clone https://github.com/Mike-ferka/paper-to-manim ~/.claude/skills/paper-to-manim
```

For one project only, clone into that project's `.claude/skills/` instead. Other agents that can read files and run Python can use it too: point them at `SKILL.md`.

### 2. Install the system packages

| System | Command |
|---|---|
| Ubuntu / Debian | `sudo apt-get install -y ffmpeg espeak-ng pkg-config libcairo2-dev libpango1.0-dev texlive-latex-extra texlive-fonts-extra texlive-science dvisvgm cm-super` |
| macOS | `brew install ffmpeg pkg-config cairo pango && brew install --cask mactex-no-gui` |
| Windows | `choco install ffmpeg miktex` |

Scanned PDFs also need [Tesseract](https://tesseract-ocr.github.io/tessdoc/Installation.html).

### 3. Install the Python packages and the voice

Needs Python 3.11 or newer.

```bash
cd ~/.claude/skills/paper-to-manim
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python scripts/check_env.py --get-voice              # downloads about 350 MB, once
python scripts/selftest.py                           # optional: proves the gates work here
```

`check_env.py` tests each dependency by using it, and prints the install command for anything missing.

### 4. Ask for a video

> Make an explainer video from `singer.pdf`. Use the Python environment in the skill's `.venv` folder.

> Turn chapters 2 to 4 of `textbook.epub` into videos.

> In the tracking video, make the second scene slower and use a British voice.

## How it works

```mermaid
flowchart LR
    A[PDF, EPUB, MD, TXT] --> B[1 Extract]
    B --> C[2 Pick concepts]
    C --> D[3 Storyboard]
    D --> E[4 Write scenes]
    E --> F{5 Four gates}
    F -- exact error, up to 5 retries --> E
    F -- pass --> G[Render and stitch]
    H[(Glossary)] <--> C
    H --> E
```

| Stage | Who | What happens |
|---|---|---|
| 1. Extract | script | Splits the document, orders columns, and crops each display equation as an image |
| 2. Pick concepts | agent | Keeps the 2 to 4 ideas per section where motion helps |
| 3. Storyboard | agent, then linter | One spoken sentence per on-screen action, 60 to 150 seconds per scene |
| 4. Write scenes | agent | Manim classes built on `VoiceoverScene` |
| 5. Validate and render | script | Runs the gates, renders, stitches and exports |

### The four gates

| Gate | Catches |
|---|---|
| 1. Syntax | Python errors, outdated Manim names, imports a scene should not have |
| 2. Layout | Text off screen or overlapping, measured after every animation in a fast dry run |
| 3. Narration | LaTeX or citations read aloud, speech with no action, action with no speech, wrong length |
| 4. Test render | Missing LaTeX packages, runtime errors, missing audio |

The design choices behind these are in [docs/how-it-works.md](docs/how-it-works.md).

## Output

```text
output/
├── my-paper.mp4                 the stitched video
├── my-paper_transcript.txt
├── s02-.../s01_scene.mp4        one MP4 and one .srt per scene
└── source/                      standalone Manim project
    ├── s02_s01_scene.py
    ├── video_kit.py, theme.py, shared.py, explainer.json
    └── README.txt               the render command for each scene
```

For a book, each chapter gets its own folder with the same contents.

## Using the scripts by hand

The agent normally runs these for you.

```bash
S=~/.claude/skills/paper-to-manim/scripts
python $S/ingest.py init paper.pdf myproject           # detect type, list sections or chapters
python $S/check_env.py --project myproject             # choose one voice for the project
python $S/ingest.py extract myproject --units 2-4      # or 5, or 1-3,7, or all
python $S/plan.py lint myproject --unit 2              # check the storyboard
python $S/plan.py scaffold myproject --unit 2          # create scene skeletons
python $S/gates.py myproject --unit 2                  # run the four gates
python $S/render.py myproject --units 2-4              # export
```

Between `extract` and `lint`, someone has to write the glossary, `concepts.json` and `storyboard.json`. [references/storyboard.md](references/storyboard.md) has the formats.

## Settings

Each project has an `explainer.json`:

| Setting | Default | Notes |
|---|---|---|
| `tts.provider` | `auto` | Kokoro, then gTTS, then a system voice. See [references/voices.md](references/voices.md) |
| `tts.voice` | `af_heart` for Kokoro | Also `af_bella`, `am_michael`, `am_fenrir`, `bf_emma`, `bm_george` |
| `tts.speed` | `1.0` | |
| `video.quality`, `video.fps` | `1080p`, `30` | 480p to 2160p |
| `timing.min_seconds`, `max_seconds` | `60`, `150` | Per scene |

**Privacy:** Kokoro, Piper and system voices run on your computer. gTTS sends the narration text to Google, and the paid voices send it to their provider. Your agent also reads the document, under its own terms.

## Examples

- [`examples/state-estimation-book`](examples/state-estimation-book): a small book written for testing, with storyboards, scenes, glossary and a finished chapter. Chapter 4 reuses the colors and drawings of Chapter 2.
- [`examples/singer-1970`](examples/singer-1970): scene source and transcript for a real paper on tracking maneuvering targets.

## Autopilot: run it with an open model

[`autopilot/`](autopilot) runs the same workflow with no interactive agent, using any model behind an OpenAI-compatible API. It includes a benchmark that compares models on the same paper. It is experimental.

## Limits

- **Review the math.** The gates check layout, timing and errors. They cannot tell whether an explanation is right or good.
- **PDF equations are transcribed by the agent** from images. Inline math in PDFs is only approximate.
- **Scans are harder.** OCR loses formulas and can mix up columns, so the agent must read the page images.
- **Layout is measured between animations**, so an overlap in the middle of a movement can slip through.
- **Rendering takes time:** expect a minute or more per scene at 1080p, plus the test renders.
- **Tested on Linux with Python 3.12, using Kokoro and espeak.** macOS, Windows, gTTS, Piper and the paid voices are supported in code but have not been tested yet. Reports are welcome.

Problems? See [docs/troubleshooting.md](docs/troubleshooting.md).

## Repository layout

```text
SKILL.md          instructions the agent follows
scripts/          ingest, glossary, plan, gates, render, check_env, selftest
assets/           runtime copied into each project (video_kit.py, settings)
references/       guides the agent reads at each stage
autopilot/        unattended runs with open models, and a model benchmark
docs/             design notes and troubleshooting, for people
examples/         finished work to learn from
```

## Contributing

Issues and pull requests are welcome. Run `python scripts/selftest.py` before you submit. If you change a gate, add a planted fault for it to `CASES` in that file.

## Acknowledgements

Built on [Manim Community](https://www.manim.community/), [manim-voiceover](https://github.com/ManimCommunity/manim-voiceover), [PyMuPDF4LLM](https://github.com/pymupdf/pymupdf4llm), [EbookLib](https://github.com/aerkalov/ebooklib) and [Kokoro](https://github.com/thewh1teagle/kokoro-onnx). The visual style is inspired by Grant Sanderson's [3Blue1Brown](https://www.3blue1brown.com/). This project is not affiliated with him or with any of these projects.

Use it on documents you have the right to use, and credit the authors when you share a video.

## License

[MIT](LICENSE). Dependencies and voice models keep their own licenses.
