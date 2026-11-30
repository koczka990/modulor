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
