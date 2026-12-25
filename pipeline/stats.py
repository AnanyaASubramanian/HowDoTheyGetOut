"""Shrinkage and 95% intervals.

The idea: before looking at a batter, assume he is average, give or take how much real
batters differ. Then update on his record. With few dismissals the answer stays near 1.0,
and with many it moves towards what he actually did.

How much do batters really differ? We learn that from all batters together, separately for
each category. The data never pins it down exactly, so instead of trusting one best guess
we try a range of values and weight each by how well it explains the data. Without this,
intervals come out too narrow whenever the best guess is "hardly any difference".

Two versions of the same idea:
  ShareModel  his share of dismissals vs the expected share    (beta-binomial)
  RateModel   his dismissals vs the expected number of them    (gamma-Poisson)
"""
import numpy as np
from scipy import stats

# How much batters might differ, from almost nothing (0.01) to a lot (0.5), all equally
# likely to begin with. strength = 1 / spread^2 acts like that many "average" dismissals
# added to each batter's record, so a small spread means heavy shrinkage.
SPREADS = np.linspace(0.01, 0.5, 50)
STRENGTHS = 1 / SPREADS ** 2


def _column(values):
    """Shape (batters, 1), so each batter is computed against every strength at once."""
    return np.asarray(values, dtype=float)[..., None]


class _Model:
    def __init__(self, outs, *context):
        """Learn how plausible each strength is from all batters' records."""
        log_likelihood = self._log_likelihood(_column(outs), *map(_column, context)).sum(axis=0)
        weights = np.exp(log_likelihood - log_likelihood.max())
        self.weights = weights / weights.sum()

    @property
    def typical_strength(self):
        return float(1 / (self.weights @ SPREADS) ** 2)

    def chance_below_average(self, outs, *context):
        """Probability that the true index is under 1.0."""
        posterior, average = self._posterior(_column(outs), *map(_column, context))
        return posterior.cdf(average) @ self.weights

    def estimate(self, outs, *context):
        """(index, low, high) for each batter. 1.0 means exactly as expected."""
        posterior, average = self._posterior(_column(outs), *map(_column, context))
        index = (posterior.mean() / average) @ self.weights
        low, high = (self._quantile(posterior, average, q) for q in (0.025, 0.975))
        return index, low, high

    def _quantile(self, posterior, average, q):
        """The blended quantile lies between the individual ones; halve the gap until found."""
        each = posterior.ppf(q)
        low, high = each.min(axis=-1), each.max(axis=-1)
        for _ in range(50):
            middle = (low + high) / 2
            too_low = posterior.cdf(middle[..., None]) @ self.weights < q
            low, high = np.where(too_low, middle, low), np.where(too_low, high, middle)
        return middle / np.broadcast_to(average, each.shape)[..., 0]


class ShareModel(_Model):
    """Context: total dismissals and expected share."""

    @staticmethod
    def _log_likelihood(outs, total, share):
        return stats.betabinom.logpmf(outs, total, STRENGTHS * share, STRENGTHS * (1 - share))

    @staticmethod
    def _posterior(outs, total, share):
        return stats.beta(STRENGTHS * share + outs, STRENGTHS * (1 - share) + total - outs), share


class RateModel(_Model):
    """Context: expected number of dismissals."""

    @staticmethod
    def _log_likelihood(outs, expected):
        return stats.nbinom.logpmf(outs, STRENGTHS, STRENGTHS / (STRENGTHS + expected))

    @staticmethod
    def _posterior(outs, expected):
        return stats.gamma(STRENGTHS + outs, scale=1 / (STRENGTHS + expected)), np.ones(1)


def is_unusual(low, high):
    """The 95% interval excludes the average."""
    return (low > 1) | (high < 1)
