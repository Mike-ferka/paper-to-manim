# How it works

This page explains the design. For the steps the agent follows, read [SKILL.md](../SKILL.md).

## Two kinds of work

Choosing what to animate and how to explain it needs judgment, so the agent does it. Splitting files, tracking colors, measuring boxes and counting retries need precision, so scripts do it. Each stage leaves a file that the next one checks.

```text
myproject/
├── project.json        detected type and list of units
├── explainer.json      voice, quality and limits
├── glossary.json       symbols, terms and colors
├── theme.py            generated from the glossary
├── shared.py           drawings used in more than one chapter
├── video_kit.py        runtime for the scenes
├── units/ID/           section.md, equations.json, concepts.json, storyboard.json, scenes/
├── build/              gate reports, logs, contact sheets
└── output/             finished videos
```

## Extraction

PDF text layers are unreliable for math. `x_{k+1}` can come out as `xk +1`, and a two-column page can be read in the wrong order. The extractor therefore:

- finds the gutter between columns and orders the blocks itself
- splits layout boxes that merged content from both columns
- saves each display equation as an image, and marks it `needs_transcription` until the agent has compared its LaTeX with the picture

The storyboard linter refuses a concept that relies on an equation nobody has checked.

EPUB math is converted from MathML, or taken from its TeX annotation when there is one. Markdown math is kept as written.

Pages that are mostly one large image are treated as scans and run through Tesseract.

## Glossary and colors

`glossary.py merge` records each symbol with its meaning, spoken form and color. It stops when a later chapter tries to:

- give an existing symbol a different color
- write an existing idea with different notation
- reuse a letter for a new meaning without saying so

Scenes write `eq(r"[[gain]] = \frac{[[a]]}{[[b]]}")`. Each `[[id]]` becomes the symbol in its color through LaTeX's `\textcolor`, which works inside fractions, where Manim's usual substring coloring breaks.

## Storyboards

A storyboard is a list of beats. Each beat has one sentence, one action, and the objects that enter, are used, or leave. The linter follows those objects to find things that appear unexplained or stay on screen unused. Fixing a sentence here takes seconds; fixing a rendered scene takes minutes.

## Gates

**Gate 1, syntax.** Parses the file with `ast`. It also limits imports and blocks calls such as `open` and `eval`, because the code is derived from a document someone else wrote. This is a guard against accidents, not a security sandbox. Run documents you don't trust in a container.

**Gate 2, layout.** Runs the scene without writing video, using a silent voice. After each animation, `video_kit.py` measures every piece of text. Text past the frame edge fails. So does text that covers more than 20% of the smaller of two items; smaller overlaps are warnings.

**Gate 3, narration.** Reads the voiceover blocks from the source. Each needs short, speakable sentences and at least one animation per sentence. Movement outside a voiceover block fails, except for fade-outs.

**Gate 4, test render.** Renders at 480p with the real voice, checks the audio stream and true length, and writes `contact.png` so the agent can look at the result.

### Retries

A failure prints a repair request with the exact errors. The agent fixes the scene and runs the same command. After five failed retries the scene stops and `FAILED.md` lists what went wrong each time. Running unchanged code again does not use a retry, so fixing a missing package costs nothing.

`render.py` refuses scenes that have not passed in their current form, unless you add `--force`.

## Voice

- The voice is chosen once per project, so it cannot change between chapters.
- Kokoro is slowed to 85% of its natural pace, about 150 words a minute, with a short pause after each sentence.
- Most voices return no word timings, which makes `wait_until_bookmark` fail in manim-voiceover. The kit estimates timings from text length instead.
- Audio is cached separately for each voice, because gTTS otherwise replays old audio after a change of accent.
- Speed changes use FFmpeg, because many builds of SoX cannot read MP3.
