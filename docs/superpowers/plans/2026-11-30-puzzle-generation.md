# Puzzle Generation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the fixed-position Python engine with a floating-clue generator that grades puzzles by required reasoning and exports them as the Flutter app's JSON assets.

**Architecture:** All 9! arrangements are indexed and sets of them are Python ints used as bitsets, so a clue (including the exactly-once rule) becomes a bitmask and uniqueness is one AND plus `bit_count()`. A greedy generator picks strong sampled clues, prunes redundant ones, and keeps puzzles whose grade — from a human-style deduction solver with six rule tiers — matches the target difficulty. An export CLI dedupes, re-verifies and writes `{"puzzles": [...]}`.

**Tech Stack:** Python 3.11 stdlib only; pytest. Spec: `docs/superpowers/specs/2026-11-30-puzzle-generation-design.md`.

**Conventions:**
- Run tests with `pyenv exec python -m pytest` from the repo root (the pyenv shims are not on PATH).
- Cells are `(row, col)`; inside the grader they are indices `0..8` row-major. Pieces inside `space`/`grader` are indices into `ALL_COOKIES`.
- The engine's colors are `red`/`blue`/`green`; only `export.py` maps `green` ↔ `yellow` for the app.
- Every commit message ends with the line `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## File structure

| File | Responsibility |
|---|---|
| `puzzle/model.py` | `Cookie`, `Grid`, `CellReveal`, floating `Clue` |
| `puzzle/patterns.py` | 8-connected normalized cell patterns |
| `puzzle/space.py` | 9! arrangement bitsets, `clue_mask`, `is_unique`, `solutions` |
| `puzzle/config.py` | `TierConfig` and `TIERS` |
| `puzzle/candidates.py` | `sample_clue` |
| `puzzle/grader.py` | `State`, rule functions per tier, `grade()` |
| `puzzle/generator.py` | `build_clues`, `prune`, `generate` |
| `puzzle/canonical.py` | `canonical_key` |
| `puzzle/export.py` | JSON conversion, `verify`, CLI |
| `tests/helpers.py` | Compact test notation (`'rc'`, `'r'`, `''`) |

---
### Task 1: Test environment and removal of the fixed-position engine

**Files:**
- Delete: `puzzle/clues.py`, `puzzle/solver.py`, `puzzle/generator.py`, `puzzle/shapes.py`
- Delete: `tests/test_clues.py`, `tests/test_solver.py`, `tests/test_generator.py`, `tests/test_shapes.py`

The project pins Python 3.11 via pyenv (`.python-version`), but the pyenv shims are not on PATH, and pytest is not installed for 3.11. Always run tests with `pyenv exec python -m pytest`.

- [ ] **Step 1: Run**

Run: `pyenv exec python -m pip install pytest`
Expected: Successfully installed pytest-…  (or "Requirement already satisfied")

Every one of these modules is built on fixed-position clues and will be replaced. Delete them now so the old tests do not fail against the new model. `puzzle/viz.py` does not import the engine and stays.

- [ ] **Step 2: Delete the old modules and tests**

```bash
git rm puzzle/clues.py puzzle/solver.py puzzle/generator.py puzzle/shapes.py tests/test_clues.py tests/test_solver.py tests/test_generator.py tests/test_shapes.py
```

- [ ] **Step 3: Run**

Run: `pyenv exec python -m pytest -q`
Expected: Only `tests/test_model.py` runs; all pass

- [ ] **Step 4: Commit**

```bash
git add -A puzzle tests
git commit -m "chore: remove fixed-position puzzle engine

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 2: Floating-clue model

**Files:**
- Modify: `puzzle/model.py` (full rewrite)
- Create: `tests/helpers.py`
- Modify: `tests/test_model.py` (full rewrite)

`tests/helpers.py` gives every later test a compact notation: a piece is `rc` (red circle), a reveal is a piece code, one letter (`r` = red only, `s` = square only) or `''` for an empty cell. Color letters r/b/g and shape letters c/s/t never overlap.

- [ ] **Step 1: Write: `tests/helpers.py`**

```python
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
```

- [ ] **Step 2: Write the failing test: `tests/test_model.py`**

```python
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
```

- [ ] **Step 3: Run**

Run: `pyenv exec python -m pytest tests/test_model.py -q`
Expected: FAIL: `ImportError` (e.g. `Grid.from_list` / `Clue.of` do not exist)

- [ ] **Step 4: Write the implementation: `puzzle/model.py`**

```python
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
```

- [ ] **Step 5: Run**

Run: `pyenv exec python -m pytest tests/test_model.py -q`
Expected: 7 passed

- [ ] **Step 6: Commit**

```bash
git add puzzle/model.py tests/helpers.py tests/test_model.py
git commit -m "feat(puzzle): floating clue model

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 3: Clue cell patterns

**Files:**
- Create: `puzzle/patterns.py`
- Create: `tests/test_patterns.py`

- [ ] **Step 1: Write the failing test: `tests/test_patterns.py`**

```python
from puzzle.patterns import is_connected, normalize, patterns


def test_is_connected_accepts_corner_touch():
    assert is_connected([(0, 0), (1, 1)])
    assert is_connected([(0, 0), (1, 1), (2, 2)])


def test_is_connected_rejects_gap():
    assert not is_connected([(0, 0), (0, 2)])
    assert not is_connected([(0, 0), (2, 0)])


def test_normalize():
    assert normalize([(1, 2), (2, 1)]) == frozenset({(0, 1), (1, 0)})


def test_patterns_are_normalized_connected_and_unique():
    result = patterns(1, 9)
    assert len(result) == len(set(result))
    for p in result:
        assert min(r for r, _ in p) == 0
        assert min(c for _, c in p) == 0
        assert is_connected(p)


