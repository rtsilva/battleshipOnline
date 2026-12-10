import pytest

from game import Board, GameError, SHIPS


def fleet(offset: int = 0) -> list[dict]:
    """A valid fleet: one ship per row, all horizontal, starting at column 0."""
    return [
        {"name": name, "row": i + offset, "col": 0, "horizontal": True}
        for i, name in enumerate(SHIPS)
    ]


def test_valid_placement():
    board = Board.from_placements(fleet())
    assert set(board.ship_cells) == set(SHIPS)
    assert len(board.cell_ship) == sum(SHIPS.values())


def test_vertical_placement():
    ships = fleet()
    ships[0] = {"name": "Carrier", "row": 0, "col": 9, "horizontal": False}
    ships[1] = {"name": "Battleship", "row": 5, "col": 5, "horizontal": False}
    board = Board.from_placements(ships)
    assert board.ship_cells["Carrier"] == [(i, 9) for i in range(5)]


def test_rejects_off_board():
    ships = fleet()
    ships[0]["col"] = 6  # Carrier length 5 -> cols 6..10, off the board
    with pytest.raises(GameError, match="off the board"):
        Board.from_placements(ships)


def test_rejects_negative_coordinates():
    ships = fleet()
    ships[0]["row"] = -1
    with pytest.raises(GameError, match="off the board"):
        Board.from_placements(ships)


def test_rejects_overlap():
    ships = fleet()
    ships[1]["row"] = 0  # Battleship on top of Carrier
    with pytest.raises(GameError, match="overlaps"):
        Board.from_placements(ships)


def test_rejects_missing_or_duplicate_ship():
    with pytest.raises(GameError):
        Board.from_placements(fleet()[:4])
    dup = fleet()
    dup[1]["name"] = "Carrier"
    with pytest.raises(GameError, match="twice"):
        Board.from_placements(dup)


def test_rejects_unknown_ship_and_bad_types():
    ships = fleet()
    ships[0]["name"] = "Dinghy"
    with pytest.raises(GameError, match="Unknown"):
        Board.from_placements(ships)
    ships = fleet()
    ships[0]["row"] = "0"
    with pytest.raises(GameError, match="integer"):
        Board.from_placements(ships)
    ships = fleet()
    ships[0]["row"] = True
    with pytest.raises(GameError, match="integer"):
        Board.from_placements(ships)
    ships = fleet()
    ships[0]["horizontal"] = "yes"
    with pytest.raises(GameError, match="horizontal"):
        Board.from_placements(ships)
    with pytest.raises(GameError):
        Board.from_placements("nope")
    with pytest.raises(GameError):
        Board.from_placements([1, 2, 3, 4, 5])


def test_miss_and_hit():
    board = Board.from_placements(fleet())
    miss = board.fire(9, 9)
    assert not miss.hit and miss.sunk is None
    hit = board.fire(0, 0)  # Carrier
    assert hit.hit and hit.sunk is None and not hit.all_sunk


def test_sinking_a_ship():
    board = Board.from_placements(fleet())
    results = [board.fire(4, c) for c in range(2)]  # Destroyer (length 2) in row 4
    assert results[0].sunk is None
    assert results[1].sunk == "Destroyer"
    assert board.sunk_ships() == ["Destroyer"]


def test_cannot_fire_twice_at_same_cell():
    board = Board.from_placements(fleet())
    board.fire(0, 0)
    with pytest.raises(GameError, match="already"):
        board.fire(0, 0)


def test_cannot_fire_off_board():
    board = Board.from_placements(fleet())
    with pytest.raises(GameError, match="off the board"):
        board.fire(10, 0)
    with pytest.raises(GameError, match="integer"):
        board.fire("a", 0)


def test_win_condition():
    board = Board.from_placements(fleet())
    last = None
    for cells in list(board.ship_cells.values()):
        for r, c in cells:
            last = board.fire(r, c)
    assert last is not None and last.all_sunk
    assert board.all_sunk()
