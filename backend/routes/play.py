"""The game in play: what each player sees, submitting an entry, and moving
on to the next step."""

from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, HTTPException
from postgrest.exceptions import APIError
from pydantic import BaseModel, StringConstraints
from storage3.types import CreateSignedUploadUrlOptions

from auth import UserId
from db import supabase
from game import GRACE_SECONDS, HOST_SECONDS, chain_for, deadline, is_drawing, seat_for
from routes.rooms import UNIQUE_VIOLATION, find_room, player_of

router = APIRouter(prefix="/rooms", tags=["game"])

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]

# The private bucket for drawings (D5, migration 0003).
BUCKET = "drawings"
# How long a link to a drawing works. A game is over well within it.
IMAGE_LINK_SECONDS = 3600


class StepIn(BaseModel):
    # The step the browser is looking at, so a late or repeated request
    # can't act on the next one.
    step: int


class EntryIn(StepIn):
    # The text for a written step. A drawing step sends none: the drawing is
    # already uploaded to the one path the API chose for it.
    text: Text | None = None


class UploadOut(BaseModel):
    # Where the drawing goes, and the token that lets this browser upload
    # to that one path (D5).
    path: str
    token: str


class Entry(BaseModel):
    step: int
    name: str
    # The text of a written step; None for a drawing, or when time ran out.
    text: str | None
    # A link to the drawing of a drawing step; None for text, or when time ran out.
    image: str | None


class GameOut(BaseModel):
    status: str
    # While playing, the step. In the reveal, the entry being shown, counted
    # from 0 through every chain in turn.
    step: int | None
    player_count: int | None
    step_ends_at: datetime | None
    # The API's clock, so a browser can count down against it, not its own.
    server_now: datetime
    # Whether this step is a drawing.
    drawing: bool
    # The asking player's seat while playing; None for a seat that joined in
    # the same instant as Start and has no turns.
    seat: int | None
    # The entry before this player's on the chain they hold now: its text,
    # or a link to its drawing. Both None at step 0, or when the player
    # before ran out of time.
    received: str | None
    received_image: str | None
    submitted: bool
    submitted_count: int
    # The chains in order: only what has been shown so far in the reveal,
    # everything once it's finished, None before that.
    chains: list[list[Entry]] | None


def now() -> datetime:
    return datetime.now(timezone.utc)


def seated(room: dict, user_id: str) -> dict:
    player = player_of(room["id"], user_id)
    if player is None:
        raise HTTPException(status_code=403, detail="Join the room first")
    return player


def turn(room: dict, user_id: str, step: int) -> tuple[dict, int]:
    """The asking player and the chain they answer at `step`, or the reason
    they can't."""
    if room["status"] != "playing" or room["step"] != step:
        raise HTTPException(status_code=409, detail="That step is over")
    me = seated(room, user_id)
    n = room["player_count"]
    if me["seat"] >= n:
        raise HTTPException(status_code=403, detail="You joined after the game started")
    return me, chain_for(me["seat"], step, n)


def drawing_path(room_id: str, chain: int, step: int) -> str:
    return f"{room_id}/{chain}/{step}.png"


def image_links(paths: list[str]) -> dict[str, str]:
    """A link to each drawing, by path, in one call to Storage."""
    if not paths:
        return {}
    signed = supabase().storage.from_(BUCKET).create_signed_urls(paths, IMAGE_LINK_SECONDS)
    return {item["path"]: item["signedURL"] for item in signed if item["signedURL"]}


def entries_at(room_id: str, step: int) -> list[dict]:
    return (
        supabase()
        .table("entries")
        .select("chain, text, image_path")
        .eq("room_id", room_id)
        .eq("step", step)
        .execute()
        .data
    )


def move(room: dict, changes: dict) -> bool:
    """Changes the room only if it is still where `room` says, so two requests
    at once move it once. True if this call moved it."""
    rows = (
        supabase()
        .table("rooms")
        .update(changes)
        .eq("id", room["id"])
        .eq("status", room["status"])
        .eq("step", room["step"])
        .execute()
        .data
    )
    return bool(rows)


def show(position: int, at: datetime) -> dict:
    """The room's changes to show entry `position` in the reveal."""
    until = at + timedelta(seconds=HOST_SECONDS)
    return {"status": "reveal", "step": position, "step_ends_at": until.isoformat()}


