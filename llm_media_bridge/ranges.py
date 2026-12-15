"""Plan audio or video work without depending on a queue or decoder."""

from dataclasses import dataclass
from math import ceil, isfinite
from typing import NamedTuple


class MediaRange(NamedTuple):
    """Own [start, end) and decode [left, right), in source seconds."""

    start: float
    end: float
    left: float
    right: float


@dataclass(frozen=True)
class RangePolicy:
    split_above_s: float
    target_s: float
    context_s: float

    def __post_init__(self):
        if not 0 < self.target_s <= self.split_above_s < float("inf"):
            raise ValueError("Target must be positive and at most the finite split threshold")
        if not isfinite(self.context_s) or self.context_s < 0:
            raise ValueError("Context must be finite and nonnegative")

    def plan(self, duration_s: float) -> list[MediaRange]:
        if not isfinite(duration_s) or duration_s <= 0:
            raise ValueError("Expected a positive, finite media duration")
        if duration_s <= self.split_above_s:
            return [MediaRange(0, duration_s, 0, duration_s)]

        # Share the tail across jobs so a tiny remainder never needs its own decode.
        count = ceil(duration_s / self.target_s)
        parts = []
        start = 0
        for i in range(1, count + 1):
            end = duration_s if i == count else duration_s * i / count
            left = max(0, start - self.context_s)
            right = min(duration_s, end + self.context_s)
            parts.append(MediaRange(start, end, left, right))
            start = end
        return parts
