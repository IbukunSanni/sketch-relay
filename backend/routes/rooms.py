import secrets
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, HTTPException
from postgrest.exceptions import APIError
from pydantic import BaseModel, StringConstraints

from auth import UserId
from db import supabase
from game import deadline

router = APIRouter(prefix="/rooms", tags=["rooms"])

# No I or O, so nobody types 1 or 0. 24 letters, 4 of them: 331,776 codes.
CODE_LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ"
CODE_LENGTH = 4

# Postgres's error code when an insert breaks a unique constraint.
UNIQUE_VIOLATION = "23505"

# A clash needs another request to win the same code or seat in the same
# moment, so a few tries is plenty; past that, something else is wrong.
TRIES = 5

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20)]


class NameIn(BaseModel):
    name: Name


class Seat(BaseModel):
    name: str
    seat: int


class RoomOut(BaseModel):
    code: str
    # The asking player's seat, or None if they haven't joined.
    me: Seat | None
    # lobby, playing, reveal or finished.
    status: str
    # Whether the asking player is the host, who starts the game.
    host: bool


def insert_room(host_user_id: str) -> dict:
    """A new room with a random free code."""
    for _ in range(TRIES):
        code = "".join(secrets.choice(CODE_LETTERS) for _ in range(CODE_LENGTH))
        try:
            return (
                supabase()
                .table("rooms")
                .insert({"code": code, "host_user_id": host_user_id})
                .execute()
                .data[0]
            )
        except APIError as error:
            if error.code != UNIQUE_VIOLATION:
                raise
    raise HTTPException(status_code=503, detail="No free room code, try again")


def find_room(code: str) -> dict:
    rows = (
        supabase()
        .table("rooms")
        .select("id, code, host_user_id, status, step, step_ends_at, player_count")
        .eq("code", code.upper())
        .execute()
        .data
    )
    if not rows:
        raise HTTPException(status_code=404, detail="No room with that code")
    return rows[0]


def player_of(room_id: str, user_id: str) -> dict | None:
    """The asking player's row in the room: id, name and seat."""
    rows = (
        supabase()
        .table("players")
        .select("id, name, seat")
        .eq("room_id", room_id)
        .eq("user_id", user_id)
        .execute()
        .data
    )
    return rows[0] if rows else None


def seat_of(room_id: str, user_id: str) -> Seat | None:
    player = player_of(room_id, user_id)
    return Seat(name=player["name"], seat=player["seat"]) if player else None


def take_seat(room_id: str, user_id: str, name: str) -> Seat:
    """Seats the player one past the highest seat taken. A player already in
    the room keeps the seat and name they have."""
    for _ in range(TRIES):
        mine = seat_of(room_id, user_id)
        if mine:
            return mine
        top = (
            supabase()
            .table("players")
            .select("seat")
            .eq("room_id", room_id)
            .order("seat", desc=True)
            .limit(1)
            .execute()
            .data
        )
        seat = top[0]["seat"] + 1 if top else 0
        try:
            supabase().table("players").insert(
                {"room_id": room_id, "user_id": user_id, "name": name, "seat": seat}
            ).execute()
            return Seat(name=name, seat=seat)
        except APIError as error:
            # Someone took this seat first, or this player joined twice at
            # once; the next pass sees which.
            if error.code != UNIQUE_VIOLATION:
                raise
    raise HTTPException(status_code=503, detail="The room is busy, try again")


def room_out(room: dict, user_id: str, me: Seat | None) -> RoomOut:
    return RoomOut(
        code=room["code"],
        me=me,
        status=room["status"],
        host=room["host_user_id"] == user_id,
    )


@router.post("")
def create_room(body: NameIn, user_id: UserId) -> RoomOut:
    """Creates a room and seats its host first."""
    room = insert_room(user_id)
    return room_out(room, user_id, take_seat(room["id"], user_id, body.name))


@router.get("/{code}")
def get_room(code: str, user_id: UserId) -> RoomOut:
    room = find_room(code)
    return room_out(room, user_id, seat_of(room["id"], user_id))


@router.post("/{code}/join")
def join_room(code: str, body: NameIn, user_id: UserId) -> RoomOut:
    """Seats the player; joining again changes nothing. Once the game has
    started, only players already seated get in (D17)."""
    room = find_room(code)
    if room["status"] != "lobby" and seat_of(room["id"], user_id) is None:
        raise HTTPException(status_code=409, detail="The game has already started")
    return room_out(room, user_id, take_seat(room["id"], user_id, body.name))


def start_game(room_id: str, n: int) -> bool:
    """The room goes from lobby to playing at step 0, with player_count n and
    the first step's deadline (D3), in one conditional update that matches
    only a room still in the lobby.

    True if this call moved the room; False if another request got there
    first, so pressing Start twice starts the game once.
    """
    now = datetime.now(timezone.utc)
    rows = (
        supabase()
        .table("rooms")
        .update(
            {
                "status": "playing",
                "step": 0,
                "step_ends_at": deadline(0, now).isoformat(),
                "player_count": n,
            }
        )
        .eq("id", room_id)
        .eq("status", "lobby")
        .execute()
        .data
    )
    return bool(rows)


@router.post("/{code}/start", status_code=204)
def start(code: str, user_id: UserId) -> None:
    """The host starts the game with everyone seated now (D17). Browsers hear
    about it through Realtime (D18), so nothing comes back."""
    room = find_room(code)
    if room["host_user_id"] != user_id:
        raise HTTPException(status_code=403, detail="Only the host can start the game")
    if room["status"] != "lobby":
        raise HTTPException(status_code=409, detail="The game has already started")
    n = (
        supabase()
        .table("players")
        .select("id", count="exact", head=True)
        .eq("room_id", room["id"])
        .execute()
        .count
    )
    if n < 3:
        raise HTTPException(status_code=400, detail="The game needs 3 players or more")
    if not start_game(room["id"], n):
        raise HTTPException(status_code=409, detail="The game has already started")
