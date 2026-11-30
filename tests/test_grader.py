import pytest

from puzzle.grader import (
    STUCK, Contradiction, State, exactly_once, frame_limits, grade,
    placement_known, ruling_out, singles,
)
from puzzle.space import PIECE_INDEX, is_unique
from tests.helpers import clue, cookie, grid

def bit(code: str) -> int:
    return 1 << PIECE_INDEX[cookie(code)]


def pieces(*codes: str) -> int:
    mask = 0
    for code in codes:
        mask |= bit(code)
    return mask


RED = pieces('rc', 'rs', 'rt')
BLUE = pieces('bc', 'bs', 'bt')


# --- individual rules ----------------------------------------------------------

def test_placement_known_applies_a_full_frame_clue():
    s = State.start([clue((0, 0, 'rc'), (2, 2, 'b'))])
    assert placement_known(s)
    assert s.domains[0] == bit('rc')
    assert s.domains[8] == BLUE
    assert not placement_known(s)


def test_frame_limits_keeps_piece_where_clue_can_reach():
    # empty cell on top: the red circle can never be in row 0
    s = State.start([clue((0, 0, ''), (1, 0, 'rc'))])
    assert frame_limits(s)
    for g in (0, 1, 2):
        assert not s.domains[g] & bit('rc')
    for g in range(3, 9):
        assert s.domains[g] & bit('rc')


def test_singles_cell_single():
    s = State.start([])
    s.domains[0] = bit('rc')
    assert singles(s)
    assert all(not s.domains[g] & bit('rc') for g in range(1, 9))


def test_singles_piece_single():
    s = State.start([])
    for g in range(1, 9):
        s.domains[g] &= ~bit('rc')
    assert singles(s)
    assert s.domains[0] == bit('rc')


def test_narrow_to_nothing_is_a_contradiction():
    s = State.start([])
    with pytest.raises(Contradiction):
        s.narrow(0, 0)


def test_ruling_out_drops_impossible_placement():
    s = State.start([clue((0, 0, 'rc'), (0, 1, 'bs'))])
    s.domains[0] &= ~bit('rc')
    assert ruling_out(s)
    assert (0, 0) not in s.placements[0]
    assert len(s.placements[0]) == 5


def test_ruling_out_narrows_cell_covered_by_every_placement():
    s = State.start([clue((0, 0, 'r'), (1, 0, 'r'))])
    s.placements[0] = [(0, 1), (1, 1)]  # middle column, top or bottom
    assert ruling_out(s)
    assert s.domains[4] == RED


def test_ruling_out_naked_pair():
    s = State.start([])
    s.domains[0] = s.domains[1] = pieces('rc', 'rs')
    assert ruling_out(s)
    assert all(not s.domains[g] & pieces('rc', 'rs') for g in range(2, 9))


def test_ruling_out_hidden_pair():
    s = State.start([])
    for g in range(2, 9):
        s.domains[g] &= ~pieces('rc', 'rs')
    assert ruling_out(s)
    assert s.domains[0] == s.domains[1] == pieces('rc', 'rs')


def test_exactly_once_certain_placement_is_the_placement():
    s = State.start([clue((0, 0, 'r'))])
    s.domains[4] = RED
    assert exactly_once(s)
    assert s.placements[0] == [(1, 1)]


def test_exactly_once_clue_must_not_match_elsewhere():
    s = State.start([clue((0, 0, 'r'), (0, 1, 'b'))])
    s.placements[0] = [(0, 0)]
    s.domains[3] = RED  # at shift (1, 0) the red cell already matches...
    assert exactly_once(s)
    assert not s.domains[4] & BLUE  # ...so cell 4 cannot be blue


# --- whole puzzles -------------------------------------------------------------

FULL = 'rc rt gs  rs gc gt  bc bt bs'

FIXTURES = {
    1: (FULL, [[(r, c, code) for (r, c), code in zip(
        [(r, c) for r in range(3) for c in range(3)], FULL.split())]]),
    3: (FULL, [
        [(0, 1, 'rt'), (1, 2, 'gt'), (2, 0, 'bc'), (2, 1, 'bt')],
        [(0, 0, 'rc'), (0, 2, 'gs'), (1, 0, 'rs'), (1, 1, 'gc')],
    ]),
    4: ('rs gs gt  gc rc rt  bs bc bt', [
        [(0, 0, 'rs'), (0, 2, 'gt'), (1, 1, 'rc'), (2, 2, 'bt')],
        [(0, 0, 'gc'), (0, 2, 't'), (1, 0, 'bs'), (1, 1, 'b')],
    ]),
    5: ('gs bc rt  rc gc rs  gt bs bt', [
        [(0, 0, 'g'), (0, 1, 'bc'), (1, 2, 'rs')],
        [(0, 0, 'c'), (0, 1, 'gc'), (1, 2, 'b')],
        [(0, 2, 'r'), (1, 1, 'g'), (2, 0, 'gt')],
        [(0, 0, 't'), (0, 1, 'b')],
    ]),
    6: ('rs gs bs  bt bc rc  gt gc rt', [
        [(0, 0, 'bt'), (0, 1, 'bc'), (1, 2, 'rt')],
        [(0, 0, 's'), (1, 1, 'rc'), (2, 0, 'c')],
        [(0, 0, 's'), (0, 1, 'g'), (0, 2, 'b')],
    ]),
    STUCK: ('rt rs bt  gt gc bc  rc gs bs', [
        [(0, 1, 'c'), (0, 2, 'bc'), (1, 0, 'rc')],
        [(0, 0, 'g'), (1, 1, 'gs'), (1, 2, 'bs')],
        [(0, 0, 'rt'), (0, 2, 'b'), (1, 1, 'g')],
    ]),
}


@pytest.mark.parametrize('expected', sorted(FIXTURES))
def test_fixture_grades(expected):
    codes, clue_cells = FIXTURES[expected]
    clues = [clue(*cells) for cells in clue_cells]
    assert is_unique(clues)
    result = grade(clues)
    assert result.grade == expected
    if expected == STUCK:
        assert result.grid is None
    else:
        assert result.grid == grid(codes)
