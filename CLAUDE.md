# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What This Project Is

Modulor is a logic puzzle game. Each puzzle is a 3×3 grid where every cell holds one of 9 unique "pieces" (3 colors × 3 shapes). Clues reveal partial information about cells; the player must deduce the full arrangement by drag-and-drop.

The repo has two independent components that do not share code at runtime:

- **`puzzle/`** — Python engine for generating and validating puzzles
- **`modulor_app/`** — Flutter app (the actual game UI)

---

## Commands

### Python (puzzle engine)

Python 3.11 via pyenv (see `.python-version`); the pyenv shims are not on PATH, so prefix commands with `pyenv exec`. Dependencies are stdlib only, plus pytest for tests.

```bash
pyenv exec python -m pip install pytest      # once
pyenv exec python -m pytest                  # run all tests
pyenv exec python -m pytest tests/test_grader.py -v
pyenv exec python -m puzzle.export beginner -n 30 --seed 1   # regenerate an asset file (--append keeps existing puzzles)
```

### Flutter (app)

All Flutter commands run from inside `modulor_app/`.

```bash
flutter run                                          # run on connected device/emulator
flutter test                                         # run all widget/unit tests
flutter test test/models/piece_test.dart             # run a single test file
flutter analyze                                      # static analysis (dart analyze equivalent)
```

---

## Architecture

### Python puzzle engine

The engine is a pure-Python pipeline (`puzzle/`). Every clue is floating: it slides (never rotates) and is true at exactly one placement. Spec: `docs/superpowers/specs/2026-11-30-puzzle-generation-design.md`.

1. **`model.py`** — `Cookie`, `Grid`, `CellReveal`, and floating `Clue` (normalized relative offsets, `placements()`, `match_count()`). Frozen dataclasses; hashable.
2. **`patterns.py`** — normalized 8-connected cell patterns that fit a 3×3 frame.
3. **`space.py`** — all 9! arrangements as int bitsets; `clue_mask` (exactly-once), `is_unique`.
4. **`config.py`** / **`candidates.py`** — per-tier settings; weighted random clue sampling.
5. **`grader.py`** — human-style deduction solver; grade = hardest rule tier needed (1–6, 7 = stuck). Beginner 1–3, intermediate 4–5, expert 6.
6. **`generator.py`** — greedy build → prune redundant clues → grade, retried until the grade fits the tier.
7. **`canonical.py`** / **`export.py`** — dedup under color/shape relabeling; verify; write `modulor_app/assets/puzzles/<tier>.json` (compact, one puzzle per line — keep asset files under 50 KB or widget tests hang in `rootBundle.loadString`).

### Flutter app

State is managed entirely in `GameScreen` (a `StatefulWidget`). The screen holds two flat lists:
- `board: List<Piece?>` — 9 cells in row-major order, initially all `null`
- `tray: List<Piece?>` — the puzzle's pieces, initially all present

Drag-and-drop uses Flutter's built-in `Draggable<DragData>` / `DragTarget<DragData>`. `DragData` carries `piece`, `fromTray`, and `sourceIndex` so both the source and target can swap correctly.

Key widget relationships:
- `GameScreen` → `ClueStrip` → `ClueCard` (one per clue, header color cycles via `AppColors.clueHeaderBg[index % 3]`)
- `GameScreen` → `BoardGrid` (each cell is a `DragTarget`; placed pieces are also `Draggable`)
- `GameScreen` → `Tray` (a `DragTarget` wrapping a `Wrap` of draggable `_PieceBox`es; overlays the CHECK button when all 9 board cells are filled)

All design tokens live in `app_theme.dart` (`AppColors`). Note: the model names `red`/`blue`/`green` map to actual display colors `pieceRed` (crimson) / `pieceBlue` (teal) / `pieceYellow` (yellow) — the enum name does not equal the visual color.

### Connection between the two components

The Python engine generates puzzles into `modulor_app/assets/puzzles/*.json`, which the app loads at runtime via `PuzzleRepository`. The engine's `green` is written as `yellow` by the exporter.

Dart naming differs from Python: `Piece` (Dart) = `Cookie` (Python); `PieceColor`/`PieceShape` are enums (Dart) vs plain strings (Python).
