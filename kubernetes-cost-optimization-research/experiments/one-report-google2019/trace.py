"""Read the extractor's tagged NDJSON records, reconstruct time and exposure."""
from collections import Counter, defaultdict
from dataclasses import dataclass, field, replace
from decimal import Decimal
import json
import math

ORIGIN = 600_000_000
HOUR = 3_600_000_000
WINDOW = 300_000_000
WEEK = 168 * HOUR


def time_at(week):
    return ORIGIN + week * WEEK


def quantile(values, q):
    ordered = sorted(values)
    return ordered[math.ceil(q * len(ordered)) - 1]


def number(value, conversion):
    return None if value is None else conversion(value)


@dataclass
class Job:
    meta: list = field(default_factory=list)
    events: dict = field(default_factory=lambda: defaultdict(set))
    windows: dict = field(default_factory=lambda: defaultdict(set))

    multiplicities: Counter = field(default_factory=Counter)

    event_copies: Counter = field(default_factory=Counter)

    def instances(self):
        return self.events.keys() | self.windows.keys()

    def readings(self, instance, after, through):
        return (r for r in self.windows[instance] if after < r[1] <= through)


def usage_window(payload):
    return (int(payload["start_time"]), int(payload["end_time"]),
            number(payload.get("machine_id"), int), None if payload.get("cpu") is None else Decimal(str(payload["cpu"])),
            number(payload.get("sample_rate"), float))


def load_rows(rows, jobs=None):
    if jobs is None:
        jobs = defaultdict(Job)
    for row in rows:
        key = row["cell"], int(row["collection_id"])
        p = row["payload"]
        if isinstance(p, str):
            p = json.loads(p,parse_float=Decimal)
        job = jobs[key]
        kind = row["kind"]
        if kind == "collection":
            job.meta.append((int(p["time"]), p.get("user"), p.get("collection_logical_name"),
                             number(p.get("parent_collection_id"), int), number(p.get("vertical_scaling"), int),
                             number(p.get("alloc_collection_id"), int)))
        elif kind == "instance":
            inst = int(p["instance_index"])
            event = (
                int(p["time"]), number(p.get("type"), int), number(p.get("machine_id"), int),
                number(p.get("missing_type"), int), number(p.get("request_cpu"), float))
            job.events[inst].add(event)
            job.event_copies[inst,event] += 1
        elif kind == "usage":
            inst, window = int(p["instance_index"]), usage_window(p)
            job.windows[inst].add(window)
            job.multiplicities[inst, window] += 1
        else:
            raise ValueError(f"Unknown record type {kind}")
    return jobs


def identities(jobs, cell, cutoff):
    """Connected components as known at issue, including nonparticipant intermediates."""
    parents = {}
    logical_groups = {}
    keys = {}

    def root(x):
        while x in parents:
            parents[x] = parents.get(parents[x], parents[x])
            x = parents[x]
        return x

    def join(x, y):
        a, b = sorted((root(x), root(y)))
        if a != b:
            parents[b] = a

    entries = jobs.items() if hasattr(jobs, "items") else jobs
    for (c, ident), job in entries:
        if c != cell:
            continue
        meta = [r for r in job.meta if r[0] <= cutoff]
        users, names, ancestors = [{r[i] for r in meta if r[i]} for i in (1, 2, 3)]
        logical = None
        pairs = {(r[1],r[2]) for r in meta if r[1] and r[2]}
        for pair in pairs:
            join(ident, logical_groups.setdefault(pair, ident))
        if len(users) == len(names) == 1 and pairs:
            logical = next(iter(users)), next(iter(names))
        for ancestor in ancestors:
            join(ident, ancestor)
        keys[ident] = logical if len(ancestors) <= 1 else None
    return {i: (k, root(i)) for i, k in keys.items()}


UNKNOWN = object()


def states(events, stop, audit, audit_start=ORIGIN):
    groups = defaultdict(list)
    for t, kind, machine, flag, cpu in events:
        if t <= stop:
            groups[t].append((kind, machine, flag, cpu))
    times = sorted(groups)
    request = active = None
    episodes = []
    for i, t in enumerate(times):
        group = groups[t]
        kind, machine, flag, cpu = group[0]
        if len(group) != 1 or flag or kind is None:
            active, request = UNKNOWN, None
            if audit_start <= t < stop or (t==0 and audit_start==ORIGIN):
                audit["ambiguous_events"] += 1
        else:
            active = (machine or UNKNOWN) if kind in (3, 10) else None
            if cpu is not None:
                request = cpu if math.isfinite(cpu) and cpu >= 0 else None
        end = times[i+1] if i+1 < len(times) else stop
        start = max(t, ORIGIN)
        if active is UNKNOWN:
            audit["unknown_state_us"] += max(0, end-max(start,audit_start))
        elif active is not None and end > start:
            if episodes and episodes[-1][1:] == (start, active):
                episodes[-1] = episodes[-1][0], end, active
            else:
                episodes.append((start, end, active))
    return episodes, active, request


