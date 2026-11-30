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


def _dump(puzzles: List[dict]) -> str:
    """One compact puzzle per line.

    Keeps files small: the app's rootBundle.loadString decodes assets over
    50 KB in a background isolate, which hangs under widget tests.
    """
    rows = ',\n'.join(json.dumps(p) for p in puzzles)
    return '{"puzzles": [\n' + rows + '\n]}\n'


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
    out.write_text(_dump(puzzles))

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
