"""Persistence for players and finished matches (SQLAlchemy Core).

There are no accounts or passwords: a player is just a case-insensitive name,
created the first time that name finishes a match.

Uses Postgres when DATABASE_URL is set (production) and a local SQLite file
otherwise (development), so there is nothing to install to run locally.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import (
    Column,
    Connection,
    DateTime,
    ForeignKey,
    Integer,
    MetaData,
    String,
    Table,
    create_engine,
    func,
    or_,
    select,
)
from sqlalchemy.exc import IntegrityError

metadata = MetaData()

users = Table(
    "users",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("username", String(10), nullable=False),  # casing as first seen
    Column("username_lower", String(10), nullable=False, unique=True),
    Column("created_at", DateTime(timezone=True), nullable=False),
)

matches = Table(
    "matches",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("winner_id", Integer, ForeignKey("users.id"), nullable=False, index=True),
    Column("loser_id", Integer, ForeignKey("users.id"), nullable=False, index=True),
    Column("winner_shots", Integer, nullable=False),
    Column("loser_shots", Integer, nullable=False),
    Column("duration_seconds", Integer, nullable=False),
    Column("played_at", DateTime(timezone=True), nullable=False, index=True),
)


def default_url() -> str:
    url = os.environ.get("DATABASE_URL")
    if not url:
        return f"sqlite:///{Path(__file__).parent / 'battleship.db'}"
    # Hosts hand out postgres:// or postgresql://; SQLAlchemy needs the driver.
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


def _iso(dt: datetime) -> str:
    if dt.tzinfo is None:  # SQLite drops tzinfo
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.isoformat()


def _user_id(conn: Connection, username: str) -> int:
    """Find the player with this name (any casing), creating them if new."""
    lower = username.lower()
    row = conn.execute(select(users.c.id).where(users.c.username_lower == lower)).first()
    if row:
        return row[0]
    result = conn.execute(
        users.insert().values(
            username=username, username_lower=lower, created_at=datetime.now(timezone.utc)
        )
    )
    return result.inserted_primary_key[0]


class Database:
    def __init__(self, url: str | None = None) -> None:
        self.engine = create_engine(url or default_url(), pool_pre_ping=True)
        metadata.create_all(self.engine)

    def record_match(
        self,
        winner: str,
        loser: str,
        winner_shots: int,
        loser_shots: int,
        duration_seconds: int,
    ) -> None:
        for attempt in (1, 2):
            try:
                with self.engine.begin() as conn:
                    conn.execute(
                        matches.insert().values(
                            winner_id=_user_id(conn, winner),
                            loser_id=_user_id(conn, loser),
                            winner_shots=winner_shots,
                            loser_shots=loser_shots,
                            duration_seconds=duration_seconds,
                            played_at=datetime.now(timezone.utc),
                        )
                    )
                return
            except IntegrityError:
                # Two games finishing at once can both try to create the same
                # new player; the retry finds the row the other one made.
                if attempt == 2:
                    raise

    def leaderboard(self, limit: int = 50) -> list[dict[str, Any]]:
        """Players with at least one match, ranked by wins then fewest losses."""
        wins = (
            select(matches.c.winner_id.label("uid"), func.count().label("n"))
            .group_by(matches.c.winner_id)
            .subquery()
        )
        losses = (
            select(matches.c.loser_id.label("uid"), func.count().label("n"))
            .group_by(matches.c.loser_id)
            .subquery()
        )
        w = func.coalesce(wins.c.n, 0)
        l = func.coalesce(losses.c.n, 0)
        stmt = (
            select(users.c.username, w.label("wins"), l.label("losses"))
            .select_from(
                users.outerjoin(wins, wins.c.uid == users.c.id).outerjoin(
                    losses, losses.c.uid == users.c.id
                )
            )
            .where(w + l > 0)
            .order_by(w.desc(), l.asc(), users.c.username_lower)
            .limit(limit)
        )
        with self.engine.connect() as conn:
            rows = conn.execute(stmt).mappings().all()
        board = []
        for rank, r in enumerate(rows, start=1):
            games = r["wins"] + r["losses"]
            board.append(
                {
                    "rank": rank,
                    "username": r["username"],
                    "wins": r["wins"],
                    "losses": r["losses"],
                    "games": games,
                    "winRate": round(r["wins"] / games, 3),
                }
            )
        return board

    def profile(self, username: str, history_limit: int = 25) -> dict[str, Any] | None:
        """Record and recent history for a name, or None if they never played."""
        with self.engine.connect() as conn:
            user = conn.execute(
                select(users).where(users.c.username_lower == username.lower())
            ).mappings().first()
            if user is None:
                return None
            uid = user["id"]
            wins = conn.execute(
                select(func.count()).select_from(matches).where(matches.c.winner_id == uid)
            ).scalar_one()
            losses = conn.execute(
                select(func.count()).select_from(matches).where(matches.c.loser_id == uid)
            ).scalar_one()
            winner_u = users.alias("winner_u")
            loser_u = users.alias("loser_u")
            rows = conn.execute(
                select(
                    matches,
                    winner_u.c.username.label("winner_name"),
                    loser_u.c.username.label("loser_name"),
                )
                .select_from(
                    matches.join(winner_u, winner_u.c.id == matches.c.winner_id).join(
                        loser_u, loser_u.c.id == matches.c.loser_id
                    )
                )
                .where(or_(matches.c.winner_id == uid, matches.c.loser_id == uid))
                .order_by(matches.c.played_at.desc(), matches.c.id.desc())
                .limit(history_limit)
            ).mappings().all()

        history = []
        for m in rows:
            won = m["winner_id"] == uid
            history.append(
                {
                    "id": m["id"],
                    "result": "win" if won else "loss",
                    "opponent": m["loser_name"] if won else m["winner_name"],
                    "yourShots": m["winner_shots"] if won else m["loser_shots"],
                    "opponentShots": m["loser_shots"] if won else m["winner_shots"],
                    "durationSeconds": m["duration_seconds"],
                    "playedAt": _iso(m["played_at"]),
                }
            )
        games = wins + losses
        return {
            "username": user["username"],
            "wins": wins,
            "losses": losses,
            "games": games,
            "winRate": round(wins / games, 3) if games else 0.0,
            "history": history,
        }
