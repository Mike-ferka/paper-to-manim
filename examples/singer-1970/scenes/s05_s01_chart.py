"""A chart you can use

From Singer (1970). Safe to edit by hand.
"""
import numpy as np
from manim import *

from theme import COLORS, SYMBOLS
from video_kit import *
import shared

EXAMPLE = np.log10(4915.2 / 600**2)  # the paper's aircraft and radar


class PerformanceChart(ExplainerMixin, VoiceoverScene):
    def construct(self):
        ax = shared.chart_axes()
        share = shared.steady(1.0, 0.1, 10**EXAMPLE, 1.0)[0, 0]
        spot = ax.c2p(0, np.log10(share))

        # Beat 1: chart axes draw
        with self.voiceover(text="That balance point can be worked out in advance, before any radar is switched on.") as t:
            self.play(Create(ax), run_time=t.duration)
        # Beat 2: axis labels appear
        ticks = shared.chart_ticks(ax)
        xt = txt("seconds between looks", size=26, color=COLORS["dt"]).next_to(ax.c2p(0, -2.5), DOWN, buff=0.55)
        yt = eq("[[p11]] / [[rvar]]", size=42).next_to(ax.c2p(-2, 0), UP, buff=0.35).shift(RIGHT * 0.3)
        self.persist(VGroup(ticks, xt, yt))
        with self.voiceover(text="Across the bottom is the time between looks, and up the side is the error that remains.") as t:
            self.play(FadeIn(ticks[:5], xt), run_time=t.duration * 0.45)
            self.play(FadeIn(ticks[5:], yt), run_time=t.get_remaining_duration() * 0.8)
        # Beat 3: top line glows
        top = DashedLine(ax.c2p(-2, 0), ax.c2p(2, 0), color=COLORS["rvar"], stroke_width=4)
        tl = txt("raw radar", size=26, color=COLORS["rvar"]).next_to(top, RIGHT, buff=0.2)
        with self.voiceover(text="Along the top line, the filter is no better than the raw radar.") as t:
            self.play(Create(top), FadeIn(tl), run_time=t.duration * 0.9)
        # Beat 4: arrow points down
        arrow = Arrow(ax.c2p(0.8, -0.3), ax.c2p(0.8, -2.0), color=COLORS["xhat"], stroke_width=8)
        al = txt("better", size=28, color=COLORS["xhat"]).next_to(arrow, RIGHT, buff=0.15)
        with self.voiceover(text="Lower is better, because more of the noise has been removed.") as t:
            self.play(GrowArrow(arrow), FadeIn(al), run_time=t.duration * 0.7)
        # Beat 5: three curves draw
        curves = VGroup(*[shared.chart_curve(ax, r, COLORS["xhat"], 3, 0.55) for r in (-4, -2, 0)])
        with self.voiceover(text="Each curve is one kind of target, set by how hard it turns compared with the radar's noise.") as t:
            self.play(FadeOut(arrow, al), run_time=0.4)
            self.play(LaggedStart(*[Create(c) for c in curves], lag_ratio=0.5), run_time=t.get_remaining_duration())
        # Beat 6: a highlighted curve sweeps upward
        lr = ValueTracker(-4)
        sweep = always_redraw(lambda: shared.chart_curve(ax, lr.get_value(), COLORS["mvar"], 6))
        with self.voiceover(text="The harder it turns, the higher the curve sits.") as t:
            self.play(FadeIn(sweep), run_time=0.4)
            self.play(lr.animate.set_value(0.5), run_time=t.get_remaining_duration())
        # Beat 7: example curve settles and one second is marked
        mark = Dot(ax.c2p(0, -2.5), radius=0.11, color=COLORS["dt"])
        with self.voiceover(text="Take the paper's example, a radar that looks once a second at an aircraft pulling four g.") as t:
            self.play(FadeOut(curves), run_time=0.4)
            self.play(lr.animate.set_value(EXAMPLE), run_time=t.duration * 0.5)
            self.play(FadeIn(mark, scale=3), run_time=t.duration * 0.25)
        # Beat 8: path runs up then across
        up = Line(ax.c2p(0, -2.5), spot, color=INK, stroke_width=5)
        across = Line(spot, ax.c2p(-2, np.log10(share)), color=INK, stroke_width=5)
        with self.voiceover(text="Go up from one second to the curve, then straight across to the side.") as t:
            self.play(Create(up), run_time=t.duration * 0.45)
            self.play(Create(across), run_time=t.duration * 0.45)
        # Beat 9: reading is labelled
        reading = VGroup(txt("a little under", size=30), txt("one half", size=40, color=COLORS["xhat"])).arrange(DOWN, buff=0.2).move_to([4.6, 0.7, 0])
        with self.voiceover(text="A little under half of the variance is left.") as t:
            self.play(Flash(across.get_end(), color=COLORS["xhat"]), FadeIn(reading, shift=LEFT * 0.3), run_time=t.duration * 0.8)
        # Beat 10: two bars shrink to scale
        unit = 3.6 / 600
        b1 = Rectangle(width=0.9, height=600 * unit, stroke_width=0, fill_color=COLORS["rvar"], fill_opacity=0.9)
        b2 = Rectangle(width=0.9, height=600 * np.sqrt(share) * unit, stroke_width=0, fill_color=COLORS["xhat"], fill_opacity=0.9)
        bars = VGroup(b1, b2).arrange(RIGHT, buff=0.75, aligned_edge=DOWN).move_to([4.5, -0.7, 0])
        caps = VGroup(txt("600 ft", size=24).next_to(b1, DOWN, buff=0.2), txt("about 400 ft", size=24).next_to(b2, DOWN, buff=0.2))
        caps[1].shift(RIGHT * 0.15)
        with self.voiceover(text="So a raw error of six hundred feet comes down to about four hundred.") as t:
            self.play(FadeOut(reading), run_time=0.4)
            self.play(GrowFromEdge(b1, DOWN), FadeIn(caps[0]), run_time=t.duration * 0.4)
            self.play(GrowFromEdge(b2, DOWN), FadeIn(caps[1]), run_time=t.duration * 0.35)
        # Beat 11: route pulses again
        glow = VMobject(color=COLORS["alpha"], stroke_width=9).set_points_as_corners([ax.c2p(0, -2.5), spot, ax.c2p(-2, np.log10(share))])
        with self.voiceover(text="One glance at a chart, and no simulation needed.") as t:
            self.play(ShowPassingFlash(glow, time_width=0.6), run_time=t.duration * 0.9)
        # Beat 12: the example is outlined
        with self.voiceover(text="Fast estimates like that were a main goal of the paper, so an engineer could judge a design early.") as t:
            self.play(Create(SurroundingRectangle(VGroup(bars, caps), color=COLORS["xhat"], buff=0.2, corner_radius=0.1)), run_time=t.duration * 0.7)
        self.play(*[FadeOut(m) for m in self.mobjects], run_time=0.6)
