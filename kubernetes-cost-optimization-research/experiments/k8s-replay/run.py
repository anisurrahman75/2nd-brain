"""Run a frozen plan on the purpose-built kind cluster."""
import argparse
import asyncio
import hashlib
import json
import subprocess
import time
from decimal import Decimal
from pathlib import Path

from measure import append_csv, arrivals, get, sample, summarize
from plan import WEEK, order
from render import NAME, deployment, resources, shared

HERE = Path(__file__).resolve().parent
STATE = HERE.parent.parent / ".state/k8s-replay"
K = ["kubectl", "--kubeconfig", str(STATE / "kubeconfig"), "--context", "kind-" + NAME,
     "--namespace", "weekly-replay"]


def kube(*args, obj=None, timeout=10):
    # Allow readiness watches and foreground deletion their full server deadline.
    request_timeout = timeout - 1 if timeout > 10 else 4
    command = K + [f"--request-timeout={request_timeout}s"]
    proc = subprocess.run(command + list(args), input=json.dumps(obj) if obj else None,
                          capture_output=True, text=True, timeout=timeout)
    if proc.returncode:
        raise RuntimeError(proc.stderr.strip() or proc.stdout.strip())
    return proc.stdout


def pods():
    return json.loads(kube("get", "pods", "-l", "app=cpu", "-o", "json"))["items"]


def ready(pod):
    return (not pod["metadata"].get("deletionTimestamp") and
            any(c["type"] == "Ready" and c["status"] == "True"
                for c in pod["status"].get("conditions", [])))


def cpu_m(q):
    if q is None:
        return None
    return Decimal(q[:-1]) if q.endswith("m") else Decimal(q)*1000


def matches(actual, cpu, arm):
    return (cpu_m(actual.get("requests", {}).get("cpu")) == cpu and
            cpu_m(actual.get("limits", {}).get("cpu")) == (cpu if arm == "limit-equals-request" else None))


def resize(event, arm, start, deadline, log):
    cpu = event["cpu_m"]
    elapsed = lambda: time.monotonic() - start
    result = dict(**event, arm=arm, requested_s=None, effective_s=None, route="in-place",
                  delay_s=None, delay_fraction=None, failures=[], status="unresolved")

    def observe():
        for pod in pods():
            if not ready(pod):
                continue
            actual = pod["status"]["containerStatuses"][0].get("resources")
            if result["route"] == "rollout":
                if pod["metadata"]["annotations"].get("epoch") != epoch:
                    continue
                # Older kubelets omit enacted resources. A ready, fresh pod
                # starts with its template allocation on those versions.
                if actual is None:
                    actual = pod["spec"]["containers"][0]["resources"]
                    evidence = "ready replacement spec"
                else:
                    evidence = "container status"
            else:
                if pod["metadata"]["uid"] != uid:
                    continue
                evidence = "container status"
            if actual and matches(actual, cpu, arm):
                result["effective_evidence"] = evidence
                return True
        return False

    def wait_until(limit):
        while time.monotonic() < limit:
            if observe() and time.monotonic() <= deadline:
                result["effective_s"] = elapsed()
                result["delay_s"] = result["effective_s"] - result["requested_s"]
                result["delay_fraction"] = result["delay_s"] / event["block_s"]
                result["status"] = "effective"
                return True
            time.sleep(.4)
        return False

    epoch = str(time.monotonic_ns())
    try:
        active = [p for p in pods() if ready(p)]
        if len(active) != 1:
            raise RuntimeError("expected one ready service pod")
        uid = active[0]["metadata"]["uid"]
        patch = {"spec": {"containers": [{"name": "cpu", "resources": resources(cpu, arm)}]}}
        result["requested_s"] = elapsed()
        kube("patch", "pod", active[0]["metadata"]["name"], "--subresource=resize",
             "--type=strategic", "-p", json.dumps(patch))
        if not wait_until(min(deadline, time.monotonic()+12)):
            raise RuntimeError("no matching effective container status within observation window")
    except (RuntimeError, subprocess.TimeoutExpired) as exc:
        result["failures"].append(str(exc))
        if time.monotonic() < deadline:
            result["route"] = "rollout"
            result["rollout_requested_s"] = elapsed()
            if result["requested_s"] is None:
                result["requested_s"] = result["rollout_requested_s"]
            try:
                kube("apply", "-f", "-", obj=deployment(cpu, arm, epoch))
                if not wait_until(deadline):
                    result["failures"].append("replacement unconfirmed by block end")
            except (RuntimeError, subprocess.TimeoutExpired) as fallback:
                result["failures"].append(str(fallback))
    log.write(json.dumps(result) + "\n")
    log.flush()
    return result


