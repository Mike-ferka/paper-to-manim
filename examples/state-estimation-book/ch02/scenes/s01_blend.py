"""Blending two sensors

Unit: ch02-combining-two-guesses. Generated from storyboard.json; safe to edit by hand.
"""
from manim import *

from theme import COLORS, SYMBOLS
from video_kit import *
import shared

M1, S1, M2, S2 = 3.0, 1.3, 6.2, 0.8


def blend_sd(k):
    return np.sqrt((1 - k) ** 2 * S1**2 + k**2 * S2**2)


class BlendTwoSensors(ExplainerMixin, VoiceoverScene):
    def construct(self):
        axes = self.persist(shared.bell_axes().to_edge(DOWN, buff=1.1))
        c1 = shared.bell(axes, M1, S1, COLORS["z1"])
        c2 = shared.bell(axes, M2, S2, COLORS["z2"])

        # Beat 1: both bell curves rise from one shared axis
        with self.voiceover(text="Two sensors measure the position of the same robot, and they do not agree.") as tracker:
            self.play(Create(axes), run_time=1)
            self.play(GrowFromEdge(c1, DOWN), GrowFromEdge(c2, DOWN), run_time=tracker.get_remaining_duration())

        # Beat 2: first curve is highlighted and labelled
        with self.voiceover(text="The first sensor is vague, so its bell curve is low and wide.") as tracker:
            l1 = eq("[[z1]]").next_to(axes.c2p(M1, 0), DOWN, buff=0.25)
            self.play(FadeIn(l1, shift=UP * 0.3), Indicate(c1, scale_factor=1.05, color=COLORS["z1"]), run_time=tracker.duration)

        # Beat 3: second curve is highlighted and labelled
        with self.voiceover(text="The second sensor is sharp, so its curve is tall and narrow.") as tracker:
            l2 = eq("[[z2]]").next_to(axes.c2p(M2, 0), DOWN, buff=0.25)
            self.play(FadeIn(l2, shift=UP * 0.3), Indicate(c2, scale_factor=1.05, color=COLORS["z2"]), run_time=tracker.duration)

        # Beat 4: first curve dims and returns
        with self.voiceover(text="We could pick a favorite, but throwing away a measurement wastes real information.") as tracker:
            self.play(c1.animate(rate_func=there_and_back).set_opacity(0.05), run_time=tracker.duration)

        # Beat 5: blend marker appears and an arrow points across
        k = ValueTracker(0.35)
        x = lambda: M1 + k.get_value() * (M2 - M1)
        marker = always_redraw(lambda: Triangle(color=COLORS["xhat"], fill_opacity=1).scale(0.14).next_to(axes.c2p(x(), 0), DOWN, buff=0.04))
        path = Arrow(axes.c2p(M1, 0.06), axes.c2p(M2, 0.06), buff=0, color=COLORS["xhat"], stroke_width=5)
        with self.voiceover(text="Instead, we start at the first reading and slide part of the way toward the second.") as tracker:
            self.play(GrowArrow(path), run_time=tracker.duration * 0.6)
            self.play(FadeIn(marker), FadeOut(path), run_time=tracker.get_remaining_duration())

        # Beat 6: blend equation writes in at the top
        blend_eq = self.persist(eq("[[xhat]]", "=", "[[z1]]", "+", "[[gain]]", r"([[z2]] - [[z1]])", size=54).to_edge(UP, buff=0.7))
        with self.voiceover(text="One number, the weight, decides how far we slide.") as tracker:
            self.play(Write(blend_eq), FadeOut(l1, l2), run_time=tracker.duration * 0.6)
            self.play(Indicate(blend_eq[4], scale_factor=1.6, color=COLORS["gain"]), run_time=tracker.get_remaining_duration())

        # Beat 7: marker sits left, weight readout shows zero
        num = DecimalNumber(k.get_value(), num_decimal_places=2, font_size=44, color=COLORS["gain"])
        tag = eq("[[gain]] =", size=44).next_to(blend_eq, DOWN, buff=0.4).shift(LEFT * 0.6)
        num.add_updater(lambda m: m.set_value(k.get_value()).next_to(tag, RIGHT, buff=0.2))
        with self.voiceover(text="At zero, the blend sits exactly on the first reading and ignores the second.") as tracker:
            self.play(FadeIn(tag, num), run_time=0.8)
            self.play(k.animate.set_value(0), run_time=tracker.get_remaining_duration())

        # Beat 8: marker travels to the second mean while the readout climbs to one
        with self.voiceover(text="At one, it jumps all the way over and trusts only the second.") as tracker:
            self.play(k.animate.set_value(1), run_time=tracker.duration)

        # Beat 9: marker returns and the blended curve grows around it
        blend = always_redraw(lambda: shared.bell(axes, x(), blend_sd(k.get_value()), COLORS["xhat"], fill=0.35))
        with self.voiceover(text="Every weight in between is a compromise, and the blend has its own bell curve.") as tracker:
            self.play(k.animate.set_value(0.3), run_time=tracker.duration * 0.5)
            self.play(FadeIn(blend), run_time=tracker.get_remaining_duration())

        # Beat 10: weight sweeps and the blended curve stretches
        with self.voiceover(text="Watch its height as the weight changes, because a taller curve means less doubt.") as tracker:
            self.play(k.animate.set_value(0.95), run_time=tracker.duration)

        # Beat 11: blend settles at the best weight
        best = S1**2 / (S1**2 + S2**2)
        with self.voiceover(text="Near the sharper sensor, the blend becomes taller than either curve we started with.") as tracker:
            self.play(k.animate.set_value(best), run_time=tracker.duration)

        # Beat 12: readout leaves and the blend is outlined
        with self.voiceover(text="Two imperfect guesses have combined into one that is better than both.") as tracker:
            self.play(FadeOut(tag, num, marker), c1.animate.set_opacity(0.12), c2.animate.set_opacity(0.12), run_time=tracker.duration * 0.6)
            self.play(Circumscribe(blend, color=COLORS["xhat"]), run_time=tracker.get_remaining_duration())
        self.clear_stage()
