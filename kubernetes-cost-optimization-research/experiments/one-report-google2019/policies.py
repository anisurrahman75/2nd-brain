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

from resources import PROFILE, active
from trace import HOUR, ORIGIN, WEEK, WINDOW, quantile

TAUS = PROFILE.taus
TAU_MIDPOINTS = tuple((Decimal(str(lo)) + Decimal(str(hi))) / 2
                      for lo, hi in zip(TAUS, TAUS[1:]))
GRID = PROFILE.grid
EPS = PROFILE.eps
ZONES = dict(zip("abcdefgh", ["America/New_York","America/Chicago","America/New_York",
             "America/New_York","Europe/Helsinki","America/Chicago","Asia/Singapore","Europe/Brussels"]))


@lru_cache(None)
def local(h, zone):
    time = datetime(2019,5,1,7,tzinfo=timezone.utc) + timedelta(hours=h)
    l = time.astimezone(ZoneInfo(zone))
    return l.hour, l.weekday()>=5


@lru_cache(None)
def distance(left,right):
    gap = abs(left[0]-right[0])
    return min(gap,24-gap) + 12 * (left[1]!=right[1])


@lru_cache(None)
def weight(left,right,bandwidth=1,nearest=0):
    # Fixed-point kernel weights. Each approximation errs by at most one
    # unit in 10**26. All subsequent accumulation and comparisons are exact.
    with localcontext() as context:
        context.prec = 50
        exponent = Decimal(nearest-distance(left,right))/12
        return int(((exponent / Decimal(str(bandwidth))).exp()*10**26).to_integral_value())


def kernel(samples, key, q, bandwidth=1):
    groups = defaultdict(int)
    nearest = 0 if bandwidth == 1 else min(distance(key,c) for _,c in samples)
    for x, calendar in samples:
        groups[x] += weight(key, calendar, bandwidth, nearest)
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


def histogram_targets(samples, profile=PROFILE):
    if profile.name == "memory":
        return memory_targets(samples)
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


def memory_targets(samples):
    """Memory adaptations of the two production references, from window peak memory.

    Autopilot-style: the largest peak in the lookback with the same 15% margin as the CPU
    reference (Rzadca et al. size memory from peaks because OOMs are costly). VPA-style:
    the decayed 90th percentile of 24-hour peaks with a 15% safety margin, as in the VPA
    recommender's memory-peaks aggregation (24-hour half-life). Both are labelled
    adaptations; pin the upstream source before comparison.
    """
    peaks = {}
    for time, value, _ in samples:
        day = (time - 1) // (24 * HOUR)
        peaks[day] = max(value, peaks.get(day, 0))
    margin = Decimal("1.15")
    largest = max(value for _, value, _ in samples)
    vpa = decayed_percentile([((d+1)*24*HOUR, x, 1) for d, x in peaks.items()], WEEK, 24, .90, False)
    return {name: (rounded(Decimal(str(value)) * margin),) * 168
            for name, value in (("Autopilot-style", largest), ("VPA-style", vpa))}


@dataclass(frozen=True)
class InstanceLevels:
    fallback: object
    overrides: tuple

    def last(self):
        return InstanceLevels(self.fallback[-1], tuple((j, v[-1]) for j,v in self.overrides))


class Curve:
    def __init__(self, peaks, first, zone, profile):
        self.profile = profile
        self.target = [local(first+168+h,zone) for h in range(168)]
        samples, early, late = [], [], []
        for (h,j),x in peaks.items():
            if not 0 <= h < 168:
                raise ValueError("History crosses issue")
            s = (x,local(first+h,zone))
            samples.append(s)
            (early if h<144 else late).append(s)
        self.samples = sorted(samples)
        early.sort()
        recent_keys = {key for _, key in late}
        base = {key: kernel(early, key, .5, profile.bandwidth) for key in recent_keys}
        self.delta = median(Decimal(str(x))-Decimal(str(base[key])) for x,key in late)
        if profile.recent_shift != 1:
            self.delta *= Decimal(str(profile.recent_shift))
        self.cache = {}

    def schedule(self, policy):
        q,k = policy
        if q not in self.cache:
            fit = {t:max(0,Decimal(str(kernel(self.samples,t,q,self.profile.bandwidth)))+self.delta) for t in set(self.target)}
            self.cache[q] = [fit[t] for t in self.target]
        v = self.cache[q]
        width, headroom = self.profile.block(k)
        def level(x):
            return rounded(x if headroom == 1 else Decimal(str(x))*headroom)
        return tuple(x for i in range(0,168,width) for x in [level(max(v[i:i+width]))]*width)


