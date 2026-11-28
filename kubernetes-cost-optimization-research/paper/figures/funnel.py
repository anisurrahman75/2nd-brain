"""Emit LaTeX rows from the eight event-only funnel exports."""
import csv
from decimal import Decimal
from pathlib import Path

root = Path(__file__).resolve().parents[2] / "experiments/one-report-google2019/results/funnel-local"
rows = [
    ("Job collections", "collection_type_0"),
    (r"Finite event span $\geq 28$ days", "observed_event_span_ge28d"),
    ("Left censored", "left_censored_jobs"),
    ("Right censored", "right_censored_jobs"),
    ("Common active request, day 14", "day14_known_common_request"),
    ("Issuable, day 7", "proxy_day7_issuable"),
    ("Issuable, day 14", "proxy_day14_issuable"),
    ("Closed reports, day 21", "proxy_day21_closed_reports"),
    ("Eligible through day 28", "proxy_eligible_days7_28"),
    ("Identifiable families, day 21", "proxy_day21_independent_known_families"),
    ("Unknown-family jobs, day 21", "proxy_day21_unknown_family_jobs"),
    ("OFF", "proxy_day21_vertical_1"),
    ("CONSTRAINED", "proxy_day21_vertical_2"),
    ("FULLY AUTOMATED", "proxy_day21_vertical_3"),
    ("UNKNOWN", "proxy_day21_vertical_0"),
    ("Scaling changed by day 21", "proxy_day21_vertical_changed"),
    (r"Free ($<100$)", "proxy_day21_priority_lt100"),
    ("Best-effort batch (100--115)", "proxy_day21_priority_100_115"),
    ("Mid (116--119)", "proxy_day21_priority_116_119"),
    ("Production (120--359)", "proxy_day21_priority_120_359"),
    (r"Monitoring ($\geq360$)", "proxy_day21_priority_ge360"),
    ("Priority unknown", "proxy_day21_priority_unknown"),
]
wanted = {key for _, key in rows}
cells = []
for cell in "abcdefgh":
    counts = {}
    with (root / cell / "funnel.csv").open() as stream:
        for row in csv.DictReader(stream):
            key = row["stage"]
            if key in wanted:
                value = Decimal(row["count"])
                if row["cell"] != cell or key in counts or value != int(value) or value < 0:
                    raise ValueError(f"Invalid {cell} count for {key}")
                counts[key] = int(value)
    cells.append(counts)

sections = {
    "proxy_day7_issuable": "Running-interval upper bounds",
    "proxy_day21_vertical_1": "Scaling mode of day-21 proxy reports",
    "proxy_day21_priority_lt100": "Priority of day-21 proxy reports",
}
print(r"""\begin{tabular*}{\linewidth}{@{}l@{\extracolsep{\fill}}rrrrrrrr@{}}\toprule
Input diagnostic & a & b & c & d & e & f & g & h \\ \midrule""")
for label, key in rows:
    if key in sections:
        print(r"\midrule\multicolumn{9}{l}{\emph{" + sections[key] + r"}} \\")
    print(" & ".join([label, *(f"{counts[key]:,}" for counts in cells)]) + r" \\")
print(r"\bottomrule\end{tabular*}")
