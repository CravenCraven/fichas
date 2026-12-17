"""Fichas: flashcards from corpus-db, with audio from the fsi-audio volume.

First version (Dec 17 2026): word cards only. A word card is a `word` row
that has Portuguese, English and an mp3. The page asks for one random card
at a time.

Two settings come from the environment:
* DATABASE_URL: where corpus-db is. On the cluster it's built from the
  corpus-db-app secret.
* AUDIO_DIR: where the fsi-audio volume is mounted. On the cluster, /audio.
"""

from __future__ import annotations

import os
from pathlib import Path

import psycopg
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

DEFAULT_URL = "postgresql://postgres:postgres@localhost:5432/corpus"
STATIC = Path(__file__).resolve().parent / "static"

# One random word card. A word only counts if it has both sides and audio.
RANDOM_CARD = """
SELECT s.id, s.pt, s.en, l.title
FROM segments s
JOIN lesson l ON l.id = s.lesson_id
WHERE s.kind = 'word'
  AND coalesce(s.pt, '') <> ''
  AND coalesce(s.en, '') <> ''
  AND EXISTS (SELECT 1 FROM segment_audio a WHERE a.segment_id = s.id)
ORDER BY random()
LIMIT 1
"""

# How many word cards there are, for the page to show.
COUNT_CARDS = """
SELECT count(*)
FROM segments s
WHERE s.kind = 'word'
  AND coalesce(s.pt, '') <> ''
  AND coalesce(s.en, '') <> ''
  AND EXISTS (SELECT 1 FROM segment_audio a WHERE a.segment_id = s.id)
"""

# The mp3 for one card. The path is relative to the fsi-audio volume.
AUDIO_PATH = """
SELECT path FROM segment_audio WHERE segment_id = %s ORDER BY id LIMIT 1
"""

app = FastAPI(title="Fichas")


def database_url() -> str:
    return os.environ.get("DATABASE_URL", DEFAULT_URL)


def audio_dir() -> Path:
    return Path(os.environ.get("AUDIO_DIR", "/audio"))


def random_card() -> dict | None:
    with psycopg.connect(database_url()) as conn:
        row = conn.execute(RANDOM_CARD).fetchone()
        (total,) = conn.execute(COUNT_CARDS).fetchone()
    if row is None:
        return None
    card_id, pt, en, lesson = row
    return {"id": card_id, "pt": pt, "en": en, "lesson": lesson, "total": total}


def audio_path(card_id: int) -> str | None:
    with psycopg.connect(database_url()) as conn:
        row = conn.execute(AUDIO_PATH, (card_id,)).fetchone()
    return row[0] if row else None


@app.get("/healthz")
def healthz() -> dict:
    """For Kubernetes: is the app up? Doesn't touch the database."""
    return {"status": "ok"}


@app.get("/")
def page() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/card")
def card() -> dict:
    found = random_card()
    if found is None:
        raise HTTPException(404, "no word cards in the database yet")
    return found


@app.get("/api/audio/{card_id}")
def audio(card_id: int) -> FileResponse:
    rel = audio_path(card_id)
    if rel is None:
        raise HTTPException(404, "this card has no audio")
    root = audio_dir().resolve()
    file = (root / rel).resolve()
    # Only serve files inside the audio folder, never ../ out of it.
    if not file.is_relative_to(root) or not file.is_file():
        raise HTTPException(404, "audio file not found")
    return FileResponse(file, media_type="audio/mpeg")


def run() -> None:
    """The `fichas` command: start the web server."""
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8000")))
