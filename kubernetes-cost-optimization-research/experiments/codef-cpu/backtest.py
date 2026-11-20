#!/usr/bin/env python3
"""Replay a worker CPU headroom rule on the verified CODEF public trace."""

import argparse
import csv
from datetime import datetime
from io import TextIOWrapper
from pathlib import Path
import statistics
import tarfile

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "analysis"))
from analyze import percentile


def backtest(archive):
    series_count = total_test = breaches = 0
    cadences = []
    with tarfile.open(archive, "r:gz") as files:
        for member in files:
            if not member.isfile() or "/CPU/" not in member.name or not member.name.endswith(".csv"):
                continue
            with files.extractfile(member) as stream:
                reader = csv.DictReader(TextIOWrapper(stream, encoding="utf-8-sig"))
                if not {"Time", "Idle"} <= set(reader.fieldnames or ()):
                    continue
                points = {}
                for row in reader:
                    try:
                        when = datetime.fromisoformat(row["Time"])
                        usage = 100 - float(row["Idle"].removesuffix("%"))
                    except (AttributeError, ValueError):
                        continue
                    if 0 <= usage <= 100:
                        points[when] = usage
            ordered = sorted(points.items())
            if len(ordered) < 60:
                continue
            split = len(ordered) * 3 // 4
            values = [usage for _, usage in ordered[:split]]
            limit = min(100, 1.25 * percentile(values, 0.95))
            later = ordered[split:]
            total_test += len(later)
            breaches += sum(usage > limit for _, usage in later)
            series_count += 1
            cadences.append(statistics.median(
                (b[0] - a[0]).total_seconds() for a, b in zip(ordered, ordered[1:])
            ))
    if not total_test:
        raise ValueError("no CPU series matched the backtest schema")
    return series_count, total_test, breaches, min(cadences), max(cadences)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    series, samples, breaches, fastest, slowest = backtest(args.archive)
    print(f"""# Public-data CPU backtest

Source: [CODEF Kubernetes experiments, v1](https://doi.org/10.5281/zenodo.19005332).
This experiment uses worker CPU utilization calculated as 100 minus Idle.
It uses each eligible CSV's first 75% of time-ordered samples to calculate
a p95 threshold with 25% relative headroom, then tests the last 25%.
Eligible files have Time and Idle columns and at least 60 valid time points.
Median sampling intervals by eligible file range from {fastest:g} to {slowest:g} seconds.

- Eligible CSV series: {series}.
- Held-out samples: {samples}.
- Samples exceeding the threshold: {breaches} ({breaches / samples:.2%}).

Some source files may cover overlapping runs. These sample counts are descriptive.
This worker-level exercise measures headroom violations in short controlled runs.
It does not measure pod rightsizing, cloud savings, or 7-, 10-, and 30-day performance.
""", end="")


if __name__ == "__main__":
    main()
