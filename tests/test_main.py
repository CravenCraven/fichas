"""Fichas app tests. No database needed: the two database calls are swapped
for small fakes, so these run anywhere."""

import pytest
from fastapi.testclient import TestClient

from fichas import main

CARD = {"id": 7, "pt": "a casa", "en": "house", "lesson": "Lição 1", "total": 1}


@pytest.fixture
def client(monkeypatch, tmp_path):
    (tmp_path / "ppp" / "assets").mkdir(parents=True)
    (tmp_path / "ppp" / "assets" / "L01_001.mp3").write_bytes(b"fake mp3")
    (tmp_path.parent / "secret.txt").write_text("not for you")
    monkeypatch.setenv("AUDIO_DIR", str(tmp_path))
    paths = {7: "ppp/assets/L01_001.mp3", 8: "../secret.txt", 9: "ppp/assets/gone.mp3"}
    monkeypatch.setattr(main, "random_card", lambda: CARD)
    monkeypatch.setattr(main, "audio_path", lambda card_id: paths.get(card_id))
    return TestClient(main.app)


def test_healthz(client):
    assert client.get("/healthz").json() == {"status": "ok"}


def test_page(client):
    res = client.get("/")
    assert res.status_code == 200
    assert "<title>Fichas</title>" in res.text


def test_card(client):
    assert client.get("/api/card").json() == CARD


def test_no_cards(client, monkeypatch):
    monkeypatch.setattr(main, "random_card", lambda: None)
    assert client.get("/api/card").status_code == 404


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
