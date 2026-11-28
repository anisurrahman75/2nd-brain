import argparse
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .engine import Settings, evaluate
from .inputs import Kubernetes, Prometheus
from .storage import JsonStore, atomic


def markdown(report):
    date = datetime.fromtimestamp(report["issue"], timezone.utc)
    lines = [f"# Weekly CPU requests for {report['namespace']} · {date:%Y-%m-%d} UTC", "",
             "| Workload | UTC block | Pod request (mCPU) | Weekly CPU-hours saved | Shortfall risk | Changes | Policy (τ, K) |",
             "|---|---|---:|---:|---:|---:|---|"]
    for name, row in report["workloads"].items():
        if "abstention" in row:
            lines.append(f"| {name} | Retain current request · {row['abstention']} | — | — | — | — | — |")
            continue
        risk = row["estimated_shortfall_risk"]
        risk_text = "unestimated" if risk is None else f"{risk:.2%}"
        for b in row["blocks"]:
            start, end = (date + timedelta(hours=b[k]) for k in ("start_hour", "end_hour"))
            lines.append(f"| {name} | {start:%m-%d %H:%M} – {end:%m-%d %H:%M} | {b['request_mcpu']} | "
                         f"{row['expected_reserved_cpu_hours_saved']:.2f} | {risk_text} | {row['changes']} | {tuple(row['policy'])} |")
    return "\n".join(lines) + "\n"


def run(store, directory, issue, namespace, cfg, prom, kube, metrics=False):
    with store.transaction() as state:
        report = evaluate(state, issue, namespace, cfg, prom, kube)
    dest = Path(directory) / "reports" / str(issue)
    atomic(dest / "report.json", json.dumps(report, indent=2, allow_nan=False) + "\n")
    atomic(dest / "report.md", markdown(report))
    if metrics:
        lines = []
        for key, row in report["workloads"].items():
            for field in ("expected_reserved_cpu_hours_saved", "estimated_shortfall_risk", "changes"):
                if row.get(field) is not None:
                    lines.append(f'weekly_rightsizer_{field}{{namespace="{namespace}",workload="{key}"}} {row[field]}\n')
        atomic(dest / "report.prom", "".join(lines))
    return report


def main():
    parser = argparse.ArgumentParser(description="Issue a weekly read-only CPU recommendation")
    parser.add_argument("--directory", type=Path, default=Path("/state"))
    parser.add_argument("--settings", type=Path, required=True)
    parser.add_argument("--metrics", action="store_true")
    args = parser.parse_args()
    now = datetime.now(timezone.utc)
    issue = now.replace(hour=0, minute=0, second=0, microsecond=0)
    if issue.weekday() != 2 or now - issue > timedelta(hours=1):
        parser.error("Run within one hour of Wednesday 00:00 UTC for a current API snapshot")
    namespace = os.environ["NAMESPACE"]
    config = Settings(**json.loads(args.settings.read_text()))
    report = run(JsonStore(args.directory), args.directory, int(issue.timestamp()), namespace, config,
                 Prometheus(os.environ["PROMETHEUS_URL"], namespace), Kubernetes(namespace), args.metrics)
    print(markdown(report), end="")


if __name__ == "__main__":
    main()
