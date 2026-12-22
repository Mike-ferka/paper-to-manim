"""Finding the best weight

Unit: ch02-combining-two-guesses. Generated from storyboard.json; safe to edit by hand.
"""
from manim import *

from theme import COLORS, SYMBOLS
from video_kit import *
import shared


class BestWeight(ExplainerMixin, VoiceoverScene):
    def construct(self):
        v1, v2 = ValueTracker(1.5), ValueTracker(0.8)
        cost = lambda k: (1 - k) ** 2 * v1.get_value() + k**2 * v2.get_value()
        best = lambda: v1.get_value() / (v1.get_value() + v2.get_value())

        # Beat 1: question equation for the weight appears
        question = eq("[[gain]]", r"= \; ?", size=96)
        with self.voiceover(text="How do we find the weight that leaves the least doubt?") as tracker:
            self.play(Write(question), run_time=tracker.duration)

        # Beat 2: axes are drawn as the question leaves
        axes = Axes(x_range=[0, 1, 0.25], y_range=[0, 2.6, 0.5], x_length=6.2, y_length=4.6, tips=False,
                    axis_config={"color": MUTED, "include_ticks": False}).to_edge(LEFT, buff=1.3).shift(DOWN * 0.1)
        xl = eq("[[gain]]", size=42).next_to(axes.x_axis, RIGHT, buff=0.2)
        yl = eq("[[pvar]]([[gain]])", size=42).next_to(axes.y_axis, UP, buff=0.15)
        graph_frame = self.persist(VGroup(axes, xl, yl))
        with self.voiceover(text="Let us draw the variance of the blend for every possible weight.") as tracker:
            self.play(FadeOut(question), run_time=0.6)
            self.play(Create(axes), FadeIn(xl, yl), run_time=tracker.get_remaining_duration())

        # Beat 3: parabola is traced left to right
        draw = lambda: axes.plot(cost, x_range=[0, 1, 0.02], color=COLORS["pvar"], stroke_width=6)
        parabola = draw()
        with self.voiceover(text="The shape is a parabola, high at both ends and low in the middle.") as tracker:
            self.play(Create(parabola), run_time=tracker.duration)
        parabola.add_updater(lambda m: m.become(draw()))

        # Beat 4: dot appears at the left end with a label
        k = ValueTracker(0)
        dot = always_redraw(lambda: Dot(axes.c2p(k.get_value(), cost(k.get_value())), radius=0.12, color=COLORS["gain"]))
        left = eq("[[var1]]", size=42).next_to(axes.c2p(0, 1.5), LEFT, buff=0.2)
        with self.voiceover(text="On the left we trust only the first sensor, so we keep all of its spread.") as tracker:
            self.play(FadeIn(dot, scale=2), run_time=tracker.duration * 0.5)
            self.play(Write(left), run_time=tracker.get_remaining_duration())

        # Beat 5: dot rolls to the right end with a label
        right = eq("[[var2]]", size=42).next_to(axes.c2p(1, 0.8), RIGHT, buff=0.2)
        with self.voiceover(text="On the right we trust only the second sensor, and keep all of its spread instead.") as tracker:
            self.play(k.animate.set_value(1), run_time=tracker.duration * 0.6)
            self.play(Write(right), run_time=tracker.get_remaining_duration())

        # Beat 6: dot rolls down to the minimum
        with self.voiceover(text="Somewhere between them, the curve touches its lowest point.") as tracker:
            self.play(k.animate.set_value(best()), run_time=tracker.duration)

        # Beat 7: tangent line rotates until it is level
        p = axes.c2p(best(), cost(best()))
        tangent = Line(LEFT * 1.3, RIGHT * 1.3, color=COLORS["gain"], stroke_width=4).move_to(p)
        level = tangent.copy()
        tangent.rotate(-0.6, about_point=p)
        with self.voiceover(text="At that point the slope is flat, and that is the condition we solve.") as tracker:
            self.play(Create(tangent), run_time=tracker.duration * 0.35)
            self.play(Transform(tangent, level), run_time=tracker.get_remaining_duration())

        # Beat 8: formula for the weight writes in
        formula = self.persist(eq("[[gain]]", "=", r"\frac{[[var1]]}{[[var1]] + [[var2]]}", size=64).to_edge(RIGHT, buff=0.8).shift(UP * 0.4))
        with self.voiceover(text="The answer is the first variance divided by the sum of both variances.") as tracker:
            self.play(FadeOut(left, right, tangent), run_time=0.6)
            self.play(Write(formula), run_time=tracker.get_remaining_duration())

        # Beat 9: left side of the parabola lifts
        k.add_updater(lambda m: m.set_value(best()))
        with self.voiceover(text="Now suppose the first sensor gets worse, so its variance grows.") as tracker:
            self.add(k)
            self.play(v1.animate.set_value(2.0), Indicate(formula[2], color=COLORS["var1"]), run_time=tracker.duration)

        # Beat 10: dot follows the moving minimum
        with self.voiceover(text="The lowest point slides right, which gives more trust to the second sensor.") as tracker:
            self.play(v1.animate.set_value(2.5), run_time=tracker.duration)

        # Beat 11: parabola drops and minimum returns left
        with self.voiceover(text="If the first sensor improves instead, the best weight slides back to the left, and we lean on that sensor again.") as tracker:
            self.play(v1.animate.set_value(0.4), run_time=tracker.duration)

        # Beat 12: formula is boxed as the graph fades
        with self.voiceover(text="The formula simply leans toward whichever sensor has earned more trust.") as tracker:
            parabola.clear_updaters()
            self.play(FadeOut(graph_frame, parabola, dot), formula.animate.scale(1.2).move_to(ORIGIN), run_time=tracker.duration * 0.55)
            self.play(Create(SurroundingRectangle(formula, color=COLORS["gain"], buff=0.35, corner_radius=0.15)), run_time=tracker.get_remaining_duration())
