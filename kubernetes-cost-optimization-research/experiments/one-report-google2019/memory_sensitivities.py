"""Paired complete-case memory replay and terminal-event association."""
from collections import Counter
from contextlib import ExitStack, closing
import json
import os
import subprocess
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from cell_bundle import verify
from local_rows import local_rows
from policies import Forecast, score
from protocol import SCRATCH
from resources import PROFILE
from spool import Spool
from sql.duckdb.run import execute, quote, ZONES
from trace import initial, time_at, week


def snapshot_query(sql,work):
    cli = os.getenv("DUCKDB",Path(__file__).resolve().parents[2]/".state/bin/duckdb")
    return subprocess.check_output([cli,"-batch","-bail","-noheader","-list",":memory:"],
        input=f"SET threads=6; SET memory_limit='12GB'; SET temp_directory={quote(work/'spill')};"+sql,
        text=True).strip()


def cache_counts(snapshot,work,parity):
    rows = snapshot/"memory-windows/*.parquet"
    selected = "" if parity is None else f" WHERE collection_id%2={int(parity)}"
    valid = "isfinite(peak) AND peak>=0 AND isfinite(page_cache_memory) AND page_cache_memory>=0"
    counts = json.loads(snapshot_query(f"""COPY (SELECT count(*) accepted_windows,
        count(*)-count(*) FILTER (WHERE {valid}) missing_or_invalid_windows,
        coalesce(sum(end_time-start_time) FILTER (WHERE {valid}),0) measured_us
        FROM read_parquet({quote(rows)}) {selected}) TO '/dev/stdout' (FORMAT json)""",work))
    counts["invalid_peak_windows"] = int(snapshot_query(f"""SELECT count(*) FILTER (WHERE disposition='invalid_cpu')
        FROM read_parquet({quote(snapshot/'usage/*.parquet')}) {selected}""",work))
    return counts


def oom_proxy(rows, work, cell, parity=None):
    selected = "" if parity is None else f" WHERE collection_id%2={int(parity)}"
    # A later terminal only establishes event-free follow-up when measurements
    # cover the next five minutes. A recorded earlier competing event closes it.
    result = snapshot_query(f"""COPY (WITH ordered AS (
        SELECT *,lead(start_time) OVER (PARTITION BY collection_id,instance_index,machine_id,episode_start
            ORDER BY start_time) AS next_start FROM read_parquet({quote(rows)}) {selected}
    ), first_window AS (
        SELECT *,peak>=assigned_memory AS high FROM ordered
        WHERE assigned_memory>0 AND isfinite(assigned_memory)
        QUALIFY row_number() OVER (PARTITION BY collection_id,instance_index,machine_id,episode_start
            ORDER BY start_time)=1
    ), classified AS (
        SELECT *,coalesce(terminal_known AND terminal_type BETWEEN 4 AND 8
            AND terminal_time>=end_time AND end_time<=episode_end AND
            (terminal_time<=end_time+300000000 OR next_start=end_time),false) AS eligible
        FROM first_window
    ) SELECT high,countif(eligible) eligible,countif(NOT eligible) excluded,
        countif(eligible AND terminal_type IN (5,7) AND terminal_time<=end_time+300000000) events
        FROM classified GROUP BY high) TO '/dev/stdout' (FORMAT json)""",work)
    report = {name:dict(eligible=0,excluded=0,events=0,fraction=None) for name in ("high","below")}
    for line in result.splitlines():
        group = json.loads(line)
        name = "high" if group.pop("high") else "below"
        report[name] = dict(group,fraction=group["events"]/group["eligible"] if group["eligible"] else None)
    report["without_index_window"] = int(snapshot_query(f"""SELECT count(*) FROM
        (SELECT collection_id,instance_index,machine_id,episode_start FROM read_parquet({quote(rows)}) {selected}
         GROUP BY ALL HAVING count(*) FILTER (WHERE assigned_memory>0 AND isfinite(assigned_memory))=0)""",work))
    high, below = (report[name]["fraction"] for name in ("high","below"))
    report["fraction_difference"] = high-below if high is not None and below is not None else None
    return report


