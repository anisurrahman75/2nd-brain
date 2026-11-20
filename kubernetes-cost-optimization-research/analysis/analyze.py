#!/usr/bin/env python3
"""Summarize collector snapshots and screen CPU/memory requests."""

import argparse
from collections import defaultdict
from datetime import datetime, timedelta
from decimal import Decimal
import json
import math
from pathlib import Path
import re
import sys


SUFFIX = {"": 1, "n": 1e-9, "u": 1e-6, "m": 1e-3, "k": 1e3, "M": 1e6,
          "G": 1e9, "T": 1e12, "P": 1e15, "E": 1e18}
SUFFIX.update({prefix + "i": 1024 ** power for power, prefix in enumerate("KMGTPE", 1)})
WINDOWS = (7, 10, 30)


def quantity(value):
    if value is None:
        return None
    match = re.fullmatch(r"([+-]?(?:\d+(?:\.\d*)?|\.\d+))(.*)", value)
    if not match:
        raise ValueError(f"invalid resource quantity {value}")
    number, suffix = match.groups()
    if re.fullmatch(r"[eE][+-]?\d+", suffix):
        return float(Decimal(number + suffix))
    return float(Decimal(number) * Decimal(str(SUFFIX[suffix])))


def percentile(values, p):
    return sorted(values)[math.ceil(len(values) * p) - 1]


