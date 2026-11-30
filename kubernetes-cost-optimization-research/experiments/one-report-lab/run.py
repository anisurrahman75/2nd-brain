#!/usr/bin/env python3
"""Replay one frozen issue in randomized complete blocks."""
import argparse
import asyncio
import hashlib
import json
import os
import platform
import random
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal, ROUND_CEILING
from pathlib import Path
from urllib.request import urlopen

import yaml

from controller import ARMS, STATE, control, kube, matches, resources, running
from load import rates, replay

HERE = Path(__file__).resolve().parent
METHODS = ("P", "Q-grid", "E")


def select(path, cell, collection, issue, scale, legacy_cpu_sha256=None):
    def milli(value):
        if not value.is_finite() or value <= 0:
            raise ValueError("this QoS-preserving lab requires positive CPU")
        return int((value * scale * 1000).to_integral_value(rounding=ROUND_CEILING))

    with path.open() as f:
        row, = (r for line in f if (r := json.loads(line, parse_float=Decimal,
                                                    parse_int=int))["cell"] == cell
                and str(r["id"]) == collection and r["issue"] == issue)
    if 'resource' not in row and 'unit' not in row:
        if hashlib.sha256(path.read_bytes()).hexdigest() != legacy_cpu_sha256:
            raise ValueError("legacy CPU ledger requires its independently recorded SHA-256")
    elif (row.get('resource'), row.get('unit')) != ('cpu', 'normalized_cpu'):
        raise ValueError("CPU replay requires normalized CPU units")
    schedules = {}
    for method in METHODS:
        changes = row["issued"][method]
        hours = [h for h, _ in changes]
        if hours != sorted(set(hours)) or hours[0] != 0 or hours[-1] >= 168:
            raise ValueError("invalid hourly change points")
        values = []
        for (h, value), end in zip(changes, hours[1:] + [168]):
            values.extend([milli(Decimal(value))] * (end-h))
        schedules[method] = dict(initial=milli(Decimal(row["audit"]["starts"][method])),
                                 hours=values)
    return row["label"], schedules


def order(reps, seed):
    rng = random.Random(seed)
    result = []
    for rep in range(1, reps+1):
        block = [(rep, arm, method) for arm in ARMS for method in METHODS]
        rng.shuffle(block)
        result.extend(block)
    return result


