from itertools import product

from puzzle.model import ALL_COOKIES, COLORS, SHAPES, CellReveal, Clue, Cookie, Grid
from tests.helpers import clue, cookie, grid

SOLUTION = grid('rc rt gs  rs gc gt  bc bt bs')


def test_all_cookies_covers_all_combinations():
    assert len(ALL_COOKIES) == 9
    assert set(ALL_COOKIES) == {Cookie(c, s) for c, s in product(COLORS, SHAPES)}


def test_grid_list_round_trip():
    pieces = list(ALL_COOKIES)
    g = Grid.from_list(pieces)
    assert g[(0, 0)] == pieces[0]
    assert g[(2, 2)] == pieces[8]
    assert g.to_list() == pieces


def test_reveal_matches():
    assert CellReveal('red', 'circle').matches(cookie('rc'))
    assert CellReveal('red', None).matches(cookie('rs'))
    assert CellReveal(None, 'square').matches(cookie('bs'))
    assert not CellReveal('red', None).matches(cookie('bs'))
    assert CellReveal().is_empty
    assert CellReveal().matches(cookie('gt'))


def test_clue_of_normalizes_offsets():
    a = Clue.of([((1, 1), CellReveal('red')), ((2, 2), CellReveal())])
    b = Clue.of([((0, 0), CellReveal('red')), ((1, 1), CellReveal())])
    assert a == b
    assert a.cells[0][0] == (0, 0)


def test_clue_size_and_placements():
    row = clue((0, 0, 'r'), (0, 1, ''), (0, 2, 'b'))
    assert (row.height, row.width) == (1, 3)
    assert row.placements() == [(0, 0), (1, 0), (2, 0)]
    domino = clue((0, 0, ''), (1, 0, 'rc'))
    assert domino.placements() == [(0, 0), (0, 1), (0, 2), (1, 0), (1, 1), (1, 2)]
    full = clue((0, 0, 'rc'), (2, 2, 'bs'), (1, 1, ''))
    assert full.is_full_frame
    assert full.placements() == [(0, 0)]


def test_revealed_at_skips_empty_cells_and_shifts():
    domino = clue((0, 0, ''), (1, 0, 'rc'))
    assert domino.revealed_at((1, 2)) == [((2, 2), CellReveal('red', 'circle'))]


def test_match_count():
    # red in row 0 and row 1 (rc/rs), so a color-only red clue matches twice
    assert clue((0, 0, 'r')).match_count(SOLUTION) == 3
    assert clue((0, 0, 'rc'), (0, 1, 'rt')).match_count(SOLUTION) == 1
    assert clue((0, 0, ''), (1, 0, 'rs')).match_count(SOLUTION) == 1
    assert clue((0, 0, 'b'), (0, 1, 'b')).match_count(SOLUTION) == 2
