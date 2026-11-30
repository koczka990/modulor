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
