"""Deterministic open-loop arrivals on the host. Late sends retain their deadlines."""
import asyncio
import csv
import time


def rates(path):
    with path.open() as f:
        rows = list(csv.DictReader(f))
    if [int(r["hour"]) for r in rows] != list(range(24)):
        raise ValueError("expected hours 0..23")
    result = [int(r["rps"]) for r in rows]
    if min(result) < 0 or not any(result):
        raise ValueError("expected nonnegative integer rates and some arrivals")
    return result


def arrivals(shape, seconds, hours):
    for hour in range(hours):
        rate = shape[hour % 24]
        for i in range(seconds * rate):
            yield hour * seconds + i / rate


async def request(epoch, due, writer):
    sent = time.monotonic() - epoch
    stream = None
    outcome = "transport-error"
    try:
        async with asyncio.timeout(3):
            reader, stream = await asyncio.open_connection("127.0.0.1", 18080)
            stream.write(b"GET /work HTTP/1.0\r\nHost: target\r\n\r\n")
            await stream.drain()
            headers = await reader.readuntil(b"\r\n\r\n")
            outcome = headers.split(b" ", 2)[1].decode("ascii")
    except TimeoutError:
        outcome = "timeout"
    except (OSError, asyncio.IncompleteReadError):
        pass
    finally:
        if stream:
            stream.close()
    writer.writerow((due, sent, time.monotonic()-epoch, outcome))


async def replay(path, shape, seconds, hours, epoch):
    with path.open("x", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(("due_s", "sent_s", "end_s", "outcome"))
        async with asyncio.TaskGroup() as tasks:
            for due in arrivals(shape, seconds, hours):
                await asyncio.sleep(max(0, epoch+due-time.monotonic()))
                tasks.create_task(request(epoch, due, writer))
            await asyncio.sleep(max(0, epoch+seconds*hours-time.monotonic()))
