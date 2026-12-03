"""The game's rules, with no database: plain functions the routes call."""

from datetime import datetime, timedelta

# How long each step lasts (Open: timer lengths).
WRITE_SECONDS = 30
DRAW_SECONDS = 90

# Entries still land for this long after the countdown shows zero: when time
# runs out, a browser sends whatever is in its text box or on its canvas,
# and an upload needs a moment. Only then are missing entries stored empty.
GRACE_SECONDS = 5

# In the reveal only the host moves on, until this long after the last move.
# Then any player can, so a host who has left doesn't end the party.
HOST_SECONDS = 20


def is_drawing(step: int) -> bool:
    """Step 0 is a written prompt; after that, odd steps are drawings and
    even steps describe the drawing before them."""
    return step % 2 == 1


def chain_for(seat: int, step: int, n: int) -> int:
    """The chain the player in `seat` works on at `step`, in a game of `n`.

    At step r, seat i works on chain (i + r) mod n. Chain c starts with seat
    c's own prompt at step 0 and passes to the seat one below after each
    step. Over n steps every seat works on every chain once, and at every
    step each chain has exactly one seat.

    A seat or step outside the game is a bug in the caller, so it raises
    rather than wrapping round to a chain that looks right.
    """
    if not 0 <= seat < n:
        raise ValueError(f"Seat {seat} is not in a game of {n}")
    if not 0 <= step < n:
        raise ValueError(f"Step {step} is not in a game of {n}")
    return (seat + step) % n


def seat_for(chain: int, step: int, n: int) -> int:
    """Whose turn `chain` is at `step`: the inverse of `chain_for`. When time
    runs out, a missing entry is stored empty under this seat (D17)."""
    if not 0 <= chain < n:
        raise ValueError(f"Chain {chain} is not in a game of {n}")
    if not 0 <= step < n:
        raise ValueError(f"Step {step} is not in a game of {n}")
    return (chain - step) % n


def deadline(step: int, now: datetime) -> datetime:
    """When `step`'s time is up, if it starts at `now` (D3)."""
    return now + timedelta(seconds=DRAW_SECONDS if is_drawing(step) else WRITE_SECONDS)
