"""Resource profiles: which trace columns a replay reads and which schedule grid it searches.

A process replays one resource, chosen by ONE_REPORT_RESOURCE (default "cpu"). The
extraction projects that resource's usage and request into the shared `cpu` and
`request_cpu` columns, so the replay, scoring and audit code is identical for both
resources; `cpu` there means "the replayed resource's value". snapshot.json records the
resource and run.py refuses an extraction made for a different one.
"""
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
import os


@dataclass(frozen=True)
class Profile:
    name: str
    # Extraction: SQL expressions over processed instance_events / instance_usage columns.
    request_column: str
    usage_expression: str
    usage_columns: tuple
    # Policy grid: risk levels crossed with a second axis (see block()).
    taus: tuple
    second: tuple
    eps: Fraction
    gamma: float
    # Success and harm gates: minimum capacity reduction vs P, then upper bounds on
    # extra shortfall frequency, V_E - 1.10 V_P per observed hour, and extra changes.
    min_reduction: float
    harm_limits: tuple

    def block(self, k):
        """Return (hours per request block, headroom multiplier) for the grid's second axis."""
        if self.name == "cpu":
            return 24 // k, Decimal(1)
        return 168, Decimal(str(k))

    @property
    def grid(self):
        # Ties prefer the higher risk level, then the first second-axis value.
        return tuple((q, k) for q in reversed(self.taus) for k in self.second)


CPU = Profile(
    name="cpu", request_column="request_cpus", usage_expression="avg_cpu::DOUBLE",
    usage_columns=("avg_cpu",),
    taus=(.80, .90, .95, .99), second=(1, 2, 4), eps=Fraction(1, 20), gamma=.005,
    min_reduction=.05, harm_limits=(.01, 0, 1))

# Memory is not compressible: a shortfall risks an OOM kill or eviction rather than
# throttling, and lowering a running container's memory may need a restart. The memory
# grid therefore holds one request for the whole week (at most one change, at issue),
# searches higher risk levels with explicit headroom, and targets 1% shortfall hours.
# The observation is the window's maximum memory, not its mean.
MEMORY = Profile(
    name="memory", request_column="request_memory", usage_expression="max_mem::DOUBLE",
    usage_columns=("max_mem",),
    taus=(.95, .99, .995, 1.0), second=(1.0, 1.1, 1.2), eps=Fraction(1, 100), gamma=.005,
    min_reduction=.05, harm_limits=(.002, 0, 1))

PROFILES = {p.name: p for p in (CPU, MEMORY)}


def active():
    name = os.environ.get("ONE_REPORT_RESOURCE", "cpu")
    if name not in PROFILES:
        raise ValueError(f"unknown ONE_REPORT_RESOURCE {name!r}; use one of {sorted(PROFILES)}")
    return PROFILES[name]


PROFILE = active()
