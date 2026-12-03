from datetime import datetime, timezone

import pytest

from game import DRAW_SECONDS, WRITE_SECONDS, chain_for, deadline, is_drawing, seat_for

# The game needs 3 players or more (D17); a party rarely passes 8.
SIZES = range(3, 9)


def test_three_players_by_hand():
    # Rows are steps 0-2, columns are seats 0-2. The three promises below
    # also hold for (seat - step) mod n, so this table pins the direction.
    assert [[chain_for(seat, step, 3) for seat in range(3)] for step in range(3)] == [
        [0, 1, 2],
        [1, 2, 0],
        [2, 0, 1],
    ]


@pytest.mark.parametrize("n", SIZES)
def test_every_step_gives_each_chain_one_player(n):
    for step in range(n):
        chains = [chain_for(seat, step, n) for seat in range(n)]
        assert sorted(chains) == list(range(n))


@pytest.mark.parametrize("n", SIZES)
def test_every_player_works_on_each_chain_once(n):
    for seat in range(n):
        chains = [chain_for(seat, step, n) for step in range(n)]
        assert sorted(chains) == list(range(n))


@pytest.mark.parametrize("n", SIZES)
def test_chain_c_starts_with_player_c(n):
    for c in range(n):
        assert chain_for(c, 0, n) == c


@pytest.mark.parametrize("seat, step", [(-1, 0), (3, 0), (0, -1), (0, 3)])
def test_a_seat_or_step_outside_the_game_raises(seat, step):
    with pytest.raises(ValueError):
        chain_for(seat, step, 3)


@pytest.mark.parametrize("n", SIZES)
def test_seat_for_undoes_chain_for(n):
    for seat in range(n):
        for step in range(n):
            assert seat_for(chain_for(seat, step, n), step, n) == seat


@pytest.mark.parametrize("chain, step", [(-1, 0), (3, 0), (0, -1), (0, 3)])
def test_a_chain_or_step_outside_the_game_raises(chain, step):
    with pytest.raises(ValueError):
        seat_for(chain, step, 3)


def test_odd_steps_are_drawings():
    assert [is_drawing(step) for step in range(5)] == [False, True, False, True, False]


def test_drawing_steps_get_longer():
    start = datetime(2026, 12, 2, tzinfo=timezone.utc)
    assert (deadline(0, start) - start).total_seconds() == WRITE_SECONDS
    assert (deadline(1, start) - start).total_seconds() == DRAW_SECONDS
    assert (deadline(2, start) - start).total_seconds() == WRITE_SECONDS
