"""One step into the future

From Singer (1970). Safe to edit by hand.
"""
import numpy as np
from manim import *

from theme import COLORS, SYMBOLS
from video_kit import *
import shared


class OneStep(ExplainerMixin, VoiceoverScene):
    def construct(self):
        # Beat 1: timeline with flashing ticks
        base = Line([-5.5, 1.6, 0], [5.5, 1.6, 0], color=MUTED)
        looks = VGroup(*[Dot([x, 1.6, 0], radius=0.13, color=COLORS["rvar"]) for x in (-4.5, -1.5, 1.5, 4.5)])
        brace = BraceBetweenPoints([-1.5, 1.6, 0], [1.5, 1.6, 0], direction=UP, color=COLORS["dt"])
        blabel = eq("[[dt]]", size=48).next_to(brace, UP, buff=0.15)
        with self.voiceover(text="The radar looks once every few seconds, so the filter has to leap from one look to the next.") as t:
            self.play(Create(base), run_time=t.duration * 0.2)
            self.play(LaggedStart(*[FadeIn(d, scale=3) for d in looks], lag_ratio=0.6), run_time=t.duration * 0.4)
            self.play(GrowFromCenter(brace), FadeIn(blabel), run_time=t.duration * 0.3)
        # Beat 2: three state words appear
        words = VGroup(txt("position", size=38, color=COLORS["xhat"]), txt("speed", size=38), txt("acceleration", size=38, color=COLORS["acc"])).arrange(RIGHT, buff=1.8).shift(DOWN * 1.2)
        with self.voiceover(text="It carries three numbers across that gap, which are position, speed, and acceleration.") as t:
            self.play(LaggedStart(*[FadeIn(w, shift=UP * 0.3) for w in words], lag_ratio=0.8), run_time=t.duration * 0.9)
        # Beat 3: arrows light up along the chain
        arrows = VGroup(*[CurvedArrow(words[i].get_bottom() + DOWN * 0.15, words[i - 1].get_bottom() + DOWN * 0.15, angle=-1.0, color=INK) for i in (2, 1)])
        with self.voiceover(text="Acceleration changes the speed, and speed changes the position.") as t:
            self.play(Create(arrows[0]), run_time=t.duration * 0.45)
            self.play(Create(arrows[1]), run_time=t.get_remaining_duration() * 0.9)
        # Beat 4: graph of the push appears
        opts = dict(x_length=5.2, y_length=4.2, tips=False, axis_config={"color": MUTED, "include_ticks": False, "stroke_width": 2})
        ga = Axes(x_range=[0, 2.6, 1], y_range=[0, 1.3, 1], **opts).move_to([-3.4, -0.4, 0])
        gp = Axes(x_range=[0, 2.6, 1], y_range=[0, 3.5, 1], **opts).move_to([3.2, -0.4, 0])
        ta = txt("acceleration", size=28, color=COLORS["acc"]).next_to(ga, UP, buff=0.25)
        tp = txt("position", size=28, color=COLORS["xhat"]).next_to(gp, UP, buff=0.25)
        start = Dot(ga.c2p(0, 1), radius=0.12, color=COLORS["acc"])
        with self.voiceover(text="Suppose the target begins this step with a steady push.") as t:
            self.play(FadeOut(base, looks, brace, blabel, words, arrows), run_time=0.6)
            self.play(Create(ga), FadeIn(ta), run_time=t.duration * 0.4)
            self.play(FadeIn(start, scale=3), run_time=t.duration * 0.25)
        # Beat 5: dashed constant line extends
        dash = lambda c: DashedVMobject(c, num_dashes=28)
        const = dash(ga.plot(lambda x: 1 + 0 * x, x_range=[0, 2.5, 0.05], color=INK, stroke_width=4))
        with self.voiceover(text="Textbook physics keeps that push going forever.") as t:
            self.play(Create(const), run_time=t.duration)
        # Beat 6: solid curve decays
        fade = ga.plot(lambda x: np.exp(-x), x_range=[0, 2.5, 0.05], color=COLORS["acc"], stroke_width=6)
        with self.voiceover(text="Singer lets it fade, because no pilot holds a turn forever.") as t:
            self.play(Create(fade), run_time=t.duration)
        # Beat 7: position graph with both curves draws
        newton = dash(gp.plot(lambda x: x * x / 2, x_range=[0, 2.5, 0.05], color=INK, stroke_width=4))
        real = gp.plot(lambda x: x - 1 + np.exp(-x), x_range=[0, 2.5, 0.05], color=COLORS["xhat"], stroke_width=6)
        with self.voiceover(text="Watch what that does to the position, which is where the two ideas part ways.") as t:
            self.play(Create(gp), FadeIn(tp), run_time=t.duration * 0.3)
            self.play(Create(newton), Create(real), run_time=t.get_remaining_duration())
        # Beat 8: gap between curves is marked
        gap = DoubleArrow(gp.c2p(2.5, 1.5 + np.exp(-2.5)), gp.c2p(2.5, 3.125), buff=0.05, color=COLORS["mvar"], stroke_width=5, tip_length=0.2)
        l1 = txt("textbook", size=24).next_to(gp.c2p(1.9, 1.9), LEFT, buff=0.35).shift(UP * 0.25)
        l2 = txt("Singer", size=24, color=COLORS["xhat"]).next_to(gp.c2p(1.7, 0.7), RIGHT, buff=0.35).shift(DOWN * 0.2)
        with self.voiceover(text="With a fading push, the target drifts less far than textbook physics predicts.") as t:
            self.play(GrowFromCenter(gap), FadeIn(l1, l2), run_time=t.duration * 0.7)
        # Beat 9: transition matrix writes in
        cell = lambda s: eq(s, size=40)
        rows = [["1", "[[dt]]", r"\frac{[[alpha]][[dt]] - 1 + e^{-[[alpha]][[dt]]}}{[[alpha]]^2}"], ["0", "1", r"\frac{1 - e^{-[[alpha]][[dt]]}}{[[alpha]]}"], ["0", "0", r"e^{-[[alpha]][[dt]]}"]]
        m = MobjectMatrix([[cell(s) for s in r] for r in rows], v_buff=1.45, h_buff=2.5, element_alignment_corner=ORIGIN)
        lead = eq("[[phi]] =", size=60)
        full = VGroup(lead, m).arrange(RIGHT, buff=0.35).shift(DOWN * 0.2)
        with self.voiceover(text="All of this fits in one matrix, which moves the state forward by one step.") as t:
            self.clear_stage()
            self.play(Write(lead), Write(m), run_time=t.get_remaining_duration())
        # Beat 10: last column is boxed
        col = m.get_columns()[2]
        box = SurroundingRectangle(col, color=COLORS["acc"], buff=0.18, corner_radius=0.1)
        with self.voiceover(text="The last column is where the fading push lives.") as t:
            self.play(Create(box), run_time=t.duration * 0.8)
        # Beat 11: condition label appears
        cond = eq("[[alpha]]", "[[dt]]", r"\to 0", size=54).to_edge(UP, buff=0.55)
        with self.voiceover(text="When the radar looks very often, the push has no time to fade between looks.") as t:
            self.play(Write(cond), run_time=t.duration * 0.7)
        # Beat 12: matrix changes into the simple one
        new = VGroup(*[cell(s).move_to(c) for s, c in zip((r"\frac{[[dt]]^2}{2}", "[[dt]]", "1"), col)])
        with self.voiceover(text="Then the matrix turns back into plain textbook motion, just as it should.") as t:
            self.play(FadeOut(box), run_time=0.3)
            self.play(*[ReplacementTransform(a, b) for a, b in zip(col, new)], run_time=t.duration * 0.6)
            self.play(Indicate(new, scale_factor=1.15), run_time=t.duration * 0.3)
        self.clear_stage()