def test_patterns_respect_size_range():
    sizes = {len(p) for p in patterns(2, 3)}
    assert sizes == {2, 3}


def test_pattern_counts():
    # size 1: one cell; size 2: horizontal, vertical, two diagonals
    assert len(patterns(1, 1)) == 1
    assert len(patterns(2, 2)) == 4
    assert len(patterns(9, 9)) == 1
```

- [ ] **Step 2: Run**

Run: `pyenv exec python -m pytest tests/test_patterns.py -q`
Expected: FAIL: `ModuleNotFoundError: No module named 'puzzle.patterns'`

- [ ] **Step 3: Write the implementation: `puzzle/patterns.py`**

```python
from functools import lru_cache
from itertools import combinations
from typing import FrozenSet, Iterable, List, Tuple

from puzzle.model import CELLS, Cell

Pattern = FrozenSet[Cell]


def is_connected(cells: Iterable[Cell]) -> bool:
    """True if the cells form one group, touching at least at a corner."""
    cell_set = set(cells)
    start = next(iter(cell_set))
    visited = {start}
    stack = [start]
    while stack:
        r, c = stack.pop()
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                nb = (r + dr, c + dc)
                if nb in cell_set and nb not in visited:
                    visited.add(nb)
                    stack.append(nb)
    return len(visited) == len(cell_set)


def normalize(cells: Iterable[Cell]) -> Pattern:
    cells = list(cells)
    min_r = min(r for r, _ in cells)
    min_c = min(c for _, c in cells)
    return frozenset((r - min_r, c - min_c) for r, c in cells)


@lru_cache(maxsize=None)
def patterns(min_cells: int, max_cells: int) -> Tuple[Pattern, ...]:
    """All distinct connected cell patterns that fit in a 3x3 frame."""
    seen = set()
    result: List[Pattern] = []
    for size in range(min_cells, max_cells + 1):
        for combo in combinations(CELLS, size):
            if not is_connected(combo):
                continue
            pattern = normalize(combo)
            if pattern not in seen:
                seen.add(pattern)
                result.append(pattern)
    return tuple(result)
```

- [ ] **Step 4: Run**

Run: `pyenv exec python -m pytest tests/test_patterns.py -q`
Expected: 6 passed

- [ ] **Step 5: Commit**

```bash
git add puzzle/patterns.py tests/test_patterns.py
git commit -m "feat(puzzle): enumerate 8-connected clue patterns

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 4: Arrangement space and uniqueness check

**Files:**
- Create: `puzzle/space.py`
- Create: `tests/test_space.py`

Arrangement `i` is the i-th permutation of `ALL_COOKIES` in lexicographic order. `_piece_table()` is built once on first use (~0.5–1 s). `clue_mask` implements exactly-once with the `once`/`seen` fold from the spec.

- [ ] **Step 1: Write the failing test: `tests/test_space.py`**

```python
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
```

- [ ] **Step 2: Run**

Run: `pyenv exec python -m pytest tests/test_space.py -q`
Expected: FAIL: `ModuleNotFoundError: No module named 'puzzle.space'`

- [ ] **Step 3: Write the implementation: `puzzle/space.py`**

```python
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
```

- [ ] **Step 4: Run**

Run: `pyenv exec python -m pytest tests/test_space.py -q`
Expected: 6 passed

- [ ] **Step 5: Commit**

```bash
git add puzzle/space.py tests/test_space.py
git commit -m "feat(puzzle): bitset arrangement space with exactly-once clue masks

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 5: Tier config and candidate sampling

**Files:**
- Create: `puzzle/config.py`
- Create: `puzzle/candidates.py`
- Create: `tests/test_candidates.py`

Config values were tuned on a prototype (see "Calibration notes" at the end of this plan). `max_cells` is lower than the spec's starting value of 6: with large clues, greedy selection finishes in 2 clues and the puzzles fall below `min_clues`.

- [ ] **Step 1: Write the implementation: `puzzle/config.py`**

```python
from dataclasses import dataclass
from typing import Dict, Tuple

# Order matches candidates.REVEAL_KINDS.
RevealWeights = Tuple[float, float, float, float]  # full, color, shape, empty


@dataclass(frozen=True)
class TierConfig:
    min_clues: int
    max_clues: int
    min_cells: int
    max_cells: int
    max_full_frame: int
    reveal_weights: RevealWeights
    min_grade: int
    max_grade: int
    samples_per_step: int = 200
    top_k: int = 5
    attempts: int = 500


TIERS: Dict[str, TierConfig] = {
    'beginner': TierConfig(
        min_clues=3, max_clues=7, min_cells=2, max_cells=4, max_full_frame=1,
        reveal_weights=(6, 1.5, 1.5, 1), min_grade=1, max_grade=3,
    ),
    'intermediate': TierConfig(
        min_clues=3, max_clues=7, min_cells=2, max_cells=3, max_full_frame=1,
        reveal_weights=(3, 3, 3, 1), min_grade=4, max_grade=5,
    ),
    'expert': TierConfig(
        min_clues=3, max_clues=7, min_cells=2, max_cells=3, max_full_frame=1,
        reveal_weights=(1, 4, 4, 1), min_grade=6, max_grade=6,
    ),
}
```

- [ ] **Step 2: Write the failing test: `tests/test_candidates.py`**

```python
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
```

- [ ] **Step 3: Run**

Run: `pyenv exec python -m pytest tests/test_candidates.py -q`
Expected: FAIL: `ModuleNotFoundError: No module named 'puzzle.candidates'`

- [ ] **Step 4: Write the implementation: `puzzle/candidates.py`**

```python
import random
from typing import Optional

from puzzle.config import TierConfig
from puzzle.model import CellReveal, Clue, Cookie, Grid
from puzzle.patterns import patterns

REVEAL_KINDS = ('full', 'color', 'shape', 'empty')


