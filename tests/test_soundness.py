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
