from itertools import permutations
from typing import Sequence, Tuple

from puzzle.model import COLORS, SHAPES, CellReveal, Clue, Cookie, Grid

Key = Tuple


def canonical_key(solution: Grid, clues: Sequence[Clue]) -> Key:
    """Identical for puzzles that differ only by renaming colors or shapes."""
    return min(
        _relabeled(solution, clues, dict(zip(COLORS, cs)), dict(zip(SHAPES, ss)))
        for cs in permutations(COLORS)
        for ss in permutations(SHAPES)
    )


def _relabeled(solution, clues, color_map, shape_map) -> Key:
    def cookie(c: Cookie):
        return (color_map[c.color], shape_map[c.shape])

    def reveal(r: CellReveal):
        return (
            color_map[r.color] if r.color else '',
            shape_map[r.shape] if r.shape else '',
        )

    grid = tuple(cookie(c) for c in solution.to_list())
    clue_keys = tuple(sorted(
        tuple((off, reveal(rev)) for off, rev in clue.cells) for clue in clues
    ))
    return (grid, clue_keys)