def make_reveal(cookie: Cookie, kind: str) -> CellReveal:
    return CellReveal(
        color=cookie.color if kind in ('full', 'color') else None,
        shape=cookie.shape if kind in ('full', 'shape') else None,
    )


def sample_clue(
    solution: Grid, cfg: TierConfig, rng: random.Random,
) -> Optional[Clue]:
    """One random clue read from the solution, or None if the draw is invalid.

    Invalid draws: nothing revealed, or the clue matches the solution at
    more than one placement (it must be true at exactly one).
    """
    pattern = sorted(rng.choice(patterns(cfg.min_cells, cfg.max_cells)))
    height = max(r for r, _ in pattern) + 1
    width = max(c for _, c in pattern) + 1
    dr = rng.randrange(4 - height)
    dc = rng.randrange(4 - width)
    kinds = rng.choices(REVEAL_KINDS, weights=cfg.reveal_weights, k=len(pattern))
    clue = Clue.of([
        ((r, c), make_reveal(solution[(r + dr, c + dc)], kind))
        for (r, c), kind in zip(pattern, kinds)
    ])
    if all(reveal.is_empty for _, reveal in clue.cells):
        return None
    if clue.match_count(solution) != 1:
        return None
    return clue
```

- [ ] **Step 5: Run**

Run: `pyenv exec python -m pytest tests/test_candidates.py -q`
Expected: 2 passed

- [ ] **Step 6: Commit**

```bash
git add puzzle/config.py puzzle/candidates.py tests/test_candidates.py
git commit -m "feat(puzzle): tier config and clue sampling

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 6: Grader state and tiers 1–3

**Files:**
- Create: `puzzle/grader.py`
- Create: `tests/test_grader.py`

Representation: a set of pieces is a 9-bit int (bit = index into `ALL_COOKIES`); cells are 0..8 row-major. Each rule takes a `State`, applies at most one firing, and returns whether it changed anything. `State.narrow` raises `Contradiction` if a cell would be left empty.

- [ ] **Step 1: Write the failing test: `tests/test_grader.py`**

```python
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
```

- [ ] **Step 2: Run**

Run: `pyenv exec python -m pytest tests/test_grader.py -q`
Expected: FAIL: `ModuleNotFoundError: No module named 'puzzle.grader'`

- [ ] **Step 3: Write the implementation: `puzzle/grader.py`**

```python
"""Human-style deduction solver used to grade puzzle difficulty.

Pieces are indices into ALL_COOKIES; a set of pieces is a 9-bit int.
Cells are indices 0..8 in row-major order.
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations
from typing import Callable, List, Optional, Sequence, Tuple

from puzzle.model import ALL_COOKIES, CellReveal, Clue, Grid, Offset

ALL_PIECES = (1 << 9) - 1
STUCK = 7

# (grid cell index, bitmask of pieces matching the reveal)
Requirement = Tuple[int, int]


class Contradiction(Exception):
    """A cell has no possible piece left: the clues admit no solution."""


def match_mask(reveal: CellReveal) -> int:
    mask = 0
    for piece, cookie in enumerate(ALL_COOKIES):
        if reveal.matches(cookie):
            mask |= 1 << piece
    return mask


def single_piece(mask: int) -> Optional[int]:
    """The piece index if mask holds exactly one piece, else None."""
    if mask and not mask & (mask - 1):
        return mask.bit_length() - 1
    return None


@dataclass
class ClueInfo:
    all_offsets: List[Offset]
    requirements: dict  # Offset -> List[Requirement]


def _clue_info(clue: Clue) -> ClueInfo:
    offsets = clue.placements()
    return ClueInfo(
        all_offsets=offsets,
        requirements={
            off: [(r * 3 + c, match_mask(rev)) for (r, c), rev in clue.revealed_at(off)]
            for off in offsets
        },
    )


@dataclass
class State:
    infos: List[ClueInfo]
    domains: List[int]
    placements: List[List[Offset]]

    @classmethod
    def start(cls, clues: Sequence[Clue]) -> State:
        infos = [_clue_info(clue) for clue in clues]
        return cls(
            infos=infos,
            domains=[ALL_PIECES] * 9,
            placements=[list(info.all_offsets) for info in infos],
        )

    def copy(self) -> State:
        return State(self.infos, list(self.domains), [list(p) for p in self.placements])

    def narrow(self, cell: int, mask: int) -> bool:
        """domains[cell] &= mask. Returns True if anything was removed."""
        new = self.domains[cell] & mask
        if new == self.domains[cell]:
            return False
        if not new:
            raise Contradiction
        self.domains[cell] = new
        return True

    def possible(self, k: int, off: Offset) -> bool:
        return all(self.domains[g] & m for g, m in self.infos[k].requirements[off])

    def certain(self, k: int, off: Offset) -> bool:
        return all(not self.domains[g] & ~m for g, m in self.infos[k].requirements[off])

    def solved(self) -> bool:
        return all(single_piece(d) is not None for d in self.domains)


# --- Tier 1: placement known -------------------------------------------------

def placement_known(s: State) -> bool:
    for k, offs in enumerate(s.placements):
        if len(offs) == 1:
            changed = False
            for g, m in s.infos[k].requirements[offs[0]]:
                changed |= s.narrow(g, m)
            if changed:
                return True
    return False


# --- Tier 2: frame limits ----------------------------------------------------

def frame_limits(s: State) -> bool:
    for k, offs in enumerate(s.placements):
        reqs = s.infos[k].requirements
        # The i-th revealed clue cell is the i-th requirement at every offset.
        for i, (_, m) in enumerate(reqs[offs[0]]):
            if single_piece(m) is None:
                continue
            reach = {reqs[off][i][0] for off in offs}
            changed = False
            for g in range(9):
                if g not in reach:
                    changed |= s.narrow(g, ~m)
            if changed:
                return True
    return False


# --- Tier 3: singles ---------------------------------------------------------

def singles(s: State) -> bool:
    for g, d in enumerate(s.domains):
        if single_piece(d) is not None:
            changed = False
            for other in range(9):
                if other != g:
                    changed |= s.narrow(other, ~d)
            if changed:
                return True
    for piece in range(9):
        bit = 1 << piece
        cells = [g for g in range(9) if s.domains[g] & bit]
        if len(cells) == 1 and s.narrow(cells[0], bit):
            return True
    return False
```