@dataclass
class Week:
    start: int
    # (relative hour, instance, normalized CPU, duration in hours)
    pieces: list
    peaks: dict
    running: float
    exposure: float
    audit: Counter
    # Whole histogram samples, recorded once at the source interval end.
    # A boundary may appear in two score pieces, but has one histogram weight.
    samples: list = field(default_factory=list)

    measurements: list = field(default_factory=list)
    running_us: int = None
    observed_us: int = None

    @property
    def covered(self):
        r = self.running_us if self.running_us is not None else round(self.running*HOUR)
        o = self.observed_us if self.observed_us is not None else round(self.exposure*HOUR)
        return r > 0 and o > 0 and 10*o >= 9*r

    @property
    def usable(self):
        return (self.covered and len({h//24 for h, j in self.peaks}) == 7
                and self.scale > 0)

    @property
    def scale(self):
        return quantile(self.peaks.values(), .95) if self.peaks else 0


def accepted_readings(job, inst, episodes, lo, hi, shorter, audit):
    raw = job.readings(inst, lo-WINDOW, hi)
    unique = set()
    for row in raw:
        s,e = row[:2]
        copies = job.multiplicities.get((inst,row),1)
        if e > lo or e == lo == ORIGIN:
            duration = max(0,e-s)
            audit["input_rows"] += copies
            audit["input_us"] += duration*copies
            audit["duplicate_rows"] += copies-1
            audit["duplicate_us"] += duration*(copies-1)
            if e<=s:
                audit["nonpositive_rows"] += 1
        if e>s:
            unique.add(row)
    rows = sorted(unique,
                  key=lambda r:(r[0],r[1]))
    previous_end = episode_index = 0
    for i,(s,e,m,cpu,_) in enumerate(rows):
        overlap = s < previous_end or (i+1<len(rows) and rows[i+1][0]<e)
        previous_end = max(previous_end,e)
        while episode_index < len(episodes) and episodes[episode_index][1]<=s:
            episode_index += 1
        if e <= lo:
            continue
        reason = None
        if overlap:
            reason = "overlap"
        elif e-s != WINDOW and not (shorter and e-s < WINDOW):
            reason = "wrong_duration"
        elif cpu is None or not math.isfinite(cpu) or cpu<0:
            reason = "invalid_cpu"
        if reason:
            audit[reason+"_rows"] += 1
            audit[reason+"_us"] += e-s
            audit["invalid_or_overlapping_windows"] += 1
            continue
        if episode_index == len(episodes):
            audit["outside_episode"] += 1
            audit["outside_episode_us"] += e-s
            continue
        a,b,machine = episodes[episode_index]
        if m != machine and a<=s and b>=e:
            audit["wrong_machine_rows"] += 1
            audit["wrong_machine_us"] += e-s
            continue
        if s<a or e>b:
            audit["outside_episode"] += 1
            audit["outside_episode_us"] += e-s
            continue
        audit["accepted_rows"] += 1
        audit["measured_zero_rows"] += cpu==0
        audit["late_us"] += max(0,lo-s)
        yield s,e,cpu


def week(job, index, shorter=False):
    lo, hi = time_at(index), time_at(index+1)
    pieces, peaks, audit = [], {}, Counter()
    samples = []
    running_us = observed_us = 0
    measurements = []
    for (_,event),copies in job.event_copies.items():
        if lo<=event[0]<hi or (index==0 and event[0]<ORIGIN):
            audit["event_rows"] += copies
            audit["duplicate_event_rows"] += copies-1
    for inst in sorted(job.instances()):
        events = job.events.get(inst, ())
        episodes, _, _ = states(events, hi, audit, lo)
        episodes = [(s,e,m) for s,e,m in episodes if e>lo]
        running_us += sum(e-max(lo,s) for s,e,_ in episodes)
        for s,e,cpu in accepted_readings(job, inst, episodes, lo, hi, shorter, audit):
            measurement = (inst,s,e)
            s = max(lo,s)
            samples.append((e-lo, float(cpu), (e-s)/WINDOW))
            while s < e:
                h = (s-lo)//HOUR
                end = min(e,lo+(h+1)*HOUR)
                measurements.append(measurement)
                pieces.append((h,inst,cpu,(end-s)/HOUR))
                peaks[h,inst] = max(cpu,peaks.get((h,inst),0))
                observed_us += end-s
                s = end
    if observed_us > running_us:
        raise ValueError("Exposure exceeds running time")
    audit["accepted_us"] = observed_us
    return Week(lo,pieces,peaks,running_us/HOUR,observed_us/HOUR,audit,samples,measurements,running_us,observed_us)


def matured_outcome(job, closed, shorter=False):
    """Append only the validated pre-cutoff pieces. Never mutate the close-time view."""
    cutoff = closed.start + WEEK
    late = []
    for inst in sorted(job.instances()):
        if not any(s < cutoff for s,e,*_ in job.readings(inst, cutoff, cutoff+WINDOW)):
            continue
        audit = Counter()
        episodes, _, _ = states(job.events.get(inst, ()), cutoff+WINDOW, audit)
        # Use the same overlap population as the arrival week's validator.
        for s,e,cpu in accepted_readings(job, inst, episodes, cutoff, cutoff+WEEK, shorter, audit):
            if s < cutoff:
                late.append((inst,s,e,cpu))
    if not late:
        return closed
    pieces = closed.pieces.copy()
    peaks = closed.peaks.copy()
    measurements = closed.measurements.copy()
    observed = closed.observed_us
    for inst,s,e,cpu in late:
        duration = cutoff-s
        hour = (s-closed.start)//HOUR
        pieces.append((hour,inst,cpu,duration/HOUR))
        measurements.append((inst,s,e))
        peaks[hour,inst] = max(cpu,peaks.get((hour,inst),0))
        observed += duration
    return replace(closed, pieces=pieces, measurements=measurements, peaks=peaks,
                   observed_us=observed, exposure=observed/HOUR)


def frequency_hours(week):
    durations = defaultdict(int)
    for h,j,_,d in week.pieces:
        durations[h,j] += round(d*HOUR)
    return {k:x for k,x in week.peaks.items() if durations[k]==HOUR}


def initial(job, cutoff):
    requests = set()
    audit = Counter()
    for events in job.events.values():
        _, active, request = states(events, cutoff, audit)
        if active is UNKNOWN:
            return None
        if active is not None:
            requests.add(request)
    return requests.pop() if len(requests)==1 else None
