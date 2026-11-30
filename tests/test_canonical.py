from puzzle.canonical import canonical_key
from tests.helpers import clue, grid


def test_renaming_colors_and_shapes_gives_the_same_key():
    a = canonical_key(
        grid('rc rt gs  rs gc gt  bc bt bs'),
        [clue((0, 0, 'rc'), (0, 1, 't')), clue((0, 0, 'g'))],
    )
    # red<->blue, circle<->square; clue order swapped
    b = canonical_key(
        grid('bs bt gc  bc gs gt  rs rt rc'),
        [clue((0, 0, 'g')), clue((0, 0, 'bs'), (0, 1, 't'))],
    )
    assert a == b


def test_different_puzzles_get_different_keys():
    sol = grid('rc rt gs  rs gc gt  bc bt bs')
    assert canonical_key(sol, [clue((0, 0, 'rc'))]) != canonical_key(sol, [clue((0, 0, 'rt'))])
