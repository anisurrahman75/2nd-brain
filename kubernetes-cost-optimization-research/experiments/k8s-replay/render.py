"""Render JSON (also valid YAML) without contacting a cluster."""
import argparse
import json
from pathlib import Path

NAME = "weekly-cpu-replay"
IMAGE = "python:3.12.8-slim"
NODE = "kindest/node:v1.34.0"
PORT = 32189


def cluster():
    return dict(kind="Cluster", apiVersion="kind.x-k8s.io/v1alpha4", nodes=[
        dict(role="control-plane", image=NODE),
        dict(role="worker", image=NODE, extraPortMappings=[
            dict(containerPort=PORT, hostPort=PORT, listenAddress="127.0.0.1")])])


def resources(cpu, arm):
    value = {"cpu": f"{cpu}m"}
    result = {"requests": value}
    if arm == "limit-equals-request":
        result["limits"] = value.copy()
    return result


def deployment(cpu, arm, generation="initial"):
    labels = dict(app="cpu")
    container = dict(name="cpu", image=IMAGE, imagePullPolicy="Never",
                     command=["python", "/src/service.py"], resources=resources(cpu, arm),
                     volumeMounts=[dict(name="src", mountPath="/src", readOnly=True)],
                     readinessProbe=dict(httpGet=dict(path="/ready", port=8080), periodSeconds=1))
    spec = dict(nodeSelector={"kubernetes.io/hostname": NAME + "-worker"},
                terminationGracePeriodSeconds=1, containers=[container],
                volumes=[dict(name="src", configMap=dict(name="source"))])
    return dict(apiVersion="apps/v1", kind="Deployment", metadata=dict(name="cpu"),
                spec=dict(replicas=1, strategy=dict(type="Recreate"), selector=dict(matchLabels=labels),
                          template=dict(metadata=dict(labels=labels, annotations=dict(epoch=generation)), spec=spec)))


def shared():
    return [
        dict(apiVersion="v1", kind="ConfigMap", metadata=dict(name="source"),
             data={"service.py": Path(__file__).with_name("service.py").read_text()}),
        dict(apiVersion="v1", kind="Service", metadata=dict(name="cpu"),
             spec=dict(selector=dict(app="cpu"), type="NodePort",
                       ports=[dict(port=8080, targetPort=8080, nodePort=PORT)])),
        dict(apiVersion="v1", kind="Pod", metadata=dict(name="stress"),
             spec=dict(nodeSelector={"kubernetes.io/hostname": NAME + "-worker"},
                       containers=[dict(name="stress", image=IMAGE, imagePullPolicy="Never",
                                        command=["python", "-c", "while True: pass"],
                                        resources=dict(requests=dict(cpu="500m")))]))]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("object", choices=["cluster", "request-only", "limit-equals-request"])
    arg = parser.parse_args().object
    print(json.dumps(cluster() if arg == "cluster" else dict(
        apiVersion="v1", kind="List", items=shared() + [deployment(250, arg)]), indent=2))
