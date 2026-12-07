"""POST /v1/audio/transcriptions (file, language) -> {"text": ...}. Loads the model lazily."""

from __future__ import annotations

import os
import tempfile
import threading
import time

from fastapi import FastAPI, File, Form, UploadFile

MODEL = os.environ.get("WHISPER_MODEL", "small")
THREADS = int(os.environ.get("WHISPER_THREADS", "6"))
app = FastAPI()
_model = None
_lock = threading.Lock()


def model():
    global _model
    with _lock:
        if _model is None:
            from faster_whisper import WhisperModel
            _model = WhisperModel(MODEL, device="cpu", compute_type="int8", cpu_threads=THREADS,
                                  download_root="/models")
        return _model


@app.get("/health")
def health():
    return {"status": "ok", "model": MODEL, "loaded": _model is not None}


@app.post("/v1/audio/transcriptions")
def transcribe(file: UploadFile = File(...), language: str = Form("")):
    with tempfile.NamedTemporaryFile(suffix="." + (file.filename or "a.webm").rsplit(".", 1)[-1]) as f:
        f.write(file.file.read())
        f.flush()
        started = time.time()
        segments, info = model().transcribe(f.name, language=language or None, vad_filter=True,
                                            beam_size=1)
        text = " ".join(s.text.strip() for s in segments).strip()
    return {"text": text, "language": info.language, "duration": info.duration,
            "seconds": round(time.time() - started, 2)}
