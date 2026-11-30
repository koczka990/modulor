import pytest

from puzzle.grader import Contradiction, State, frame_limits, placement_known, singles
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
