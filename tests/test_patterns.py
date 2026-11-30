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
