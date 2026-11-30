import random

from puzzle.model import ALL_COOKIES, Grid
from puzzle.space import (
    ALL, N_ARRANGEMENTS, arrangement_index, clue_mask, clues_mask, grid_at,
    is_unique, iter_indices, solutions,
)
from tests.helpers import clue, grid

SOLUTION = grid('rc rt gs  rs gc gt  bc bt bs')


def test_first_arrangement_is_cookie_order():
    assert grid_at(0) == Grid.from_list(list(ALL_COOKIES))
    assert arrangement_index(grid_at(0)) == 0


def test_index_round_trip():
    rng = random.Random(0)
    for _ in range(200):
        i = rng.randrange(N_ARRANGEMENTS)
        assert arrangement_index(grid_at(i)) == i


def test_iter_indices():
    assert list(iter_indices(0b10110)) == [1, 2, 4]


def test_clue_mask_agrees_with_direct_check():
    rng = random.Random(1)
    clues = [
        clue((0, 0, 'r'), (0, 1, 's')),
        clue((0, 0, 'b'), (1, 1, '')),
        clue((0, 0, 'gc')),
        clue((0, 0, 't'), (1, 0, 't'), (2, 0, 't')),
    ]
    for c in clues:
        mask = clue_mask(c)
        for _ in range(300):
            i = rng.randrange(N_ARRANGEMENTS)
            assert bool(mask >> i & 1) == (c.match_count(grid_at(i)) == 1)


def test_single_full_clue_is_unique():
    full = clue(*[(r, c, code) for (r, c), code in zip(
        [(r, c) for r in range(3) for c in range(3)],
        'rc rt gs rs gc gt bc bt bs'.split(),
    )])
    assert is_unique([full])
    assert solutions([full]) == [SOLUTION]


def test_no_clues_allows_everything():
    assert clues_mask([]) == ALL
    assert not is_unique([])
