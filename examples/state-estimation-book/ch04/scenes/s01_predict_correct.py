"""Predict, then correct

Unit: ch04-the-kalman-filter. Generated from storyboard.json; safe to edit by hand.
"""
from manim import *

from theme import COLORS, SYMBOLS
from video_kit import *
import shared


class PredictCorrect(ExplainerMixin, VoiceoverScene):
    def construct(self):
        axes = self.persist(shared.bell_axes(x_max=14, width=12.4).to_edge(DOWN, buff=1.1))
        mean, sd = ValueTracker(1.8), ValueTracker(1.0)
        est = always_redraw(lambda: shared.bell(axes, mean.get_value(), sd.get_value(), COLORS["xhat"], fill=0.35))
        noise, drift = 0.8, 0.75

        def predict(step, secs):
            wide = np.sqrt(sd.get_value() ** 2 + drift**2)
            self.play(mean.animate.set_value(mean.get_value() + step), sd.animate.set_value(wide), run_time=secs)

        def correct(z, secs, *extra):
            p = sd.get_value() ** 2
            gain = p / (p + noise**2)
            self.play(mean.animate.set_value(mean.get_value() + gain * (z - mean.get_value())),
                      sd.animate.set_value(np.sqrt((1 - gain) * p)), *extra, run_time=secs)

        # Beat 1: estimate curve appears on a track
        with self.voiceover(text="The Kalman filter tracks something that will not sit still, such as a robot or an aircraft.") as tracker:
            self.play(Create(axes), run_time=1)
            self.play(FadeIn(est), run_time=tracker.get_remaining_duration())

        # Beat 2: estimate is labelled
        label = eq("[[xhat]]").next_to(axes.c2p(1.8, 0), DOWN, buff=0.2)
        with self.voiceover(text="It begins with a guess, drawn as the same bell curve we used for blending.") as tracker:
            self.play(Write(label), run_time=tracker.duration * 0.4)
            self.play(Circumscribe(est, color=COLORS["xhat"]), run_time=tracker.get_remaining_duration())

        # Beat 3: estimate slides right
        step = txt("predict", size=36, color=MUTED).to_edge(UP, buff=0.7)
        with self.voiceover(text="First comes the prediction, which pushes the curve forward along the track.") as tracker:
            self.play(FadeIn(step), FadeOut(label), run_time=0.7)
            self.play(mean.animate.set_value(4.2), run_time=tracker.get_remaining_duration())

        # Beat 4: estimate widens and flattens
        with self.voiceover(text="Moving adds uncertainty, so the curve also spreads out and sinks.") as tracker:
            self.play(sd.animate.set_value(1.25), run_time=tracker.duration)

        # Beat 5: measurement curve drops in
        z = ValueTracker(5.4)
        meas = always_redraw(lambda: shared.bell(axes, z.get_value(), noise, COLORS["zk"], fill=0.2))
        with self.voiceover(text="Then a sensor reports where it thinks the object is.") as tracker:
            self.play(FadeIn(meas, shift=DOWN), run_time=tracker.duration)

        # Beat 6: both curves pulse together
        with self.voiceover(text="This is exactly the two sensor problem from chapter two.") as tracker:
            self.play(Circumscribe(VGroup(est[1], meas[1]).copy(), color=COLORS["gain"], time_width=0.6), run_time=tracker.duration)

        # Beat 7: gain formula writes in
        formula = self.persist(eq("[[gain]]", "=", r"\frac{[[pvar]]}{[[pvar]] + [[noise_r]]}", size=52).to_corner(UR, buff=0.7))
        with self.voiceover(text="The gain is the best weight again, with the prediction playing the first sensor.") as tracker:
            self.play(Write(formula), run_time=tracker.duration)

        # Beat 8: estimate slides toward measurement and sharpens
        step2 = txt("correct", size=36, color=MUTED).move_to(step)
        with self.voiceover(text="Correcting pulls the estimate toward the measurement, and makes it narrow again.") as tracker:
            self.play(FadeOut(step), run_time=0.4)
            correct(5.4, tracker.get_remaining_duration(), FadeIn(step2))

        # Beat 9: one full cycle plays
        with self.voiceover(text="Now the cycle repeats, with a prediction that widens and a correction that sharpens.") as tracker:
            self.play(FadeOut(step2, meas), run_time=0.5)
            predict(2.2, tracker.duration * 0.4)
            z.set_value(7.9)
            self.play(FadeIn(meas), run_time=0.4)
            correct(7.9, tracker.get_remaining_duration())

        # Beat 10: another full cycle plays
        with self.voiceover(text="Each pass leaves the curve a little more certain than the last one.") as tracker:
            self.play(FadeOut(meas), run_time=0.4)
            predict(2.0, tracker.duration * 0.4)
            z.set_value(9.6)
            self.play(FadeIn(meas), run_time=0.4)
            correct(9.6, tracker.get_remaining_duration())

        # Beat 11: a third cycle ends with the same shape
        with self.voiceover(text="After a few rounds the widening and the sharpening cancel out.") as tracker:
            self.play(FadeOut(meas), run_time=0.4)
            predict(1.8, tracker.duration * 0.4)
            z.set_value(11.5)
            self.play(FadeIn(meas), run_time=0.4)
            correct(11.5, tracker.get_remaining_duration())

        # Beat 12: gain formula is boxed
        with self.voiceover(text="The gain stops changing, and the filter has learned how much to trust its sensor.") as tracker:
            self.play(FadeOut(meas), run_time=0.5)
            self.play(Create(SurroundingRectangle(formula, color=COLORS["gain"], buff=0.2, corner_radius=0.1)), run_time=tracker.get_remaining_duration())
        self.clear_stage()
