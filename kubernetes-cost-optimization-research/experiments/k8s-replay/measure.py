"""Independent open-loop arrivals and service cgroup observations."""
import asyncio
import csv
import json
import math
import time

from render import PORT


class HTTPError(ValueError):
    """Non-success HTTP status received from the service."""


async def get(path):
    reader, writer = await asyncio.open_connection("127.0.0.1", PORT)
    try:
        writer.write(f"GET /{path} HTTP/1.0\r\nHost: localhost\r\n\r\n".encode())
        await writer.drain()
        headers = await reader.readuntil(b"\r\n\r\n")
        if headers.split()[1] != b"200":
            raise HTTPError(headers.split()[1].decode())
        return await reader.read()
    finally:
        writer.close()
        await writer.wait_closed()


async def arrivals(start, seconds, rps, stream):
    pending = set()

    async def request(i, due):
        sent = time.monotonic()
        error = ""
        try:
            if await asyncio.wait_for(get("work"), 5) != b"ok":
                raise ValueError("incomplete response")
        except HTTPError as exc:
            error = f"HTTP {exc}"
        except (OSError, asyncio.TimeoutError, ValueError, EOFError) as exc:
            error = type(exc).__name__
        end = time.monotonic()
        stream.write(json.dumps(dict(id=i, due_s=i/rps, send_lag_ms=(sent-due)*1000,
                                     latency_ms=(end-due)*1000, error=error)) + "\n")

    for i in range(seconds * rps):
        due = start + i / rps
        await asyncio.sleep(max(0, due - time.monotonic()))
        task = asyncio.create_task(request(i, due))
        pending.add(task)
        task.add_done_callback(pending.discard)
    await asyncio.gather(*pending)


async def sample(start, seconds, stream):
    for offset in range(seconds + 1):
        await asyncio.sleep(max(0, start + offset - time.monotonic()))
        row = dict(offset=offset)
        try:
            identity, stat = json.loads(await asyncio.wait_for(get("stat"), 0.8))
            values = dict(line.split() for line in stat.splitlines())
            row.update(instance=identity, throttled_usec=int(values["throttled_usec"]))
        except (OSError, asyncio.TimeoutError, ValueError, KeyError, EOFError) as exc:
            row["error"] = type(exc).__name__
        row["observed_s"] = time.monotonic() - start
        stream.write(json.dumps(row) + "\n")


def records(path):
    with path.open() as stream:
        for line in stream:
            yield json.loads(line)


def summarize(folder, seconds, rps):
    latency, lags, ids = [], [], set()
    for event in records(folder / "arrivals.ndjson"):
        i = event["id"]
        if i in ids or i not in range(seconds * rps):
            raise ValueError("invalid arrival id")
        ids.add(i)
        lags.append(event["send_lag_ms"])
        if not event["error"]:
            latency.append(event["latency_ms"])
    if len(ids) != seconds * rps:
        raise ValueError("incomplete arrival log")
    latency.sort()
    covered = delta = 0
    previous = {}
    for i, sample_row in enumerate(records(folder / "cpu.ndjson")):
        if sample_row["offset"] != i or i > seconds:
            raise ValueError("invalid counter sample sequence")
        if ("instance" in sample_row and sample_row["instance"] == previous.get("instance")
                and sample_row["throttled_usec"] >= previous["throttled_usec"]):
            covered += 1
            delta += sample_row["throttled_usec"] - previous["throttled_usec"]
        previous = sample_row
    return dict(offered=len(ids), successes=len(latency), errors=len(ids)-len(latency),
                throughput_rps=len(latency)/seconds,
                p99_ms=latency[math.ceil(.99*len(latency))-1] if latency else None,
                max_send_lag_ms=max(lags), throttle_intervals=covered,
                throttle_coverage=covered/seconds, observed_throttled_usec=delta if covered else None)


def append_csv(path, row):
    new = not path.exists()
    with path.open("a", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=row)
        if new:
            writer.writeheader()
        writer.writerow(row)
