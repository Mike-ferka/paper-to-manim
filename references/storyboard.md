# Concepts and storyboard

## concepts.json

```json
{
  "concepts": [
    {
      "id": "best_weight",
      "title": "The bottom of the parabola",
      "motion_type": "derivation",
      "why_motion": "A dot rolls to the lowest point of the curve, so the best weight is seen before it is derived",
      "subtopic": "t1",
      "equations": ["eq02", "eq03"],
      "glossary": ["gain", "var1", "var2"]
    }
  ],
  "skipped": [{"what": "inverse variance form", "why": "algebraic restatement, nothing moves"}]
}
```

- `motion_type`: `geometry`, `derivation`, `state-transition`, `cause-effect`, `process` or `comparison`.
- `equations`: ids from `equations.json`. Each must be transcribed.
- Two to four concepts per unit. A very short section may have one: add `"count_reason": "..."` at the top level.
- `skipped` is for the user: it shows what you left out on purpose.

A long chapter has several sub-topics in `subtopics.json`. Use them to spread the concepts over the chapter; a rich sub-topic may earn two scenes and a dry one none.

## Glossary entries (glossary.py merge)

```json
[
  {"id": "gain", "kind": "symbol", "latex": "K", "spoken": "the weight",
   "meaning": "share of trust given to the second source", "unit": "ch02-combining-two-guesses",
   "color": "yellow", "visual": "yellow number and marker"},
  {"id": "variance", "kind": "term", "spoken": "variance", "meaning": "average squared error",
   "unit": "ch02-combining-two-guesses", "visual": "width of a bell curve"}
]
```

- Leave `color` out to get the next free one. Names: blue, yellow, coral, mint, violet, orange, pink, teal, sand, sky.
- Give related things one color on purpose: a reading and its variance, for example. Color should mean "belongs to this", not "is a different letter".
- Set `"colored": false` for indices and minor constants. Past about five colors in a scene, none of them helps.
- To mark that a later unit uses an existing entry, merge it again with the same `id` and the new `unit`.
- `"reuses_symbol": true` allows a letter the book already used for something else. Say so in the narration.

## storyboard.json

```json
{
  "scenes": [
    {
      "id": "s01_best_weight",
      "class_name": "BestWeight",
      "title": "Finding the best weight",
      "concept": "best_weight",
      "persistent": ["axes"],
      "beats": [
        {"say": "The shape is a parabola, high at both ends and low in the middle.",
         "action": "parabola is traced left to right",
         "enter": ["parabola"], "uses": ["axes"], "exit": []},
        {"say": "Somewhere between them, the curve touches its lowest point.",
         "action": "dot rolls down to the minimum",
         "enter": ["dot"], "uses": ["parabola"], "exit": []}
      ]
    }
  ]
}
```

- `enter`, `uses` and `exit` name the objects on screen. The linter follows them to find things that appear unexplained or linger unused.
- `persistent` lists what should stay: axes, or a formula under discussion.
- `extra_bases`: `["ThreeDScene"]` or `["MovingCameraScene"]` when needed.
- `duration_reason` allows a length outside 60-150 s. Use it only for a real cause, such as a two-line section.

## Shape of a good scene

At 150 words a minute, 60-150 seconds is about 150-350 words, or 11-20 beats. Plan for at least 66 seconds, because real voices often run a little faster than the estimate.

1. **Open on a question or a tension**, with something already on screen. Not a title card, not "in this video".
2. **Picture first, symbols second.** Show the thing happening, then write the formula as a name for what was just seen.
3. **One change at a time.** Move one parameter; let the viewer predict; show the result.
4. **Build on objects already there.** Transform and slide them. A new object for every sentence makes a slideshow.
5. **End on the meaning**, not a recap.

## Narration

Write for the ear. Read each line aloud in your head.

- One sentence per beat, ideally 8-20 words. Over 32 fails.
- Say math as speech: "the first variance divided by the sum of both", not "sigma one squared over...". Never put symbols, LaTeX, Greek letters, citations or figure numbers in `say`.
- Point at what the viewer sees: "the curve", "this gap", "on the left".
- Prefer plain verbs: grows, slides, cancels, pulls.
- Vary sentence length. A six-word sentence after a long one lands hard.
- Keep claims as strong as the source and no stronger. If you simplify, say "roughly" or "for this simple case".
- Spell out what a voice would misread: "two D" for 2D, "R squared" for R².

| Source | Spoken |
|---|---|
| "The variance is minimized when dP/dK = 0" | "At that point the slope is flat, and that is the condition we solve." |
| "As shown in Eq. (4), η must satisfy 0 < η < 2/λ" | "Push the step size past this line, and every hop lands further away." |
| "We utilize a Gaussian prior" | "We start with a bell curve that says what we believe before any data." |
