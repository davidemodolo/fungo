# 0007: Embeddings and speech to text

Status: accepted for embeddings, provisional for speech to text.

## Embeddings
Qwen3-Embedding-0.6B (Q8_0 GGUF) on the official llama.cpp server image, CPU only
(`--embeddings --pooling last`), about 1 GB of RAM measured. Multilingual, so Italian works.
Vectors are stored as float32 blobs in SQLite and searched by brute force: the memory is a few
hundred chunks, so an index would add a dependency for nothing.

## Speech to text
faster-whisper with the `small` model, int8, CPU, behind a tiny FastAPI that exposes
`/v1/audio/transcriptions`. The plan wanted a comparison with whisper.cpp on five Italian voice
notes recorded by the user: that comparison has not been done. Until then `WHISPER_MODEL` is a
setting (`base` is faster, `medium` more accurate).

## Consequences
Voice quality in Italian on this CPU is unmeasured. Record five voice notes and compare models
before relying on it.
