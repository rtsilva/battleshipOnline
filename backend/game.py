"""Pure Battleship game logic: no I/O, no networking."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

BOARD_SIZE = 10
# Ship name -> length. Names are unique so a placement can reference each one once.
SHIPS: dict[str, int] = {
    "Carrier": 5,
    "Battleship": 4,
    "Cruiser": 4,
    "Submarine": 3,
    "Destroyer": 2,
}

Cell = tuple[int, int]


class GameError(ValueError):
    """Raised for any illegal placement or move."""


@dataclass
class ShotResult:
    row: int
    col: int
    hit: bool
    sunk: str | None  # name of the ship this shot sank, if any
    all_sunk: bool  # True when this shot sank the last remaining ship

    def to_dict(self) -> dict[str, Any]:
        return {"row": self.row, "col": self.col, "hit": self.hit, "sunk": self.sunk}


def _in_bounds(row: int, col: int) -> bool:
    return 0 <= row < BOARD_SIZE and 0 <= col < BOARD_SIZE


def _as_int(value: Any, field_name: str) -> int:
    # bool is an int subclass in Python; reject it so `true` is not read as 1.
    if isinstance(value, bool) or not isinstance(value, int):
        raise GameError(f"{field_name} must be an integer")
    return value


@dataclass
class Board:
    placements: list[dict[str, Any]] = field(default_factory=list)
    ship_cells: dict[str, list[Cell]] = field(default_factory=dict)
    cell_ship: dict[Cell, str] = field(default_factory=dict)
    shots: dict[Cell, bool] = field(default_factory=dict)

    @classmethod
    def from_placements(cls, raw: Any) -> "Board":
        """Validate untrusted placement data and build a Board.

        `raw` is a list of {name, row, col, horizontal}. Every ship must appear
        exactly once, fit on the board, and not overlap another ship.
        """
        if not isinstance(raw, list):
            raise GameError("ships must be a list")
        if len(raw) != len(SHIPS):
            raise GameError(f"Place exactly {len(SHIPS)} ships")

        board = cls()
        for item in raw:
            if not isinstance(item, dict):
                raise GameError("Each ship must be an object")
            name = item.get("name")
            if name not in SHIPS:
                raise GameError(f"Unknown ship: {name!r}")
            if name in board.ship_cells:
                raise GameError(f"Ship placed twice: {name}")
            row = _as_int(item.get("row"), "row")
            col = _as_int(item.get("col"), "col")
            horizontal = item.get("horizontal")
            if not isinstance(horizontal, bool):
                raise GameError("horizontal must be true or false")

            length = SHIPS[name]
            cells = [
                (row, col + i) if horizontal else (row + i, col) for i in range(length)
            ]
            for r, c in cells:
                if not _in_bounds(r, c):
                    raise GameError(f"{name} goes off the board")
                if (r, c) in board.cell_ship:
                    raise GameError(f"{name} overlaps {board.cell_ship[(r, c)]}")

            board.ship_cells[name] = cells
            for cell in cells:
                board.cell_ship[cell] = name
            board.placements.append(
                {"name": name, "row": row, "col": col, "horizontal": horizontal}
            )
        return board

    def fire(self, row: Any, col: Any) -> ShotResult:
        row = _as_int(row, "row")
        col = _as_int(col, "col")
        if not _in_bounds(row, col):
            raise GameError("Shot is off the board")
        if (row, col) in self.shots:
            raise GameError("You already fired at that cell")

        ship = self.cell_ship.get((row, col))
        hit = ship is not None
        self.shots[(row, col)] = hit

        sunk = None
        if ship is not None and all(c in self.shots for c in self.ship_cells[ship]):
            sunk = ship
        return ShotResult(row, col, hit, sunk, self.all_sunk())

    def sunk_ships(self) -> list[str]:
        return [
            name
            for name, cells in self.ship_cells.items()
            if all(c in self.shots for c in cells)
        ]

    def all_sunk(self) -> bool:
        return bool(self.ship_cells) and len(self.sunk_ships()) == len(self.ship_cells)
