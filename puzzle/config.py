from dataclasses import dataclass
from typing import Dict, Tuple

# Order matches candidates.REVEAL_KINDS.
RevealWeights = Tuple[float, float, float, float]  # full, color, shape, empty


@dataclass(frozen=True)
class TierConfig:
    min_clues: int
    max_clues: int
    min_cells: int
    max_cells: int
    max_full_frame: int
    reveal_weights: RevealWeights
    min_grade: int
    max_grade: int
    samples_per_step: int = 200
    top_k: int = 5
    attempts: int = 500


TIERS: Dict[str, TierConfig] = {
    'beginner': TierConfig(
        min_clues=3, max_clues=7, min_cells=2, max_cells=4, max_full_frame=1,
        reveal_weights=(6, 1.5, 1.5, 1), min_grade=1, max_grade=3,
    ),
    'intermediate': TierConfig(
        min_clues=3, max_clues=7, min_cells=2, max_cells=3, max_full_frame=1,
        reveal_weights=(3, 3, 3, 1), min_grade=4, max_grade=5,
    ),
    'expert': TierConfig(
        min_clues=3, max_clues=7, min_cells=2, max_cells=3, max_full_frame=1,
        reveal_weights=(1, 4, 4, 1), min_grade=6, max_grade=6,
    ),
}
