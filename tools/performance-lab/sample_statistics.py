import math
import statistics


def median(samples: list[float]) -> float:
    if not samples:
        raise ValueError("a median needs at least one sample")
    return statistics.median(samples)


def percentile_by_nearest_rank(samples: list[float], percentile: float) -> float:
    if not samples:
        raise ValueError("a percentile needs at least one sample")
    if not 0 < percentile <= 100:
        raise ValueError("the percentile must be above 0 and at most 100")
    ordered = sorted(samples)
    rank = math.ceil(percentile / 100 * len(ordered))
    return ordered[rank - 1]


def ninetieth_percentile(samples: list[float]) -> float:
    return percentile_by_nearest_rank(samples, 90)
