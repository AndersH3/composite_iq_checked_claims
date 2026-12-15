"""Canonical centered-moment reduction shared by Dask and IQ-gap studies.

NumPy calculates block means and centered variances; the parallel
Chan and two-pass merges retain between-block and between-replicate variation. Inputs and outputs carry the
original Deal contracts, including the worker transport allowance.
No model-specific sampling or file I/O belongs in this module.

Researcher/requester: Anders Hellström.
AI disclosure: AI-assisted source consolidation; regression checks pending.
"""
from collections.abc import Callable
from typing import Final
import math
from typing import TypedDict

import deal
import numpy as np
from numpy.typing import NDArray

# A centered summary stores scalar Python numbers, never sample arrays.
# Keep the three nested event counts fixed in length and order.
TailCounts = tuple[int, int, int]
FloatArray = NDArray[np.float16 | np.float32 | np.float64 | np.longdouble]


class MomentSummary(TypedDict):
    """Serializable block or replicate summary with centered sum of squares.

    n counts observations, mean is the sample mean, m2 is the unnormalized
    centered sum of squares, and mse_sum is the sum of squared prediction
    errors. counts records the three nested threshold events in order.
    This schema has no runtime constructor or change to the dictionary format.
    """

    n: int
    mean: float
    m2: float
    mse_sum: float
    counts: TailCounts


# Result-only invariants use post; ensure is reserved for relations to
# the actual input arguments, including optional arrays and thresholds.
# Typed predicates for partial_moment; input and result types mirror its signature.
# Preserve the complete original lambda and its runtime argument names.
_r72_check_partial_moment_post_09: Final[Callable[[MomentSummary], bool | str]] = (
    lambda result: math.isfinite(result["mean"]) and math.isfinite(result["m2"])
)

_r72_check_partial_moment_post_10: Final[Callable[[MomentSummary], bool | str]] = (
    lambda result: result["m2"] >= 0 and result["mse_sum"] >= 0
)

_r72_check_partial_moment_post_11: Final[Callable[[MomentSummary], bool | str]] = (
    lambda result: isinstance(result["counts"], tuple) and len(result["counts"]) == 3
)

_r72_check_partial_moment_post_14: Final[Callable[[MomentSummary], bool | str]] = (
    lambda result: result["counts"][0] >= result["counts"][1] >= result["counts"][2]
)

@deal.pre(lambda values, mse=None, rare_threshold=None: isinstance(values, np.ndarray))
@deal.pre(lambda values, mse=None, rare_threshold=None: values.ndim == 1 and values.size >= 1)
@deal.pre(lambda values, mse=None, rare_threshold=None: np.issubdtype(values.dtype, np.floating))
@deal.pre(lambda values, mse=None, rare_threshold=None: values.size <= 2_000_000)
@deal.pre(lambda values, mse=None, rare_threshold=None: mse is None or isinstance(mse, np.ndarray) and mse.shape == values.shape)
@deal.pre(lambda values, mse=None, rare_threshold=None: mse is None or np.issubdtype(mse.dtype, np.floating))
@deal.pre(lambda values, mse=None, rare_threshold=None: rare_threshold is None or isinstance(rare_threshold, float) and math.isfinite(rare_threshold) and rare_threshold > 3)
@deal.ensure(lambda values, mse=None, rare_threshold=None, *, result: result["n"] == values.size)
@deal.post(_r72_check_partial_moment_post_09)
@deal.post(_r72_check_partial_moment_post_10)
@deal.post(_r72_check_partial_moment_post_11)
@deal.ensure(lambda values, mse=None, rare_threshold=None, *, result: all(type(count) is int and 0 <= count <= values.size for count in result["counts"]))
@deal.ensure(lambda values, mse=None, rare_threshold=None, *, result: rare_threshold is not None or result["counts"] == (0, 0, 0))
@deal.post(_r72_check_partial_moment_post_14)
@deal.ensure(lambda values, mse=None, rare_threshold=None, *, result: mse is not None or result["mse_sum"] == 0)
@deal.raises(ValueError, TypeError, OverflowError)
@deal.has("network")
def partial_moment(
    values: FloatArray,
    mse: FloatArray | None = None,
    rare_threshold: float | None = None,
) -> MomentSummary:
    """Center each block before squaring to avoid unstable raw second moments.

    n, mean, and m2=sum((x-mean)^2) admit numerically stable parallel
    composition. Optional squared prediction errors and nested tail counts
    use identical rows, rather than independent resimulated samples.
    """
    mean = float(np.mean(values))
    m2 = float(np.var(values, ddof=0)) * int(values.size)
    if rare_threshold is None:
        counts = (0, 0, 0)
    else:
        # A fixed-size tuple preserves the threshold order and makes the
        # arity explicit to both type checkers.
        counts = (
            int(np.count_nonzero(values > 2.0)),
            int(np.count_nonzero(values > 3.0)),
            int(np.count_nonzero(values > rare_threshold)),
        )
    return {"n": int(values.size), "mean": mean, "m2": m2,
            "mse_sum": float(np.sum(mse)) if mse is not None else 0.0,
            "counts": counts}


