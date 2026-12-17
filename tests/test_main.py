"""Fichas app tests. No database needed: the two database calls are swapped
for small fakes, so these run anywhere."""

import pytest
from fastapi.testclient import TestClient

from fichas import main

CARDS = {
    "word": {"id": 7, "kind": "word", "pt": "a casa", "en": "house",
             "lesson": "Lição 1", "audio": True, "total": 1},
    "pair": {"id": 20, "kind": "pair", "pt": "Alguém está aí?",
             "en": "Is someone there?", "lesson": "Lição 11", "audio": False,
             "total": 1},
}


@pytest.fixture
def client(monkeypatch, tmp_path):
    (tmp_path / "ppp" / "assets").mkdir(parents=True)
    (tmp_path / "ppp" / "assets" / "L01_001.mp3").write_bytes(b"fake mp3")
    (tmp_path.parent / "secret.txt").write_text("not for you")
    monkeypatch.setenv("AUDIO_DIR", str(tmp_path))
    paths = {7: "ppp/assets/L01_001.mp3", 8: "../secret.txt", 9: "ppp/assets/gone.mp3"}
    monkeypatch.setattr(main, "random_card", lambda kind: CARDS[kind])
    monkeypatch.setattr(main, "audio_path", lambda card_id: paths.get(card_id))
    return TestClient(main.app)


def test_healthz(client):
    assert client.get("/healthz").json() == {"status": "ok"}


def test_page(client):
    res = client.get("/")
    assert res.status_code == 200
    assert "<title>Fichas</title>" in res.text


def test_card_defaults_to_words(client):
    assert client.get("/api/card").json() == CARDS["word"]


def test_pair_card(client):
    card = client.get("/api/card?kind=pair").json()
    assert card == CARDS["pair"]
    assert card["audio"] is False


def test_unknown_kind(client):
    assert client.get("/api/card?kind=question").status_code == 422


def test_no_cards(client, monkeypatch):
    monkeypatch.setattr(main, "random_card", lambda kind: None)
    assert client.get("/api/card?kind=pair").status_code == 404


def test_kinds_need_both_sides_and_only_words_need_audio():
    assert set(main.KINDS) == {"word", "pair"}
    assert "segment_audio" in main.KINDS["word"]
    assert main.KINDS["pair"] == ""
    sql = main.COUNT_CARDS.format(extra=main.KINDS["pair"])
    assert "s.pt" in sql and "s.en" in sql


def test_audio(client):
    res = client.get("/api/audio/7")
    assert res.status_code == 200
    assert res.headers["content-type"] == "audio/mpeg"
    assert res.content == b"fake mp3"


def test_audio_missing(client):
    assert client.get("/api/audio/1").status_code == 404  # no audio row
    assert client.get("/api/audio/9").status_code == 404  # row, but no file


def test_audio_stays_in_folder(client):
    assert client.get("/api/audio/8").status_code == 404
