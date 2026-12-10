"""FastAPI server: the /ws game socket, a small read-only REST API for the
leaderboard and player records, and /health.

There are no accounts: a player is a case-insensitive name of 1-10 letters or
digits, sent when creating or joining a room.

WebSocket protocol (JSON text frames)
  client -> server: create_room{username} | join_room{code,username}
                    | rejoin{code,token} | place_ships{ships} | fire{row,col}
                    | forfeit | rematch | ping
  server -> client: joined{code,token,seat} | state{...} | error{message} | pong
After every change each connected player receives a fresh, personalised `state`
snapshot, so a reconnecting client only has to render the latest one.

REST
  GET  /api/leaderboard
  GET  /api/players/{username}         -> record + recent match history
"""
from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import os
from typing import Any

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from db import Database
from game import GameError
from names import clean_username
from rooms import OVER, Player, Room, RoomRegistry

log = logging.getLogger("battleship")

registry = RoomRegistry()
db: Database | None = None

# Comma-separated origins allowed to call the API / open a WebSocket, e.g.
# "https://yourname.github.io". Unset = allow any origin (local development).
ALLOWED_ORIGINS = {
    o.strip() for o in os.environ.get("ALLOWED_ORIGINS", "").split(",") if o.strip()
}


def get_db() -> Database:
    """Create the database connection on first use so a slow or unreachable
    database never prevents the game server itself from starting."""
    global db
    if db is None:
        db = Database()
    return db


async def _cleanup_loop() -> None:
    while True:
        await asyncio.sleep(60)
        registry.cleanup()


@contextlib.asynccontextmanager
async def lifespan(_: FastAPI):
    try:
        await asyncio.to_thread(get_db)
    except Exception:
        log.exception("Database unavailable at startup; accounts and records are offline")
    task = asyncio.create_task(_cleanup_loop())
    yield
    task.cancel()


app = FastAPI(title="Battleship", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=sorted(ALLOWED_ORIGINS) or ["*"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


@app.exception_handler(SQLAlchemyError)
async def _db_error(_: Request, exc: SQLAlchemyError) -> JSONResponse:
    log.exception("Database error", exc_info=exc)
    return JSONResponse({"detail": "Database unavailable, try again shortly"}, status_code=503)


@app.get("/health")
async def health() -> dict[str, Any]:
    return {"status": "ok", "rooms": len(registry.rooms)}


# --- REST: records (sync defs run in FastAPI's threadpool) -------------------
@app.get("/api/leaderboard")
def leaderboard() -> list[dict[str, Any]]:
    return get_db().leaderboard()


@app.get("/api/players/{username}")
def player_profile(username: str) -> dict[str, Any]:
    profile = get_db().profile(username)
    if profile is None:
        raise HTTPException(404, "Player not found")
    return profile


# --- WebSocket game ---------------------------------------------------------
async def _send(player: Player, payload: dict[str, Any]) -> None:
    ws = player.ws
    if ws is None:
        return
    try:
        await ws.send_json(payload)
    except Exception:
        # Socket is dead; its receive loop will clean up. Never let one bad
        # connection break a broadcast to the other player.
        if player.ws is ws:
            player.ws = None


async def _broadcast(room: Room) -> None:
    for p in room.players:
        await _send(p, room.snapshot(p.seat))


async def _error(ws: WebSocket, message: str) -> None:
    with contextlib.suppress(Exception):
        await ws.send_json({"type": "error", "message": message})


async def _attach(ws: WebSocket, room: Room, player: Player) -> None:
    """Make `ws` the live connection for `player`, replacing any older one."""
    old = player.ws
    player.ws = ws
    if old is not None and old is not ws:
        with contextlib.suppress(Exception):
            await old.close()
    await _send(
        player,
        {"type": "joined", "code": room.code, "token": player.token, "seat": player.seat},
    )
    room.touch()
    await _broadcast(room)


async def _record_if_finished(room: Room) -> None:
    """Save a finished game exactly once, before clients see `over`."""
    if room.phase != OVER:
        return
    result = room.match_result()
    if result is None:
        return
    room.recorded = True
    try:
        await asyncio.to_thread(get_db().record_match, **result)
        room.saved = True
    except Exception:
        log.exception("Failed to record match %s", result)


@app.websocket("/ws")
async def game_socket(ws: WebSocket) -> None:
    origin = ws.headers.get("origin")
    if ALLOWED_ORIGINS and origin not in ALLOWED_ORIGINS:
        await ws.close(code=1008)
        return
    await ws.accept()

    room: Room | None = None
    player: Player | None = None

    try:
        while True:
            try:
                msg = json.loads(await ws.receive_text())
            except json.JSONDecodeError:
                await _error(ws, "Invalid message")
                continue
            if not isinstance(msg, dict):
                await _error(ws, "Invalid message")
                continue
            kind = msg.get("type")

            try:
                if kind == "ping":
                    await ws.send_json({"type": "pong"})

                elif kind == "create_room":
                    if room is not None:
                        raise GameError("You are already in a room")
                    username = clean_username(msg.get("username"))
                    room = registry.create()
                    player = room.add_player(username)
                    await _attach(ws, room, player)

                elif kind == "join_room":
                    if room is not None:
                        raise GameError("You are already in a room")
                    target = registry.get(msg.get("code"))
                    if target is None:
                        raise GameError("Room not found")
                    username = clean_username(msg.get("username"))
                    player = target.add_player(username)
                    room = target
                    await _attach(ws, room, player)

                elif kind == "rejoin":
                    if room is not None:
                        raise GameError("You are already in a room")
                    target = registry.get(msg.get("code"))
                    found = target.player_for_token(msg.get("token")) if target else None
                    if target is None or found is None:
                        raise GameError("Could not rejoin that game")
                    room, player = target, found
                    await _attach(ws, room, player)

                elif room is None or player is None:
                    raise GameError("Create or join a room first")

                elif kind == "place_ships":
                    room.place_ships(player.seat, msg.get("ships"))
                    await _broadcast(room)

                elif kind == "fire":
                    room.fire(player.seat, msg.get("row"), msg.get("col"))
                    await _record_if_finished(room)
                    await _broadcast(room)

                elif kind == "forfeit":
                    room.forfeit(player.seat)
                    await _record_if_finished(room)
                    await _broadcast(room)

                elif kind == "rematch":
                    room.request_rematch(player.seat)
                    await _broadcast(room)

                else:
                    raise GameError("Unknown message type")
            except GameError as exc:
                await _error(ws, str(exc))
    except WebSocketDisconnect:
        pass
    finally:
        if room is not None and player is not None and player.ws is ws:
            player.ws = None
            room.touch()
            await _broadcast(room)
