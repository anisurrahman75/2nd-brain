"""Read namespace-scoped snapshots. Each range sample closes a five-minute bin."""
import json
import math
import ssl
from collections import Counter, defaultdict
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .paper import Week, trace_time

SPAN = 7 * 86400
STEP = 300


def get_json(url, **kwargs):
    with urlopen(Request(url, headers=kwargs.get("headers", {})),
                 context=kwargs.get("context"), timeout=120) as response:
        return json.load(response)


class Prometheus:
    def __init__(self, url, namespace, fetch=get_json):
        self.url = url.rstrip("/") + "/api/v1/query_range"
        ns = 'namespace=' + json.dumps(namespace)
        self.fetch = fetch
        owner = 'kube_pod_owner{' + ns + ',owner_is_controller="true",owner_kind='
        sts = owner + '"StatefulSet"}'
        rs = 'label_replace(' + owner + '"ReplicaSet"}, "replicaset", "$1", "owner_name", "(.+)")'
        deploy = 'max by(namespace,replicaset,owner_name) (kube_replicaset_owner{' + ns + ',owner_kind="Deployment",owner_is_controller="true"})'
        self.queries = {
            "owner": 'max by(pod,uid,kind,workload) (' +
                     'label_replace(label_replace(' + sts + ',"workload","$1","owner_name","(.+)"),"kind","StatefulSet","owner_kind",".+") or ' +
                     'label_replace(' + rs + ' * on(namespace,replicaset) group_left(workload) label_replace(' + deploy +
                     ',"workload","$1","owner_name","(.+)"),"kind","Deployment","owner_kind",".+"))',
            "requests": 'max by(pod,container) (kube_pod_container_resource_requests{' + ns + ',resource="cpu",unit="core"})',
            "usage": 'sum by(pod,container) (max by(pod,container,cpu) (rate(container_cpu_usage_seconds_total{' + ns + ',container!="",container!="POD"}[5m])))',
        }

    def samples(self, key, issue):
        params = urlencode(dict(query=self.queries[key], start=issue-SPAN+STEP, end=issue, step=STEP))
        result = self.fetch(self.url + "?" + params)
        if result["status"] != "success" or result.get("warnings") or result["data"]["resultType"] != "matrix":
            raise ValueError(f"Incomplete Prometheus response for {key}")
        for series in result["data"]["result"]:
            for timestamp, raw in series["values"]:
                offset = timestamp - (issue - SPAN)
                if not 0 < offset <= SPAN or offset % STEP:
                    raise ValueError("Unexpected Prometheus sample time")
                value = float(raw)
                if math.isfinite(value) and value >= 0:
                    yield int(offset), series["metric"], value


class Kubernetes:
    def __init__(self, namespace):
        self.namespace = namespace

    def items(self, resource):
        sa = Path("/var/run/secrets/kubernetes.io/serviceaccount")
        prefix = "apis/apps/v1" if resource == "replicasets" else "api/v1"
        base = f'https://kubernetes.default.svc/{prefix}/namespaces/{self.namespace}/{resource}'
        context = ssl.create_default_context(cafile=str(sa / "ca.crt"))
        headers = {"Authorization": "Bearer " + (sa / "token").read_text().strip()}
        token = ""
        while True:
            page = get_json(base + "?" + urlencode({"limit": 500, "continue": token}),
                            context=context, headers=headers)
            yield from page["items"]
            token = page["metadata"].get("continue", "")
            if not token:
                break


def controller(obj):
    return next((r for r in obj["metadata"].get("ownerReferences", []) if r.get("controller")), {})


def cores(quantity):
    s = str(quantity)
    factor = {"m": ".001", "u": ".000001", "n": ".000000001"}
    return Decimal(s[:-1]) * Decimal(factor[s[-1]]) if s[-1] in factor else Decimal(s)


@dataclass
class Workload:
    uid: str
    containers: frozenset
    request: float | None
    replicas: int = 1


def inventory(client):
    parents = {r["metadata"]["uid"]: controller(r) for r in client.items("replicasets")}
    result = {}
    for pod in client.items("pods"):
        if pod["status"]["phase"] != "Running" or pod["metadata"].get("deletionTimestamp"):
            continue
        ref = controller(pod)
        if ref.get("kind") == "ReplicaSet":
            ref = parents.get(ref["uid"], {})
        if ref.get("kind") not in ("Deployment", "StatefulSet"):
            continue
        key = ref["kind"] + "/" + ref["name"]
        spec = pod["spec"]
        containers = spec["containers"]
        names = frozenset(c["name"] for c in containers)
        amounts = [c.get("resources", {}).get("requests", {}).get("cpu") for c in containers]
        request = None
        if all(v is not None for v in amounts) and not (spec.get("initContainers") or
                spec.get("resources") or spec.get("overhead")):
            request = float(sum(cores(v) for v in amounts))
        if key in result:
            w = result[key]
            w.replicas += 1
            if (w.uid, w.containers, w.request) != (ref["uid"], names, request):
                w.request = None
        else:
            result[key] = Workload(ref["uid"], names, request)
    return result


def observations(prom, issue, workloads):
    owners = defaultdict(set)
    for offset, m, v in prom.samples("owner", issue):
        if v == 1:
            owners[offset, m["pod"]].add((m["kind"] + "/" + m["workload"], m.get("uid") or m["pod"]))
    readings = {}
    for key in ("requests", "usage"):
        bins = defaultdict(dict)
        for offset, m, v in prom.samples(key, issue):
            bins[offset, m["pod"]][m["container"]] = v
        readings[key] = bins
    weeks = {k: Week(trace_time(issue-SPAN), [], {}, 0, 0, Counter()) for k in workloads}
    for slot, candidates in sorted(owners.items()):
        offset, pod = slot
        for key, uid in candidates:
            if key not in weeks:
                continue
            w = weeks[key]
            w.running += STEP/3600
            names = workloads[key].containers
            req = readings["requests"].get(slot, {})
            cpu = readings["usage"].get(slot, {})
            if len(candidates) != 1 or names != req.keys() or names != cpu.keys():
                continue
            x = float(sum(Decimal(str(v)) for v in cpu.values()))
            h = (offset-1)//3600
            w.peaks[h, uid] = max(w.peaks.get((h, uid), 0), x)
            w.pieces.append((h, uid, x, STEP/3600))
            w.samples.append((offset*1_000_000, x, 1))
            w.exposure += STEP/3600
    return weeks
