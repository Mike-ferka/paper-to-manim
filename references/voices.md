# Voices

Set in `P/explainer.json` under `tts`. `check_env.py --project P` resolves `"auto"` once and stores it as `resolved`, so the voice never changes between chapters. To switch, set `provider` yourself and delete `resolved`. Every scene is then narrated again, and lengths change, so re-run the gates.

| provider | Cost | Needs | Notes |
|---|---|---|---|
| `kokoro` | free | `check_env.py --get-voice` (350 MB, once) | **Default.** Offline and natural, English. `voice`: `af_heart` (default), `af_bella`, `am_michael`, `am_fenrir`, `bf_emma` (British), `bm_george` (British) |
| `gtts` | free | internet | Google Translate voice. Accent through `tld` (`com`, `co.uk`, `com.au`, `co.in`), language through `lang` |
| `espeak` | free | espeak-ng | Offline and robotic. Drafts only |
| `say` | free | macOS | Offline; `voice` such as `"Samantha"` |
| `sapi` | free | Windows, `pip install pyttsx3` | Offline |
| `piper` | free | `pip install piper-tts` and a downloaded voice | Offline and natural. `python -m piper.download_voices en_US-lessac-medium`, then set `voice` to the full path of the downloaded `.onnx` file |
| `openai`, `azure`, `elevenlabs` | paid | `pip install "manim-voiceover[openai]"` (or the matching extra) and an API key | Best quality. Narration text is sent to that company |
| `silent` | free | ffmpeg | Timing only, for drafts |

Keys come from environment variables: `OPENAI_API_KEY`; `AZURE_SUBSCRIPTION_KEY` and `AZURE_SERVICE_REGION`; `ELEVEN_API_KEY`. Never write a key into the project. Ask before choosing a paid provider: every changed sentence is billed again.

gTTS also sends the narration to Google. If the document is confidential, use an offline voice.

- `speed`: 1.0 is normal, 0.5 to 2.0 allowed. Kokoro changes its pace while speaking; other voices are time-stretched.
- `voice` for `openai`: `alloy`, `nova`, `onyx` and so on; add `"model"` if needed.
- Another language: set `lang` (gTTS) or a matching `voice`, and write narration in that language. The word-count limits assume space-separated words.
- Recording your own voice: render with any provider, then replace the audio using the `.srt` timings, or see manim-voiceover's `RecorderService`.
