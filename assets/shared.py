"""Visual building blocks reused across chapters (a bell curve, a state box, a robot icon).

When chapter 4 refers back to an idea from chapter 1, both should call the same function here,
so the viewer sees the same picture. Each function returns a mobject and never plays an animation.
"""
import numpy as np
from manim import *

from theme import COLORS, SYMBOLS