def save(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")


def counters():
    data = kube("exec", "target", "--", "cat", "/sys/fs/cgroup/cpu.stat")
    return {key: int(value) for key, value in (line.split() for line in data.splitlines())}


def burners():
    pods = json.loads(kube("get", "pods", "-l", "app=replay-stress", "-o", "json"))["items"]
    if len(pods) != 2:
        raise RuntimeError("expected two stress co-tenants")
    identities = []
    for pod in pods:
        status, = pod["status"]["containerStatuses"]
        if (not status["ready"] or pod["spec"]["nodeName"] != "one-report-lab-worker"
                or "running" not in status["state"]):
            raise RuntimeError("stress co-tenant unavailable")
        identities.append((pod["metadata"]["uid"], status["containerID"]))
    return sorted(identities)


def trial(path, arm, schedule, shape, seconds, hours):
    path.mkdir()
    pod = yaml.safe_load((HERE / "target.yaml").read_text())
    initial = schedule["initial"]
    pod["spec"]["containers"][0]["resources"] = resources(initial, arm)
    kube("delete", "pod", "target", "--ignore-not-found", "--wait=true")
    kube("create", "-f", "-", stdin=json.dumps(pod))
    kube("wait", "--for=condition=Ready", "pod/target", "--timeout=120s")
    before = json.loads(kube("get", "pod", "target", "-o", "json"))
    if not matches(running(before), initial, arm):
        raise RuntimeError("initial CPU differs from archived start")
    for attempt in range(30):
        try:
            with urlopen("http://127.0.0.1:18080/work", timeout=2) as response:
                if response.status == 200:
                    break
        except OSError:
            pass
        time.sleep(1)
    else:
        raise RuntimeError("loopback NodePort unavailable")
    time.sleep(2)
    co_tenants = burners()
    base = counters()
    epoch = time.monotonic() + 0.5
    with (path / "resize.ndjson").open("x", buffering=1) as log, ThreadPoolExecutor(1) as pool:
        future = pool.submit(control, schedule["hours"][:hours], initial, arm, seconds, epoch,
                             lambda event: print(json.dumps(event), file=log))
        asyncio.run(replay(path/"requests.csv", shape, seconds, hours, epoch))
        future.result()
    end = counters()
    after = json.loads(kube("get", "pod", "target", "-o", "json"))
    running(after)
    if burners() != co_tenants:
        raise RuntimeError("stress co-tenants changed during run")
    if before["metadata"]["uid"] != after["metadata"]["uid"]:
        raise RuntimeError("pod replaced")
    status, = after["status"]["containerStatuses"]
    save(path/"complete.json", dict(before=base, after=end, uid=after["metadata"]["uid"],
                                    co_tenants=co_tenants, image=status["imageID"], qos=after["status"]["qosClass"]))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--legacy-cpu-sha256", help="digest from the generating CPU run")
    p.add_argument("--ledger", type=Path, default=HERE.parent/"one-report-google2019/results/synthetic/ledger.ndjson")
    p.add_argument("--cell", default="a")
    p.add_argument("--collection", default="1")
    p.add_argument("--issue", type=int, default=1815000000000)
    p.add_argument("--cores-per-unit", type=Decimal, default=Decimal(20))
    p.add_argument("--shape", type=Path, default=HERE/"load.csv")
    p.add_argument("--seconds-per-hour", type=int, default=15)
    p.add_argument("--reps", type=int, choices=range(3, 6), default=3)
    p.add_argument("--seed", type=int, default=20261124)
    p.add_argument("--name", required=True, help="new output directory name under lab state")
    p.add_argument("--plan-only", action="store_true")
    p.add_argument("--smoke", action="store_true", help="one hour and one configuration")
    args = p.parse_args()
    if (Path(args.name).name != args.name or args.name in ("", ".", "..")
            or args.seconds_per_hour < 1 or not args.cores_per_unit.is_finite()
            or args.cores_per_unit <= 0):
        p.error("invalid name, seconds-per-hour or scale")
    shape = rates(args.shape)
    label, schedules = select(args.ledger, args.cell, args.collection, args.issue, args.cores_per_unit,args.legacy_cpu_sha256)
    hours = 1 if args.smoke else 168
    runs = order(args.reps, args.seed)
    if args.smoke:
        runs = runs[:1]
    plan = dict(schema=1, source_label=label, cell=args.cell, collection=args.collection,
                issue=args.issue, ledger_sha256=digest(args.ledger), shape_sha256=digest(args.shape),
                cores_per_unit=str(args.cores_per_unit), schedules=schedules, rps=shape,
                hours=hours, seconds_per_hour=args.seconds_per_hour, seed=args.seed, runs=runs,
                sources={f.name: digest(f) for f in sorted(HERE.iterdir())
                         if f.suffix in (".py", ".sh", ".yaml") or f.name == "Dockerfile"})
    if args.plan_only:
        print(json.dumps(plan, indent=2))
        return
    import fcntl
    os.umask(0o077)
    STATE.mkdir(parents=True, exist_ok=True)
    with (STATE/"run.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        path = STATE/args.name
        path.mkdir()
        cpu = subprocess.check_output(["docker", "inspect", "-f", "{{.HostConfig.CpusetCpus}}",
                                       "one-report-lab-worker"], text=True).strip()
        if not cpu.isdecimal():
            raise RuntimeError("worker requires exactly one pinned logical CPU")
        kube("rollout", "status", "deployment/stress", "--timeout=60s")
        plan.update(worker_cpu=cpu, python=platform.python_version(),
                    kubernetes=json.loads(kube("version", "-o", "json")),
                    kind=subprocess.check_output(["kind", "version"], text=True).strip())
        node = json.loads(kube("get", "node", "one-report-lab-worker", "-o", "json"))["status"]
        plan.update(node_info=node["nodeInfo"], capacity=node["capacity"], allocatable=node["allocatable"])
        save(path/"plan.json", plan)
        for i, (_, arm, method) in enumerate(runs):
            trial(path/f"run-{i+1:02d}", arm, schedules[method], shape, args.seconds_per_hour, hours)


if __name__ == "__main__":
    main()
