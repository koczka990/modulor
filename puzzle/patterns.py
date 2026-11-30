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
