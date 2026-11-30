# Puzzle Generation — Design

**Date:** 2026-11-30
**Status:** Approved design, pending implementation plan
**Supersedes:** the fixed-position engine described in `docs/puzzle-generation.md` (that document and `docs/floating-clues.md` become historical once this lands)

## Goal

Generate Modulor puzzles offline, grade them by the reasoning a human needs, and export them as the Flutter app's JSON assets (`modulor_app/assets/puzzles/{beginner,intermediate,expert}.json`).

## Game rules the engine must implement

- A puzzle is a 3×3 grid holding all 9 pieces (3 colors × 3 shapes), each exactly once.
- Every clue is **floating**: a pattern of cells with relative positions. It slides to any offset where its bounding box fits in the grid. It **never rotates**.
- A clue is true at **exactly one** placement in the solution. A candidate clue that also matches at another placement is invalid. Players may use this rule as a deduction.
- Each clue cell is one of: empty, color-only, shape-only, full (color + shape). Empty cells reveal nothing about their own cell but constrain the placement geometrically.
- Clue cells are **8-connected**: every cell touches another at least at a corner.
- Difficulty is defined by the **reasoning required**, not by reveal types.

## Architecture

Pure Python 3.11, stdlib only. `puzzle/` is rewritten around floating clues.

| Module | Responsibility |
|---|---|
| `model.py` | `Cookie`, `Grid` (kept). `CellReveal` (kept). `Clue` redefined: tuple of `(offset, CellReveal)` with offsets normalized so min row = min col = 0. `Clue.placements()` returns the in-grid shifts `(dr, dc)`. |
| `patterns.py` (replaces `shapes.py`) | Enumerates normalized, 8-connected cell patterns within a 3×3 frame, filterable by cell count. |
| `space.py` | Index of all 9! arrangements; base bitsets; `clue_mask(clue)`; `is_unique(clues)`; `solutions(clues)`. |
| `candidates.py` (replaces `clues.py`) | Weighted random sampling of valid clues from a solution. |
| `grader.py` | Human-style deduction solver; returns grade (1–7) and step count. |
| `generator.py` | `generate(tier, rng)` → one accepted puzzle or failure after the attempt budget. |
| `config.py` | Per-tier settings. |
| `canonical.py` | Canonical form under the 36 color/shape relabelings (deduplication). |
| `export.py` | CLI: generate, dedupe, verify, write JSON. |

Deleted: `solver.py`, old `clues.py`, `shapes.py`, and their tests. `viz.py` (standalone matplotlib helper, no engine imports) is left as is.

## Uniqueness checker (`space.py`)

All 9! = 362,880 arrangements are indexed `0..362879` (lexicographic permutations of piece indices). A set of arrangements is a Python `int` used as a bitset.

Precomputed once (~1 s, cached at module level):
- `PIECE[cell][piece]` — arrangements with that piece in that cell (81 bitsets)
- `COLOR[cell][color]`, `SHAPE[cell][shape]` — 27 + 27 bitsets; each is the OR of the relevant `PIECE` bitsets

Clue at placement `p`: AND over revealed cells of the matching base bitset (full → `PIECE`, color-only → `COLOR`, shape-only → `SHAPE`; empty cells contribute nothing). A clue that reveals nothing is invalid.

Exactly-once across the clue's placements:

```python
once, seen = 0, 0
for p in placement_masks:
    once = (once & ~p) | (p & ~seen)
    seen |= p
```

`clue_mask(clue) = once`. A puzzle is unique iff `AND(all clue masks).bit_count() == 1`, and that bit is the solution.

## Candidate sampling (`candidates.py`)

The full candidate space (patterns × placements × 4^k reveal combinations) runs to millions, so candidates are **sampled**, not enumerated:

1. Pick a pattern whose cell count is within the tier's range.
2. Pick a placement uniformly from its in-grid shifts.
3. For each cell, pick a reveal type by the tier's weights and read the value from the solution.
4. Reject if no cell reveals anything, or if the clue does not match the solution exactly once (checked directly on the solution grid, without bitsets).

## Grader (`grader.py`)

**State:** `domain[cell]` — set of pieces still possible (starts with all 9). `placements[clue]` — placements still possible (starts with all in-grid shifts).

**Definitions**, for clue K at placement p:
- *possible* — every revealed cell's domain contains at least one piece matching its reveal.
- *certain* — every revealed cell's domain contains only pieces matching its reveal.

**Loop:** find the lowest tier whose rule changes the state; apply one firing (one step); restart from tier 1. Solved when every domain is a singleton. If no rule fires, grade = 7. Result: `grade = max tier fired`, `steps = number of firings`, plus the final grid.

