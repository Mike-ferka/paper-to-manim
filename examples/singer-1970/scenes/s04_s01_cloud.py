"""Predict and correct

From Singer (1970). Safe to edit by hand.
"""
import numpy as np
from manim import *

from theme import COLORS, SYMBOLS
from video_kit import *
import shared

ALPHA, VAR, R = 1.0, 0.5, 1.0  # illustrative values that make the maneuver term easy to see


class PredictCorrect(ExplainerMixin, VoiceoverScene):
    def construct(self):
        F, Q = shared.phi(1, ALPHA), shared.q(1, ALPHA, VAR)
        axes = Axes(x_range=[-4, 4, 1], y_range=[-3.2, 3.2, 1], x_length=7.4, y_length=6, tips=False,
                    axis_config={"color": MUTED, "include_ticks": False, "stroke_width": 2}).to_edge(LEFT, buff=0.7)
        names = VGroup(txt("position", size=24, color=MUTED).next_to(axes.c2p(4, 0), DOWN, buff=0.15).shift(LEFT * 0.6),
                       txt("speed", size=24, color=MUTED).next_to(axes.c2p(0, 3.2), RIGHT, buff=0.2).shift(DOWN * 0.1))
        draw = lambda P, c=(0, 0): shared.ellipse(axes, P[:2, :2], COLORS["cov"], c)

        def update(P, z):
            k = P[:, 0] / (P[0, 0] + R)
            return P - np.outer(k, P[0]), k, (k[0] * z, k[1] * z)
        P = np.diag(np.diag(shared.steady(1, ALPHA, VAR, R)))
        cloud = draw(P)

        # Beat 1: axes and cloud appear
        with self.voiceover(text="Let us draw the filter's doubt as a cloud, with position running across and speed running up.") as t:
            self.play(Create(axes), FadeIn(names), run_time=t.duration * 0.4)
            self.play(GrowFromCenter(cloud), run_time=t.get_remaining_duration() * 0.8)
        # Beat 2: cloud swells and shrinks
        with self.voiceover(text="A big cloud means we are unsure, and a small one means we know.") as t:
            self.play(Transform(cloud, draw(P * 2.0)), run_time=t.duration * 0.45)
            self.play(Transform(cloud, draw(P)), run_time=t.get_remaining_duration())
        # Beat 3: cloud shears to the right
        lean = F @ P @ F.T
        with self.voiceover(text="First the filter predicts, and faster targets travel farther, so the cloud leans over.") as t:
            self.play(Transform(cloud, draw(lean)), run_time=t.duration)
        # Beat 4: cloud inflates as the prediction equation writes in
        predict = eq("[[cov]]", r"\;\to\;", r"[[phi]] [[cov]] [[phi]]^{\top}", "+", "[[qcov]]", size=50).move_to([4.1, 1.9, 0])
        P = lean + Q
        with self.voiceover(text="Then it adds extra doubt, for the turn the pilot might be making.") as t:
            self.play(Write(predict), run_time=t.duration * 0.45)
            self.play(Transform(cloud, draw(P)), run_time=t.get_remaining_duration())
        # Beat 5: maneuver term is highlighted
        why = VGroup(eq("[[mvar]]", size=44), txt("and", size=26, color=MUTED), eq("[[alpha]]", size=44)).arrange(RIGHT, buff=0.3).next_to(predict[4], DOWN, buff=0.9).shift(LEFT * 0.5)
        arrow = Arrow(why.get_top(), predict[4].get_bottom(), buff=0.12, color=COLORS["qcov"])
        with self.voiceover(text="That extra doubt is built from Singer's two numbers.") as t:
            self.play(Indicate(predict[4], scale_factor=1.6, color=COLORS["qcov"]), run_time=t.duration * 0.4)
            self.play(FadeIn(why), GrowArrow(arrow), run_time=t.duration * 0.4)
        # Beat 6: vertical band appears
        z = 1.3
        strip = lambda x: Rectangle(width=axes.c2p(2 * np.sqrt(R), 0)[0] - axes.c2p(0, 0)[0], height=6, stroke_width=0, fill_color=COLORS["rvar"], fill_opacity=0.22).move_to(axes.c2p(x, 0))
        band = strip(z)
        with self.voiceover(text="Now the radar reports a position, but it says nothing about speed.") as t:
            self.play(FadeIn(band, shift=DOWN), run_time=t.duration * 0.7)
        # Beat 7: cloud is squeezed inside the band
        before = P.copy()
        P, k, c = update(P, z)
        with self.voiceover(text="Only the part of the cloud near that band stays believable.") as t:
            self.play(Transform(cloud, draw(P, c)), run_time=t.duration)
        # Beat 8: speed range bar shrinks beside the axis
        x0 = axes.c2p(-4, 0)[0] + 0.15
        bar = lambda m, v, col: Line([x0, axes.c2p(0, m - 2 * np.sqrt(v))[1], 0], [x0, axes.c2p(0, m + 2 * np.sqrt(v))[1], 0], color=col, stroke_width=9)
        speed = bar(0, before[1, 1], INK)
        with self.voiceover(text="Because the cloud was leaning, learning the position also taught us something about the speed.") as t:
            self.play(FadeOut(why, arrow, predict), run_time=0.5)
            self.play(Create(speed), run_time=t.duration * 0.3)
            self.play(Transform(speed, bar(c[1], P[1, 1], COLORS["cov"])), run_time=t.get_remaining_duration() * 0.8)
        # Beat 9: gain formula writes in
        gain = eq("[[gain]]", "=", r"\frac{[[p11]]}{[[p11]] + [[rvar]]}", size=56).move_to([4.1, 1.6, 0])
        with self.voiceover(text="The gain sets how far we move toward each new report.") as t:
            self.play(FadeOut(speed), run_time=0.3)
            self.play(Write(gain), run_time=t.get_remaining_duration())
        # Beat 10: one full cycle plays with the live gain
        num = DecimalNumber(k[0], num_decimal_places=2, font_size=56)
        live = VGroup(eq("[[gain]] =", size=56), num).arrange(RIGHT, buff=0.25).move_to([4.1, -0.4, 0])

        def cycle(P, z, secs, *extra):
            """Predict, new report, correct. Position is redrawn relative to each new prediction."""
            P = F @ P @ F.T + Q
            self.play(Transform(cloud, draw(P)), FadeOut(self.band), *extra, run_time=secs * 0.42)
            self.band = strip(z)
            self.play(FadeIn(self.band), run_time=secs * 0.16)
            P, k, c = update(P, z)
            self.play(Transform(cloud, draw(P, c)), ChangeDecimalToValue(num, k[0]), run_time=secs * 0.42)
            return P
        self.band = band
        with self.voiceover(text="And since possible turns add fresh doubt every time, the gain never drops to zero.") as t:
            P = cycle(P, -1.1, t.duration * 0.95, FadeIn(live))
        # Beat 11: another cycle plays
        with self.voiceover(text="That is why this filter stays alert, when a straight line tracker would have stopped listening.") as t:
            P = cycle(P, 0.9, t.duration * 0.95)
        # Beat 12: a last cycle returns to the same cloud
        with self.voiceover(text="After a few rounds, the growth and the squeeze balance out.") as t:
            P = cycle(P, 0.0, t.duration * 0.95)
        self.clear_stage()