class Forecast(Curve):
    def __init__(self, history, cutoff, zone, profile=PROFILE):
        active()
        if not history.usable or history.start+WEEK != cutoff:
            raise ValueError("A complete eligible lookback must close at issue")
        first = (cutoff-ORIGIN)//HOUR-168
        super().__init__(history.peaks, first, zone, profile)
        by_hour = defaultdict(list)
        by_instance = defaultdict(dict)
        for (h,j),x in history.peaks.items():
            by_hour[h].append(x)
            if profile.per_instance:
                by_instance[j][h,j] = x
        self.instances = {j: Curve(peaks, first, zone, profile)
                          for j,peaks in by_instance.items()
                          if len({h//24 for h,_ in peaks}) == 7}
        self.scale = history.scale
        self.external = {
            "p95": (rounded(self.scale),)*168,
            "p99": (rounded(quantile(history.peaks.values(),.99)),)*168,
        }
        self.external["last-hour"] = tuple(rounded(median(by_hour[h])) if by_hour[h] else None for h in range(168))
        self.external.update(histogram_targets(history.samples, profile))

    def schedule(self, policy):
        common = super().schedule(policy)
        if self.profile.per_instance:
            return InstanceLevels(common, tuple((j, curve.schedule(policy))
                                               for j,curve in self.instances.items()))
        return common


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
    reservation_us: str = None

    @property
    def pair(self):
        return Fraction(self.hits,self.count), self.cost


def score(sched,start,week,scale,profile=PROFILE):
    if isinstance(sched, InstanceLevels):
        schedules = dict(sched.overrides)
        default = sched.fallback
        starts = dict(start.overrides) if isinstance(start, InstanceLevels) else {}
        common_start = start.fallback if isinstance(start, InstanceLevels) else start
        # One collection resize epoch even when multiple replicas change together.
        epochs = set()
        for j in schedules.keys() | starts.keys() | {None}:
            values = schedules.get(j, default)
            previous = starts.get(j, common_start)
            epochs.update(h for h,(a,b) in enumerate(zip((previous,)+values,values)) if a!=b)
        changes = len(epochs)
    else:
        default, schedules = sched, {}
        changes = sum(a!=b for a,b in zip((start,)+sched,sched))
    levels = {v for values in (default,*schedules.values()) for v in values}
    requests = {v:Decimal(str(v)) for v in levels}
    request_us = dict.fromkeys(requests,0)
    r = 0.
    excess_durations = {}
    observed_us = 0
    hits = sum(Decimal(str(x))>requests[schedules.get(j,default)[h]] for (h,j),x in week.peaks.items())
    excess = []
    previous = None
    for i,(h,j,x,duration) in enumerate(week.pieces):
        requested = schedules.get(j,default)[h]
        segment = (week.measurements[i] if week.measurements else i, requested)
        difference = Decimal(str(x))-requests[requested]
        micros = round(duration*HOUR)
        observed_us += micros
        if difference>0:
            key = (x,requested)
            excess_durations[key] = excess_durations.get(key,0) + micros
        request_us[requested] += micros
        r += requested*duration
        if difference>0 and segment != previous:
            excess.append(float(difference))
        previous = segment
    volume_us = sum(((Fraction(str(cpu))-Fraction(requests[requested]))*micros
                     for (cpu,requested),micros in excess_durations.items()),Fraction())
    # Decimal inputs and integer microseconds give a terminating decimal integral.
    with localcontext() as ctx:
        ctx.prec = len(str(volume_us.numerator)) + 4*len(str(volume_us.denominator))
        volume_text = str(Decimal(volume_us.numerator)/Decimal(volume_us.denominator))
    reservation = sum(Fraction(requests[v])*micros for v,micros in request_us.items())
    return Score(r,hits,len(week.peaks),float(volume_us/HOUR),week.exposure,changes,
                 r/(float(scale)*week.exposure)+profile.gamma*changes, quantile(excess,.95) if excess else 0., volume_text, observed_us, str(reservation))


def frequency(value):
    return value if isinstance(value,Fraction) else Fraction(str(value))


def average(vectors):
    return {p:(mean(frequency(v[p][0]) for v in vectors), mean(v[p][1] for v in vectors)) for p in vectors[0]}


def choose(vector, fallback=None, grid=None, profile=PROFILE):
    if grid is None:
        grid = profile.grid
    active()
    feasible = [p for p in grid if frequency(vector[p][0])<=profile.eps]
    if feasible:
        return min(feasible,key=lambda p:vector[p][1]),False
    if fallback is None:
        return min(grid,key=lambda p:vector[p]),True
    return fallback,True


def shrink(prior,update,n=2):
    return {p:((n*frequency(prior[p][0]) + frequency(update[p][0]))/(n+1),
               (n*prior[p][1]+update[p][1])/(n+1)) for p in prior}


def track(q,f,profile=PROFILE):
    update = q+f-profile.eps if profile.eta == 1 else q+profile.eta*(f-profile.eps)
    return min(profile.taus[-1],max(profile.taus[0],update))


def snap(q,profile=PROFILE):
    mids = tuple((Decimal(str(a))+Decimal(str(b)))/2 for a,b in zip(profile.taus,profile.taus[1:]))
    return profile.taus[bisect_right(mids, Decimal(str(q)))]
