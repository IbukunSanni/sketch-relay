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
