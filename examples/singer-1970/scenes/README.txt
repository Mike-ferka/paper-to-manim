Edit any scene, then render it from this folder:
  manim -qh --disable_caching s02_s01_target_turns.py TargetTurns
  manim -qh --disable_caching s02_s02_memory.py ManeuverMemory
  manim -qh --disable_caching s02_s03_strength.py ManeuverStrength
  manim -qh --disable_caching s03_s01_step.py OneStep
  manim -qh --disable_caching s04_s01_cloud.py PredictCorrect
  manim -qh --disable_caching s05_s01_chart.py PerformanceChart
  manim -qh --disable_caching s06_s01_rate.py FasterRadar

Needs manim, manim-voiceover, LaTeX and ffmpeg, and for the default voice kokoro-onnx plus its model files (check_env.py --get-voice). The voice is set in explainer.json, colors in theme.py.
