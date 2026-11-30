"""Adapt Kubernetes wall-clock time and units to the unmodified experiment."""
import sys
from pathlib import Path
from datetime import datetime, timezone
from fractions import Fraction

SOURCE = Path(__file__).resolve().parents[3] / "experiments/one-report-google2019"
sys.path.insert(0, str(SOURCE))
from resources import active
if active().name != 'cpu':
    raise ValueError('weekly rightsizer requires CPU')
import policies
from trace import Week, HOUR, WEEK, ORIGIN

GRID = policies.GRID
ANCHOR = int(datetime(2019, 5, 1, 7, tzinfo=timezone.utc).timestamp())


def trace_time(epoch):
    return ORIGIN + (epoch - ANCHOR) * 1_000_000


def choose(vector, target, fallback=None):
    # Translate the feasibility threshold without changing order or tie breaks.
    offset = policies.EPS - Fraction(str(target))
    return policies.choose({p: (f + offset, c) for p, (f, c) in vector.items()}, fallback)
