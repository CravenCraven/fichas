# fichas

Flashcards for my Brazilian Portuguese, built from the corpus in my homelab.

Part of Laboratório Brasil (Phase 7, Fichas). The cards come from corpus-db, the Postgres database that fsi-scraper loads, and the audio comes from the fsi-audio volume on the cluster.

## What it does right now

- Word cards only: words from Português para principiantes that have Portuguese, English and an mp3 (1,519 of them)
- One random card at a time: Portuguese on the front, flip for the English, play the audio

## Run it on my Mac

Tab 1, the tunnel to corpus-db:

    while true; do kubectl -n brasil port-forward svc/corpus-db-rw 5433:5432; sleep 1; done

Tab 2, the app:

    cd ~/Developer/fichas
    source .venv/bin/activate
    export DATABASE_URL="postgresql://corpus:$(kubectl -n brasil get secret corpus-db-app -o jsonpath='{.data.password}' | base64 -d)@localhost:5433/corpus"
    uvicorn fichas.main:app --port 8001

Then open http://localhost:8001. Audio only plays on the cluster, where the mp3s live.

## Settings

- `DATABASE_URL`: where corpus-db is
- `AUDIO_DIR`: where the fsi-audio volume is mounted (`/audio` on the cluster)
- `PORT`: the port the `fichas` command listens on (8000 by default)

## Tests

    pip install -e '.[dev]'
    pytest -q

The tests don't need a database.
