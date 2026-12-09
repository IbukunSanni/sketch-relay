from fastapi import APIRouter
from pydantic import BaseModel

from auth import UserId
from db import supabase
from routes.rooms import NameIn

router = APIRouter(tags=["players"])


class ProfileOut(BaseModel):
    # None until the player has picked one.
    name: str | None


# Proves the API knows who is asking: the user id behind the token.
@router.get("/me")
def me(user_id: UserId) -> dict[str, str]:
    return {"user_id": user_id}


# The name drop-in play shows under a player's panels (D25), asked once.
@router.get("/me/profile")
def read_profile(user_id: UserId) -> ProfileOut:
    rows = supabase().table("profiles").select("name").eq("user_id", user_id).execute().data
    return ProfileOut(name=rows[0]["name"] if rows else None)


# Sets the name, or changes it. Past panels show the new one too.
@router.post("/me/profile")
def save_profile(body: NameIn, user_id: UserId) -> ProfileOut:
    supabase().table("profiles").upsert({"user_id": user_id, "name": body.name}).execute()
    return ProfileOut(name=body.name)


class MyChain(BaseModel):
    id: str
    # How many panels it has, out of how many: all an open chain shows (D29).
    panels: int
    length: int
    finished: bool
    # A finished chain's first prompt, to know it by; None while it's open (D28).
    prompt: str | None


@router.get("/me/chains")
def my_chains(user_id: UserId) -> list[MyChain]:
    """Every chain I added to (D29), the one I added to last first."""
    mine = (
        supabase()
        .table("panels")
        .select("chain_id")
        .eq("author_id", user_id)
        .order("created_at", desc=True)
        .execute()
        .data
    )
    # Each chain once, where my latest panel on it puts it.
    ids = dict.fromkeys(row["chain_id"] for row in mine)
    order = {chain_id: i for i, chain_id in enumerate(ids)}
    if not order:
        return []
    rows = (
        supabase()
        .table("chains")
        .select("id, length, status, panels(position, text)")
        .in_("id", list(order))
        .execute()
        .data
    )
    chains = []
    for row in sorted(rows, key=lambda row: order[row["id"]]):
        finished = row["status"] == "finished"
        prompt = next(panel["text"] for panel in row["panels"] if panel["position"] == 0)
        chains.append(
            MyChain(
                id=row["id"],
                panels=len(row["panels"]),
                length=row["length"],
                finished=finished,
                prompt=prompt if finished else None,
            )
        )
    return chains
