"""What a faster radar buys

From Singer (1970). Safe to edit by hand.
"""
import numpy as np
from manim import *

from theme import COLORS, SYMBOLS
from video_kit import *
import shared

EXAMPLE = np.log10(4915.2 / 600**2)
SPAN = 10.0  # seconds ahead
ALPHA = 0.1


class FasterRadar(ExplainerMixin, VoiceoverScene):
    def construct(self):
        # Beat 1: four symbols appear and one stays lit
        items = VGroup(*[VGroup(eq(f"[[{k}]]", size=84), txt(s, size=24, color=MUTED)).arrange(DOWN, buff=0.4) for k, s in
                         (("mvar", "how hard"), ("alpha", "how long"), ("rvar", "radar noise"), ("dt", "time between looks"))]).arrange(RIGHT, buff=1.2, aligned_edge=DOWN)
        with self.voiceover(text="Of all these numbers, a designer can usually change just one, the time between looks.") as t:
            self.play(FadeIn(items), run_time=t.duration * 0.35)
            self.play(items[:3].animate.set_opacity(0.2), items[3].animate.scale(1.25), run_time=t.duration * 0.5)
        # Beat 2: dot slides down the performance curve
        ax = shared.chart_axes().move_to([0, -0.1, 0])
        ticks = shared.chart_ticks(ax)
        xt = txt("seconds between looks", size=26, color=COLORS["dt"]).next_to(ax.c2p(0, -2.5), DOWN, buff=0.55)
        yt = eq("[[p11]] / [[rvar]]", size=42).next_to(ax.c2p(-2, 0), UP, buff=0.3).shift(RIGHT * 0.3)
        curve = shared.chart_curve(ax, EXAMPLE, COLORS["xhat"], 6)
        ys = [np.log10(shared.steady(10**v, 0.1, 10**EXAMPLE, 1.0)[0, 0]) for v in shared.LOG_T]
        lt = ValueTracker(0.7)
        dot = always_redraw(lambda: Dot(ax.c2p(lt.get_value(), np.interp(lt.get_value(), shared.LOG_T, ys)), radius=0.14, color=COLORS["dt"]))
        with self.voiceover(text="Look more often, and the leftover error keeps falling.") as t:
            self.play(FadeOut(items), run_time=0.4)
            self.play(FadeIn(ax, ticks, xt, yt), Create(curve), FadeIn(dot), run_time=t.duration * 0.4)
            self.play(lt.animate.set_value(-0.8), run_time=t.get_remaining_duration())
        # Beat 3: dot runs to the lower left
        with self.voiceover(text="In the limit of constant watching, the error in where the target is now fades to nothing.") as t:
            self.play(lt.animate.set_value(-2), run_time=t.duration)
        # Beat 4: dot runs to the top right
        with self.voiceover(text="Look too rarely, and the filter does no better than a single raw reading from the radar.") as t:
            self.play(lt.animate.set_value(1.9), run_time=t.duration)

        # Prediction fan: position doubt after s seconds, scaled so the maneuver part ends 1.9 units tall
        x = lambda s: -5.2 + 10.0 * s / SPAN
        y0 = -0.75
        s_grid = np.linspace(0, SPAN, 41)
        grow = np.array([0.0] + [shared.q(s, ALPHA, 1.0)[0, 0] for s in s_grid[1:]])
        scale = 1.9 / (2 * np.sqrt(grow[-1]))
        start = ValueTracker(1.0)
        half = lambda: 2 * np.sqrt(scale**2 * grow + start.get_value() * (0.2**2 + (0.045 * s_grid) ** 2))
        # Beat 5: scene changes to a target on a time axis
        now = Dot([x(0), y0, 0], radius=0.14, color=COLORS["xhat"])
        ahead = DashedLine([x(0), y0, 0], [x(SPAN), y0, 0], color=MUTED)
        marks = VGroup(txt("now", size=26, color=MUTED).move_to([x(0) - 0.8, y0, 0]), txt("10 s", size=26, color=MUTED).move_to([x(SPAN) + 0.6, y0, 0]))
        with self.voiceover(text="But now ask a harder question, where will the target be ten seconds from now?") as t:
            self.play(FadeOut(ax, ticks, xt, yt, curve, dot), run_time=0.5)
            self.play(FadeIn(now, scale=2), FadeIn(marks[0]), run_time=t.duration * 0.3)
            self.play(Create(ahead), FadeIn(marks[1]), run_time=t.duration * 0.4)
        # Beat 6: several futures unfold
        rng, h, n = np.random.default_rng(105), 0.1, 100
        paths = VGroup()
        for _ in range(12):
            state, pts = np.zeros(3), [(x(0), y0)]
            F, L = shared.phi(h, ALPHA), np.linalg.cholesky(shared.q(h, ALPHA, 1.0) + 1e-14 * np.eye(3))
            for i in range(1, n + 1):
                state = F @ state + L @ rng.normal(size=3)
                pts.append((x(i * h), y0 + scale * state[0]))
            paths.add(shared.polyline(pts, COLORS["acc"], 3))
        with self.voiceover(text="From this same point, the pilot might push either way.") as t:
            self.play(LaggedStart(*[Create(p) for p in paths], lag_ratio=0.08), run_time=t.duration)
        # Beat 7: fan envelope fills in
        fan = always_redraw(lambda: Polygon(*[[x(s), y0 + w, 0] for s, w in zip(s_grid, half())], *[[x(s), y0 - w, 0] for s, w in zip(s_grid[::-1], half()[::-1])],
                                            color=COLORS["mvar"], fill_opacity=0.18, stroke_width=3))
        with self.voiceover(text="Every one of these paths is possible, so the doubt opens up like a fan.") as t:
            self.play(FadeIn(fan), run_time=t.duration * 0.8)
        # Beat 8: starting width narrows to a point
        with self.voiceover(text="A faster radar shrinks the doubt right here, at the start.") as t:
            self.play(start.animate.set_value(0.0), run_time=t.duration)
        # Beat 9: far width is bracketed
        width = DoubleArrow([x(SPAN) + 0.12, y0 - 1.9, 0], [x(SPAN) + 0.12, y0 + 1.9, 0], buff=0, color=COLORS["mvar"], stroke_width=6, tip_length=0.22)
        with self.voiceover(text="But it cannot take away the pilot's freedom, so the far end stays wide.") as t:
            self.play(FadeOut(marks[1]), GrowFromCenter(width), run_time=t.duration * 0.6)
        # Beat 10: prediction equation shows which term remains
        form = eq(r"\text{future doubt}", "=", r"[[phi]] [[cov]] [[phi]]^{\top}", "+", "[[qcov]]", size=52).to_edge(UP, buff=0.55)
        with self.voiceover(text="That puts a floor under every prediction, no matter how good the sensor is.") as t:
            self.play(Write(form), run_time=t.duration * 0.6)
            self.play(form[2].animate.set_opacity(0.25), Indicate(form[4], scale_factor=1.5, color=COLORS["qcov"]), run_time=t.duration * 0.35)
        # Beat 11: the two terms are lit in turn
        who = VGroup(txt("sensor", size=28, color=COLORS["rvar"]).next_to(form[2], DOWN, buff=0.25), txt("pilot", size=28, color=COLORS["mvar"]).next_to(form[4], DOWN, buff=0.25))
        who[1].match_y(who[0])
        with self.voiceover(text="So the doubt comes from two places, the sensor and the pilot.") as t:
            self.play(FadeOut(paths, width), run_time=0.4)
            self.play(form[2].animate.set_opacity(1), FadeIn(who[0], shift=UP * 0.2), run_time=t.duration * 0.35)
            self.play(FadeIn(who[1], shift=UP * 0.2), run_time=t.duration * 0.3)
        # Beat 12: equation is boxed as the fan fades
        with self.voiceover(text="Singer's filter works because it keeps an honest count of both.") as t:
            self.play(FadeOut(fan, now, ahead, marks[0]), VGroup(form, who).animate.move_to(ORIGIN), run_time=t.duration * 0.45)
            self.play(Create(SurroundingRectangle(VGroup(form, who), color=COLORS["xhat"], buff=0.35, corner_radius=0.15)), run_time=t.duration * 0.4)
        self.clear_stage()
