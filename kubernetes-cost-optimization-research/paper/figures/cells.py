"""Figure: E versus P, five fixed cells and two aggregation rules."""
from interval_plot import confirmation, plot

report = confirmation()
if report is None:
    print(r"\fbox{Capacity estimates and intervals: \pending{}}")
else:
    effects = report["comparisons"]["P"]
    rows = [(cell, effects["per_cell"][cell][0], None) for cell in "defgh"]
    rows.extend([
        ("Equal-cell", effects["point"][0], effects["reduction_interval"]),
        ("Equal-collection", effects["equal_collection"], None),
    ])
    plot(rows, [0, 0.05])
    print(r"\par\scriptsize Axis in percent. Line segment: available 95\% interval. "
          r"Missing points denote undefined estimates.")
    remaining = [entry[0] for entry in effects["leave_out"].values()]
    if remaining and None not in remaining:
        print(f"Leave-one-cell-out range {100*min(remaining):.2f} to {100*max(remaining):.2f}\\%.")