def timestamp(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def fresh(metric, moment, interval):
    return metric is not None and abs(moment - timestamp(metric["time"])) <= 2 * interval


def counter_deltas(previous, current, interval):
    if not previous or not current:
        return None
    elapsed = timestamp(current["time"]) - timestamp(previous["time"])
    if not timedelta(0) < elapsed <= 2 * interval:
        return None
    keys = ("rxBytes", "txBytes")
    if any(key not in previous or key not in current or current[key] < previous[key] for key in keys):
        return None
    return tuple(current[key] - previous[key] for key in keys)


class Window:
    def __init__(self, days, end, interval):
        self.days = days
        self.start = end - timedelta(days=days)
        self.interval = interval
        self.expected = math.ceil(timedelta(days=days) / interval)
        self.samples = 0
        self.observed_nodes = 0
        self.total_nodes = 0
        self.observed_pods = 0
        self.total_pods = 0
        self.traffic = {kind: {} for kind in ("node", "pod")}
        self.previous_network = {}
        self.previous_metrics = {}
        self.resources = defaultdict(lambda: {"cpu": [], "memory": [], "expected": 0})

    def observe(self, data, moment):
        if moment < self.start:
            return
        self.samples += 1
        self.observed_nodes += sum(node["observed"] for node in data["nodes"])
        self.total_nodes += len(data["nodes"])
        current_network = {}
        current_metrics = {}
        for node in data["nodes"]:
            metadata = node["metadata"]
            self.observe_network("node", metadata, node.get("network"), current_network)
        for pod in data["pods"] or ():
            if pod["status"]["phase"] != "Running":
                continue
            metadata = pod["metadata"]
            uid = metadata["uid"]
            self.total_pods += 1
            self.observed_pods += bool(pod.get("cpu") or pod.get("memory"))
            self.observe_network("pod", metadata, pod.get("network"), current_network)
            controller = next((o for o in metadata.get("ownerReferences", ()) if o["controller"]), None)
            workload = f'{controller["kind"]}/{controller["name"]}' if controller else f'Pod/{metadata["name"]}'
            containers = {c["name"]: c for c in pod.get("containers", ())}
            for container in pod["spec"]["containers"]:
                name = container["name"]
                requests = container["resources"].get("requests") or {}
                key = (metadata["namespace"], workload, name,
                       quantity(requests.get("cpu")), quantity(requests.get("memory")))
                series = self.resources[key]
                series["expected"] += 1
                sample = containers.get(name, {})
                for group, value_key, scale in (("cpu", "usageNanoCores", 1e9),
                                                ("memory", "workingSetBytes", 1)):
                    metric = sample.get(group)
                    sample_key = (uid, name, group)
                    if fresh(metric, moment, self.interval) and metric.get(value_key) is not None:
                        if self.previous_metrics.get(sample_key) != metric["time"]:
                            series[group].append(metric[value_key] / scale)
                        current_metrics[sample_key] = metric["time"]
        self.previous_network = current_network
        self.previous_metrics = current_metrics

    def observe_network(self, kind, metadata, network, latest):
        uid = metadata["uid"]
        key = (kind, uid)
        latest[key] = network
        deltas = counter_deltas(self.previous_network.get(key), network, self.interval)
        if deltas is None:
            return
        traffic = self.traffic[kind].setdefault(uid, {
            "uid": uid, "name": metadata["name"], "namespace": metadata.get("namespace"),
            "rx_bytes": 0, "tx_bytes": 0, "intervals": 0,
        })
        traffic["rx_bytes"] += deltas[0]
        traffic["tx_bytes"] += deltas[1]
        traffic["intervals"] += 1

    def summarize(self):
        coverage = min(self.samples / self.expected, 1)
        candidates = []
        if coverage >= 0.9:
            for (namespace, workload, name, cpu_request, memory_request), series in self.resources.items():
                for group, request, percentile_rank in (("cpu", cpu_request, 0.95),
                                                        ("memory", memory_request, 0.99)):
                    values = series[group]
                    if request is None or request <= 0 or len(values) < 60:
                        continue
                    sample_coverage = min(len(values) / series["expected"], 1)
                    if sample_coverage < 0.9:
                        continue
                    peak = percentile(values, percentile_rank)
                    candidate = max(peak * 1.25, request * 0.5)
                    if 0 < candidate < request * 0.9:
                        candidates.append({"namespace": namespace, "workload": workload,
                                           "container": name, "resource": group, "requested": request,
                                           "candidate": candidate, "coverage": sample_coverage})
        return {
            "days": self.days,
            "samples": self.samples,
            "expected": self.expected,
            "coverage": coverage,
            "observed_node_snapshots": self.observed_nodes,
            "node_snapshots": self.total_nodes,
            "observed_running_pod_snapshots": self.observed_pods,
            "running_pod_snapshots": self.total_pods,
            "pods_with_network_deltas": len(self.traffic["pod"]),
            "received_bytes_summed_over_pods": sum(t["rx_bytes"] for t in self.traffic["pod"].values()),
            "transmitted_bytes_summed_over_pods": sum(t["tx_bytes"] for t in self.traffic["pod"].values()),
            "pod_network": list(self.traffic["pod"].values()),
            "node_network": list(self.traffic["node"].values()),
            "rightsizing_candidates": candidates,
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--interval-seconds", type=int, default=60)
    parser.add_argument("--report", type=Path, required=True, help="local report including workload identifiers")
    parser.add_argument("--evidence", type=Path, required=True, help="aggregate evidence for paper preparation")
    args = parser.parse_args()
    if args.interval_seconds <= 0:
        parser.error("collection interval must be positive")
    end = datetime.now().astimezone()
    windows = [Window(days, end, timedelta(seconds=args.interval_seconds)) for days in WINDOWS]
    last = None
    for line in sys.stdin:
        data = json.loads(line)
        moment = timestamp(data["time"])
        if (last and moment <= last) or moment > end + timedelta(seconds=args.interval_seconds):
            raise ValueError("snapshot time outside expected ordering")
        last = moment
        for window in windows:
            window.observe(data, moment)

    results = [window.summarize() for window in windows]
    report = {"last_snapshot": last.isoformat() if last else None, "windows": results}
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    evidence = [
        "# Experimental log",
        "",
        "These observations come from an isolated, single-node kind test cluster with synthetic HTTP traffic.",
        "They verify collection and report generation. There are no measured cloud charges or "
        "completed cost-savings experiments.",
        "The RX and TX totals below are separate pod counters and may include the two endpoints of "
        "the same transfer. They do not establish traffic direction between workloads or billable bytes.",
        "",
        f"Latest collected snapshot (UTC): {report['last_snapshot'] or 'none'}.",
        "",
        "| Window | Snapshots | Node observations | Running pod observations | Pods with counter deltas | Pod RX bytes | Pod TX bytes |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in results:
        evidence.append(
            f"| {row['days']} days | {row['samples']}/{row['expected']} "
            f"| {row['observed_node_snapshots']}/{row['node_snapshots']} "
            f"| {row['observed_running_pod_snapshots']}/{row['running_pod_snapshots']} "
            f"| {row['pods_with_network_deltas']} | {row['received_bytes_summed_over_pods']} "
            f"| {row['transmitted_bytes_summed_over_pods']} |"
        )
    args.evidence.write_text("\n".join(evidence) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
