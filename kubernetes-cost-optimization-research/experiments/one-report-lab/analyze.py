#!/usr/bin/env python3
"""Summarize complete runs and paired differences within randomized blocks."""
import argparse
import csv
import json
import math
from collections import Counter
from pathlib import Path
from statistics import median

from load import arrivals


def percentile(values, q):
    if values:
        return sorted(values)[math.ceil(q * len(values)) - 1]
    return None


def summarize(plan, path):
    stats = json.loads((path/"complete.json").read_text())
    actions = [json.loads(line) for line in (path/"resize.ndjson").read_text().splitlines()]
    with (path/"requests.csv").open() as f:
        requests = list(csv.DictReader(f))
    expected = list(arrivals(plan["rps"], plan["seconds_per_hour"], plan["hours"]))
    if sorted(float(r["due_s"]) for r in requests) != expected:
        raise ValueError(f"arrival mismatch: {path}")
    elapsed = plan["seconds_per_hour"] * plan["hours"]
    ok = [r for r in requests if r["outcome"] == "200"]
    finished = sum(float(r["end_s"]) <= elapsed for r in ok)
    latency = [(float(r["end_s"])-float(r["sent_s"]))*1000 for r in ok]
    lag = [(float(r["sent_s"])-float(r["due_s"]))*1000 for r in requests]
    delays = [r["effective_s"]-r["requested_s"] for r in actions if r["outcome"] == "effective"]
    dwell_fractions = [(r["effective_s"]-r["due_s"]) / (r["block_end_s"]-r["due_s"])
                      for r in actions if r["outcome"] == "effective"]
    conditions = Counter(reason for r in actions for reason in {
        c.get("reason") for sample in r["conditions"] for c in sample["values"]
        if c["type"] == "PodResizePending"})
    def delta(key):
        if key in stats["before"] and key in stats["after"]:
            value = stats["after"][key] - stats["before"][key]
            if value < 0:
                raise ValueError(f"counter reset: {key}")
            return value
        return None

    return dict(offered=len(requests), successes=len(ok), errors=len(requests)-len(ok),
                success_rps=finished/elapsed, p99_ms=percentile(latency, .99),
                dispatch_p99_ms=percentile(lag, .99), resize_count=len(actions),
                resize_outcomes=dict(Counter(r["outcome"] for r in actions)),
                pending_reasons=dict(conditions), resize_p95_s=percentile(delays, .95),
                max_block_fraction_to_effective=max(dwell_fractions, default=None),
                throttled_usec=delta("throttled_usec"), nr_throttled=delta("nr_throttled"),
                nr_periods=delta("nr_periods"))


def analyze(path):
    plan = json.loads((path/"plan.json").read_text())
    runs = []
    pairs = {}
    for i, (rep, arm, method) in enumerate(plan["runs"], 1):
        row = summarize(plan, path/f"run-{i:02d}")
        runs.append(dict(rep=rep, arm=arm, method=method, **row))
        pairs.setdefault((rep, arm), {})[method] = row
    contrasts = []
    for arm in sorted({a for _, a in pairs}):
        for method in ("E", "Q-grid"):
            blocks = [v for (_, a), v in pairs.items() if a == arm and method in v and "P" in v]
            if blocks:
                for metric in ("p99_ms", "success_rps", "errors", "throttled_usec"):
                    diffs = [b[method][metric]-b["P"][metric] for b in blocks
                             if b[method][metric] is not None and b["P"][metric] is not None]
                    contrasts.append(dict(arm=arm, method=method, metric=metric, paired_n=len(diffs),
                                          median_difference=median(diffs) if diffs else None))
    return dict(source_label=plan["source_label"], hours=plan["hours"], runs=runs, contrasts=contrasts)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    print(json.dumps(analyze(p.parse_args().directory), indent=2))
