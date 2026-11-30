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
