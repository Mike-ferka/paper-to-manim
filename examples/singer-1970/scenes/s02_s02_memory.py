"""Acceleration with a memory

From Singer (1970). Safe to edit by hand.
"""
import numpy as np
from manim import *

from theme import COLORS, SYMBOLS
from video_kit import *
import shared


class ManeuverMemory(ExplainerMixin, VoiceoverScene):
    def construct(self):
        ink = {"color": MUTED, "include_ticks": False, "stroke_width": 2}
        axes = Axes(x_range=[0, 10, 1], y_range=[-0.4, 1.4, 1], x_length=11, y_length=4, tips=False, axis_config=ink)
        tag = VGroup(txt("acceleration", size=26, color=COLORS["acc"]).next_to(axes, UP, buff=0.2).align_to(axes, LEFT), txt("time", size=26, color=MUTED).next_to(axes.c2p(10, 0), DOWN, buff=0.2).shift(LEFT * 0.4))
        smooth_step = lambda x: np.clip(x, 0, 1) ** 2 * (3 - 2 * np.clip(x, 0, 1))
        hold = lambda x: smooth_step(x - 2) - smooth_step((x - 6) / 2)
        flat = axes.plot(lambda x: 0.0 * x, x_range=[0, 10, 0.1], color=COLORS["acc"], stroke_width=6)
        push = axes.plot(hold, x_range=[0, 10, 0.1], color=COLORS["acc"], stroke_width=6)

        # Beat 1: axis with a flat acceleration line
        with self.voiceover(text="Flying straight at steady speed means zero acceleration, so any maneuver shows up as acceleration.") as t:
            self.play(Create(axes), FadeIn(tag), run_time=t.duration * 0.4)
            self.play(Create(flat), run_time=t.get_remaining_duration())
        # Beat 2: the line swells into a held push
        with self.voiceover(text="A turn is not an instant kick, because the pilot holds it for a while.") as t:
            self.play(Transform(flat, push), run_time=t.duration)
        # Beat 3: two close dots sit on the push
        later = ValueTracker(4.0)
        now = Dot(axes.c2p(3.5, 1), radius=0.12, color=INK)
        then = always_redraw(lambda: Dot(axes.c2p(later.get_value(), hold(later.get_value())), radius=0.12, color=COLORS["alpha"]))
        with self.voiceover(text="So if the target is accelerating now, it is probably still accelerating a moment later.") as t:
            self.play(FadeIn(now, scale=2), run_time=t.duration * 0.4)
            self.play(FadeIn(then, scale=2), run_time=t.duration * 0.3)
        # Beat 4: the second dot slides off the push
        with self.voiceover(text="Wait longer, and that link fades away.") as t:
            self.play(later.animate.set_value(9), run_time=t.duration)
        # Beat 5: the push is replaced by the correlation curve
        ca = Axes(x_range=[-60, 60, 20], y_range=[0, 1.1, 1], x_length=11, y_length=3.8, tips=False, axis_config=ink).shift(DOWN * 0.9)
        ticks = VGroup(*[txt(s, size=24, color=MUTED).next_to(ca.c2p(v, 0), DOWN, buff=0.2) for v, s in ((-60, "-60"), (0, "0"), (60, "60"))], txt("delay in seconds", size=24, color=MUTED).next_to(ca.c2p(32, 0), DOWN, buff=0.2))
        la = ValueTracker(np.log(1 / 25))
        grid = np.sort(np.concatenate([np.linspace(-60, 60, 121), np.linspace(-3, 3, 61)]))
        curve = always_redraw(lambda: shared.polyline([ca.c2p(x, np.exp(-np.exp(la.get_value()) * abs(x))) for x in grid], COLORS["acc"], 6))
        with self.voiceover(text="Singer draws the link as a curve that peaks at zero delay and falls away on both sides.") as t:
            self.play(FadeOut(now, then, flat, axes, tag), run_time=0.6)
            self.play(Create(ca), FadeIn(ticks), run_time=t.duration * 0.25)
            self.play(Create(curve), run_time=t.get_remaining_duration())
        # Beat 6: correlation formula writes in
        formula = eq("r(\\tau)", "=", "[[mvar]]", r"e^{-[[alpha]]|\tau|}", size=56).to_edge(UP, buff=0.55).to_edge(LEFT, buff=1.2)
        with self.voiceover(text="One number, alpha, sets how quickly the memory fades.") as t:
            self.play(Write(formula), run_time=t.duration)
        # Beat 7: the curve is wide
        case = lambda a, b: VGroup(txt(a, size=32), txt(b, size=26, color=COLORS["alpha"])).arrange(DOWN, buff=0.15).move_to([4.2, 2.7, 0])
        c1, c2, c3 = case("lazy turn", "about 60 seconds"), case("evasive maneuver", "about 20 seconds"), case("turbulence", "about 1 second")
        with self.voiceover(text="A lazy turn can last a minute, so its memory is long.") as t:
            self.play(FadeIn(c1), la.animate.set_value(np.log(1 / 60)), run_time=t.duration * 0.8)
        # Beat 8: the curve narrows
        with self.voiceover(text="An evasive maneuver lasts nearer twenty seconds, so the curve pulls in.") as t:
            self.play(FadeOut(c1), run_time=0.4)
            self.play(FadeIn(c2), la.animate.set_value(np.log(1 / 20)), run_time=t.duration * 0.7)
        # Beat 9: the curve becomes a spike
        with self.voiceover(text="Air turbulence forgets in about a second, which leaves only a thin spike.") as t:
            self.play(FadeOut(c2), run_time=0.4)
            self.play(FadeIn(c3), la.animate.set_value(0), run_time=t.duration * 0.7)
        # Beat 10: a slowly drifting acceleration path draws
        n, h = 480, 0.25
        w = np.random.default_rng(159).normal(size=n)

        def walk():
            r = np.exp(-np.exp(mem.get_value()) * h)
            a = np.empty(n)
            a[0] = w[0]
            for i in range(1, n):
                a[i] = r * a[i - 1] + np.sqrt(1 - r * r) * w[i]
            return a
        mem = ValueTracker(np.log(1 / 60))
        ma = Axes(x_range=[0, 120, 20], y_range=[-3, 3, 1], x_length=11.5, y_length=4.4, tips=False, axis_config=ink).shift(DOWN * 0.9)
        make = lambda: shared.polyline([ma.c2p(i * h, v) for i, v in enumerate(walk())], COLORS["acc"], 4)
        motion = make()
        mtag = txt("acceleration over two minutes", size=24, color=MUTED).next_to(ma, UP, buff=0.05).align_to(ma, LEFT).shift(RIGHT * 0.3)
        with self.voiceover(text="Here is what a long memory looks like as motion.") as t:
            self.play(FadeOut(ca, ticks, curve, formula, c3), run_time=0.5)
            self.play(Create(ma), FadeIn(mtag), run_time=0.7)
            self.play(Create(motion, rate_func=linear), run_time=t.get_remaining_duration())
        motion.add_updater(lambda m: m.become(make()))
        # Beat 11: the path turns jagged as alpha grows
        with self.voiceover(text="Now shorten the memory, and those slow drifts break up into nervous jitter.") as t:
            self.play(mem.animate.set_value(0), run_time=t.duration)
        # Beat 12: driving equation writes in
        recipe = eq(r"\dot{[[acc]]}", "=", "-", "[[alpha]]", "[[acc]]", "+", "w", size=60).to_edge(UP, buff=0.6)
        with self.voiceover(text="Both come from one recipe, where random noise feeds a value that keeps leaking back toward zero.") as t:
            self.play(Write(recipe), run_time=t.duration * 0.5)
            self.play(Indicate(recipe[6], scale_factor=1.6), run_time=t.duration * 0.2)
            self.play(Indicate(recipe[2:5], scale_factor=1.3), run_time=t.get_remaining_duration())
        self.clear_stage()
