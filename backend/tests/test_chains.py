from datetime import datetime, timedelta, timezone

import pytest

from chains import DRAW_HOLD_SECONDS, WRITE_HOLD_SECONDS, OpenChain, hold_until, is_held, pick_chain
from game import GRACE_SECONDS

NOW = datetime(2026, 12, 7, 12, 0, tzinfo=timezone.utc)
ME, YOU, THEM = "me", "you", "them"


def seconds(n: float) -> datetime:
    return NOW + timedelta(seconds=n)


def test_an_empty_pool_says_start_one():
    assert pick_chain([], ME, NOW) is None


def test_never_a_chain_whose_last_panel_is_mine():
    assert pick_chain([OpenChain("a", 3, ME)], ME, NOW) is None


def test_the_last_panel_is_all_that_counts():
    # I may have written earlier panels on it; D27 only stops two in a row.
    assert pick_chain([OpenChain("a", 3, YOU)], ME, NOW) == "a"


def test_a_deleted_author_never_blocks_a_chain():
    assert pick_chain([OpenChain("a", 3, None)], ME, NOW) == "a"


def test_never_one_someone_else_holds():
    held = OpenChain("a", 3, YOU, held_by=THEM, held_until=seconds(60))
    assert pick_chain([held], ME, NOW) is None


def test_my_own_hold_counts_as_held():
    # The route hands back my hold before it asks; this never hands it out.
    held = OpenChain("a", 3, YOU, held_by=ME, held_until=seconds(60))
    assert pick_chain([held], ME, NOW) is None


def test_a_hold_lasts_through_its_grace():
    # Its deadline passed a moment ago, but the holder's panel can still land.
    chain = OpenChain("a", 3, YOU, held_by=THEM, held_until=seconds(-(GRACE_SECONDS - 1)))
    assert is_held(chain, NOW)
    assert pick_chain([chain], ME, NOW) is None


def test_a_hold_past_its_grace_is_free():
    chain = OpenChain("a", 3, YOU, held_by=THEM, held_until=seconds(-GRACE_SECONDS))
    assert not is_held(chain, NOW)
    assert pick_chain([chain], ME, NOW) == "a"


def test_nobody_holding_is_free():
    assert not is_held(OpenChain("a", 3, YOU), NOW)


def test_the_fullest_goes_first():
    pool = [OpenChain("a", 2, YOU), OpenChain("b", 6, YOU), OpenChain("c", 4, THEM)]
    assert pick_chain(pool, ME, NOW) == "b"


def test_the_fullest_open_for_me_goes_first():
    # The fullest is mine and the next is held, so the third goes.
    pool = [
        OpenChain("mine", 8, ME),
        OpenChain("held", 7, YOU, held_by=THEM, held_until=seconds(30)),
        OpenChain("free", 5, YOU),
        OpenChain("short", 1, THEM),
    ]
    assert pick_chain(pool, ME, NOW) == "free"


def test_a_tie_goes_to_choice_with_only_the_tied_chains():
    pool = [OpenChain("a", 4, YOU), OpenChain("b", 2, YOU), OpenChain("c", 4, THEM)]
    offered = []

    def last(chains):
        offered.extend(c.id for c in chains)
        return chains[-1]

    assert pick_chain(pool, ME, NOW, choice=last) == "c"
    assert offered == ["a", "c"]


def test_a_tie_is_random_by_default():
    pool = [OpenChain("a", 4, YOU), OpenChain("b", 4, THEM)]
    # Both come up; 200 picks all landing on one has odds of 2 in 2^200.
    assert {pick_chain(pool, ME, NOW) for _ in range(200)} == {"a", "b"}


@pytest.mark.parametrize("panels", range(1, 9))
def test_any_open_chain_can_be_handed_out(panels):
    assert pick_chain([OpenChain("a", panels, YOU)], ME, NOW) == "a"


def test_a_skipped_chain_never_comes_straight_back():
    pool = [OpenChain("full", 6, YOU), OpenChain("next", 3, THEM)]
    assert pick_chain(pool, ME, NOW, skip={"full"}) == "next"


def test_skipping_the_only_chain_says_start_one():
    assert pick_chain([OpenChain("a", 3, YOU)], ME, NOW, skip={"a"}) is None


def test_words_are_held_a_minute_and_drawings_three():
    assert hold_until(0, NOW) == seconds(WRITE_HOLD_SECONDS) == seconds(60)
    assert hold_until(1, NOW) == seconds(DRAW_HOLD_SECONDS) == seconds(180)
    assert hold_until(8, NOW) == seconds(60)
