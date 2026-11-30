"""Published at cutoff: forecast, freeze windows; evaluated after closure: score."""
from bisect import bisect_right
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_CEILING, localcontext
from fractions import Fraction
from functools import lru_cache
from statistics import mean, median
from zoneinfo import ZoneInfo

from trace import HOUR, ORIGIN, WEEK, WINDOW, quantile

TAUS = (.80, .90, .95, .99)
TAU_MIDPOINTS = tuple((Decimal(str(lo)) + Decimal(str(hi))) / 2
                      for lo, hi in zip(TAUS, TAUS[1:]))
GRID = tuple((q,k) for q in reversed(TAUS) for k in (1,2,4))
EPS = Fraction(1, 20)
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
    # Fixed-point kernel weights. Each approximation errs by at most one
    # unit in 10**26. All subsequent accumulation and comparisons are exact.
    with localcontext() as context:
        context.prec = 50
        exponent = -Decimal(min(gap,24-gap))/12 - int(left[1]!=right[1])
        return int((exponent.exp()*10**26).to_integral_value())


def kernel(samples, key, q):
    groups = defaultdict(int)
    for x, calendar in samples:
        groups[x] += weight(key, calendar)
    target = Fraction(str(q)) * sum(groups.values())
    cumulative = 0
    for x, mass in groups.items():  # samples are sorted by CPU
        cumulative += mass
        if cumulative >= target:
            return x
    return samples[-1][0]


def rounded(x):
    ticks = int((Decimal(str(x))*10000).to_integral_value(rounding=ROUND_CEILING))
    return ticks / 10000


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
        recent_keys = {key for _, key in late}
        base = {key: kernel(early, key, .5) for key in recent_keys}
        self.delta = median(Decimal(str(x))-Decimal(str(base[key])) for x,key in late)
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
            fit = {t:max(0,Decimal(str(kernel(self.samples,t,q)))+self.delta) for t in set(self.target)}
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
    volume_cpu_us: str = None
    observed_us: int = None

    @property
    def pair(self):
        return Fraction(self.hits,self.count), self.cost


def score(sched,start,week,scale):
    requests = {v:Decimal(str(v)) for v in set(sched)}
    def tick(value):
        scaled = value*10000
        return int(scaled) if scaled==scaled.to_integral_value() else scaled
    tick_values = {v:tick(value) for v,value in requests.items()}
    ticks = tuple(tick_values[v] for v in sched)
    # The observed starting request and a carried value can be off-grid.
    changes = sum(a!=b for a,b in zip((Decimal(str(start))*10000,)+ticks,ticks))
    r = 0.
    excess_durations = {}
    observed_us = 0
    hits = sum(Decimal(str(x))>requests[sched[h]] for (h,_),x in week.peaks.items())
    excess = []
    previous = None
    for i,(h,_,x,duration) in enumerate(week.pieces):
        segment = (week.measurements[i] if week.measurements else i, sched[h])
        difference = Decimal(str(x))-requests[sched[h]]
        micros = round(duration*HOUR)
        observed_us += micros
        if difference>0:
            key = (x,sched[h])
            excess_durations[key] = excess_durations.get(key,0) + micros
        r += sched[h]*duration
        if difference>0 and segment != previous:
            excess.append(float(difference))
        previous = segment
    volume_us = sum(((Fraction(str(cpu))-Fraction(requests[requested]))*micros
                     for (cpu,requested),micros in excess_durations.items()),Fraction())
    # Decimal inputs and integer microseconds give a terminating decimal integral.
    with localcontext() as ctx:
        ctx.prec = len(str(volume_us.numerator)) + 4*len(str(volume_us.denominator))
        volume_text = str(Decimal(volume_us.numerator)/Decimal(volume_us.denominator))
    return Score(r,hits,len(week.peaks),float(volume_us/HOUR),week.exposure,changes,
                 r/(float(scale)*week.exposure)+.005*changes, quantile(excess,.95) if excess else 0., volume_text, observed_us)


def frequency(value):
    return value if isinstance(value,Fraction) else Fraction(str(value))


def average(vectors):
    return {p:(mean(frequency(v[p][0]) for v in vectors), mean(v[p][1] for v in vectors)) for p in GRID}


def choose(vector, fallback=None, grid=GRID):
    feasible = [p for p in grid if frequency(vector[p][0])<=EPS]
    if feasible:
        return min(feasible,key=lambda p:vector[p][1]),False
    if fallback is None:
        return min(grid,key=lambda p:vector[p]),True
    return fallback,True


def shrink(prior,update,n=2):
    return {p:((n*frequency(prior[p][0]) + frequency(update[p][0]))/(n+1),
               (n*prior[p][1]+update[p][1])/(n+1)) for p in GRID}


def track(q,f):
    return min(.99,max(.8,q+f-EPS))


def snap(q):
    return TAUS[bisect_right(TAU_MIDPOINTS, Decimal(str(q)))]