- [ ] **Step 4: Run**

Run: `pyenv exec python -m pytest tests/test_grader.py -q`
Expected: 5 passed

- [ ] **Step 5: Commit**

```bash
git add puzzle/grader.py tests/test_grader.py
git commit -m "feat(puzzle): grader state and tiers 1-3

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 7: Grader tiers 4–5

**Files:**
- Modify: `puzzle/grader.py` (append)
- Modify: `tests/test_grader.py` (import line + append)

- [ ] **Step 1: Replace the grader import in `tests/test_grader.py`**

Replace:

```python
from puzzle.grader import Contradiction, State, frame_limits, placement_known, singles
```

with:

```python
from puzzle.grader import (
    Contradiction, State, exactly_once, frame_limits, placement_known,
    ruling_out, singles,
)
```

- [ ] **Step 2: Append to `tests/test_grader.py`**

```python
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
```

- [ ] **Step 3: Run**

Run: `pyenv exec python -m pytest tests/test_grader.py -q`
Expected: FAIL: `ImportError: cannot import name 'exactly_once'`

- [ ] **Step 4: Append to `puzzle/grader.py`**

```python
# --- Tier 4: ruling out ------------------------------------------------------

def ruling_out(s: State) -> bool:
    # (a) drop placements that are no longer possible
    for k, offs in enumerate(s.placements):
        keep = [off for off in offs if s.possible(k, off)]
        if not keep:
            raise Contradiction
        if len(keep) < len(offs):
            s.placements[k] = keep
            return True
    # (b) a cell revealed by every remaining placement
    for k, offs in enumerate(s.placements):
        covered = None
        for off in offs:
            here = {}
            for g, m in s.infos[k].requirements[off]:
                here[g] = here.get(g, ALL_PIECES) & m
            if covered is None:
                covered = here
            else:
                covered = {g: covered[g] | m for g, m in here.items() if g in covered}
        for g, m in covered.items():
            if s.narrow(g, m):
                return True
    # (c) naked pairs: two cells sharing the same two pieces
    for a, b in combinations(range(9), 2):
        d = s.domains[a]
        if d == s.domains[b] and d.bit_count() == 2:
            changed = False
            for g in range(9):
                if g not in (a, b):
                    changed |= s.narrow(g, ~d)
            if changed:
                return True
    # (c) hidden pairs: two pieces that only fit in the same two cells
    where = [frozenset(g for g in range(9) if s.domains[g] & (1 << p)) for p in range(9)]
    for p, q in combinations(range(9), 2):
        if where[p] == where[q] and len(where[p]) == 2:
            pair = (1 << p) | (1 << q)
            changed = False
            for g in where[p]:
                changed |= s.narrow(g, pair)
            if changed:
                return True
    return False


# --- Tier 5: exactly-once ----------------------------------------------------

def exactly_once(s: State) -> bool:
    # (a) a placement that certainly matches is the clue's placement
    for k, offs in enumerate(s.placements):
        if len(offs) > 1:
            for off in offs:
                if s.certain(k, off):
                    s.placements[k] = [off]
                    return True
    # (b) a known clue must not also match at any other shift
    for k, offs in enumerate(s.placements):
        if len(offs) != 1:
            continue
        reqs = s.infos[k].requirements
        for off in s.infos[k].all_offsets:
            if off == offs[0]:
                continue
            if not s.possible(k, off):
                continue
            uncertain = [(g, m) for g, m in reqs[off] if s.domains[g] & ~m]
            if not uncertain:
                raise Contradiction
            if len(uncertain) == 1:
                g, m = uncertain[0]
                if s.narrow(g, ~m):
                    return True
    return False
```

- [ ] **Step 5: Run**

Run: `pyenv exec python -m pytest tests/test_grader.py -q`
Expected: 11 passed

- [ ] **Step 6: Commit**

```bash
git add puzzle/grader.py tests/test_grader.py
git commit -m "feat(puzzle): grader tiers 4-5 (ruling out, pairs, exactly-once)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 8: Grader tier 6 and grade()

**Files:**
- Modify: `puzzle/grader.py` (append)
- Modify: `tests/test_grader.py` (import line + append)

The fixture puzzles below were found by the prototype generator and are checked to be unique. There is no grade-2 fixture: frame limits are almost never the hardest rule a real puzzle needs, so tier 2 is covered by its rule test only. Grade 1 is a single full-frame clue revealing the whole board.

- [ ] **Step 1: Replace the grader import in `tests/test_grader.py`**

Replace:

```python
from puzzle.grader import (
    Contradiction, State, exactly_once, frame_limits, placement_known,
    ruling_out, singles,
)
```

with:

```python
from puzzle.grader import (
    STUCK, Contradiction, State, exactly_once, frame_limits, grade,
    placement_known, ruling_out, singles,
)
```

- [ ] **Step 2: Append to `tests/test_grader.py`**

```python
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
```

- [ ] **Step 3: Run**

Run: `pyenv exec python -m pytest tests/test_grader.py -q`
Expected: FAIL: `ImportError: cannot import name 'STUCK'`

- [ ] **Step 4: Append to `puzzle/grader.py`**

