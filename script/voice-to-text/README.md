# Voice-to-text for the language tutor (whisper.cpp)

Offline speech recognition used by `../stt.py` to transcribe speaking exercises and voice messages.

| Path | What | In git |
|---|---|---|
| `models/ggml-large-v3-turbo.bin` | multilingual "large-v3-turbo" model, 1.6 GB - hears French articles and elisions that "small" gets wrong, a few seconds per short clip | no - `sh ../../setup/download_models.sh whisper` |
| `whisper.cpp/build/bin/whisper-cli` | the recognizer, built for the machine that runs it (the Claude desktop workspace is Linux; a Mac build won't run there) | no - `sh ../../setup/build_whisper.sh` |

`stt.py` picks the best model present (large-v3-turbo > medium > small > base > tiny): add `ggml-base.bin` for speed or `ggml-large-v3-turbo.bin` (1.6 GB) for accuracy - it hears French articles and elisions that small gets wrong (huggingface.co/ggerganov/whisper.cpp). Without whisper.cpp it can also use `faster-whisper` (`pip install faster-whisper`).

## Use

```
python3 ../stt.py --check
python3 ../stt.py --lang fr path/to/recording.m4a
```

It prints JSON: the transcript, per-word confidence and the low-confidence words (likely pronunciation trouble spots).
