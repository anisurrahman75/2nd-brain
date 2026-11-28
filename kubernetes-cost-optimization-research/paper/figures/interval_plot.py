"""Render capacity contrasts in TeX picture coordinates (input units: fractions)."""
import json
import math
import sys
from pathlib import Path


def confirmation():
    path = Path(sys.argv[1])
    if not path.exists():
        return None
    report = json.loads(path.read_text())
    if report["phase"] != "confirm" or report["label"] != "Observed confirm cohort":
        raise ValueError(f"{path} does not contain observed confirmatory results")
    return report


def plot(rows, references):
    values = list(references)
    for _, point, interval in rows:
        if point is not None:
            values.append(point)
        if interval is not None:
            low, high = interval
            if low > high:
                raise ValueError("Reversed interval")
            values.extend(interval)
    if not all(math.isfinite(value) for value in values):
        raise ValueError("Nonfinite contrast")
    lo, hi = min(values), max(values)

    def x(value):
        return 85 + 119 * (value - lo) / (hi - lo)

    height = 12 * len(rows) + 17
    print(r"\setlength{\unitlength}{1pt}\scriptsize")
    print(rf"\begin{{picture}}(220,{height})")
    for ref in references:
        print(rf"\put({x(ref):.2f},12){{\line(0,1){{{height-14}}}}}")
    # Axis endpoints give the scale even when a measured effect exceeds a margin.
    for value in (lo, hi):
        print(rf"\put({x(value):.2f},5){{\makebox(0,0){{{100*value:.2g}}}}}")
    for i, (label, point, interval) in enumerate(rows):
        y = height - 8 - i * 12
        print(rf"\put(0,{y}){{\makebox(0,0)[l]{{{label}}}}}")
        if interval is not None:
            left, right = map(x, interval)
            if right > left:
                print(rf"\put({left:.2f},{y}){{\line(1,0){{{right-left:.2f}}}}}")
        if point is not None:
            print(rf"\put({x(point):.2f},{y}){{\circle*{{3}}}}")
    print(r"\end{picture}")
