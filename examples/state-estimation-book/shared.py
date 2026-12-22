"""Visual building blocks reused across chapters (a bell curve, a state box, a robot icon).

When chapter 4 refers back to an idea from chapter 1, both should call the same function here,
so the viewer sees the same picture. Each function returns a mobject and never plays an animation.
"""
import numpy as np
from manim import *

from theme import COLORS, SYMBOLS


def bell_axes(x_max=10, width=11.0, height=3.6):
    """The shared 'position' axis that every belief in this book is drawn on."""
    return Axes(x_range=[0, x_max, 1], y_range=[0, 0.8, 0.2], x_length=width, y_length=height,
                axis_config={"include_ticks": False, "color": "#8B98A5", "stroke_width": 2},
                y_axis_config={"stroke_opacity": 0}, tips=False)


def bell(axes, mean, sd, color, fill=0.25):
    """A belief: centre is the best guess, width is the doubt, area is always one."""
    pdf = lambda x: np.exp(-0.5 * ((x - mean) / sd) ** 2) / (sd * np.sqrt(2 * np.pi))
    lo, hi = axes.x_range[0], axes.x_range[1]
    curve = axes.plot(pdf, x_range=[max(lo, mean - 4 * sd), min(hi, mean + 4 * sd), 0.05], color=color, stroke_width=4)
    return VGroup(axes.get_area(curve, color=color, opacity=fill), curve)
