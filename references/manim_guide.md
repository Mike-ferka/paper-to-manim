# Writing scenes that pass and look good

Contents: skeleton, kit, timing, layout, motion patterns, color, API traps, 3D, performance.

## Skeleton

```python
from manim import *

from theme import COLORS, SYMBOLS
from video_kit import *
import shared


class BestWeight(ExplainerMixin, VoiceoverScene):
    def construct(self):
        k = ValueTracker(0)
        with self.voiceover(text="Somewhere between them, the curve touches its lowest point.") as tracker:
            self.play(k.animate.set_value(0.65), run_time=tracker.duration)
        self.clear_stage()
```

Scenes may import only manim, manim_voiceover, numpy, scipy, small standard modules (math, random, itertools, functools, collections, typing, dataclasses) and the three project files. The code is derived from a document someone else wrote, so file, network and system access is refused.

## Kit (video_kit.py)

| Call | Use |
|---|---|
| `eq("[[gain]]", "=", r"\frac{[[a]]}{[[b]]}", size=48)` | Math with glossary colors. Each argument is a part you can animate: `m[0]`, `m[2]` |
| `txt("predict", size=32)` | A few on-screen words |
| `self.heading("...")` | Small persistent title, top left. Returns it; you play it |
| `self.fit(m, width=5)` | Shrink to a size, or to the safe area |
| `self.keep_in(m)` | Push back inside the margins, useful for labels that follow a point |
| `self.clear_stage(a, b)` | Fade out everything except `a`, `b` and persistent items |
| `self.persist(m)` | Meant to stay; not reported as lingering |
| `self.allow_overlap(a, b)` | A deliberate text overlap |
| `COLORS["gain"]` | Hex color for shapes that stand for a symbol |

Put drawings used in more than one unit in `shared.py`, as functions that return a mobject and play nothing.

## Timing

- `run_time=tracker.duration` makes an animation span the sentence.
- For two steps: the first `run_time=tracker.duration * 0.4`, the last `run_time=tracker.get_remaining_duration()`. Fixed times must add up to less than the sentence.
- Hit a word: put `<bookmark mark='A'/>` in the text and call `self.wait_until_bookmark("A")`. Timing is estimated from text length, accurate to a few tenths of a second.
- The block waits for the voice by itself, so do not add `self.wait()` to fill time. Long stillness is reported as "the picture is still"; stretch or add motion.

## Layout

The frame is 14.2 wide by 8 tall, centred on the origin. Keep content within about x ±6.5 and y ±3.55.

- Place by relation, not coordinates: `next_to`, `to_edge(UP, buff=0.7)`, `to_corner`, `align_to`, `VGroup(...).arrange(DOWN, buff=0.5)`.
- Split screen: graph at `to_edge(LEFT, buff=1.0)` about 6 wide, formula on the right.
- Use the height. A graph 3 units tall in an 8-unit frame looks lost.
- Gate 2 measures after each animation, not during. If something travels, check its path in the contact sheet.
- Text on a busy background: `m.add_background_rectangle(opacity=0.8, buff=0.1)`.

## Motion patterns

| Idea | Pattern |
|---|---|
| Parameter changes a curve | `ValueTracker` with `always_redraw(lambda: axes.plot(...))`, then animate the tracker |
| Point on a curve | `always_redraw(lambda: Dot(axes.c2p(x.get_value(), f(x.get_value()))))` |
| Live number | `DecimalNumber` with an updater that calls `set_value` |
| Algebra step | `eq(...)` with matching parts, then `TransformMatchingTex(old, new)` |
| Draw attention | `Indicate(m[2], scale_factor=1.3)`, `Circumscribe(m)`; dim the rest with `.animate.set_opacity(0.2)` |
| State machine | Circles and arrows; move one glowing dot along with `MoveAlongPath` |
| Cause and effect | Change the cause, hold, then let the effect follow in a second play |
| Matrix acting on space | `NumberPlane` with `.animate.apply_matrix(A)` |

Prefer `Transform`, `ReplacementTransform` and trackers to fading in replacements: continuity is what carries the explanation.

## Color

`eq` colors glossary symbols. Color shapes to match: the curve for x-hat takes `COLORS["xhat"]`. Leave operators and unnamed quantities in the default ink. Use `MUTED` for axes and secondary words.

## API traps (Manim Community)

- `eq("a", "b")` parts must each be valid LaTeX alone. Never split inside `\frac{...}` or `\left( ... \right)`.
- `ReplacementTransform(a, b)` leaves `b` on screen; `Transform(a, b)` leaves `a`, now looking like `b`. Mixing them up is the usual cause of ghost objects.
- An `always_redraw` object is rebuilt each frame, so `.animate` on it does nothing. Animate the tracker.
- A plain `lambda` in a loop captures the last value: write `lambda m, i=i: ...`.
- Do not animate a mobject while its own updater also moves it; call `clear_updaters()` first.
- `axes.get_area(graph, x_range=[a, b])` needs a graph made by the same `axes.plot`.
- `axes.plot` without a step can be jagged at corners: `x_range=[a, b, 0.02]`.
- `Tex` is text mode, `MathTex` and `eq` are math mode.
- `Create` for lines, `Write` for text and math, `FadeIn(m, shift=UP * 0.3)` for entrances.
- 3b1b's own library (manimgl) differs: `ShowCreation`, `TexMobject`, `get_graph`, `self.frame` and `t2c` on Tex do not exist here.
- Unsure of an argument? Ask the installed version: `python -c "import manim, inspect; print(inspect.signature(manim.Axes.plot))"`.

## 3D

`class Bowl(ExplainerMixin, VoiceoverScene, ThreeDScene)`, with `"extra_bases": ["ThreeDScene"]` in the storyboard. Set the camera with `self.set_camera_orientation(phi=65 * DEGREES, theta=-45 * DEGREES)`. Pin text with `self.add_fixed_in_frame_mobjects(m)` inside a voiceover block; gate 2 measures only pinned text in 3D. Keep surfaces at `resolution=(24, 24)` or lower, since they render slowly. Use 3D only when the third dimension is the point.

## Performance

Heavy `always_redraw` objects dominate render time. Redraw only what changes, and avoid rebuilding `eq(...)` in an updater; move it instead.
