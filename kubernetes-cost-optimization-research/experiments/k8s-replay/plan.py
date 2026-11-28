"""Freeze a replay from one issued collection-week in the offline ledger."""
import argparse
import hashlib
import json
import random
from decimal import Decimal, ROUND_CEILING
from pathlib import Path

METHODS = ("P", "Q-grid", "E")
ARMS = ("request-only", "limit-equals-request")
HOUR = 15
WEEK = 168 * HOUR


def order(seed, repeats):
    if repeats not in range(3, 6):
        raise ValueError("choose three to five repeats")
    rng = random.Random(seed)
    runs = []
    for repeat in range(1, repeats + 1):
        group = [(repeat, m, a) for m in METHODS for a in ARMS]
        rng.shuffle(group)
        runs.extend(group)
    return runs


def schedule(row, method, factor):
    def milli(value):
        if value is None or factor <= 0 or Decimal(str(value)) <= 0:
            raise ValueError("both arms need positive, known requests and scale")
        return int((Decimal(str(value)) * factor * 1000).to_integral_value(rounding=ROUND_CEILING))

    k = row["policy"][method][1]
    if k not in (1, 2, 4):
        raise ValueError("unexpected daily block count")
    hours = 24 // k
    pairs = row["issued"][method]
    changes = {}
    for h, value in pairs:
        if type(h) is not int or h not in range(0, 168, hours) or h in changes:
            raise ValueError("invalid or duplicate schedule boundary")
        changes[h] = milli(value)
    if 0 not in changes or list(changes) != sorted(changes):
        raise ValueError("expected ordered schedule beginning at hour zero")
    start = previous = milli(row["audit"]["starts"][method])
    events = []
    for h, cpu in changes.items():
        if cpu != previous:
            events.append(dict(offset_s=h * HOUR, block_s=hours * HOUR, cpu_m=cpu))
        previous = cpu
    return dict(start_m=start, events=events)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("ledger", type=Path)
    p.add_argument("cell")
    p.add_argument("collection")
    p.add_argument("issue", type=int)
    p.add_argument("--cores-per-unit", type=Decimal, required=True)
    p.add_argument("--rps", type=int, default=20)
    p.add_argument("--seed", type=int, default=20261124)
    p.add_argument("--repeats", type=int, default=3)
    args = p.parse_args()
    if args.rps < 1 or not args.cores_per_unit.is_finite():
        p.error("expected positive integer arrivals/s and finite scale")
    digest = hashlib.sha256()
    selected = None
    with args.ledger.open("rb") as stream:
        for line in stream:
            digest.update(line)
            row = json.loads(line, parse_float=Decimal)
            if (row["cell"], str(row["id"]), row["issue"]) == (args.cell, args.collection, args.issue):
                if selected is not None:
                    p.error("duplicate collection-week")
                selected = row
    if selected is None:
        p.error("collection-week absent")
    print(json.dumps(dict(cell=args.cell, collection=args.collection, issue=args.issue,
                          ledger_sha256=digest.hexdigest(), cores_per_unit=str(args.cores_per_unit),
                          label=selected.get("label"), rps=args.rps, seed=args.seed,
                          wall_s_per_trace_hour=HOUR, compression=3600 // HOUR,
                          week_s=WEEK, runs=order(args.seed, args.repeats),
                          schedules={m: schedule(selected, m, args.cores_per_unit) for m in METHODS}),
                     indent=2))


if __name__ == "__main__":
    main()
