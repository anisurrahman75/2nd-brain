"""Resource profiles: which trace columns a replay reads and which schedule grid it searches.

A process replays one resource, chosen by ONE_REPORT_RESOURCE (default "cpu"). The
extraction projects that resource's usage and request into the shared `cpu` and
`request_cpu` columns, so the replay, scoring and audit code is identical for both
resources; `cpu` there means "the replayed resource's value". snapshot.json records the
resource and run.py refuses an extraction made for a different one.
"""
from dataclasses import dataclass, replace
from functools import cached_property
from math import isfinite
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

    n0: float = 2
    eta: float = 1

    bandwidth: float = 1
    recent_shift: float = 1
    memory_block_hours: int = 168
    per_instance: bool = False
    prior_pool: str = "cell"
    min_collections: int = 2
    observation: str = "peak"

    @property
    def exposure_metric(self):
        return "cpu" if self.name=="cpu" else "peak_memory"

    @property
    def population_integral(self):
        return "cpu_us" if self.name=="cpu" else "peak_mem_us"

    @property
    def unit(self):
        return "normalized_" + self.name

    def block(self, k):
        """Return (hours per request block, headroom multiplier) for the grid's second axis."""
        if self.name == "cpu":
            return 24 // k, Decimal(1)
        return self.memory_block_hours, Decimal(str(k))

    @cached_property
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
    if "PROFILE" in globals() and PROFILE.name != name:
        raise ValueError("resource changed after import; start a fresh interpreter")
    return PROFILES[name]


PROFILE = active()


def development_profiles(configs, base=PROFILE):
    allowed = {"taus", "second", "eps", "gamma", "n0", "eta", "bandwidth", "recent_shift", "memory_block_hours",
               "per_instance", "prior_pool", "min_collections", "observation"}
    if not isinstance(configs, list) or not configs:
        raise ValueError("expected a nonempty configuration list")
    profiles = []
    for config in configs:
        if not isinstance(config, dict) or config.keys() - allowed:
            raise ValueError(f"invalid policy configuration {config!r}")
        values = config.copy()
        for key, value in config.items():
            if key == "per_instance":
                if type(value) != bool:
                    raise ValueError("per_instance must be boolean")
                continue
            if key in ("prior_pool", "observation"):
                options = ("cell", "user", "logical_name") if key == "prior_pool" else (
                    "peak", "complete_peak", "without_cache")
                if value not in options or key == "observation" and base.name != "memory":
                    raise ValueError(f"invalid {key}")
                continue
            if key == "recent_shift" and type(value) is bool:
                values[key] = int(value)
                continue
            axis = key in ("taus", "second")
            items = value if axis else [value]
            if not isinstance(items, list) or not items or any(
                    type(x) not in (int, float) or not isfinite(x) for x in items):
                raise ValueError(f"invalid numeric value for {key}")
            if axis:
                if len(set(items)) != len(items) or min(items) <= 0:
                    raise ValueError(f"invalid {key} grid")
                if key == "taus" and (items != sorted(items) or max(items) > 1):
                    raise ValueError("taus must increase within (0,1]")
                if key == "second" and base.name == "cpu" and any(
                        type(k) != int or 24 % k for k in items):
                    raise ValueError("CPU block counts must divide 24")
                values[key] = tuple(map(float, items)) if key == "taus" else tuple(sorted(items) if base.name == "cpu" else items)
            elif key == "bandwidth" and value <= 0 or key == "recent_shift" and value not in (0,.5,1):
                raise ValueError(f"invalid {key}")
            elif key == "memory_block_hours" and (base.name != "memory" or type(value) != int or value not in (24,84,168)):
                raise ValueError("invalid memory_block_hours")
            elif key == "min_collections" and (type(value) != int or value < 1):
                raise ValueError("invalid min_collections")
            elif value < 0 or key == "eps" and value > 1:
                raise ValueError(f"invalid {key}")
            elif key in ("eps", "n0", "eta"):
                values[key] = Fraction(str(value))
        profiles.append(replace(base, **values))
    return profiles
