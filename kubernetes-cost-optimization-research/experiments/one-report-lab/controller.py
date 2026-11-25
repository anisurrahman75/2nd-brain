"""Observe a single container's in-place CPU changes against a monotonic clock."""
import json
import subprocess
import time
from decimal import Decimal
from pathlib import Path

STATE = Path(__file__).resolve().parent / "../../.state/one-report-lab"
ARMS = ("request-only", "limit-equals-request")


def kube(*args, stdin=None):
    cmd = ["kubectl", "--kubeconfig", str(STATE / "kubeconfig"),
           "--context", "kind-one-report-lab", "-n", "one-report-lab",
           "--request-timeout=10s", *args]
    return subprocess.check_output(cmd, input=stdin, text=True, stderr=subprocess.PIPE)


def cpu_m(value):
    for suffix, scale in (("n", "0.000001"), ("u", "0.001"), ("m", "1")):
        if value.endswith(suffix):
            return Decimal(value[:-1]) * Decimal(scale)
    return Decimal(value) * 1000


def resources(cpu, arm):
    values = {"requests": {"cpu": f"{cpu}m", "memory": "96Mi"},
              "limits": {"memory": "96Mi"}}
    if arm == ARMS[1]:
        values["limits"]["cpu"] = f"{cpu}m"
    return values


def running(pod):
    status, = pod["status"]["containerStatuses"]
    if "running" not in status["state"] or status["restartCount"]:
        raise RuntimeError("target stopped or restarted")
    return status["resources"]


def matches(actual, cpu, arm):
    limit = actual.get("limits", {}).get("cpu")
    return (cpu_m(actual["requests"]["cpu"]) == cpu and
            (limit is None if arm == ARMS[0] else limit is not None and cpu_m(limit) == cpu))


def control(schedule, initial, arm, seconds, epoch, emit, api=kube,
            clock=time.monotonic, sleep=time.sleep):
    changes = [(h, cpu) for h, cpu in enumerate(schedule)
               if cpu != (schedule[h-1] if h else initial)]
    for index, (hour, cpu) in enumerate(changes):
        due = hour * seconds
        next_hour = changes[index+1][0] if index+1 < len(changes) else len(schedule)
        deadline = epoch + next_hour * seconds
        sleep(max(0, epoch + due - clock()))
        row = dict(hour=hour, cpu_m=cpu, due_s=due, block_end_s=next_hour * seconds, requested_s=None,
                   effective_s=None, conditions=[], outcome="missed")
        if clock() < deadline:
            patch = {"spec": {"containers": [{"name": "target", "resources": resources(cpu, arm)}]}}
            row["requested_s"] = clock() - epoch
            try:
                reply = json.loads(api("patch", "pod", "target", "--subresource=resize",
                                       "--type=strategic", "-p", json.dumps(patch), "-o", "json"))
            except subprocess.CalledProcessError as exc:
                row.update(outcome="patch-error", error=exc.stderr.strip())
            else:
                gen = row["generation"] = reply["metadata"]["generation"]
                row["outcome"] = "unobserved-by-boundary"
                previous = None
                while clock() < deadline:
                    try:
                        pod = json.loads(api("get", "pod", "target", "-o", "json"))
                    except subprocess.CalledProcessError as exc:
                        row.setdefault("read_errors", []).append(
                            dict(at_s=clock()-epoch, error=exc.stderr.strip()))
                        sleep(max(0, min(1, deadline-clock())))
                        continue
                    seen = clock()
                    active = [c for c in pod["status"].get("conditions", [])
                              if c["type"] in ("PodResizePending", "PodResizeInProgress")
                              and c["status"] == "True" and c.get("observedGeneration") == gen]
                    if active and active != previous:
                        row["conditions"].append(dict(at_s=seen-epoch, values=active))
                    previous = active
                    actual = running(pod)
                    if (seen <= deadline and pod["status"].get("observedGeneration", 0) >= gen
                            and matches(actual, cpu, arm)):
                        row.update(outcome="effective", effective_s=seen-epoch)
                        break
                    sleep(max(0, min(1, deadline-clock())))
        emit(row)
