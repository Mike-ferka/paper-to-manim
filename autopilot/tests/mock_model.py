#!/usr/bin/env python3
"""A fake model server with scripted mistakes, to test engine.py without a key or cost.   mock_model.py PORT

It sends broken JSON, then a storyboard that fails the linter, then a good one; code with text off screen, then fixed code;
and one serious review problem, then none.
"""
import json, re, sys
from http.server import BaseHTTPRequestHandler, HTTPServer

SAY = ["Picture a ball resting on the side of a smooth round bowl.", "Each step of the method moves the ball a little way downhill.",
       "The size of that step is the only thing we get to choose.", "Take a tiny step, and the ball creeps toward the bottom very slowly, one small nudge at a time.",
       "Take a larger step, and it gets there in only a few moves, without wasting any effort.", "But push the step too far, and the ball jumps clean over the bottom.",
       "It lands on the other side, still closer than it was before, so the method still works.", "Push it further still, and every jump lands higher than the last.",
       "There is a sharp line between settling down and flying away.", "Steeper bowls move that line, because the same step carries more force.",
       "So the steepness of the bowl sets the largest step we can trust.", "Stay under that limit, and the ball always finds its way home."]
seen = {}


def storyboard(bad):
    beats = [{"say": s, "action": "the ball moves along the curve", "enter": ["curve", "ball"] if i == 0 else [], "uses": ["curve", "ball"] if i else [], "exit": []} for i, s in enumerate(SAY)]
    if bad:
        beats[3]["say"] = "Take $\\eta$ small. Then it is slow."
    return {"scenes": [{"id": "s01_bowl", "class_name": "Bowl", "title": "A ball in a bowl", "concept": "bowl", "persistent": ["curve"], "beats": beats}]}


def plan(user, bad):
    unit = re.search(r"Unit id: (\S+)", user)[1]
    return {"glossary": [{"id": "eta", "latex": "\\eta", "spoken": "the step size", "meaning": "how far each update moves", "unit": unit}],
            "concepts": {"count_reason": "test", "concepts": [{"id": "bowl", "title": "Bowl", "motion_type": "geometry", "equations": [], "glossary": ["eta"],
                         "why_motion": "As the step grows, you see the ball creep, settle, then fly out"}], "skipped": []},
            "storyboard": storyboard(bad)}


def scene(bad):
    body = "\n".join(f"        with self.voiceover(text={s!r}) as t:\n            self.play(x.animate.set_value({(-1) ** i * (1.7 - 0.12 * i):.2f}), run_time=t.duration)" for i, s in enumerate(SAY[1:]))
    off = "RIGHT * 7" if bad else "UP * 2.6"
    return f'''from manim import *
from theme import COLORS, SYMBOLS
from video_kit import *
import shared


class Bowl(ExplainerMixin, VoiceoverScene):
    def construct(self):
        ax = Axes(x_range=[-2, 2], y_range=[0, 4], x_length=9, y_length=5, axis_config={{"color": MUTED, "include_ticks": False}}).shift(DOWN * 0.5)
        x = ValueTracker(1.8)
        curve = ax.plot(lambda v: v * v, color=INK)
        ball = always_redraw(lambda: Dot(ax.c2p(x.get_value(), x.get_value() ** 2), radius=0.14, color=COLORS["eta"]))
        tag = self.persist(eq("[[eta]]", size=60).move_to({off}))
        with self.voiceover(text={SAY[0]!r}) as t:
            self.play(Create(ax), Create(curve), FadeIn(ball, tag), run_time=t.duration)
{body}
        self.clear_stage()
'''


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, obj):
        b = json.dumps(obj).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        self.send({"data": [{"id": i, "pricing": {"input": "0.0000003", "output": "0.0000012"}} for i in ("mock/writer", "mock/vision")]})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        sysmsg, user = body["messages"][0]["content"], body["messages"][1]["content"]
        image = isinstance(user, list)
        user = user[0]["text"] if image else user
        kind = "tex" if sysmsg.startswith("You transcribe") else "review" if sysmsg.startswith("You review") else "plan" if sysmsg.startswith("You plan") else "code"
        assert image == (kind in ("tex", "review")), "images go only to the vision stages"
        n = seen[kind] = seen.get(kind, 0) + 1
        if kind == "tex":
            r = "$$x_{k+1} = x_k - \\eta \\nabla f(x_k)$$"
        elif kind == "plan":
            r = "```json\n{\"glossary\": [}\n```" if n == 1 else "```json\n" + json.dumps(plan(user, n == 2)) + "\n```"
        elif kind == "review":
            r = "```json\n" + json.dumps({"problems": [{"beat": 2, "severity": "serious", "problem": "label is far from the ball", "fix": "move it"}] if n == 1 else []}) + "\n```"
        else:
            r = "Here it is:\n```python\n" + scene(n == 1) + ("# revised\n" if "reviewer looked" in user else "") + "```"
        self.send({"choices": [{"message": {"content": r}, "finish_reason": "stop"}], "usage": {"prompt_tokens": len(str(body)) // 4, "completion_tokens": len(r) // 4}})


HTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()
