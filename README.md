# Online Battleship

1v1 Battleship on a 10x10 board. Each player places 5 ships (5, 4, 4, 3 and 2 pegs), then players take
turns picking a cell on the other board. The first player to have every ship cell found loses.
There is a leaderboard, per-player match history and a win/loss record.

- `backend/`: Python (FastAPI). One WebSocket for the game, a small read-only REST API for records.
- `frontend/`: React + TypeScript (Vite).

**Usernames, no accounts.** You pick a name of up to 10 letters or numbers (not case sensitive: `Alice` and
`ALICE` are the same player). Every finished game is recorded under the two names. There are no passwords,
so anyone can type any name, including someone else's. This is meant for friendly play.

The server is authoritative: it never sends the opponent's ship positions to a client until the game is over.
Leaving a game in progress counts as a forfeit (a loss).

## Run locally

Two terminals:

```bash
# 1. backend (http://localhost:8000)
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn main:app --reload --host 0.0.0.0 --port 8000

# 2. frontend (http://localhost:5173)
cd frontend
npm install
npm run dev -- --host
```

Local data lives in `backend/battleship.db` (SQLite, created automatically, git-ignored).

**Same computer:** open `http://localhost:5173` in two browser windows (use a private window for the second one)
and pick two different usernames.

**Two computers on the same Wi-Fi:** the second player opens `http://<your-computer's-LAN-IP>:5173`. The frontend
finds the backend on that same host at port 8000, so no configuration is needed.

Tests: `cd backend && pytest`, and `cd frontend && npm run lint && npm run build`.

## Deploy for free (Render)

Everything runs on Render's free plan, defined in `render.yaml`:

| Piece | Render resource | Notes |
|---|---|---|
| React frontend | Static site `battleship` | free |
| Python backend | Web service `battleship-api` | sleeps after ~15 min idle (first request takes up to a minute) |
| Database | Postgres `battleship-db` | free databases **expire after 30 days**, which deletes the leaderboard and match history |

Check Render's current free-tier terms before relying on them.

1. Push this repo to GitHub.
2. In Render choose New -> Blueprint, select this repo and apply. There is nothing to fill in.
3. Open `https://battleship.onrender.com`. Both players use that URL; enter a username, one clicks **Create game**
   and shares the 4-letter code (or the invite link), the other joins with it.

`render.yaml` assumes the services get the names `battleship` and `battleship-api`. If Render adds a suffix because
a name is taken, edit `ALLOWED_ORIGINS` (the frontend's URL) and `VITE_SERVER_URL` (the backend's URL) in
`render.yaml` or in the Render dashboard, then redeploy.

## How it works

- Rooms are held in server memory, so a backend restart ends games in progress (recorded matches survive because
  they are in the database).
- A refresh or dropped connection rejoins the same seat automatically.
- Leaderboard ranks by wins, then by fewest losses.
- Closing the tab mid-game is not recorded; only an explicit Leave (forfeit) or a finished game is.
