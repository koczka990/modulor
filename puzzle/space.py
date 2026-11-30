"""Every possible arrangement of the 9 pieces, indexed 0..9!-1.

Sets of arrangements are Python ints used as bitsets: bit i is set when
arrangement i is in the set. Arrangement i is the i-th permutation of
ALL_COOKIES in lexicographic order (as produced by itertools.permutations).
"""
from functools import lru_cache
from itertools import permutations
from math import factorial
from typing import Iterator, List, Sequence, Tuple

from puzzle.model import ALL_COOKIES, CELLS, CellReveal, Clue, Grid, Offset

N_ARRANGEMENTS = factorial(9)
ALL = (1 << N_ARRANGEMENTS) - 1
PIECE_INDEX = {cookie: i for i, cookie in enumerate(ALL_COOKIES)}


@lru_cache(maxsize=1)
def _piece_table() -> Tuple[Tuple[int, ...], ...]:
    """_piece_table()[cell][piece]: arrangements with that piece in that cell."""
    size = N_ARRANGEMENTS // 8
    raw = [[bytearray(size) for _ in range(9)] for _ in range(9)]
    for i, perm in enumerate(permutations(range(9))):
        byte, bit = i >> 3, 1 << (i & 7)
        for cell, piece in enumerate(perm):
            raw[cell][piece][byte] |= bit
    return tuple(
        tuple(int.from_bytes(b, 'little') for b in row) for row in raw
    )


@lru_cache(maxsize=None)
def reveal_mask(cell_index: int, reveal: CellReveal) -> int:
    """Arrangements whose piece at cell_index matches the reveal."""
    row = _piece_table()[cell_index]
    mask = 0
    for piece, cookie in enumerate(ALL_COOKIES):
        if reveal.matches(cookie):
            mask |= row[piece]
    return mask


def placement_mask(clue: Clue, offset: Offset) -> int:
    """Arrangements where the clue matches at this placement."""
    mask = ALL
    for (r, c), reveal in clue.revealed_at(offset):
        mask &= reveal_mask(r * 3 + c, reveal)
    return mask


@lru_cache(maxsize=200_000)
def clue_mask(clue: Clue) -> int:
    """Arrangements where the clue matches at exactly one placement."""
    once, seen = 0, 0
    for offset in clue.placements():
        p = placement_mask(clue, offset)
        once = (once & ~p) | (p & ~seen)
        seen |= p
    return once


def clues_mask(clues: Sequence[Clue]) -> int:
    mask = ALL
    for clue in clues:
        mask &= clue_mask(clue)
    return mask


def is_unique(clues: Sequence[Clue]) -> bool:
    return clues_mask(clues).bit_count() == 1


def arrangement_index(grid: Grid) -> int:
    """Lexicographic rank of the grid's permutation of ALL_COOKIES."""
    remaining = list(range(9))
    index = 0
    for pos, cell in enumerate(CELLS):
        piece = PIECE_INDEX[grid[cell]]
        index += remaining.index(piece) * factorial(8 - pos)
        remaining.remove(piece)
    return index


def grid_at(index: int) -> Grid:
    """Inverse of arrangement_index."""
    remaining = list(range(9))
    pieces = []
    for pos in range(9):
        digit, index = divmod(index, factorial(8 - pos))
        pieces.append(ALL_COOKIES[remaining.pop(digit)])
    return Grid.from_list(pieces)


def iter_indices(mask: int) -> Iterator[int]:
    while mask:
        low = mask & -mask
        yield low.bit_length() - 1
        mask ^= low


def solutions(clues: Sequence[Clue], limit: int = 10) -> List[Grid]:
    result = []
    for index in iter_indices(clues_mask(clues)):
        if len(result) >= limit:
            break
        result.append(grid_at(index))
    return result
