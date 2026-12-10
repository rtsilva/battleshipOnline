"""End-to-end protocol tests using Starlette's in-process WebSocket client."""
from game import SHIPS


def fleet() -> list[dict]:
    return [
        {"name": name, "row": i, "col": 0, "horizontal": True}
        for i, name in enumerate(SHIPS)
    ]


def recv_until(ws, predicate):
    for _ in range(20):
        msg = ws.receive_json()
        if predicate(msg):
            return msg
    raise AssertionError("expected message never arrived")


def latest_state(ws):
    return recv_until(ws, lambda m: m["type"] == "state")


def start_game(a, b, name_a="alice", name_b="bob"):
    """Join two sockets into one room and place ships; returns (code, tokenA, tokenB)."""
    a.send_json({"type": "create_room", "username": name_a})
    joined_a = recv_until(a, lambda m: m["type"] == "joined")
    code = joined_a["code"]
    b.send_json({"type": "join_room", "code": code, "username": name_b})
    joined_b = recv_until(b, lambda m: m["type"] == "joined")
    a.send_json({"type": "place_ships", "ships": fleet()})
    b.send_json({"type": "place_ships", "ships": fleet()})
    return code, joined_a["token"], joined_b["token"]


def drain_to_state(ws, predicate):
    return recv_until(ws, lambda m: m["type"] == "state" and predicate(m))


def test_health(client):
    assert client.get("/health").json()["status"] == "ok"


def test_full_game_and_opponent_ships_hidden_until_over(client):
    with client.websocket_connect("/ws") as a, client.websocket_connect("/ws") as b:
        start_game(a, b)
        state_a = drain_to_state(a, lambda m: m["phase"] == "playing")
        state_b = drain_to_state(b, lambda m: m["phase"] == "playing")
        # Seat 0 shoots first; nobody can see the other board yet.
        assert state_a["yourTurn"] and not state_b["yourTurn"]
        assert state_a["opponentShips"] == [] and state_b["opponentShips"] == []

        final_a, final_b = play_until_a_wins(a, b)
        assert final_a["winner"] == "you" and final_b["winner"] == "opponent"
        assert len(final_a["opponentShips"]) == 5  # revealed only after game over


SHIPS_LEN = list(SHIPS.values())


def play_until_a_wins(a, b):
    """A (seat 0, shoots first) sinks every ship; B only misses. Waits for each
    state before the next shot so the two sockets cannot race. Returns the
    final `state` seen by A and by B."""
    targets = [(r, c) for r in range(5) for c in range(SHIPS_LEN[r])]
    final_a = final_b = None
    for i, (r, c) in enumerate(targets):
        a.send_json({"type": "fire", "row": r, "col": c})
        final_a = drain_to_state(a, lambda m: len(m["shotsFired"]) == i + 1)
        final_b = drain_to_state(b, lambda m: len(m["shotsReceived"]) == i + 1)
        if i < len(targets) - 1:
            # B answers with a miss in the empty bottom half.
            b.send_json({"type": "fire", "row": 5 + i // 10, "col": i % 10})
            drain_to_state(a, lambda m: len(m["shotsReceived"]) == i + 1)
            drain_to_state(b, lambda m: len(m["shotsFired"]) == i + 1)
    return final_a, final_b


def test_cannot_fire_out_of_turn(client):
    with client.websocket_connect("/ws") as a, client.websocket_connect("/ws") as b:
        start_game(a, b)
        drain_to_state(b, lambda m: m["phase"] == "playing")
        b.send_json({"type": "fire", "row": 0, "col": 0})
        err = recv_until(b, lambda m: m["type"] == "error")
        assert "not your turn" in err["message"]


def test_room_not_found_and_full(client):
    with client.websocket_connect("/ws") as a, client.websocket_connect("/ws") as b, \
            client.websocket_connect("/ws") as c:
        a.send_json({"type": "join_room", "code": "ZZZZ"})
        assert "not found" in recv_until(a, lambda m: m["type"] == "error")["message"]
        code, _, _ = start_game(a, b)
        c.send_json({"type": "join_room", "code": code, "username": "carol"})
        assert "full" in recv_until(c, lambda m: m["type"] == "error")["message"]


def test_rejoin_with_token_and_bad_token(client):
    with client.websocket_connect("/ws") as a, client.websocket_connect("/ws") as b:
        code, token_a, _ = start_game(a, b)
        drain_to_state(a, lambda m: m["phase"] == "playing")
        a.close()
        lost = drain_to_state(b, lambda m: not m["opponentConnected"])
        assert lost["phase"] == "playing"

        with client.websocket_connect("/ws") as a2:
            a2.send_json({"type": "rejoin", "code": code, "token": "wrong"})
            assert "rejoin" in recv_until(a2, lambda m: m["type"] == "error")["message"]
            a2.send_json({"type": "rejoin", "code": code, "token": token_a})
            state = drain_to_state(a2, lambda m: m["phase"] == "playing")
            assert state["seat"] == 0 and len(state["myShips"]) == 5
            assert state["yourTurn"]


def test_rematch_resets_game(client):
    with client.websocket_connect("/ws") as a, client.websocket_connect("/ws") as b:
        start_game(a, b)
        final_a, _ = play_until_a_wins(a, b)
        assert final_a["phase"] == "over"
        a.send_json({"type": "rematch"})
        b.send_json({"type": "rematch"})
        state = drain_to_state(a, lambda m: m["phase"] == "placing")
        assert state["myShips"] == [] and state["shotsFired"] == []
