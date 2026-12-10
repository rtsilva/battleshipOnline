"""Room and player state. Pure logic, no networking: the server layer in main.py
sends the snapshots this module produces."""
from __future__ import annotations

import secrets
import time
from dataclasses import dataclass, field
from typing import Any

from game import Board, GameError

# No 0/O/1/I so codes are easy to read aloud.
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
CODE_LENGTH = 4
# Delete a room once nobody has touched it for this long.
ROOM_IDLE_SECONDS = 30 * 60

WAITING, PLACING, PLAYING, OVER = "waiting", "placing", "playing", "over"


@dataclass
class Player:
    seat: int
    token: str = field(default_factory=lambda: secrets.token_urlsafe(16))
    ws: Any = None  # live WebSocket, or None while disconnected
    board: Board | None = None  # None until ships are placed
    wants_rematch: bool = False
    username: str = ""


@dataclass
class Room:
    code: str
    players: list[Player] = field(default_factory=list)
    phase: str = WAITING
    first: int = 0  # seat that shoots first this game
    turn: int = 0
    winner: int | None = None
    last_shot: dict[str, Any] | None = None
    # shots[seat] = shots fired BY that seat at the opponent, in order.
    shots: list[list[dict[str, Any]]] = field(default_factory=lambda: [[], []])
    last_activity: float = field(default_factory=time.monotonic)
    started_at: float | None = None  # when the current game entered PLAYING
    recorded: bool = False  # True once a save has been attempted (never retried)
    saved: bool = False  # True only if that save succeeded

    def touch(self) -> None:
        self.last_activity = time.monotonic()

    # --- membership -------------------------------------------------------
    def add_player(self, username: str) -> Player:
        if len(self.players) >= 2:
            raise GameError("Room is full")
        if any(p.username.lower() == username.lower() for p in self.players):
            raise GameError("Your opponent already has that username. Pick a different one")
        player = Player(seat=len(self.players), username=username)
        self.players.append(player)
        if len(self.players) == 2:
            self.phase = PLACING
        self.touch()
        return player

    def player_for_token(self, token: Any) -> Player | None:
        for p in self.players:
            if isinstance(token, str) and secrets.compare_digest(p.token, token):
                return p
        return None

    def opponent(self, seat: int) -> Player | None:
        return self.players[1 - seat] if len(self.players) == 2 else None

    @property
    def connected_count(self) -> int:
        return sum(1 for p in self.players if p.ws is not None)

    # --- game actions -----------------------------------------------------
    def place_ships(self, seat: int, raw: Any) -> None:
        if self.phase != PLACING:
            raise GameError("Ships can only be placed during setup")
        me = self.players[seat]
        if me.board is not None:
            raise GameError("You already placed your ships")
        me.board = Board.from_placements(raw)
        opp = self.opponent(seat)
        if opp is not None and opp.board is not None:
            self.phase = PLAYING
            self.turn = self.first
            self.started_at = time.monotonic()
        self.touch()

    def fire(self, seat: int, row: Any, col: Any) -> dict[str, Any]:
        if self.phase != PLAYING:
            raise GameError("The game is not in progress")
        if self.turn != seat:
            raise GameError("It is not your turn")
        opp = self.opponent(seat)
        assert opp is not None and opp.board is not None
        result = opp.board.fire(row, col)
        shot = result.to_dict()
        self.shots[seat].append(shot)
        self.last_shot = {"by": seat, **shot}
        if result.all_sunk:
            self.phase = OVER
            self.winner = seat
        else:
            self.turn = 1 - seat
        self.touch()
        return shot

    def forfeit(self, seat: int) -> None:
        """Leaving a game in progress counts as a loss for the leaver."""
        if self.phase != PLAYING:
            raise GameError("The game is not in progress")
        self.phase = OVER
        self.winner = 1 - seat
        self.touch()

    def request_rematch(self, seat: int) -> None:
        if self.phase != OVER:
            raise GameError("The game is not over")
        self.players[seat].wants_rematch = True
        if all(p.wants_rematch for p in self.players) and len(self.players) == 2:
            self.first = 1 - self.first
            self.phase = PLACING
            self.winner = None
            self.last_shot = None
            self.shots = [[], []]
            self.started_at = None
            self.recorded = False
            self.saved = False
            for p in self.players:
                p.board = None
                p.wants_rematch = False
        self.touch()

    def match_result(self) -> dict[str, Any] | None:
        """Result of a finished game not yet saved, or None if there is nothing to record."""
        if self.phase != OVER or self.winner is None or self.recorded:
            return None
        winner, loser = self.players[self.winner], self.players[1 - self.winner]
        started = self.started_at if self.started_at is not None else time.monotonic()
        return {
            "winner": winner.username,
            "loser": loser.username,
            "winner_shots": len(self.shots[winner.seat]),
            "loser_shots": len(self.shots[loser.seat]),
            "duration_seconds": int(time.monotonic() - started),
        }

    # --- views ------------------------------------------------------------
    def snapshot(self, seat: int) -> dict[str, Any]:
        """Everything `seat` is allowed to know. The opponent's ship positions
        are only included once the game is over."""
        me = self.players[seat]
        opp = self.opponent(seat)
        last = None
        if self.last_shot is not None:
            last = {**self.last_shot, "by": "you" if self.last_shot["by"] == seat else "opponent"}
        winner = None
        if self.winner is not None:
            winner = "you" if self.winner == seat else "opponent"
        return {
            "type": "state",
            "code": self.code,
            "seat": seat,
            "phase": self.phase,
            "yourName": me.username,
            "opponentName": opp.username if opp else None,
            "matchSaved": self.saved,
            "opponentJoined": opp is not None,
            "opponentConnected": opp is not None and opp.ws is not None,
            "youReady": me.board is not None,
            "opponentReady": opp is not None and opp.board is not None,
            "yourTurn": self.phase == PLAYING and self.turn == seat,
            "myShips": me.board.placements if me.board else [],
            "shotsFired": self.shots[seat],
            "shotsReceived": self.shots[1 - seat],
            "lastShot": last,
            "winner": winner,
            "opponentShips": (
                opp.board.placements if self.phase == OVER and opp and opp.board else []
            ),
            "rematch": {
                "you": me.wants_rematch,
                "opponent": opp is not None and opp.wants_rematch,
            },
        }


class RoomRegistry:
    def __init__(self) -> None:
        self.rooms: dict[str, Room] = {}

    def create(self) -> Room:
        while True:
            code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))
            if code not in self.rooms:
                break
        room = Room(code=code)
        self.rooms[code] = room
        return room

    def get(self, code: Any) -> Room | None:
        if not isinstance(code, str):
            return None
        return self.rooms.get(code.strip().upper())

    def cleanup(self, now: float | None = None) -> int:
        """Drop rooms nobody is connected to that have been idle too long."""
        now = time.monotonic() if now is None else now
        stale = [
            code
            for code, room in self.rooms.items()
            if room.connected_count == 0 and now - room.last_activity > ROOM_IDLE_SECONDS
        ]
        for code in stale:
            del self.rooms[code]
        return len(stale)