```python
# --- Tier 6: combining two clues ---------------------------------------------

BASIC_RULES: List[Callable[[State], bool]] = [placement_known, frame_limits, singles]


def _consistent(s: State) -> bool:
    try:
        while any(rule(s) for rule in BASIC_RULES):
            pass
    except Contradiction:
        return False
    return True


def combining(s: State) -> bool:
    for a, offs in enumerate(s.placements):
        if len(offs) < 2:
            continue
        for off_a in offs:
            for b in range(len(s.placements)):
                if b == a:
                    continue
                if not any(
                    _consistent(_fix(s, a, off_a, b, off_b))
                    for off_b in s.placements[b]
                ):
                    s.placements[a] = [o for o in offs if o != off_a]
                    return True
    return False


def _fix(s: State, a: int, off_a: Offset, b: int, off_b: Offset) -> State:
    trial = s.copy()
    trial.placements[a] = [off_a]
    trial.placements[b] = [off_b]
    return trial


RULES: List[Tuple[int, Callable[[State], bool]]] = [
    (1, placement_known),
    (2, frame_limits),
    (3, singles),
    (4, ruling_out),
    (5, exactly_once),
    (6, combining),
]


@dataclass(frozen=True)
class GradeResult:
    grade: int          # hardest tier used; STUCK (7) if not solvable by rules
    steps: int          # number of rule firings
    grid: Optional[Grid]  # the deduced solution, None when stuck


def grade(clues: Sequence[Clue]) -> GradeResult:
    s = State.start(clues)
    hardest, steps = 0, 0
    while not s.solved():
        for tier, rule in RULES:
            if rule(s):
                hardest = max(hardest, tier)
                steps += 1
                break
        else:
            return GradeResult(STUCK, steps, None)
    grid = Grid.from_list([ALL_COOKIES[single_piece(d)] for d in s.domains])
    return GradeResult(hardest, steps, grid)
```

- [ ] **Step 5: Run**

Run: `pyenv exec python -m pytest tests/test_grader.py -q`
Expected: 17 passed

- [ ] **Step 6: Commit**

```bash
git add puzzle/grader.py tests/test_grader.py
git commit -m "feat(puzzle): grader tier 6 and grade()

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 9: Generator

**Files:**
- Create: `puzzle/generator.py`
- Create: `tests/test_generator.py`
- Create: `tests/test_soundness.py`

- [ ] **Step 1: Write the failing test: `tests/test_generator.py`**

```python
import random

import pytest

from puzzle.config import TIERS
from puzzle.generator import build_clues, generate, prune, random_solution
from puzzle.grader import grade
from puzzle.space import arrangement_index, clues_mask, is_unique


def test_random_solution_uses_every_piece_once():
    sol = random_solution(random.Random(0))
    assert len(set(sol.to_list())) == 9


def test_build_clues_reaches_a_unique_solution():
    rng = random.Random(1)
    sol = random_solution(rng)
    clues = build_clues(sol, TIERS['intermediate'], rng)
    assert clues is not None
    assert clues_mask(clues) == 1 << arrangement_index(sol)


def test_prune_leaves_a_minimal_set():
    rng = random.Random(2)
    sol = random_solution(rng)
    clues = prune(build_clues(sol, TIERS['expert'], rng), rng)
    assert is_unique(clues)
    for clue in clues:
        assert not is_unique([c for c in clues if c != clue])


@pytest.mark.parametrize('tier', sorted(TIERS))
def test_generate_meets_the_tier(tier):
    cfg = TIERS[tier]
    puzzle = generate(tier, random.Random(3))
    assert puzzle is not None
    assert clues_mask(puzzle.clues) == 1 << arrangement_index(puzzle.solution)
    assert cfg.min_clues <= len(puzzle.clues) <= cfg.max_clues
    assert sum(c.is_full_frame for c in puzzle.clues) <= cfg.max_full_frame
    assert all(c.match_count(puzzle.solution) == 1 for c in puzzle.clues)
    assert cfg.min_grade <= puzzle.grade <= cfg.max_grade
    assert grade(puzzle.clues).grade == puzzle.grade
```

- [ ] **Step 2: Write the failing test: `tests/test_soundness.py`**

```python
import random

from puzzle.config import TIERS
from puzzle.generator import build_clues, prune, random_solution
from puzzle.grader import RULES, State
from puzzle.space import PIECE_INDEX


def test_rules_never_remove_the_truth():
    """Soundness: every firing keeps the real piece and real placement."""
    rng = random.Random(5)
    checked = 0
    for tier in ('beginner', 'intermediate', 'expert') * 10:
        solution = random_solution(rng)
        clues = build_clues(solution, TIERS[tier], rng)
        if clues is None:
            continue
        clues = prune(clues, rng)
        truth = [PIECE_INDEX[c] for c in solution.to_list()]
        true_offsets = [
            next(o for o in c.placements() if c.matches_at(solution, o))
            for c in clues
        ]
        s = State.start(clues)
        while not s.solved():
            if not any(rule(s) for _, rule in RULES):
                break
            for g in range(9):
                assert s.domains[g] >> truth[g] & 1
            for k, off in enumerate(true_offsets):
                assert off in s.placements[k]
        checked += 1
    assert checked >= 20
```

- [ ] **Step 3: Run**

Run: `pyenv exec python -m pytest tests/test_generator.py tests/test_soundness.py -q`
Expected: FAIL: `ModuleNotFoundError: No module named 'puzzle.generator'`

- [ ] **Step 4: Write the implementation: `puzzle/generator.py`**

```python
import random
from dataclasses import dataclass
from typing import List, Optional, Tuple

from puzzle.candidates import sample_clue
from puzzle.config import TIERS, TierConfig
from puzzle.grader import grade
from puzzle.model import ALL_COOKIES, Clue, Grid
from puzzle.space import ALL, clue_mask, is_unique


@dataclass(frozen=True)
class Puzzle:
    solution: Grid
    clues: Tuple[Clue, ...]
    grade: int
    steps: int


