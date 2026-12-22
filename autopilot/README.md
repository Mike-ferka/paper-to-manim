# Autopilot

Runs paper-to-manim without an interactive agent. A **writer** model plans, scripts and codes. A **vision** model reads equation images and reviews one frame per sentence. The skill's own scripts still do the extraction, checks and rendering.

**Experimental.** Watch every video before you share it.

## Run it

```bash
printf '%s' 'YOUR_KEY' > /tmp/key        # the engine deletes this file as soon as it has read it
python autopilot/engine.py paper.pdf myproject --units 2,3 \
  --model deepseek/deepseek-v4.1-flash --key-file /tmp/key --max-usd 3
```

The default endpoint is the Vercel AI Gateway. Use `--base-url` for another OpenAI-compatible service that lists `pricing` under `/models`; without prices the spending limit cannot work, so the engine stops.

| Option | Default | |
|---|---|---|
| `--max-usd` | 5 | No new model call starts after this much is spent. One call can go slightly over |
| `--max-scenes` | 2 | Scenes per section |
| `--vision-model` | `deepseek/deepseek-v4.1-flash` | Must accept images |
| `--review-rounds` | 2 | 0 turns off the visual review |

## Compare models

The **Model test** workflow gives each model the same paper (`bench/gradient-descent.pdf`, written for this test) and reports scenes passed, retries, visual problems and cost.

1. In the repository, open **Settings > Secrets and variables > Actions** and add `AI_GATEWAY_API_KEY`.
2. Open **Actions > Model test > Run workflow**. The default limit is $3 per model.
3. Download the `comparison` artifact. Open `blind.html` and judge the videos before you read `key.txt`.

In a public repository, anyone signed in to GitHub can download the artifacts.

## Safety

Scene code is written by a model from a document someone else wrote. Gate 1 blocks file, network and system calls, but that is not a sandbox. Run documents you don't trust in a disposable container or virtual machine. Keep API keys out of the environment, as the workflow does.

## Test without a key

```bash
python autopilot/tests/mock_model.py 8123 &
printf x > /tmp/key
python autopilot/engine.py autopilot/bench/gradient-descent.pdf /tmp/mock --kind paper --units 2 \
  --model mock/writer --vision-model mock/vision --base-url http://127.0.0.1:8123/v1 --key-file /tmp/key --quality 480p
```
