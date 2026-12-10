"""Player names: 1-10 letters or digits. Names are case-insensitive, so
"Alice" and "ALICE" are the same player on the leaderboard."""
from __future__ import annotations

import re
from typing import Any

from game import GameError

USERNAME_RE = re.compile(r"^[A-Za-z0-9]{1,10}$")


def clean_username(raw: Any) -> str:
    if not isinstance(raw, str):
        raise GameError("Enter a username")
    name = raw.strip()
    if not USERNAME_RE.match(name):
        raise GameError("Username must be 1-10 letters or numbers")
    return name