def random_solution(rng: random.Random) -> Grid:
    cookies = list(ALL_COOKIES)
    rng.shuffle(cookies)
    return Grid.from_list(cookies)


def build_clues(
    solution: Grid, cfg: TierConfig, rng: random.Random,
) -> Optional[List[Clue]]:
    """Greedily add strong clues until only the solution remains.

    Returns None if that takes more than cfg.max_clues clues.
    """
    alive = ALL
    clues: List[Clue] = []
    while alive.bit_count() > 1:
        if len(clues) == cfg.max_clues:
            return None
        full_frames = sum(c.is_full_frame for c in clues)
        scored = []
        for _ in range(cfg.samples_per_step):
            clue = sample_clue(solution, cfg, rng)
            if clue is None or clue in clues:
                continue
            if clue.is_full_frame and full_frames >= cfg.max_full_frame:
                continue
            remaining = alive & clue_mask(clue)
            if remaining != alive:
                scored.append((remaining.bit_count(), clue, remaining))
        if not scored:
            return None
        scored.sort(key=lambda item: item[0])
        _, clue, alive = rng.choice(scored[:cfg.top_k])
        clues.append(clue)
    return clues


def prune(clues: List[Clue], rng: random.Random) -> List[Clue]:
    """Drop every clue the puzzle stays unique without."""
    active = list(clues)
    order = list(clues)
    rng.shuffle(order)
    for clue in order:
        without = [c for c in active if c != clue]
        if is_unique(without):
            active = without
    return active


def generate(
    tier: str, rng: random.Random, cfg: Optional[TierConfig] = None,
) -> Optional[Puzzle]:
    """One puzzle whose grade falls in the tier's range, or None."""
    cfg = cfg or TIERS[tier]
    for _ in range(cfg.attempts):
        solution = random_solution(rng)
        clues = build_clues(solution, cfg, rng)
        if clues is None:
            continue
        clues = prune(clues, rng)
        if not cfg.min_clues <= len(clues) <= cfg.max_clues:
            continue
        result = grade(clues)
        if cfg.min_grade <= result.grade <= cfg.max_grade:
            return Puzzle(solution, tuple(clues), result.grade, result.steps)
    return None
```

- [ ] **Step 5: Run**

Run: `pyenv exec python -m pytest tests/test_generator.py tests/test_soundness.py -q`
Expected: 7 passed

- [ ] **Step 6: Commit**

```bash
git add puzzle/generator.py tests/test_generator.py tests/test_soundness.py
git commit -m "feat(puzzle): greedy generator with pruning and grading

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 10: Canonical form for deduplication

**Files:**
- Create: `puzzle/canonical.py`
- Create: `tests/test_canonical.py`

- [ ] **Step 1: Write the failing test: `tests/test_canonical.py`**

```python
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
```

- [ ] **Step 2: Run**

Run: `pyenv exec python -m pytest tests/test_canonical.py -q`
Expected: FAIL: `ModuleNotFoundError: No module named 'puzzle.canonical'`

- [ ] **Step 3: Write the implementation: `puzzle/canonical.py`**

```python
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
```

- [ ] **Step 4: Run**

Run: `pyenv exec python -m pytest tests/test_canonical.py -q`
Expected: 2 passed

- [ ] **Step 5: Commit**

```bash
git add puzzle/canonical.py tests/test_canonical.py
git commit -m "feat(puzzle): canonical puzzle key under color/shape relabeling

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 11: Export CLI

**Files:**
- Create: `puzzle/export.py`
- Create: `tests/test_export.py`

- [ ] **Step 1: Write the failing test: `tests/test_export.py`**

```python
import json

import pytest

from puzzle.config import TIERS
from puzzle.export import (
    VerificationError, main, puzzle_from_json, puzzle_to_json, verify,
)
from tests.helpers import clue, grid

SOLUTION = grid('rc rt gs  rs gc gt  bc bt bs')
CLUES = [
    clue((0, 1, 'rt'), (1, 2, 'gt'), (2, 0, 'bc'), (2, 1, 'bt')),
    clue((0, 0, 'rc'), (0, 2, 'gs'), (1, 0, 'rs'), (1, 1, 'gc')),
]


def test_to_json_uses_app_format():
    data = puzzle_to_json('beginner_001', SOLUTION, [clue((0, 0, 'g'), (1, 0, ''))])
    assert data['id'] == 'beginner_001'
    assert data['solution'][2] == {'color': 'yellow', 'shape': 'square'}
    assert data['clues'] == [{'cells': [{'r': 0, 'c': 0, 'color': 'yellow'}, {'r': 1, 'c': 0}]}]


def test_json_round_trip():
    data = json.loads(json.dumps(puzzle_to_json('x', SOLUTION, CLUES)))
    assert puzzle_from_json(data) == (SOLUTION, CLUES)


def test_verify_accepts_a_good_puzzle():
    verify(SOLUTION, CLUES, TIERS['beginner'])  # grade 3


def test_verify_rejects_wrong_tier():
    with pytest.raises(VerificationError, match='grade'):
        verify(SOLUTION, CLUES, TIERS['expert'])


def test_verify_rejects_non_unique():
    with pytest.raises(VerificationError, match='unique'):
        verify(SOLUTION, CLUES[:1], TIERS['beginner'])


def test_main_writes_and_appends(tmp_path):
    out = tmp_path / 'beginner.json'
    out.write_text(json.dumps({'puzzles': [puzzle_to_json('easy_001', SOLUTION, CLUES)]}))
    assert main(['beginner', '-n', '3', '--seed', '1', '--append', '--out', str(out)]) == 0
    puzzles = json.loads(out.read_text())['puzzles']
    assert [p['id'] for p in puzzles] == ['easy_001', 'beginner_001', 'beginner_002', 'beginner_003']
    for p in puzzles[1:]:
        verify(*puzzle_from_json(p), TIERS['beginner'])

    assert main(['beginner', '-n', '2', '--seed', '2', '--out', str(out)]) == 0
    assert len(json.loads(out.read_text())['puzzles']) == 2
