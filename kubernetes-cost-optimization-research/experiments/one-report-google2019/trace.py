"""Read the extractor's tagged NDJSON records, reconstruct time and exposure."""
from collections import Counter, defaultdict
from dataclasses import dataclass, field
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


    def readings(self, instance, after, through):
        return (r for r in self.windows[instance] if after < r[1] <= through)


def usage_window(payload):
    return (int(payload["start_time"]), int(payload["end_time"]),
            number(payload.get("machine_id"), int), number(payload.get("cpu"), float),
            number(payload.get("sample_rate"), float))


def load_rows(rows, jobs=None):
    if jobs is None:
        jobs = defaultdict(Job)
    for row in rows:
        key = row["cell"], int(row["collection_id"])
        p = row["payload"]
        if isinstance(p, str):
            p = json.loads(p)
        job = jobs[key]
        kind = row["kind"]
        if kind == "collection":
            job.meta.append((int(p["time"]), p.get("user"), p.get("collection_logical_name"),
                             number(p.get("parent_collection_id"), int), number(p.get("vertical_scaling"), int),
                             number(p.get("alloc_collection_id"), int)))
        elif kind == "instance":
            job.events[int(p["instance_index"])].add((
                int(p["time"]), number(p.get("type"), int), number(p.get("machine_id"), int),
                number(p.get("missing_type"), int), number(p.get("request_cpu"), float)))
        elif kind == "usage":
            job.windows[int(p["instance_index"])].add(usage_window(p))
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
        if len(users) == len(names) == 1:
            logical = next(iter(users)), next(iter(names))
            join(ident, logical_groups.setdefault(logical, ident))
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

    @property
    def covered(self):
        return self.running > 0 and self.exposure + 1e-8 >= .9*self.running

    @property
    def usable(self):
        return (self.covered and len({h//24 for h, j in self.peaks}) == 7
                and self.scale > 0)

    @property
    def scale(self):
        return quantile(self.peaks.values(), .95) if self.peaks else 0


def week(job, index):
    lo, hi = time_at(index), time_at(index+1)
    pieces, peaks, audit = [], {}, Counter()
    samples = []
    running_us = observed_us = 0
    for inst in sorted(job.events):
        events = job.events[inst]
        episodes, _, _ = states(events, hi, audit, lo)
        episodes = [(s,e,m) for s,e,m in episodes if e>lo]
        running_us += sum(e-max(lo,s) for s,e,_ in episodes)
        rows = sorted((r for r in job.readings(inst, lo-WINDOW, hi) if r[1]>r[0]),
                      key=lambda r:(r[0],r[1]))
        previous_end = episode_index = 0
        for i,(s,e,m,cpu,_) in enumerate(rows):
            overlap = s < previous_end or (i+1<len(rows) and rows[i+1][0]<e)
            previous_end = max(previous_end,e)
            while episode_index < len(episodes) and episodes[episode_index][1]<=s:
                episode_index += 1
            if e <= lo:
                continue
            if overlap or e-s != WINDOW or cpu is None or not math.isfinite(cpu) or cpu<0:
                audit["invalid_or_overlapping_windows"] += 1
                continue
            if episode_index == len(episodes):
                audit["outside_episode"] += 1
                continue
            a,b,machine = episodes[episode_index]
            if m != machine or s<a or e>b:
                audit["outside_episode"] += 1
                continue
            s = max(lo,s)
            samples.append((e-lo, cpu, (e-s)/WINDOW))
            while s < e:
                h = (s-lo)//HOUR
                end = min(e,lo+(h+1)*HOUR)
                pieces.append((h,inst,cpu,(end-s)/HOUR))
                peaks[h,inst] = max(cpu,peaks.get((h,inst),0))
                observed_us += end-s
                s = end
    if observed_us > running_us:
        raise ValueError("Exposure exceeds running time")
    return Week(lo,pieces,peaks,running_us/HOUR,observed_us/HOUR,audit,samples)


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
