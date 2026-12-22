"""The target that turns

From Singer (1970). Safe to edit by hand.
"""
import numpy as np
from manim import *

from theme import COLORS, SYMBOLS
from video_kit import *
import shared

OLD = "#D9BF94"
NOISE = 0.13


def flight():
    """True path: straight, a steady left turn, then straight. One point per second."""
    v, w = 0.25, 0.11
    p, h, out = np.array([-6.0, -2.2]), 0.0, []
    for k in range(46):
        out.append(p.copy())
        h += w if 20 <= k < 34 else 0
        p = p + v * np.array([np.cos(h), np.sin(h)])
    return np.array(out)


class TargetTurns(ExplainerMixin, VoiceoverScene):
    def construct(self):
        truth = flight()
        z = truth + np.random.default_rng(4).normal(0, NOISE, truth.shape)
        cv = np.column_stack([shared.run_filter(z[:, i], np.array([[1, 1], [0, 1.0]]), np.eye(2) * 1e-9, NOISE**2, np.eye(2) * 0.05) for i in (0, 1)])
        singer = np.column_stack([shared.run_filter(z[:, i], shared.phi(1, 1 / 20), shared.q(1, 1 / 20, 0.02**2), NOISE**2, np.diag([0.05, 0.05, 4e-4])) for i in (0, 1)])
        dots = [Dot([*p, 0], radius=0.06, color=COLORS["rvar"]) for p in z]
        seg = lambda a, i, j, c, w=4: shared.polyline(a[i:j + 1], c, w)
        pop = lambda i, j: LaggedStart(*[FadeIn(d, scale=2) for d in dots[i:j]], lag_ratio=0.5)

        # Beat 1: blue dots appear one by one
        with self.voiceover(text="A radar watches an aircraft, and once a second it reports a position.") as t:
            self.play(pop(0, 13), run_time=t.duration)
        # Beat 2: true path draws through the dots
        path1 = seg(truth, 0, 12, INK)
        with self.voiceover(text="Every report is a little off, so the dots scatter around the true path.") as t:
            self.play(Create(path1, rate_func=linear), run_time=t.duration)
        # Beat 3: straight line estimate draws in
        fx, fy = (np.polyfit(np.arange(13), z[:13, i], 1) for i in (0, 1))
        line = Line([np.polyval(fx, 0), np.polyval(fy, 0), 0], [np.polyval(fx, 12), np.polyval(fy, 12), 0], color=OLD, stroke_width=4)
        with self.voiceover(text="While the aircraft flies straight, the fix is easy, because we can fit a line through the dots.") as t:
            self.play(Create(line), run_time=t.duration)
        # Beat 4: the line thickens and firms up
        path2 = seg(truth, 12, 20, INK)
        old1 = seg(cv, 12, 20, OLD, 6)
        with self.voiceover(text="The longer we watch, the more certain that line becomes.") as t:
            self.play(pop(13, 21), Create(path2, rate_func=linear), Create(old1, rate_func=linear), line.animate.set_stroke(width=6), run_time=t.duration)
        # Beat 5: true path and dots bend upward
        path3 = seg(truth, 20, 45, INK)
        with self.voiceover(text="Then the pilot turns.") as t:
            self.play(pop(21, 46), Create(path3, rate_func=linear), run_time=t.duration + 0.6)
        # Beat 6: the line estimate continues to the right
        old2 = seg(cv, 20, 36, OLD, 6)
        with self.voiceover(text="The straight line tracker still trusts its history, so it sails right past the turn.") as t:
            self.play(Create(old2, rate_func=linear), run_time=t.duration)
        # Beat 7: gap markers appear between the line and the path
        gap = VGroup(*[Line([*cv[k], 0], [*truth[k], 0], color="#FC6255", stroke_width=5) for k in (26, 29, 32, 36)])
        with self.voiceover(text="That gap is the tracker's error, and it keeps growing.") as t:
            self.play(LaggedStart(*[Create(g) for g in gap], lag_ratio=0.6), run_time=t.duration)
        # Beat 8: jagged path connects the raw dots
        jagged = seg(z, 0, 45, COLORS["rvar"], 3)
        with self.voiceover(text="We could trust only the newest dot, but then we are back to raw noise.") as t:
            self.play(FadeOut(gap), run_time=0.5)
            self.play(Create(jagged, rate_func=linear), run_time=t.get_remaining_duration())
        # Beat 9: both failures fade away
        paths = VGroup(path1, path2, path3)
        with self.voiceover(text="What we need is a tracker that expects turns, without knowing when they will come.") as t:
            self.play(FadeOut(jagged, line, old1, old2), paths.animate.set_stroke(opacity=0.45), run_time=t.duration * 0.6)
        # Beat 10: paper label appears
        credit = VGroup(txt("Robert A. Singer, 1970", size=36), txt("tracking manned maneuvering targets", size=24, color=MUTED)).arrange(DOWN, aligned_edge=LEFT, buff=0.2).move_to([-3.1, 1.8, 0])
        with self.voiceover(text="Robert Singer's paper from nineteen seventy gave a simple answer.") as t:
            self.play(FadeIn(credit, shift=UP * 0.3), run_time=t.duration * 0.5)
        # Beat 11: label gives way to the filter's name
        name = VGroup(txt("maneuver statistics", size=32, color=COLORS["mvar"]), txt("+", size=32), txt("Kalman filter", size=32, color=COLORS["xhat"])).arrange(DOWN, buff=0.2).move_to(credit)
        with self.voiceover(text="Describe the pilot's maneuvers with a few honest statistics, and hand those to a Kalman filter.") as t:
            self.play(FadeOut(credit), run_time=0.5)
            self.play(LaggedStart(*[FadeIn(m, shift=UP * 0.2) for m in name], lag_ratio=0.7), run_time=t.get_remaining_duration())
        # Beat 12: green estimate traces the turn
        est = seg(singer, 0, 45, COLORS["xhat"], 7)
        with self.voiceover(text="Now the estimate bends with the turn, and it stays with the aircraft.") as t:
            self.play(Create(est, rate_func=linear), run_time=t.duration + 0.9)
        self.clear_stage()
