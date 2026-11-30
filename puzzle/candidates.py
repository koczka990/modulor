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
