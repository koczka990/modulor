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


def test_main_writes_one_compact_puzzle_per_line(tmp_path):
    out = tmp_path / 'beginner.json'
    assert main(['beginner', '-n', '2', '--seed', '3', '--out', str(out)]) == 0
    lines = out.read_text().splitlines()
    assert lines[0] == '{"puzzles": ['
    assert lines[-1] == ']}'
    assert len(lines) == 4
    assert all(line.startswith('{"id": ') for line in lines[1:-1])
