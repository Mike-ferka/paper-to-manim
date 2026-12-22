# Example: a scanned paper from 1970

Scene source and transcript for a 7-minute video explaining:

> R. A. Singer, "Estimating Optimal Tracking Filter Performance for Manned Maneuvering Targets," *IEEE Transactions on Aerospace and Electronic Systems*, vol. AES-6, no. 4, pp. 473-483, July 1970.

The paper is not included, because it is under copyright. Find it through IEEE Xplore.

The trackers, curves and prediction fan are computed from the paper's equations in `scenes/shared.py`. The uncertainty-cloud scene uses made-up values, chosen so the effect is easy to see.

To render a scene:

```bash
cd examples/singer-1970/scenes
manim -qh --disable_caching s04_s01_cloud.py PredictCorrect
```

`scenes/README.txt` lists the command for each scene. The voice needs `check_env.py --get-voice` first.
