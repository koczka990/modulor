"""Compact notation for tests.

A piece is two letters: color (r/b/g) then shape (c/s/t), e.g. 'rc' is a
red circle. A reveal is a piece code, a single color or shape letter, or ''
for an empty clue cell.
"""
from puzzle.model import CellReveal, Clue, Cookie, Grid

_COLORS = {'r': 'red', 'b': 'blue', 'g': 'green'}
_SHAPES = {'c': 'circle', 's': 'square', 't': 'triangle'}


def cookie(code: str) -> Cookie:
    return Cookie(_COLORS[code[0]], _SHAPES[code[1]])


def grid(codes: str) -> Grid:
    """grid('rc rt gs  rs gc gt  bc bt bs') -> row-major Grid."""
    return Grid.from_list([cookie(code) for code in codes.split()])


def reveal(code: str) -> CellReveal:
    return CellReveal(
        color=next((_COLORS[ch] for ch in code if ch in _COLORS), None),
        shape=next((_SHAPES[ch] for ch in code if ch in _SHAPES), None),
    )


def clue(*cells) -> Clue:
    """clue((0, 0, 'rc'), (0, 1, 's'), (1, 0, '')) -> normalized Clue."""
    return Clue.of([((r, c), reveal(code)) for r, c, code in cells])
