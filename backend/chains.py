"""Drop-in play's rules, with no database: plain functions the routes call.
Which chain a player is handed, and for how long they hold it (D26, D27)."""

import random
from collections.abc import Callable, Collection, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta

from game import GRACE_SECONDS, is_drawing

# How long a player holds a chain (D26): longer than a room's steps, as
# nobody is waiting on one player here.
WRITE_HOLD_SECONDS = 60
DRAW_HOLD_SECONDS = 180


@dataclass(frozen=True)
class OpenChain:
    """What the hand-out needs to know about one open chain."""

    id: str
    # How many panels it has; the next one goes at this position.
    panels: int
    # Who wrote the last panel; None if that player has since been deleted.
    last_author: str | None
    # Who holds it, and until when (D26); both None when nobody does.
    held_by: str | None = None
    held_until: datetime | None = None


def is_held(chain: OpenChain, now: datetime) -> bool:
    """Whether someone holds `chain` at `now`. A hold lasts GRACE_SECONDS past
    its deadline, while its holder's last-second panel can still land (D21);
    handing the chain on sooner would turn that panel away."""
    return chain.held_until is not None and now < chain.held_until + timedelta(seconds=GRACE_SECONDS)


def hold_until(position: int, now: datetime) -> datetime:
    """When a hold taken at `now` for the panel at `position` runs out: the
    same rule as a room's steps, 0 and even words, odd drawings."""
    seconds = DRAW_HOLD_SECONDS if is_drawing(position) else WRITE_HOLD_SECONDS
    return now + timedelta(seconds=seconds)


def pick_chain(
    chains: Sequence[OpenChain],
    me: str,
    now: datetime,
    skip: Collection[str] = (),
    choice: Callable[[list[OpenChain]], OpenChain] = random.choice,
) -> str | None:
    """The id of the open chain to hand `me`, or None: nothing is open for me,
    so I start one.

    A chain is open for me when nobody holds it and its last panel isn't
    mine: I can come back to a chain, but never add two panels in a row
    (D27). Of those, the chain with the most panels goes first, so chains
    finish sooner and few stay open; `choice` breaks a tie. Chains in `skip`
    are ones I just skipped: without it, the fullest would come straight back.

    The route gives back a chain I already hold before it asks this, so here
    my own hold counts as held like anyone else's.
    """
    open_for_me = [
        c for c in chains if c.last_author != me and c.id not in skip and not is_held(c, now)
    ]
    if not open_for_me:
        return None
    most = max(c.panels for c in open_for_me)
    return choice([c for c in open_for_me if c.panels == most]).id