```

- [ ] **Step 2: Run**

Run: `pyenv exec python -m pytest tests/test_export.py -q`
Expected: FAIL: `ModuleNotFoundError: No module named 'puzzle.export'`

- [ ] **Step 3: Write the implementation: `puzzle/export.py`**

```python
"""Generate puzzles for one tier and write them as a Flutter asset.

    python -m puzzle.export beginner -n 30 --seed 42 [--append] [--out PATH]
"""
import argparse
import json
import random
import sys
from collections import Counter
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from puzzle.canonical import canonical_key
from puzzle.config import TIERS, TierConfig
from puzzle.generator import Puzzle, generate
from puzzle.grader import grade
from puzzle.model import CellReveal, Clue, Cookie, Grid
from puzzle.patterns import is_connected
from puzzle.space import arrangement_index, clues_mask

ASSETS_DIR = Path(__file__).resolve().parent.parent / 'modulor_app' / 'assets' / 'puzzles'

# The engine's 'green' is displayed (and stored) by the app as 'yellow'.
TO_APP_COLOR = {'red': 'red', 'blue': 'blue', 'green': 'yellow'}
FROM_APP_COLOR = {v: k for k, v in TO_APP_COLOR.items()}


class VerificationError(Exception):
    pass


# --- JSON conversion ---------------------------------------------------------

def _reveal_to_json(r: int, c: int, reveal: CellReveal) -> dict:
    cell: dict = {'r': r, 'c': c}
    if reveal.color:
        cell['color'] = TO_APP_COLOR[reveal.color]
    if reveal.shape:
        cell['shape'] = reveal.shape
    return cell


def puzzle_to_json(puzzle_id: str, solution: Grid, clues: Sequence[Clue]) -> dict:
    return {
        'id': puzzle_id,
        'solution': [
            {'color': TO_APP_COLOR[c.color], 'shape': c.shape}
            for c in solution.to_list()
        ],
        'clues': [
            {'cells': [_reveal_to_json(r, c, rev) for (r, c), rev in clue.cells]}
            for clue in clues
        ],
    }


def puzzle_from_json(data: dict) -> Tuple[Grid, List[Clue]]:
    solution = Grid.from_list([
        Cookie(FROM_APP_COLOR[p['color']], p['shape']) for p in data['solution']
    ])
    clues = [
        Clue.of([
            ((cell['r'], cell['c']), CellReveal(
                color=FROM_APP_COLOR[cell['color']] if 'color' in cell else None,
                shape=cell.get('shape'),
            ))
            for cell in clue['cells']
        ])
        for clue in data['clues']
    ]
    return solution, clues


# --- Verification ------------------------------------------------------------

def verify(solution: Grid, clues: Sequence[Clue], cfg: TierConfig) -> None:
    """Independent re-checks of a generated puzzle; raises VerificationError."""
    if clues_mask(clues) != 1 << arrangement_index(solution):
        raise VerificationError('stored solution is not the unique solution')
    for clue in clues:
        if clue.match_count(solution) != 1:
            raise VerificationError(f'clue does not match exactly once: {clue}')
        if not is_connected(off for off, _ in clue.cells):
            raise VerificationError(f'clue is not connected: {clue}')
    result = grade(clues)
    if result.grid != solution:
        raise VerificationError('grader did not reach the stored solution')
    if not cfg.min_grade <= result.grade <= cfg.max_grade:
        raise VerificationError(f'grade {result.grade} outside tier range')
    round_trip = puzzle_from_json(json.loads(json.dumps(puzzle_to_json('x', solution, clues))))
    if round_trip != (solution, list(clues)):
        raise VerificationError('JSON round trip changed the puzzle')


# --- CLI ---------------------------------------------------------------------

def _next_ids(tier: str, taken: set, count: int) -> List[str]:
    ids, n = [], 1
    while len(ids) < count:
        candidate = f'{tier}_{n:03d}'
        if candidate not in taken:
            ids.append(candidate)
        n += 1
    return ids


def run(tier: str, count: int, seed: int, append: bool, out: Path) -> int:
    cfg = TIERS[tier]
    rng = random.Random(seed)

    existing: List[dict] = []
    if append and out.exists():
        existing = json.loads(out.read_text())['puzzles']
    seen = {canonical_key(*puzzle_from_json(p)) for p in existing}

    made: List[Puzzle] = []
    failures = 0
    while len(made) < count:
        puzzle = generate(tier, rng, cfg)
        if puzzle is None:
            failures += 1
            if failures >= 10:
                print(f'giving up: attempt budget exhausted {failures} times', file=sys.stderr)
                return 1
            continue
        key = canonical_key(puzzle.solution, puzzle.clues)
        if key in seen:
            continue
        verify(puzzle.solution, puzzle.clues, cfg)
        seen.add(key)
        made.append(puzzle)

    made.sort(key=lambda p: p.steps)
    ids = _next_ids(tier, {p['id'] for p in existing}, len(made))
    puzzles = existing + [
        puzzle_to_json(pid, p.solution, p.clues) for pid, p in zip(ids, made)
    ]
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({'puzzles': puzzles}, indent=2) + '\n')

    grades = Counter(p.grade for p in made)
    steps = [p.steps for p in made]
    print(f'{tier}: wrote {len(made)} new puzzles ({len(puzzles)} total) to {out}')
    print(f'  grades: {dict(sorted(grades.items()))}')
    print(f'  steps: min {min(steps)}, max {max(steps)}')
    print(f'  clue counts: {dict(sorted(Counter(len(p.clues) for p in made).items()))}')
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('tier', choices=sorted(TIERS))
    parser.add_argument('-n', '--count', type=int, default=30)
    parser.add_argument('--seed', type=int, default=0)
    parser.add_argument('--append', action='store_true')
    parser.add_argument('--out', type=Path)
    args = parser.parse_args(argv)
    out = args.out or ASSETS_DIR / f'{args.tier}.json'
    return run(args.tier, args.count, args.seed, args.append, out)