def cache_replay(snap, work, cell):
    windows = snap/"memory-windows/*.parquet"
    valid = "isfinite(page_cache_memory) AND page_cache_memory>=0"
    counts = json.loads(execute(f"""COPY (SELECT count(*) accepted_windows,
        count(*)-count(*) FILTER (WHERE {valid}) missing_or_invalid_windows,
        coalesce(sum(end_time-start_time) FILTER (WHERE {valid}),0) measured_us
        FROM read_parquet({quote(windows)})) TO '/dev/stdout' (FORMAT json)""",":memory:",work,cell))
    counts["invalid_peak_windows"] = int(execute(f"""SELECT count(*) FROM
        read_parquet({quote(snap/'usage/*.parquet')}) WHERE disposition='invalid_cpu'""",":memory:",work,cell))
    arms = ("peak","without_cache")
    coverage = {arm:Counter() for arm in arms}
    totals = {arm:{str(policy):Counter() for policy in PROFILE.grid} for arm in arms}
    unmatched = {arm:set() for arm in arms}
    matched = 0
    with ExitStack() as stack:
        streams = []
        for arm in arms:
            folder = work/arm
            (folder/"usage").mkdir(parents=True)
            for name in ("snapshot.json","collection.parquet","instance"):
                (folder/name).symlink_to(snap/name)
            value = "w.peak" if arm=="peak" else "greatest(0,w.peak-w.page_cache_memory)"
            for shard in sorted((snap/"memory-windows").glob("*.parquet")):
                execute(f"""COPY (SELECT u.* REPLACE ({value} AS cpu) FROM
                    read_parquet({quote(snap/'usage'/shard.name)}) u JOIN read_parquet({quote(shard)}) w
                    USING(collection_id,instance_index,machine_id,start_time,end_time)
                    WHERE u.disposition='accepted' AND isfinite(w.page_cache_memory) AND w.page_cache_memory>=0) TO {quote(folder/'usage'/shard.name)}
                    (FORMAT parquet)""",":memory:",work,cell)
            spool = Spool(folder/"rows.db",local_rows(folder,cell,folder))
            stack.enter_context(closing(spool.db))
            streams.append(spool.items_for(cell))
        for pair in zip(*streams,strict=True):
            if pair[0][0]!=pair[1][0]:
                raise ValueError("cache replay collection mismatch")
            ident = pair[0][0][1]
            for w in (2,3):
                inputs = []
                for arm,(_,job) in zip(arms,pair):
                    history, actual = week(job,w-1), week(job,w,matured=True)
                    start = initial(job,time_at(w))
                    coverage[arm].update(running_us=actual.running_us, observed_us=actual.observed_us,
                                         covered_job_weeks=int(actual.covered))
                    inputs.append((history,actual,start))
                eligible = [h.usable and a.covered and start is not None for h,a,start in inputs]
                if not all(eligible):
                    for arm,ok in zip(arms,eligible):
                        if ok:
                            unmatched[arm].add(ident)
                    continue
                matched += 1
                for arm,(history,actual,start) in zip(arms,inputs):
                    forecast = Forecast(history,time_at(w),ZONES[cell])
                    for policy in PROFILE.grid:
                        result = score(forecast.schedule(policy),start,actual,forecast.scale)
                        totals[arm][str(policy)].update(reservation=result.r,excess=result.v,
                            hits=result.hits,instance_hours=result.count,changes=result.changes)
    return dict(**counts,coverage=coverage,matched_job_weeks=matched,
                unmatched_jobs={arm:len(ids) for arm,ids in unmatched.items()},grid_totals=totals)


def analyze(cell, directory, out, seal):
    if PROFILE.name != "memory" or verify(directory,cell)!=seal:
        raise ValueError("memory sensitivity inputs differ")
    snap = directory/"memory/snapshot"
    SCRATCH.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=SCRATCH) as tmp:
        work = Path(tmp)
        report = dict(cell=cell,bundle_sha256=seal,cache=cache_replay(snap,work,cell),
                      oom_proxy=oom_proxy(snap/"memory-windows/*.parquet",work,cell))
    with out.open("x") as f:
        json.dump(report,f,indent=2,allow_nan=False)
        f.write("\n")


if __name__=="__main__":
    cell,directory,out,seal = sys.argv[1:]
    analyze(cell,Path(directory),Path(out),seal)
