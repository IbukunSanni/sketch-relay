"""Drop-in play (D23): chains anyone can add to, one panel at a time. The
rules live in chains.py; these routes read and write the tables (D25)."""

from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, HTTPException
from postgrest.exceptions import APIError
from pydantic import BaseModel
from storage3.types import CreateSignedUploadUrlOptions

from auth import UserId
from chains import OpenChain, hold_until, pick_chain
from db import supabase
from game import GRACE_SECONDS, is_drawing
from routes.play import BUCKET, Text, UploadOut, image_links, now
from routes.rooms import TRIES, UNIQUE_VIOLATION

router = APIRouter(tags=["drop-in"])


class PromptIn(BaseModel):
    text: Text


class ChainOut(BaseModel):
    id: str


class PlayIn(BaseModel):
    # Chains I just skipped, so the hand-out doesn't give them straight back.
    skip: list[str] = []


class PositionIn(BaseModel):
    # The position the browser is answering, so a late or repeated send
    # can't land on the next one.
    position: int


class PanelIn(PositionIn):
    # Words at an even position. A drawing sends none: it's already uploaded
    # to the one path the API chose for it.
    text: Text | None = None


class TurnOut(BaseModel):
    # The chain I hold, or None: nothing is open for me, so I start one.
    chain: str | None
    # Where my panel goes, out of how many, and whether it's a drawing.
    position: int | None = None
    length: int | None = None
    drawing: bool = False
    # The panel before mine, the only one I see (D28): its words, or a link
    # to its drawing.
    received: str | None = None
    received_image: str | None = None
    held_until: datetime | None = None
    # The API's clock, so a browser counts down against it, not its own.
    server_now: datetime


class PanelOut(BaseModel):
    # Whether my panel was the chain's last.
    finished: bool


def stamp(at: datetime) -> str:
    """A time for a PostgREST filter: UTC with a Z, as a + in a query string
    can arrive as a space."""
    return at.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def drawing_path(chain_id: str, position: int) -> str:
    return f"chains/{chain_id}/{position}.png"


def require_profile(user_id: str) -> None:
    """A panel shows its author's name, so a player picks one before adding any (D25)."""
    rows = supabase().table("profiles").select("user_id").eq("user_id", user_id).execute().data
    if not rows:
        raise HTTPException(status_code=409, detail="Pick a name first")


def open_chains() -> list[OpenChain]:
    """Every open chain, as the hand-out sees it."""
    rows = (
        supabase()
        .table("chains")
        .select("id, held_by, held_until, panels(position, author_id)")
        .eq("status", "open")
        .execute()
        .data
    )
    chains = []
    for row in rows:
        panels = sorted(row["panels"], key=lambda panel: panel["position"])
        chains.append(
            OpenChain(
                id=row["id"],
                panels=len(panels),
                last_author=panels[-1]["author_id"] if panels else None,
                held_by=row["held_by"],
                held_until=datetime.fromisoformat(row["held_until"]) if row["held_until"] else None,
            )
        )
    return chains


def my_hold(user_id: str, at: datetime) -> str | None:
    """The chain I hold with time left on it, if any: one at a time (D26)."""
    rows = (
        supabase()
        .table("chains")
        .select("id")
        .eq("status", "open")
        .eq("held_by", user_id)
        .gt("held_until", stamp(at))
        .order("held_until", desc=True)
        .limit(1)
        .execute()
        .data
    )
    return rows[0]["id"] if rows else None


def keep_one_hold(user_id: str, at: datetime, taken: str) -> str:
    """Two Plays at once from one player (a double click, or React running an
    effect twice in development) can each take a hold. Each then keeps the
    same one, the lowest id, and lets the others go, so a player holds one
    chain at a time (D26)."""
    rows = (
        supabase()
        .table("chains")
        .select("id")
        .eq("status", "open")
        .eq("held_by", user_id)
        .gt("held_until", stamp(at))
        .execute()
        .data
    )
    ids = sorted(row["id"] for row in rows) or [taken]
    for other in ids[1:]:
        supabase().table("chains").update({"held_by": None, "held_until": None}).eq(
            "id", other
        ).eq("held_by", user_id).execute()
    return ids[0]


def turn_out(chain_id: str) -> TurnOut:
    """My turn on a chain I hold: where my panel goes, and the panel before it."""
    chain = (
        supabase()
        .table("chains")
        .select("length, held_until, panels(position, text, image_path)")
        .eq("id", chain_id)
        .execute()
        .data[0]
    )
    panels = sorted(chain["panels"], key=lambda panel: panel["position"])
    last = panels[-1] if panels else {"text": None, "image_path": None}
    position = len(panels)
    image = last["image_path"]
    return TurnOut(
        chain=chain_id,
        position=position,
        length=chain["length"],
        drawing=is_drawing(position),
        received=last["text"],
        received_image=image_links([image]).get(image) if image else None,
        held_until=chain["held_until"],
        server_now=now(),
    )


def holding(chain_id: str, user_id: str, at: datetime) -> tuple[dict, int]:
    """The chain, if I hold it at `at`, and the position my panel goes at; or
    why I can't add to it. A hold still counts through D21's grace."""
    rows = (
        supabase()
        .table("chains")
        .select("id, length, status, held_by, held_until, panels(position)")
        .eq("id", chain_id)
        .execute()
        .data
    )
    if not rows:
        raise HTTPException(status_code=404, detail="No such chain")
    chain = rows[0]
    position = len(chain["panels"])
    if chain["status"] != "open" or position >= chain["length"]:
        raise HTTPException(status_code=409, detail="That chain is finished")
    if chain["held_by"] != user_id:
        raise HTTPException(status_code=409, detail="You don't hold this chain")
    if at >= datetime.fromisoformat(chain["held_until"]) + timedelta(seconds=GRACE_SECONDS):
        raise HTTPException(status_code=409, detail="Time's up")
    return chain, position


