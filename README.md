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

## Deploy for free

GitHub Pages can only host static files, so there are three pieces:

| Piece | Where | Cost |
|---|---|---|
| React frontend | GitHub Pages | free |
| Python backend | Render web service (free plan) | free, sleeps after ~15 min idle (first request takes up to a minute) |
| Database | Neon (or Supabase) Postgres | free tier. Render's own disk is wiped on restart, so SQLite cannot hold records there |

Check each provider's current free-tier terms before relying on them.

1. **Database.** Create a free Postgres project on [Neon](https://neon.tech) and copy the connection string.
2. **Backend.** In Render choose New -> Blueprint and select this repo (it reads `render.yaml`). When asked, set:
   - `DATABASE_URL`: the Neon connection string
   - `ALLOWED_ORIGINS`: `https://<your-github-username>.github.io`

   Note the service URL, e.g. `https://battleship-api.onrender.com`.
3. **Frontend.** In the GitHub repo: Settings -> Pages -> Source: **GitHub Actions**, then Settings -> Secrets and
   variables -> Actions -> **Variables** -> add `VITE_SERVER_URL` = your Render URL. Push to `main` (or run the
   workflow manually). The site appears at `https://<your-github-username>.github.io/<repo-name>/`.
4. Both players open that URL and enter a username. One clicks **Create game** and shares the 4-letter code (or
   the invite link); the other joins with it.

## How it works

- Rooms are held in server memory, so a backend restart ends games in progress (recorded matches survive because
  they are in the database).
- A refresh or dropped connection rejoins the same seat automatically.
- Leaderboard ranks by wins, then by fewest losses.
- Closing the tab mid-game is not recorded; only an explicit Leave (forfeit) or a finished game is.
