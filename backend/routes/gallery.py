"""Finished chains, for anyone (D28): one chain's page and the gallery. No
sign-in needed. An open chain stays hidden, so it's a 404 like one that
doesn't exist."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from db import supabase
from routes.drop_in import stamp
from routes.play import image_links

router = APIRouter(tags=["gallery"])

# Chains on one page of the gallery.
PAGE = 20


class PanelView(BaseModel):
    position: int
    # Its author's name; None if they've since been deleted.
    name: str | None
    # Words at an even position, a link to the drawing at an odd one.
    text: str | None
    image: str | None


class ChainView(BaseModel):
    id: str
    panels: list[PanelView]


class ChainCard(BaseModel):
    # A finished chain in the gallery: the first prompt, the first drawing
    # and the last line, as that's where the joke is (D24).
    id: str
    prompt: str
    drawing: str | None
    last: str


class GalleryOut(BaseModel):
    chains: list[ChainCard]
    # Pass as `before` for the next page; None when there are no more.
    more: datetime | None


@router.get("/chains/{chain_id}")
def finished_chain(chain_id: UUID) -> ChainView:
    """Every panel of a finished chain, with its author's name."""
    rows = (
        supabase()
        .table("chains")
        .select("id, panels(position, text, image_path, profiles(name))")
        .eq("id", str(chain_id))
        .eq("status", "finished")
        .execute()
        .data
    )
    if not rows:
        raise HTTPException(status_code=404, detail="No such chain")
    panels = sorted(rows[0]["panels"], key=lambda panel: panel["position"])
    links = image_links([panel["image_path"] for panel in panels if panel["image_path"]])
    return ChainView(
        id=rows[0]["id"],
        panels=[
            PanelView(
                position=panel["position"],
                name=panel["profiles"]["name"] if panel["profiles"] else None,
                text=panel["text"],
                image=links.get(panel["image_path"]) if panel["image_path"] else None,
            )
            for panel in panels
        ],
    )


@router.get("/chains")
def gallery(before: datetime | None = None) -> GalleryOut:
    """Finished chains, newest first: a page of them, or the page of chains
    that finished before `before`."""
    query = (
        supabase()
        .table("chains")
        .select("id, finished_at, panels(position, text, image_path)")
        .eq("status", "finished")
        .order("finished_at", desc=True)
        .limit(PAGE)
    )
    if before is not None:
        query = query.lt("finished_at", stamp(before))
    rows = query.execute().data
    chains = [(row, sorted(row["panels"], key=lambda panel: panel["position"])) for row in rows]
    links = image_links([panels[1]["image_path"] for _, panels in chains])
    return GalleryOut(
        chains=[
            ChainCard(
                id=row["id"],
                prompt=panels[0]["text"],
                drawing=links.get(panels[1]["image_path"]),
                last=panels[-1]["text"],
            )
            for row, panels in chains
        ],
        more=rows[-1]["finished_at"] if len(rows) == PAGE else None,
    )
