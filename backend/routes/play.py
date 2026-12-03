"""The game in play: what each player sees, submitting an entry, and moving
on to the next step."""

from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, HTTPException
from postgrest.exceptions import APIError
from pydantic import BaseModel, StringConstraints

from auth import UserId
from db import supabase
from game import chain_for, deadline, seat_for
from routes.rooms import UNIQUE_VIOLATION, find_room, player_of

router = APIRouter(prefix="/rooms", tags=["game"])

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class EntryIn(BaseModel):
    # The step the browser is answering; an answer for a past step is refused.
    step: int
    text: Text


class StepIn(BaseModel):
    # The step whose time the browser saw run out.
    step: int


class Entry(BaseModel):
    step: int
    name: str
    # None when time ran out with no answer.
    text: str | None


class GameOut(BaseModel):
    status: str
    step: int | None
    player_count: int | None
    step_ends_at: datetime | None
    # The API's clock, so a browser can count down against it, not its own.
    server_now: datetime
    # The asking player's seat while playing; None for a seat that joined in
    # the same instant as Start and has no turns.
    seat: int | None
    # The entry before this player's on the chain they hold now. None at
    # step 0, or when the player before ran out of time.
    received: str | None
    submitted: bool
    submitted_count: int
    # Every chain in order, once the game is over (3h).
    chains: list[list[Entry]] | None


def now() -> datetime:
    return datetime.now(timezone.utc)


def seated(room: dict, user_id: str) -> dict:
    player = player_of(room["id"], user_id)
    if player is None:
        raise HTTPException(status_code=403, detail="Join the room first")
    return player


def entries_at(room_id: str, step: int) -> list[dict]:
    return (
        supabase()
        .table("entries")
        .select("chain, text")
        .eq("room_id", room_id)
        .eq("step", step)
        .execute()
        .data
    )


def advance(room: dict) -> bool:
    """Step r to r + 1, or to the reveal after the last step, once every entry
    for r is in or r's time is up (D3). Missing entries are stored empty first
    (D17). The move is one conditional update on the room's step, so two
    calls at once move it once. True if this call moved the game."""
    step, n = room["step"], room["player_count"]
    done = {entry["chain"] for entry in entries_at(room["id"], step)}
    at = now()
    if len(done) < n:
        if at < datetime.fromisoformat(room["step_ends_at"]):
            return False
        players = (
            supabase().table("players").select("id, seat").eq("room_id", room["id"]).execute().data
        )
        id_of_seat = {player["seat"]: player["id"] for player in players}
        missing = [
            {
                "room_id": room["id"],
                "chain": chain,
                "step": step,
                "author_player_id": id_of_seat[seat_for(chain, step, n)],
                "text": None,
            }
            for chain in range(n)
            if chain not in done
        ]
        # An answer that lands in the same moment keeps its place; the empty
        # one is skipped.
        supabase().table("entries").upsert(
            missing, on_conflict="room_id,chain,step", ignore_duplicates=True
        ).execute()
    if step + 1 < n:
        changes = {"step": step + 1, "step_ends_at": deadline(step + 1, at).isoformat()}
    else:
        changes = {"status": "reveal", "step_ends_at": None}
    rows = (
        supabase()
        .table("rooms")
        .update(changes)
        .eq("id", room["id"])
        .eq("status", "playing")
        .eq("step", step)
        .execute()
        .data
    )
    return bool(rows)


def all_chains(room: dict) -> list[list[Entry]]:
    players = (
        supabase().table("players").select("id, name").eq("room_id", room["id"]).execute().data
    )
    name_of = {player["id"]: player["name"] for player in players}
    rows = (
        supabase()
        .table("entries")
        .select("chain, step, author_player_id, text")
        .eq("room_id", room["id"])
        .order("chain")
        .order("step")
        .execute()
        .data
    )
    chains: list[list[Entry]] = [[] for _ in range(room["player_count"])]
    for row in rows:
        chains[row["chain"]].append(
            Entry(step=row["step"], name=name_of[row["author_player_id"]], text=row["text"])
        )
    return chains


@router.get("/{code}/game")
def get_game(code: str, user_id: UserId) -> GameOut:
    """The game as the asking player sees it."""
    room = find_room(code)
    me = seated(room, user_id)
    out = GameOut(
        status=room["status"],
        step=room["step"],
        player_count=room["player_count"],
        step_ends_at=room["step_ends_at"],
        server_now=now(),
        seat=None,
        received=None,
        submitted=False,
        submitted_count=0,
        chains=None,
    )
    if room["status"] == "playing":
        step, n = room["step"], room["player_count"]
        entries = entries_at(room["id"], step)
        out.submitted_count = len(entries)
        if me["seat"] < n:
            chain = chain_for(me["seat"], step, n)
            out.seat = me["seat"]
            out.submitted = any(entry["chain"] == chain for entry in entries)
            if step > 0:
                before = [e for e in entries_at(room["id"], step - 1) if e["chain"] == chain]
                out.received = before[0]["text"] if before else None
    elif room["status"] in ("reveal", "finished"):
        out.chains = all_chains(room)
    return out


@router.post("/{code}/entries", status_code=204)
def submit(code: str, body: EntryIn, user_id: UserId) -> None:
    """Stores this step's text on the chain whose turn it is for the asking
    player. The last entry of a step moves the game on."""
    room = find_room(code)
    if room["status"] != "playing" or room["step"] != body.step:
        raise HTTPException(status_code=409, detail="That step is over")
    me = seated(room, user_id)
    n = room["player_count"]
    if me["seat"] >= n:
        raise HTTPException(status_code=403, detail="You joined after the game started")
    try:
        supabase().table("entries").insert(
            {
                "room_id": room["id"],
                "chain": chain_for(me["seat"], body.step, n),
                "step": body.step,
                "author_player_id": me["id"],
                "text": body.text,
            }
        ).execute()
    except APIError as error:
        if error.code != UNIQUE_VIOLATION:
            raise
        raise HTTPException(status_code=409, detail="Already sent, or time ran out")
    advance(room)


@router.post("/{code}/advance", status_code=204)
def advance_room(code: str, body: StepIn, user_id: UserId) -> None:
    """A browser's countdown for `step` reached zero. The API checks the stored
    deadline against its own clock (D3); 409 means not yet."""
    room = find_room(code)
    seated(room, user_id)
    if room["status"] != "playing" or room["step"] != body.step:
        return  # Already moved on.
    if not advance(room):
        raise HTTPException(status_code=409, detail="Not yet")