if __name__ == '__main__':
    sys.exit(main())
```

- [ ] **Step 4: Run**

Run: `pyenv exec python -m pytest tests/test_export.py -q`
Expected: 6 passed

- [ ] **Step 5: Run**

Run: `pyenv exec python -m pytest -q`
Expected: 53 passed

- [ ] **Step 6: Commit**

```bash
git add puzzle/export.py tests/test_export.py
git commit -m "feat(puzzle): export CLI with verification and dedup

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 12: Generate the assets and update the docs

**Files:**
- Modify: `modulor_app/assets/puzzles/beginner.json`, `intermediate.json`, `expert.json`
- Modify: `CLAUDE.md` (Python engine section)
- Modify: `docs/puzzle-generation.md`, `docs/floating-clues.md` (superseded notice at the top)
- Modify: `docs/superpowers/specs/2026-11-30-puzzle-generation-design.md` (config table)

- [ ] **Step 1: Check what the existing asset files hold**

Run: `pyenv exec python -c "import json; [print(t, [p['id'] for p in json.load(open(f'modulor_app/assets/puzzles/{t}.json'))['puzzles']]) for t in ('beginner','intermediate','expert')]"`

These are hand-made puzzles. Ask the user whether to keep them (use `--append`) or replace them (omit `--append`) before running Step 2.

- [ ] **Step 2: Generate 30 puzzles per tier**

```bash
pyenv exec python -m puzzle.export beginner -n 30 --seed 1 --append
pyenv exec python -m puzzle.export intermediate -n 30 --seed 2 --append
pyenv exec python -m puzzle.export expert -n 30 --seed 3 --append
```

Expected per tier: `wrote 30 new puzzles`, grades within range (beginner `{3: …}` possibly with some 1–2, intermediate mostly `{4: …}`, expert `{6: …}`), each run under a minute.

- [ ] **Step 3: Confirm the app still loads the assets**

Run: `cd modulor_app && flutter test && flutter analyze`
Expected: all tests pass, no new analyzer issues. Then run `flutter run` and open one puzzle from each tier to check the clues render.

- [ ] **Step 4: Update `CLAUDE.md`**

Replace the five numbered items under "### Python puzzle engine" with:

```markdown
1. **`model.py`** — `Cookie`, `Grid`, `CellReveal`, and floating `Clue` (relative offsets, `placements()`, `match_count()`). Frozen dataclasses; hashable.
2. **`patterns.py`** — normalized 8-connected cell patterns that fit a 3×3 frame.
3. **`space.py`** — all 9! arrangements as int bitsets; `clue_mask` (exactly-once), `is_unique`.
4. **`candidates.py`** / **`config.py`** — weighted random clue sampling; per-tier settings.
5. **`grader.py`** — human-style deduction solver; grade = hardest tier (1–6, 7 = stuck).
6. **`generator.py`** — greedy build → prune → grade, retried until the grade fits the tier.
7. **`canonical.py`** / **`export.py`** — dedup under color/shape relabeling; `python -m puzzle.export <tier> -n N --seed S [--append]` writes `modulor_app/assets/puzzles/<tier>.json`.
```

Also replace the "### Python (puzzle engine)" commands block with:

```bash
pyenv exec python -m pip install pytest      # once
pyenv exec python -m pytest                  # run all tests
pyenv exec python -m pytest tests/test_grader.py -v
pyenv exec python -m puzzle.export beginner -n 30 --seed 1 --append
```

and replace "The Python engine generates puzzles; the Flutter app currently uses `kHardcodedPuzzle`…" with: "The Python engine generates puzzles into `modulor_app/assets/puzzles/*.json`, which the app loads at runtime. The engine's `green` is written as `yellow` by the exporter."

- [ ] **Step 5: Mark the old design docs as superseded**

Add as the first line of `docs/puzzle-generation.md` and `docs/floating-clues.md`:

```markdown
> **Superseded** by `docs/superpowers/specs/2026-11-30-puzzle-generation-design.md`. Kept for history.
```

- [ ] **Step 6: Sync the spec's config table with `puzzle/config.py`**

In the spec's Configuration table, change "Cells per clue" to `2–4 | 2–3 | 2–3`, and add below the table: "Values tuned on the prototype; see the plan's calibration notes."

- [ ] **Step 7: Run everything and commit**

Run: `pyenv exec python -m pytest -q`
Expected: `53 passed`

```bash
git add modulor_app/assets/puzzles CLAUDE.md docs/puzzle-generation.md docs/floating-clues.md docs/superpowers/specs/2026-11-30-puzzle-generation-design.md
git commit -m "feat: generated puzzle assets; docs for the floating-clue engine

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

## Calibration notes (from the prototype, 60 puzzles per setting)

- With clues of up to 6 cells, greedy selection is done after 2–3 clues and grades bunch at 3–4. Capping cells at 3–4 gives 3–5 clues per puzzle.
- Hardest rule needed, by reveal mix: full-heavy → mostly tier 4a (ruling out placements), ~20% tier 3; mixed → mostly 4; partial-heavy → ~30% tier 6, a few stuck (7).
- Tier 5 (exactly-once) is rarely the hardest rule needed; intermediate puzzles will mostly be grade 4. That is expected, not a bug.
- With the committed config, generation takes about 0.2–0.3 s per accepted puzzle in every tier.
