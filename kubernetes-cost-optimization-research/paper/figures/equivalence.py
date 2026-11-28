"""Figure: Q-grid minus E, with both reductions relative to P."""
from interval_plot import confirmation, plot

report = confirmation()
if report is None:
    print(r"\fbox{Paired estimate and interval: \pending{}}")
else:
    contrast = report["equivalence"]["forward"]
    plot([("Q-grid minus E", contrast["point"][0], contrast["reduction_interval"])],
         [-0.02, 0, 0.02])
    if contrast["reduction_interval"] is None:
        print(r"\par Paired interval undefined.")
