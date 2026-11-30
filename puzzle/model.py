from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

Color = str
Shape = str
Cell = Tuple[int, int]
Offset = Tuple[int, int]

COLORS = ('red', 'blue', 'green')
SHAPES = ('circle', 'square', 'triangle')
CELLS: Tuple[Cell, ...] = tuple((r, c) for r in range(3) for c in range(3))


@dataclass(frozen=True)
class Cookie:
    color: Color
    shape: Shape


ALL_COOKIES: Tuple[Cookie, ...] = tuple(
    Cookie(c, s) for c in COLORS for s in SHAPES
)


@dataclass
class Grid:
    cookies: Dict[Cell, Cookie]

    def __getitem__(self, cell: Cell) -> Cookie:
        return self.cookies[cell]

    @classmethod
    def from_list(cls, cookies: Sequence[Cookie]) -> Grid:
        """Build from 9 cookies in row-major order."""
        return cls(cookies=dict(zip(CELLS, cookies)))

    def to_list(self) -> List[Cookie]:
        return [self.cookies[cell] for cell in CELLS]


@dataclass(frozen=True)
class CellReveal:
    color: Optional[Color] = None
    shape: Optional[Shape] = None

    @property
    def is_empty(self) -> bool:
        return self.color is None and self.shape is None

    def matches(self, cookie: Cookie) -> bool:
        return (
            (self.color is None or cookie.color == self.color)
            and (self.shape is None or cookie.shape == self.shape)
        )


@dataclass(frozen=True)
class Clue:
    """A floating clue: cells at offsets relative to its bounding box.

    Offsets are normalized (min row == min col == 0) and sorted, so two
    clues with the same pattern and reveals compare equal.
    """
    cells: Tuple[Tuple[Offset, CellReveal], ...]

    @classmethod
    def of(cls, cells: Sequence[Tuple[Cell, CellReveal]]) -> Clue:
        min_r = min(r for (r, _), _ in cells)
        min_c = min(c for (_, c), _ in cells)
        return cls(cells=tuple(sorted(
            (((r - min_r, c - min_c), reveal) for (r, c), reveal in cells),
            key=lambda item: item[0],
        )))

    @property
    def height(self) -> int:
        return max(r for (r, _), _ in self.cells) + 1

    @property
    def width(self) -> int:
        return max(c for (_, c), _ in self.cells) + 1

    @property
    def is_full_frame(self) -> bool:
        return self.height == 3 and self.width == 3

    def placements(self) -> List[Offset]:
        """Every shift (dr, dc) that keeps the clue inside the 3x3 grid."""
        return [
            (dr, dc)
            for dr in range(4 - self.height)
            for dc in range(4 - self.width)
        ]

    def revealed_at(self, offset: Offset) -> List[Tuple[Cell, CellReveal]]:
        """Grid cells and reveals of the non-empty clue cells at a placement."""
        dr, dc = offset
        return [
            ((r + dr, c + dc), reveal)
            for (r, c), reveal in self.cells
            if not reveal.is_empty
        ]

    def matches_at(self, grid: Grid, offset: Offset) -> bool:
        return all(
            reveal.matches(grid[cell])
            for cell, reveal in self.revealed_at(offset)
        )

    def match_count(self, grid: Grid) -> int:
        return sum(self.matches_at(grid, off) for off in self.placements())
