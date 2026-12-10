"""Usernames, match recording, leaderboard and history."""
import pytest

import main
from test_server import drain_to_state, play_until_a_wins, recv_until, start_game


def play_game(client, winner="alice", loser="bob"):
    """Play one complete game in which `winner` (seat 0) beats `loser`."""
    with client.websocket_connect("/ws") as a, client.websocket_connect("/ws") as b:
        start_game(a, b, winner, loser)
        play_until_a_wins(a, b)


# --- usernames --------------------------------------------------------------
@pytest.mark.parametrize(
    "bad", ["", "   ", "elevenchars", "bad name", "bad!", "émile", "a-b", None, 7]
)
def test_invalid_usernames_are_rejected(client, bad):
    with client.websocket_connect("/ws") as a:
        msg = {"type": "create_room"}
        if bad is not None:
            msg["username"] = bad
        a.send_json(msg)
        err = recv_until(a, lambda m: m["type"] == "error")
        assert "sername" in err["message"]
    assert main.registry.rooms == {}  # no room is left behind


def test_ten_character_alphanumeric_name_is_accepted(client):
    with client.websocket_connect("/ws") as a:
        a.send_json({"type": "create_room", "username": "  Abc123XYZ9 "})
        state = recv_until(a, lambda m: m["type"] == "state")
        assert state["yourName"] == "Abc123XYZ9"


def test_cannot_use_same_name_as_opponent_in_any_case(client):
    with client.websocket_connect("/ws") as a, client.websocket_connect("/ws") as b:
        a.send_json({"type": "create_room", "username": "alice"})
        code = recv_until(a, lambda m: m["type"] == "joined")["code"]
        b.send_json({"type": "join_room", "code": code, "username": "ALICE"})
        err = recv_until(b, lambda m: m["type"] == "error")
        assert "different" in err["message"]


# --- recording --------------------------------------------------------------
def test_game_is_recorded_and_ranked(client):
    with client.websocket_connect("/ws") as a, client.websocket_connect("/ws") as b:
        start_game(a, b, "alice", "bob")
        state = drain_to_state(a, lambda m: m["phase"] == "playing")
        assert state["yourName"] == "alice" and state["opponentName"] == "bob"
        final_a, _ = play_until_a_wins(a, b)
        assert final_a["winner"] == "you"

    board = client.get("/api/leaderboard").json()
    assert [(r["username"], r["wins"], r["losses"]) for r in board] == [
        ("alice", 1, 0),
        ("bob", 0, 1),
    ]
    assert board[0]["rank"] == 1 and board[0]["winRate"] == 1.0

    alice = client.get("/api/players/alice").json()
    assert (alice["wins"], alice["losses"], alice["games"]) == (1, 0, 1)
    game = alice["history"][0]
    assert game["result"] == "win" and game["opponent"] == "bob"
    assert game["yourShots"] == 18 and game["opponentShots"] == 17

    bob = client.get("/api/players/bob").json()
    assert bob["history"][0]["result"] == "loss" and bob["history"][0]["opponent"] == "alice"


def test_names_are_case_insensitive_across_games(client):
    play_game(client, "Alice", "bob")
    play_game(client, "ALICE", "BOB")
    board = client.get("/api/leaderboard").json()
    assert [(r["username"], r["wins"], r["losses"]) for r in board] == [
        ("Alice", 2, 0),  # name keeps the casing it was first seen with
        ("bob", 0, 2),
    ]
    assert client.get("/api/players/aLiCe").json()["games"] == 2


def test_finished_game_is_recorded_once(client):
    with client.websocket_connect("/ws") as a, client.websocket_connect("/ws") as b:
        start_game(a, b)
        play_until_a_wins(a, b)
        # Extra messages after game over must not record a second result.
        a.send_json({"type": "fire", "row": 9, "col": 9})
        recv_until(a, lambda m: m["type"] == "error")
    assert client.get("/api/players/alice").json()["games"] == 1


def test_forfeit_counts_as_a_loss(client):
    with client.websocket_connect("/ws") as a, client.websocket_connect("/ws") as b:
        start_game(a, b)
        drain_to_state(a, lambda m: m["phase"] == "playing")
        a.send_json({"type": "forfeit"})
        over = drain_to_state(b, lambda m: m["phase"] == "over")
        assert over["winner"] == "you"
        # Forfeiting twice must not record twice.
        a.send_json({"type": "forfeit"})
        recv_until(a, lambda m: m["type"] == "error")
    assert client.get("/api/players/bob").json()["wins"] == 1
    assert client.get("/api/players/alice").json()["losses"] == 1


def test_unknown_player_404(client):
    assert client.get("/api/players/nobody").status_code == 404


def test_leaderboard_orders_by_wins_then_fewer_losses():
    database = main.get_db()
    # ann 2W-0L, ben 2W-1L (same wins, more losses), cy 1W-4L, dee never played
    for w, l in [("ann", "cy"), ("ann", "cy"), ("ben", "cy"), ("ben", "cy"), ("cy", "ben")]:
        database.record_match(w, l, 20, 15, 300)
    board = database.leaderboard()
    assert [r["username"] for r in board] == ["ann", "ben", "cy"]
    assert [(r["wins"], r["losses"]) for r in board] == [(2, 0), (2, 1), (1, 4)]


def test_snapshot_says_whether_the_match_was_saved(client, monkeypatch):
    with client.websocket_connect("/ws") as a, client.websocket_connect("/ws") as b:
        start_game(a, b)
        final_a, _ = play_until_a_wins(a, b)
        assert final_a["matchSaved"] is True

    def broken(*args, **kwargs):
        raise RuntimeError("database down")

    monkeypatch.setattr(main.get_db(), "record_match", broken)
    with client.websocket_connect("/ws") as a, client.websocket_connect("/ws") as b:
        start_game(a, b)
        final_a, _ = play_until_a_wins(a, b)
        assert final_a["phase"] == "over" and final_a["matchSaved"] is False
