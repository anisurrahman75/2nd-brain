"""Published at cutoff: forecast, freeze windows; evaluated after closure: score."""
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_CEILING
from functools import lru_cache
import math
from statistics import mean, median
from zoneinfo import ZoneInfo

from trace import HOUR, ORIGIN, WEEK, WINDOW, quantile

TAUS = (.80, .90, .95, .99)
GRID = tuple((q,k) for q in reversed(TAUS) for k in (1,2,4))
EPS = .05
ZONES = dict(zip("abcdefgh", ["America/New_York","America/Chicago","America/New_York",
             "America/New_York","Europe/Helsinki","America/Chicago","Asia/Singapore","Europe/Brussels"]))


@lru_cache(None)
def local(h, zone):
    time = datetime(2019,5,1,7,tzinfo=timezone.utc) + timedelta(hours=h)
    l = time.astimezone(ZoneInfo(zone))
    return l.hour, l.weekday()>=5


@lru_cache(None)
def weight(left,right):
    gap = abs(left[0]-right[0])
    return math.exp(-min(gap,24-gap)/12 - (left[1]!=right[1]))


def kernel(samples, key, q):
    weights = [weight(key,s) for _,s in samples]
    target = sum(weights)*q
    total = 0.
    for (x,_),w in zip(samples, weights):
        total += w
        if total >= target:
            return x
    return samples[-1][0]


def rounded(x):
    return float(Decimal(str(x)).quantize(Decimal(".0001"), rounding=ROUND_CEILING))


def decayed_percentile(samples, end, half_life, q, load_weighted):
    """Samples carry end offset (us), CPU, and observed fraction of an interval."""
    weights = defaultdict(float)
    for time, cpu, exposure in samples:
        if time <= end:
            age = (end - time) / HOUR
            weight = exposure * 2 ** (-age / half_life)
            weights[cpu] += weight * (cpu if load_weighted else 1)
    if not weights:
        return None
    threshold = q * sum(weights.values())
    total = 0.
    for cpu in sorted(weights):
        total += weights[cpu]
        if total >= threshold:
            return cpu
    return max(weights)


def histogram_targets(samples):
    # Rzadca et al., sec. 3.2.1, Eq. 1/3. Choose serving p95, 15% fixed margin.
    # Evaluate each 5 min in the past hour. The latest closed window is usable.
    bounds = range(WEEK - HOUR + WINDOW, WEEK + 1, WINDOW)
    estimates = (decayed_percentile(samples, t, 12, .95, True) for t in bounds)
    max_load = max(x for x in estimates if x is not None)
    # kubernetes/autoscaler@d0b0456 (tag vertical-pod-autoscaler-1.4.0):
    # pkg/recommender/{model/aggregations_config.go,logic/recommender.go}
    # use frequency over observed NCU instead of a per-core exponential bucket.
    vpa = decayed_percentile(samples, WEEK, 24, .90, False)
    margin = Decimal("1.15")
    return {name: (rounded(Decimal(str(value)) * margin),) * 168
            for name, value in (("Autopilot-style", max_load), ("VPA-style", vpa))}


class Forecast:
    def __init__(self, history, cutoff, zone):
        if not history.usable or history.start+WEEK != cutoff:
            raise ValueError("A complete eligible lookback must close at issue")
        first = (cutoff-ORIGIN)//HOUR-168
        self.target = [local(first+168+h,zone) for h in range(168)]
        samples, early, late = [], [], []
        by_hour = defaultdict(list)
        for (h,j),x in history.peaks.items():
            if not 0 <= h < 168:
                raise ValueError("History crosses issue")
            s = (x,local(first+h,zone))
            samples.append(s)
            (early if h<144 else late).append(s)
            by_hour[h].append(x)
        self.samples = sorted(samples)
        early.sort()
        base = {key:kernel(early,key,.5) for _,key in set(late)}
        self.delta = median(x-base[key] for x,key in late)
        self.scale = history.scale
        self.external = {
            "p95": (rounded(self.scale),)*168,
            "p99": (rounded(quantile(history.peaks.values(),.99)),)*168,
        }
        self.external["last-hour"] = tuple(rounded(median(by_hour[h])) if by_hour[h] else None for h in range(168))
        self.external.update(histogram_targets(history.samples))
        self.cache = {}

    def schedule(self, policy):
        q,k = policy
        if q not in self.cache:
            fit = {t:max(0,kernel(self.samples,t,q)+self.delta) for t in set(self.target)}
            self.cache[q] = [fit[t] for t in self.target]
        v = self.cache[q]
        width = 24//k
        return tuple(x for i in range(0,168,width) for x in [rounded(max(v[i:i+width]))]*width)


def external(name, forecast, start):
    values = []
    for x in forecast.external[name]:
        start = start if x is None else x
        values.append(start)
    return tuple(values)


@dataclass(frozen=True)
class Score:
    r: float
    hits: int
    count: int
    v: float
    time: float
    changes: int
    cost: float
    excess95: float

    @property
    def pair(self):
        return self.hits/self.count, self.cost


def score(sched,start,week,scale):
    changes = sum(a!=b for a,b in zip((start,)+sched,sched))
    r = v = 0.
    hits = sum(x>sched[h] for (h,_),x in week.peaks.items())
    excess = []
    for h,_,x,duration in week.pieces:
        v += max(0,x-sched[h])*duration
        r += sched[h]*duration
        if x>sched[h]:
            excess.append(x-sched[h])
    return Score(r,hits,len(week.peaks),v,week.exposure,changes,
                 r/(scale*week.exposure)+.005*changes, quantile(excess,.95) if excess else 0.)


def average(vectors):
    return {p:(mean(v[p][0] for v in vectors), mean(v[p][1] for v in vectors)) for p in GRID}


def choose(vector, fallback=None, grid=GRID):
    feasible = [p for p in grid if vector[p][0]<=EPS]
    if feasible:
        return min(feasible,key=lambda p:vector[p][1]),False
    if fallback is None:
        return min(grid,key=lambda p:vector[p]),True
    return fallback,True


def shrink(prior,update,n=2):
    return {p:tuple((n*x+y)/(n+1) for x,y in zip(prior[p],update[p])) for p in GRID}


def track(q,f):
    return min(.99,max(.8,q+f-EPS))


def snap(q):
    return min(reversed(TAUS),key=lambda t:round(abs(q-t),12))