async def control(schedule, arm, start, log):
    results = []
    for event in schedule["events"]:
        due = start + event["offset_s"]
        await asyncio.sleep(max(0, due-time.monotonic()))
        results.append(await asyncio.to_thread(resize, event, arm, start, due+event["block_s"], log))
    return results


async def trial(plan, method, arm, folder):
    schedule = plan["schedules"][method]
    kube("create", "-f", "-", obj=deployment(schedule["start_m"], arm))
    try:
        kube("rollout", "status", "deployment/cpu", "--timeout=90s", timeout=100)
        # Probe the same stable host port that the generator uses.
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            try:
                if await asyncio.wait_for(get("ready"), 2) == b"ok":
                    break
            except (OSError, asyncio.TimeoutError, ValueError, EOFError):
                pass
            await asyncio.sleep(.25)
        else:
            raise RuntimeError("service unavailable via NodePort")
        with ((folder/"arrivals.ndjson").open("w") as requests,
              (folder/"cpu.ndjson").open("w") as counters,
              (folder/"resizes.ndjson").open("w") as resizes):
            start = time.monotonic()+1
            (folder/"clock.json").write_text(json.dumps({"start_unix_s": time.time()+start-time.monotonic()}))
            _, _, events = await asyncio.gather(
                arrivals(start, WEEK, plan["rps"], requests), sample(start, WEEK, counters),
                control(schedule, arm, start, resizes))
        row = summarize(folder, WEEK, plan["rps"])
        return dict(**row, resizes=len(events), unresolved=sum(e["status"] != "effective" for e in events),
                    resizes_with_failures=sum(bool(e["failures"]) for e in events))
    finally:
        kube("delete", "deployment/cpu", "--cascade=foreground", "--timeout=90s", timeout=100)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    args = parser.parse_args()
    raw = args.plan.read_bytes()
    plan = json.loads(raw)
    if (plan["runs"] != list(map(list, order(plan["seed"], len(plan["runs"])//6)))
            or plan["week_s"] != WEEK or plan["compression"] != 240):
        parser.error("inconsistent frozen protocol")
    expected = (STATE/"namespace-uid").read_text().strip()
    if not expected or kube("get", "ns", "weekly-replay", "-o", "jsonpath={.metadata.uid}") != expected:
        parser.error("setup namespace identity mismatch")
    folder = STATE/"results"
    folder.mkdir()
    (folder/"plan.json").write_bytes(raw)
    (folder/"nodes.json").write_text(kube("get", "nodes", "-o", "json"))
    sources = {f.name: hashlib.sha256(f.read_bytes()).hexdigest()
               for f in [*HERE.glob("*.py"), HERE/"setup.sh"]}
    (folder/"sources.json").write_text(json.dumps(sources, indent=2))
    for obj in shared():
        kube("create", "-f", "-", obj=obj)
    kube("wait", "--for=condition=Ready", "pod/stress", "--timeout=90s", timeout=100)
    for index, (repeat, method, arm) in enumerate(plan["runs"], 1):
        trial_dir = folder/f"run-{index:02d}"
        trial_dir.mkdir()
        identity = dict(run=index, repeat=repeat, method=method, arm=arm)
        (trial_dir/"identity.json").write_text(json.dumps(identity))
        before = kube("get", "pod/stress", "-o", "json")
        metrics = asyncio.run(trial(plan, method, arm, trial_dir))
        after = kube("get", "pod/stress", "-o", "json")
        stress = [json.loads(state) for state in (before, after)]
        stable = (all(ready(p) for p in stress) and
                  len({p["status"]["containerStatuses"][0]["containerID"] for p in stress}) == 1)
        append_csv(folder/"results.csv", dict(**identity, stress_stable=stable, **metrics))


if __name__ == "__main__":
    main()
