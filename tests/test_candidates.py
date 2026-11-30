import random

from puzzle.candidates import make_reveal, sample_clue
from puzzle.config import TIERS
from puzzle.model import CellReveal
from puzzle.patterns import is_connected
from tests.helpers import cookie, grid

SOLUTION = grid('rc rt gs  rs gc gt  bc bt bs')


def test_make_reveal():
    rc = cookie('rc')
    assert make_reveal(rc, 'full') == CellReveal('red', 'circle')
    assert make_reveal(rc, 'color') == CellReveal('red', None)
    assert make_reveal(rc, 'shape') == CellReveal(None, 'circle')
    assert make_reveal(rc, 'empty') == CellReveal()


def test_sampled_clues_are_valid():
    cfg = TIERS['intermediate']
    rng = random.Random(0)
    clues = [sample_clue(SOLUTION, cfg, rng) for _ in range(500)]
    valid = [c for c in clues if c is not None]
    assert len(valid) > 100
    for c in valid:
        assert cfg.min_cells <= len(c.cells) <= cfg.max_cells
        assert not all(rev.is_empty for _, rev in c.cells)
        assert is_connected(off for off, _ in c.cells)
        assert c.match_count(SOLUTION) == 1
