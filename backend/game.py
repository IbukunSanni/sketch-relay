"""The game's rules, with no database: plain functions the routes call."""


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
