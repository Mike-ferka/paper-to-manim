"""Visual building blocks reused across chapters (a bell curve, a state box, a robot icon).

When chapter 4 refers back to an idea from chapter 1, both should call the same function here,
so the viewer sees the same picture. Each function returns a mobject and never plays an animation.
"""
import numpy as np
from manim import *

from theme import COLORS, SYMBOLS
from scipy.linalg import solve_discrete_are

H = np.array([[1.0, 0.0, 0.0]])
TRUTH = "#F2F4F6"


def phi(T, a):
    """Singer transition matrix, equation 13."""
    e = np.exp(-a * T)
    return np.array([[1, T, (a * T + np.expm1(-a * T)) / a**2], [0, 1, (1 - e) / a], [0, 0, e]])


def q(T, a, var):
    """Maneuver covariance, equation 19, integrated numerically so short steps stay accurate."""
    x, w = np.polynomial.legendre.leggauss(40)
    s, w = (x + 1) * T / 2, w * T / 2
    n = np.array([(a * s + np.expm1(-a * s)) / a**2, -np.expm1(-a * s) / a, np.exp(-a * s)])
    return 2 * a * var * (n * w) @ n.T


def steady(T, a, var, r):
    """Filtered covariance once the filter has settled."""
    p = solve_discrete_are(phi(T, a).T, H.T, q(T, a, var), np.array([[r]]))
    return p - p @ H.T @ H @ p / (p[0, 0] + r)


def run_filter(z, F, Q, r, P0):
    """Kalman filter on one coordinate; returns filtered positions."""
    n = len(F)
    h = np.zeros((1, n)); h[0, 0] = 1
    x = np.zeros(n); x[0], x[1] = z[1], z[1] - z[0]
    P, out = P0.copy(), [z[0], z[1]]
    for m in z[2:]:
        x, P = F @ x, F @ P @ F.T + Q
        k = (P @ h.T / (P[0, 0] + r)).ravel()
        x, P = x + k * (m - x[0]), P - np.outer(k, P[0])
        out.append(x[0])
    return np.array(out)


def ellipse(axes, cov, color, center=(0, 0), k=2.0, fill=0.25):
    """The k-sigma cloud of a 2x2 covariance."""
    root = np.linalg.cholesky(cov + 1e-9 * np.eye(2))  # varies smoothly, so morphs do not twist
    th = np.linspace(0, TAU, 80)
    pts = root @ np.array([np.cos(th), np.sin(th)]) * k
    m = VMobject(color=color, stroke_width=4, fill_color=color, fill_opacity=fill)
    m.set_points_as_corners([axes.c2p(center[0] + a, center[1] + b) for a, b in pts.T])
    return m


def polyline(pts, color, width=4):
    m = VMobject(color=color, stroke_width=width)
    m.set_points_as_corners([np.array([p[0], p[1], 0.0]) for p in pts])
    return m


LOG_T = np.linspace(-2, 2, 41)


def chart_axes():
    """Log-log performance chart: seconds between looks across, leftover share of radar variance up."""
    ax = Axes(x_range=[-2, 2, 1], y_range=[-2.5, 0, 0.5], x_length=6.6, y_length=4.8, tips=False,
              axis_config={"color": "#8B98A5", "stroke_width": 2, "include_ticks": False})
    ax.set_stroke(opacity=0)  # the built-in axes cross at log 0; draw the frame at the lower left instead
    a, b, c = ax.c2p(-2, 0.12), ax.c2p(-2, -2.5), ax.c2p(2, -2.5)
    ax.add(Line(b, a, color="#8B98A5", stroke_width=2), Line(b, c, color="#8B98A5", stroke_width=2))
    return ax.to_edge(LEFT, buff=1.5).shift(DOWN * 0.1)


def chart_ticks(ax):
    f = lambda s: Text(s, font_size=22, color="#8B98A5")
    xs = [f(s).next_to(ax.c2p(v, -2.5), DOWN, buff=0.15) for v, s in zip(range(-2, 3), ["0.01", "0.1", "1", "10", "100"])]
    ys = [f(s).next_to(ax.c2p(-2, v), LEFT, buff=0.15) for v, s in ((0, "1"), (-1, "0.1"), (-2, "0.01"))]
    return VGroup(*xs, *ys)


def chart_curve(ax, log_ratio, color, width=4, opacity=1.0):
    """Steady position variance over radar variance, for alpha = 0.1 per second."""
    y = [np.log10(steady(10**t, 0.1, 10**log_ratio, 1.0)[0, 0]) for t in LOG_T]
    pts = [(t, v) for t, v in zip(LOG_T, y) if v >= -2.5]
    return polyline([ax.c2p(*p) for p in pts], color, width).set_stroke(opacity=opacity)
