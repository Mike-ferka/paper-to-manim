"""How hard can it turn?

From Singer (1970). Safe to edit by hand.
"""
import numpy as np
from manim import *

from theme import COLORS, SYMBOLS
from video_kit import *
import shared

A, BASE = 4.6, -1.7  # half width on screen of the acceleration limit, height of the axis


class ManeuverStrength(ExplainerMixin, VoiceoverScene):
    def construct(self):
        p0, pm = ValueTracker(0.3), ValueTracker(0.15)
        at = lambda x, y=0.0: np.array([x, BASE + y, 0])
        sigma = lambda: A * np.sqrt((1 + 4 * pm.get_value() - p0.get_value()) / 3)

        def spike(x, prob):
            top = at(x, 5 * prob)
            return VGroup(Line(at(x), top, color=COLORS["acc"], stroke_width=8), Triangle(color=COLORS["acc"], fill_opacity=1).scale(0.13).move_to(top))
        center = always_redraw(lambda: spike(0, p0.get_value()))
        sides = always_redraw(lambda: VGroup(spike(-A, pm.get_value()), spike(A, pm.get_value())))
        slab = always_redraw(lambda: Polygon(at(-A), at(A), at(A, 1.6 * (1 - p0.get_value() - 2 * pm.get_value())), at(-A, 1.6 * (1 - p0.get_value() - 2 * pm.get_value())),
                                             color=COLORS["acc"], fill_opacity=0.25, stroke_width=2))

        # Beat 1: acceleration axis appears
        axis = VGroup(Line(at(-6), at(6), color=MUTED, stroke_width=2), txt("no acceleration", size=22, color=MUTED).move_to(at(0, -0.92)))
        with self.voiceover(text="Next, we ask how strong a maneuver can be.") as t:
            self.play(Create(axis[0]), FadeIn(axis[1]), run_time=t.duration)
        # Beat 2: walls rise at both limits
        walls = VGroup(*[DashedLine(at(s * A), at(s * A, 2.6), color=MUTED) for s in (-1, 1)])
        lim = VGroup(eq("-[[amax]]", size=40).next_to(at(-A), DOWN, buff=0.75), eq("[[amax]]", size=40).next_to(at(A), DOWN, buff=0.75))
        with self.voiceover(text="Every vehicle has a limit, so its acceleration stays between two walls.") as t:
            self.play(Create(walls), FadeIn(lim), run_time=t.duration)
        # Beat 3: center spike grows
        l0 = eq("[[pzero]]", size=40).add_updater(lambda m: m.move_to(at(0.5, 5 * p0.get_value())))
        with self.voiceover(text="Part of the time the target simply flies straight, which puts a spike at zero.") as t:
            self.play(GrowFromEdge(center, DOWN), FadeIn(l0), run_time=t.duration * 0.7)
        # Beat 4: side spikes grow
        ls = VGroup(eq("[[pmax]]", size=40), eq("[[pmax]]", size=40))
        ls[0].add_updater(lambda m: m.move_to(at(-A - 0.85, 5 * pm.get_value())))
        ls[1].add_updater(lambda m: m.move_to(at(A + 0.85, 5 * pm.get_value())))
        with self.voiceover(text="Sometimes the pilot turns as hard as possible, which adds a spike at each wall.") as t:
            self.play(GrowFromEdge(sides, DOWN), FadeIn(ls), run_time=t.duration * 0.7)
        # Beat 5: slab fills in
        with self.voiceover(text="Everything in between is treated as equally likely, so it becomes a flat slab.") as t:
            self.play(FadeIn(slab), run_time=t.duration * 0.7)
        # Beat 6: spread markers slide out from zero
        spread = always_redraw(lambda: DoubleArrow(at(-sigma(), -0.38), at(sigma(), -0.38), buff=0, color=COLORS["mvar"], stroke_width=6, tip_length=0.22))
        with self.voiceover(text="How far this picture spreads out from zero is the maneuver variance.") as t:
            self.play(GrowFromCenter(spread), run_time=t.duration * 0.8)
        # Beat 7: variance formula writes in
        formula = eq("[[mvar]]", "=", r"\frac{[[amax]]^{2}}{3}", r"\left(1 + 4[[pmax]] - [[pzero]]\right)", size=54).to_edge(UP, buff=0.6)
        with self.voiceover(text="All of it collapses into one short formula.") as t:
            self.play(Write(formula), run_time=t.duration)
        # Beat 8: side spikes rise and markers move out
        with self.voiceover(text="Make full turns more likely, and the spread moves outward.") as t:
            self.play(pm.animate.set_value(0.32), run_time=t.duration)
        # Beat 9: center spike rises and markers move in
        with self.voiceover(text="Make straight flight more likely instead, and the spread shrinks.") as t:
            self.play(pm.animate.set_value(0.08), p0.animate.set_value(0.65), run_time=t.duration)
        # Beat 10: example values set in, walls labelled
        g4 = VGroup(txt("-4 g", size=30).move_to(lim[0]), txt("4 g", size=30).move_to(lim[1]))
        with self.voiceover(text="The paper's example is an aircraft that can pull four g, and spends half its time flying straight.") as t:
            self.play(FadeOut(lim), run_time=0.5)
            self.play(FadeIn(g4), pm.animate.set_value(0.10), p0.animate.set_value(0.50), run_time=t.duration * 0.6)
        # Beat 11: markers settle and are labelled
        ans = txt("2.2 g", size=34, color=COLORS["mvar"]).move_to(at(2.5, -0.85))
        with self.voiceover(text="Its typical maneuver works out to a little over two g.") as t:
            self.play(FadeIn(ans, shift=LEFT * 0.3), Indicate(formula[0], scale_factor=1.4), run_time=t.duration * 0.8)
        # Beat 12: the picture clears to the two symbols
        pair = VGroup(*[VGroup(eq(f"[[{k}]]", size=110), txt(s, size=32, color=MUTED)).arrange(DOWN, buff=0.5) for k, s in (("mvar", "how hard"), ("alpha", "how long"))]).arrange(RIGHT, buff=3.2, aligned_edge=DOWN)
        with self.voiceover(text="So two numbers describe the pilot, how hard the turns are, and how long they last.") as t:
            self.clear_stage()
            self.play(LaggedStart(*[FadeIn(m, shift=UP * 0.3) for m in pair], lag_ratio=0.8), run_time=t.get_remaining_duration() * 0.8)
        self.clear_stage()