# Typed predicates for merge_moments; input and result types mirror its signature.
# Preserve the complete original lambda and its runtime argument names.
_r72_check_merge_moments_post_10: Final[Callable[[MomentSummary], bool | str]] = (
    lambda result: result["n"] > 0 and result["m2"] >= 0 and result["mse_sum"] >= 0
)

_r72_check_merge_moments_post_11: Final[Callable[[MomentSummary], bool | str]] = (
    lambda result: math.isfinite(result["mean"]) and math.isfinite(result["m2"])
)

_r72_check_merge_moments_post_14: Final[Callable[[MomentSummary], bool | str]] = (
    lambda result: 0 <= result["counts"][2] <= result["counts"][1] <= result["counts"][0] <= result["n"]
)

@deal.pre(lambda parts, method="chan": method in ("chan", "two_pass"))
@deal.pre(lambda parts, method="chan": isinstance(parts, list) and bool(parts))
@deal.pre(lambda parts, method="chan": all(isinstance(item, dict) and {"n", "mean", "m2", "mse_sum", "counts"} <= item.keys() for item in parts))
@deal.pre(lambda parts, method="chan": all(type(item["n"]) is int and item["n"] > 0 for item in parts))
@deal.pre(lambda parts, method="chan": all(math.isfinite(item["mean"]) and math.isfinite(item["m2"]) and math.isfinite(item["mse_sum"]) for item in parts))
@deal.pre(lambda parts, method="chan": all(item["m2"] >= 0 and item["mse_sum"] >= 0 for item in parts))
@deal.pre(lambda parts, method="chan": all(len(item["counts"]) == 3 for item in parts))
@deal.pre(lambda parts, method="chan": all(item["counts"][0] >= item["counts"][1] >= item["counts"][2] >= 0 for item in parts))
@deal.ensure(lambda parts, method="chan", *, result: result["n"] == sum(item["n"] for item in parts))
@deal.post(_r72_check_merge_moments_post_10)
@deal.post(_r72_check_merge_moments_post_11)
@deal.ensure(lambda parts, method="chan", *, result: result["counts"] == tuple(sum(item["counts"][i] for item in parts) for i in range(3)))
@deal.ensure(lambda parts, method="chan", *, result: math.isclose(result["mse_sum"], math.fsum(item["mse_sum"] for item in parts), rel_tol=1e-13, abs_tol=1e-12))
@deal.post(_r72_check_merge_moments_post_14)
@deal.ensure(lambda parts, method="chan", *, result:
             method != "two_pass" or result["mean"] ==
             math.fsum(item["n"] * item["mean"] for item in parts) / result["n"])
@deal.raises(ValueError, TypeError, OverflowError, KeyError)
@deal.has("network")
def merge_moments(
    parts: list[MomentSummary], method: str = "chan"
) -> MomentSummary:
    """Merge partial centered moments without ignoring between-block shifts.

    For block means m_A,m_B, counts n_A,n_B and sums M2_A,M2_B,
    the new M2 is M2_A + M2_B + (m_B-m_A)^2*n_A*n_B/(n_A+n_B).
    The default Chan strategy preserves the fixed ascending block order.
    The two_pass strategy preserves the weighted fsum mean and separately
    sums within- and between-group variation for completed replicates.
    The strategies agree in exact arithmetic but may differ in floating
    point. Counts and squared prediction errors share one additive path.
    """
    if method == "two_pass":
        # Retain the report's previous weighted fsum order exactly.
        n = sum(item["n"] for item in parts)
        mean = math.fsum(item["n"] * item["mean"] for item in parts) / n
        within = math.fsum(item["m2"] for item in parts)
        between = math.fsum(
            item["n"] * (item["mean"] - mean) ** 2 for item in parts
        )
        m2 = within + between
    else:
        # Retain the block worker's fixed-order Chan recurrence.
        n, mean, m2 = 0, 0.0, 0.0
        for item in parts:
            size = item["n"]
            new_total = n + size
            delta = item["mean"] - mean
            mean += delta * (size / new_total)
            m2 += item["m2"] + delta * delta * (n * size / new_total)
            n = new_total
    # These additive quantities do not depend on the variance strategy.
    counts = (
        sum(item["counts"][0] for item in parts),
        sum(item["counts"][1] for item in parts),
        sum(item["counts"][2] for item in parts),
    )
    return {"n": n, "mean": mean, "m2": m2,
            "mse_sum": math.fsum(item["mse_sum"] for item in parts),
            "counts": counts}
