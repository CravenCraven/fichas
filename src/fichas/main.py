"""Fichas: flashcards from corpus-db, with audio from the fsi-audio volume.

Two kinds of cards, picked on the page:
* word: a `word` row with Portuguese, English and an mp3 (1,519 cards).
* pair: a `pair` row with Portuguese and English. Pairs are full sentences
  from the grammar sections, and none of them has an mp3, so pair cards
  are text only.
The page asks for one random card of the chosen kind at a time.

Two settings come from the environment:
* DATABASE_URL: where corpus-db is. On the cluster it's built from the
  corpus-db-app secret.
* AUDIO_DIR: where the fsi-audio volume is mounted. On the cluster, /audio.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

import psycopg
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

DEFAULT_URL = "postgresql://postgres:postgres@localhost:5432/corpus"
STATIC = Path(__file__).resolve().parent / "static"

# What makes a row count as a card, per kind. Every card needs both sides.
# Words also need an mp3; pairs have none in the book, so they don't.
KINDS = {
    "word": "AND EXISTS (SELECT 1 FROM segment_audio a WHERE a.segment_id = s.id)",
    "pair": "",
}

CARDS_WHERE = """
WHERE s.kind = %(kind)s
  AND coalesce(s.pt, '') <> ''
  AND coalesce(s.en, '') <> ''
  {extra}
"""

# One random card of a kind, and whether it has an mp3 (the page hides
# the play button when it doesn't).
RANDOM_CARD = """
SELECT s.id, s.pt, s.en, l.title,
       EXISTS (SELECT 1 FROM segment_audio a WHERE a.segment_id = s.id)
FROM segments s
JOIN lesson l ON l.id = s.lesson_id
""" + CARDS_WHERE + """
ORDER BY random()
LIMIT 1
"""

# How many cards of a kind there are, for the page to show.
COUNT_CARDS = "SELECT count(*) FROM segments s" + CARDS_WHERE

# The mp3 for one card. The path is relative to the fsi-audio volume.
AUDIO_PATH = """
SELECT path FROM segment_audio WHERE segment_id = %s ORDER BY id LIMIT 1
"""

app = FastAPI(title="Fichas")


def database_url() -> str:
    return os.environ.get("DATABASE_URL", DEFAULT_URL)


def audio_dir() -> Path:
    return Path(os.environ.get("AUDIO_DIR", "/audio"))


def random_card(kind: str) -> dict | None:
    # `extra` only ever comes from KINDS above, never from the request.
    extra = KINDS[kind]
    params = {"kind": kind}
    with psycopg.connect(database_url()) as conn:
        row = conn.execute(RANDOM_CARD.format(extra=extra), params).fetchone()
        (total,) = conn.execute(COUNT_CARDS.format(extra=extra), params).fetchone()
    if row is None:
        return None
    card_id, pt, en, lesson, has_audio = row
    return {"id": card_id, "kind": kind, "pt": pt, "en": en, "lesson": lesson,
            "audio": has_audio, "total": total}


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
def card(kind: Literal["word", "pair"] = "word") -> dict:
    found = random_card(kind)
    if found is None:
        raise HTTPException(404, f"no {kind} cards in the database yet")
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