def advance(room: dict) -> bool:
    """Step r to r + 1, or to the reveal after the last step, once every entry
    for r is in or r's time is up (D3), plus a short grace for answers sent
    as it ran out. Missing entries are stored empty first (D17). True if this
    call moved the game."""
    step, n = room["step"], room["player_count"]
    done = {entry["chain"] for entry in entries_at(room["id"], step)}
    at = now()
    if len(done) < n:
        grace = timedelta(seconds=GRACE_SECONDS)
        if at < datetime.fromisoformat(room["step_ends_at"]) + grace:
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
        return move(room, {"step": step + 1, "step_ends_at": deadline(step + 1, at).isoformat()})
    return move(room, show(0, at))


def chains_shown(room: dict) -> list[list[Entry]]:
    """Every chain in order, as far as the reveal has come. Each chain has
    exactly n entries by now, so the first k rows are the first k shown."""
    n = room["player_count"]
    shown = room["step"] + 1 if room["status"] == "reveal" else n * n
    players = (
        supabase().table("players").select("id, name").eq("room_id", room["id"]).execute().data
    )
    name_of = {player["id"]: player["name"] for player in players}
    rows = (
        supabase()
        .table("entries")
        .select("chain, step, author_player_id, text, image_path")
        .eq("room_id", room["id"])
        .order("chain")
        .order("step")
        .limit(shown)
        .execute()
        .data
    )
    links = image_links([row["image_path"] for row in rows if row["image_path"]])
    chains: list[list[Entry]] = [[] for _ in range(n)]
    for row in rows:
        chains[row["chain"]].append(
            Entry(
                step=row["step"],
                name=name_of[row["author_player_id"]],
                text=row["text"],
                image=links.get(row["image_path"]) if row["image_path"] else None,
            )
        )
    return [chain for chain in chains if chain]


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
        drawing=room["status"] == "playing" and is_drawing(room["step"]),
        seat=None,
        received=None,
        received_image=None,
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
                if before:
                    out.received = before[0]["text"]
                    if before[0]["image_path"]:
                        path = before[0]["image_path"]
                        out.received_image = image_links([path]).get(path)
    elif room["status"] in ("reveal", "finished"):
        out.chains = chains_shown(room)
    return out


@router.post("/{code}/drawing-upload")
def drawing_upload(code: str, body: StepIn, user_id: UserId) -> UploadOut:
    """A signed upload URL for this player's drawing at `step`, for the one
    path the API chooses (D5). The image never passes through the API."""
    room = find_room(code)
    if not is_drawing(body.step):
        raise HTTPException(status_code=400, detail="This step is written, not drawn")
    _, chain = turn(room, user_id, body.step)
    path = drawing_path(room["id"], chain, body.step)
    # upsert, so a second try after a failed upload can write the same path.
    signed = (
        supabase()
        .storage.from_(BUCKET)
        .create_signed_upload_url(path, CreateSignedUploadUrlOptions(upsert="true"))
    )
    return UploadOut(path=signed["path"], token=signed["token"])


@router.post("/{code}/entries", status_code=204)
def submit(code: str, body: EntryIn, user_id: UserId) -> None:
    """Stores this step's entry on the chain whose turn it is for the asking
    player: the text, or the drawing already uploaded. The last entry of a
    step moves the game on."""
    room = find_room(code)
    me, chain = turn(room, user_id, body.step)
    if is_drawing(body.step):
        path = drawing_path(room["id"], chain, body.step)
        if not supabase().storage.from_(BUCKET).exists(path):
            raise HTTPException(status_code=400, detail="Upload the drawing first")
        entry = {"text": None, "image_path": path}
    elif body.text is None:
        raise HTTPException(status_code=400, detail="Write something first")
    else:
        entry = {"text": body.text}
    try:
        supabase().table("entries").insert(
            {
                "room_id": room["id"],
                "chain": chain,
                "step": body.step,
                "author_player_id": me["id"],
                **entry,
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


@router.post("/{code}/reveal", status_code=204)
def reveal(code: str, body: StepIn, user_id: UserId) -> None:
    """Shows the next entry, or finishes after the last. The host's to press,
    until the host has been quiet for HOST_SECONDS."""
    room = find_room(code)
    seated(room, user_id)
    if room["status"] != "reveal" or room["step"] != body.step:
        return  # Already moved on.
    at = now()
    if room["host_user_id"] != user_id and at < datetime.fromisoformat(room["step_ends_at"]):
        raise HTTPException(status_code=403, detail="The host moves the reveal on")
    if body.step + 1 < room["player_count"] ** 2:
        move(room, show(body.step + 1, at))
    else:
        move(room, {"status": "finished", "step_ends_at": None})
