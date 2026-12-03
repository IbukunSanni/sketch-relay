"""The game's rules, with no database: plain functions the routes call."""

from datetime import datetime, timedelta

# How long each step lasts (Open: timer lengths). Step 4 gives the drawing
# steps their own.
WRITE_SECONDS = 30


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
    return now + timedelta(seconds=WRITE_SECONDS)