# A new chain, opened by my prompt as panel 0. Nobody holds it, so the next
# Play can hand it on (D26).
@router.post("/chains")
def start_chain(body: PromptIn, user_id: UserId) -> ChainOut:
    require_profile(user_id)
    chain = supabase().table("chains").insert({}).execute().data[0]
    try:
        supabase().table("panels").insert(
            {"chain_id": chain["id"], "position": 0, "author_id": user_id, "text": body.text}
        ).execute()
    except Exception:
        # No transactions through the client: take the empty chain back out,
        # so the hand-out never finds a chain with no panels.
        supabase().table("chains").delete().eq("id", chain["id"]).execute()
        raise
    return ChainOut(id=chain["id"])


@router.post("/play")
def play(body: PlayIn, user_id: UserId) -> TurnOut:
    """My next turn (D26): the chain I already hold, or a new hold on the one
    the hand-out picks. `chain` None means nothing is open for me, so I
    start one."""
    require_profile(user_id)
    at = now()
    mine = my_hold(user_id, at)
    if mine:
        return turn_out(mine)
    for _ in range(TRIES):
        chains = open_chains()
        pick = pick_chain(chains, user_id, at, skip=set(body.skip))
        if pick is None:
            return TurnOut(chain=None, server_now=at)
        position = next(chain.panels for chain in chains if chain.id == pick)
        # The hold is one conditional update: it lands only if nobody holds
        # the chain, or the last hold and its grace are over (is_held), so
        # two players asking at once can't both hold it.
        free_since = at - timedelta(seconds=GRACE_SECONDS)
        rows = (
            supabase()
            .table("chains")
            .update({"held_by": user_id, "held_until": hold_until(position, at).isoformat()})
            .eq("id", pick)
            .eq("status", "open")
            .or_(f"held_until.is.null,held_until.lte.{stamp(free_since)}")
            .execute()
            .data
        )
        if rows:
            return turn_out(keep_one_hold(user_id, at, pick))
        # Someone held it first; look again.
        at = now()
    raise HTTPException(status_code=503, detail="Busy, try again")


@router.post("/chains/{chain_id}/drawing-upload")
def drawing_upload(chain_id: UUID, body: PositionIn, user_id: UserId) -> UploadOut:
    """A signed upload URL for my drawing on a chain I hold, for the one path
    the API chooses (D5). The image never passes through the API."""
    chain, position = holding(str(chain_id), user_id, now())
    if body.position != position:
        raise HTTPException(status_code=409, detail="That panel is done")
    if not is_drawing(position):
        raise HTTPException(status_code=400, detail="This panel is words, not a drawing")
    # upsert, so a second try after a failed upload can write the same path.
    signed = (
        supabase()
        .storage.from_(BUCKET)
        .create_signed_upload_url(
            drawing_path(chain["id"], position), CreateSignedUploadUrlOptions(upsert="true")
        )
    )
    return UploadOut(path=signed["path"], token=signed["token"])


@router.post("/chains/{chain_id}/panels")
def add_panel(chain_id: UUID, body: PanelIn, user_id: UserId) -> PanelOut:
    """Stores my panel on a chain I hold: my words, or the drawing I uploaded.
    Then I let go of the chain, or it's finished if mine was the last."""
    at = now()
    chain, position = holding(str(chain_id), user_id, at)
    if body.position != position:
        raise HTTPException(status_code=409, detail="That panel is done")
    if is_drawing(position):
        path = drawing_path(chain["id"], position)
        if not supabase().storage.from_(BUCKET).exists(path):
            raise HTTPException(status_code=400, detail="Upload the drawing first")
        panel = {"text": None, "image_path": path}
    elif body.text is None:
        raise HTTPException(status_code=400, detail="Write something first")
    else:
        panel = {"text": body.text}
    try:
        supabase().table("panels").insert(
            {"chain_id": chain["id"], "position": position, "author_id": user_id, **panel}
        ).execute()
    except APIError as error:
        if error.code != UNIQUE_VIOLATION:
            raise
        raise HTTPException(status_code=409, detail="Already sent")
    finished = position + 1 >= chain["length"]
    if finished:
        # Whoever holds it now, the chain is complete.
        supabase().table("chains").update(
            {"status": "finished", "finished_at": at.isoformat(), "held_by": None, "held_until": None}
        ).eq("id", chain["id"]).eq("status", "open").execute()
    else:
        # Only my own hold: never clear one someone else has taken since.
        supabase().table("chains").update({"held_by": None, "held_until": None}).eq(
            "id", chain["id"]
        ).eq("held_by", user_id).execute()
    return PanelOut(finished=finished)


@router.post("/chains/{chain_id}/skip", status_code=204)
def skip(chain_id: UUID, user_id: UserId) -> None:
    """Lets go of a chain I hold without adding to it. The browser then asks
    Play again with this chain in `skip`."""
    rows = (
        supabase()
        .table("chains")
        .update({"held_by": None, "held_until": None})
        .eq("id", str(chain_id))
        .eq("held_by", user_id)
        .execute()
        .data
    )
    if not rows:
        raise HTTPException(status_code=409, detail="You don't hold this chain")