| Tier | Rule |
|---|---|
| 1. Placement known | Clue has exactly one remaining placement → each revealed cell's domain ∩= pieces matching its reveal. |
| 2. Frame limits | A full-reveal clue cell names a unique piece P. P can only be in grid cells this clue cell lands on across the clue's remaining placements → remove P from all other domains. |
| 3. Singles | Cell single: `domain[c] = {P}` → remove P from all other cells. Piece single: P appears in only one domain → that domain = {P}. |
| 4. Ruling out | (a) Remove a placement that isn't possible. (b) If every remaining placement puts a revealed cell on grid cell g, then `domain[g]` ∩= the union of the pieces matching those reveals. (c) Pairs: two cells whose domains are the same two pieces → remove those pieces from all other cells; and the hidden form: two pieces that are each possible in only the same two cells → those cells' domains = those two pieces. |
| 5. Exactly-once | (a) A placement that is certain becomes the only placement. (b) Once a clue's placement is known, for every other in-grid shift q (including shifts already ruled out as the placement): if every revealed cell at q is certain except one, remove the pieces matching that cell's reveal from its domain. |
| 6. Combining two clues | Remove placement a of clue A if, for every remaining placement b of another clue B, applying both to a copy of the state and running tiers 1–3 until nothing changes leaves some domain empty. |
| 7. Trial and error | Never applied. Reaching it means the puzzle is rejected. |

Rule 5b uses every in-grid shift, not just the remaining placements: "not the clue's placement" does not imply "the pattern does not match there".

**Grade → file:** beginner = 1–3, intermediate = 4–5, expert = 6. Grade 7 is never exported.

## Configuration (`config.py`)

Starting values; all are tunable:

| | beginner | intermediate | expert |
|---|---|---|---|
| Clues per puzzle | 3–7 | 3–7 | 3–7 |
| Cells per clue | 2–4 | 2–3 | 2–3 |
| Max clues filling the whole 3×3 frame | 1 | 1 | 1 |
| Reveal weights (full / color / shape / empty) | 6 / 1.5 / 1.5 / 1 | 3 / 3 / 3 / 1 | 1 / 4 / 4 / 1 |
| Accepted grades | 1–3 | 4–5 | 6 |
| Candidates sampled per step | 200 | 200 | 200 |
| Pick randomly among the best | 5 | 5 | 5 |
| Attempt budget per puzzle | 500 | 500 | 500 |

The reveal weights only affect how often a puzzle lands in the target tier. The grade alone decides the tier.

Values tuned on the prototype; see the calibration notes in `docs/superpowers/plans/2026-11-30-puzzle-generation.md`. Asset files are written one compact puzzle per line to stay under 50 KB (larger assets hang widget tests in `rootBundle.loadString`).

## Generator (`generator.py`)

`generate(tier, rng)`:

1. Random solution. `alive` = the bitset of all arrangements.
2. **Build up:** sample candidates; discard those that don't shrink `alive`; score each by `(alive & mask).bit_count()` (lower is better); choose at random from the best few; add it and update `alive`. Repeat until `alive.bit_count() == 1`. If the clue count exceeds the maximum, restart the attempt.
3. **Prune:** in random order, drop each clue whose removal keeps the puzzle unique. The result is minimal: every clue is needed.
4. **Size checks:** clue count within range; full-frame clues within the limit.
5. **Grade:** accept if the grade is in the tier's range; otherwise start a new attempt.
6. After the attempt budget runs out, return failure (the CLI reports it).

All randomness flows through the passed `random.Random`, so runs are reproducible from a seed.

## Export (`export.py`)

```
python -m puzzle.export <tier> -n 30 --seed 42 [--append] [--out PATH]
```

- Default output: `modulor_app/assets/puzzles/<tier>.json`. Overwrites by default; `--append` keeps existing puzzles and skips duplicates.
- **Dedup:** canonical form = the lexicographically smallest serialization over the 36 color×shape relabelings.
- **Verification before writing** (any failure aborts with an error and writes nothing):
  - the bitset check gives exactly one solution, equal to the stored solution
  - every clue matches the solution exactly once
  - every clue is 8-connected
  - the grader reaches the stored solution with a grade in the tier's range
  - the puzzle survives a round trip through the app's JSON format
- **Format:** `{"puzzles": [...]}`, one compact puzzle per line. Each puzzle has an `id` (`<tier>_<NNN>`), a `solution` (9 entries, row-major), and `clues` (`cells` with `r`, `c` and optional `color`/`shape`; empty cells listed explicitly). Puzzles are sorted by grader step count. The engine's `green` is written as `yellow`; this is the only place that mapping happens.
- Prints a summary: puzzles requested vs. produced, acceptance rate, and grade/step distribution.

## Testing

- **Unit:** pattern enumeration (8-connectivity, normalization, counts); placements; `clue_mask` against brute-force checks on sampled arrangements; exactly-once rejection in sampling; canonical form invariance under relabeling; each grader rule on small hand-built states.
- **Grader soundness:** over many generated puzzles, the grader never removes the solution's piece from a cell or a clue's true placement from its placements.
- **Grader calibration:** one hand-made puzzle per tier gets exactly that grade.
- **Generator properties** (fixed seed): puzzles are unique, minimal, every clue matches exactly once, and grades are in range.
- **Export:** output parses into the structure the app's `Puzzle.fromJson` expects; `--append` preserves existing puzzles.

## Out of scope

- Runtime generation in the app (puzzles stay pre-generated assets).
- Grader rules beyond tier 6 (triples, chains, guessing).
- Changing the app's JSON format.
