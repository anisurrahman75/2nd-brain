"""Paired complete-case memory replay and terminal-event association."""
from collections import Counter
from contextlib import ExitStack, closing
from copy import copy
import json
import os
import subprocess
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import protocol
from cell_bundle import publish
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


def oom_proxy(rows, work, cell, parity=None, episodes=None):
    if cell in set("defgh"):
        protocol.verify_freeze()
    selected = "" if parity is None else f" WHERE collection_id%2={int(parity)}"
    episodes = episodes or rows.parent.parent/"episodes/*.parquet"
    contained = f"""WITH episodes AS (SELECT * FROM read_parquet({quote(episodes)}) {selected}),
        contained AS (SELECT w.* FROM read_parquet({quote(rows)}) w JOIN episodes e
        ON (w.collection_id,w.instance_index,w.machine_id,w.episode_start)=
           (e.collection_id,e.instance_index,e.machine,e.episode_start)
        AND w.start_time>=e.episode_start AND (e.episode_end IS NULL OR w.end_time<=e.episode_end))"""
    # A later terminal only establishes event-free follow-up when measurements
    # cover the next five minutes. A recorded earlier competing event closes it.
    result = snapshot_query(f"""COPY ({contained}, ordered AS (
        SELECT *,lead(start_time) OVER (PARTITION BY collection_id,instance_index,machine_id,episode_start
            ORDER BY start_time) AS next_start FROM contained
    ), first_window AS (
        SELECT *,peak>=assigned_memory AS high, row_number() OVER (
            PARTITION BY collection_id,instance_index,machine_id,episode_start ORDER BY start_time) AS ordinal
        FROM ordered
        WHERE assigned_memory>0 AND isfinite(assigned_memory)
    ), classified AS (
        SELECT *,coalesce(terminal_known AND terminal_type BETWEEN 4 AND 8
            AND terminal_time>=end_time AND end_time<=episode_end AND
            (terminal_time<=end_time+300000000 OR next_start=end_time),false) AS eligible
        FROM first_window WHERE ordinal=1
    ) SELECT high,countif(eligible) eligible,countif(NOT eligible) excluded,
        countif(eligible AND terminal_type IN (5,7) AND terminal_time<=end_time+300000000) events
        FROM classified GROUP BY high) TO '/dev/stdout' (FORMAT json)""",work)
    report = {name:dict(eligible=0,excluded=0,events=0,fraction=None) for name in ("high","below")}
    for line in result.splitlines():
        group = json.loads(line)
        name = "high" if group.pop("high") else "below"
        report[name] = dict(group,fraction=group["events"]/group["eligible"] if group["eligible"] else None)
    reasons = snapshot_query(f"""COPY ({contained}, counts AS (
        SELECT e.collection_id,e.instance_index,e.machine,e.episode_start,count(w.start_time) windows,
            count(*) FILTER (WHERE w.assigned_memory>0 AND isfinite(w.assigned_memory)) AS valid_windows
        FROM episodes e LEFT JOIN contained w ON (w.collection_id,w.instance_index,w.machine_id,w.episode_start)=
            (e.collection_id,e.instance_index,e.machine,e.episode_start) GROUP BY e.collection_id,e.instance_index,e.machine,e.episode_start)
        SELECT count(*) FILTER (WHERE windows=0) no_contained_window,
            count(*) FILTER (WHERE windows>0 AND valid_windows=0) no_valid_assignment
        FROM counts) TO '/dev/stdout' (FORMAT json)""",work)
    report["no_index_reasons"] = json.loads(reasons)
    report["without_index_window"] = sum(report["no_index_reasons"].values())
    high, below = (report[name]["fraction"] for name in ("high","below"))
    report["fraction_difference"] = high-below if high is not None and below is not None else None
    return report


def cache_replay(snap, work, cell):
    if cell in set("defgh"):
        protocol.verify_freeze()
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
        spool = Spool(work/"cache.db",local_rows(snap,cell,work,cache_windows=True),"complete_peak")
        stack.enter_context(closing(spool.db))
        adjusted = copy(spool)
        adjusted.observation = "without_cache"
        streams = [bank.items_for(cell) for bank in (spool,adjusted)]
        for pair in zip(*streams,strict=True):
            if pair[0][0]!=pair[1][0]:
                raise ValueError("cache replay collection mismatch")
            ident = pair[0][0][1]
            ends = {arm:{} for arm in arms}
            entry = [initial(job,time_at(2)) for _,job in pair]
            for w in (2,3):
                inputs = []
                for arm,(_,job),start in zip(arms,pair,entry):
                    history, actual = week(job,w-1), week(job,w,matured=True)
                    coverage[arm].update(running_us=actual.running_us, observed_us=actual.observed_us,
                                         covered_job_weeks=int(actual.covered))
                    if start is None or not history.usable:
                        coverage[arm]["unknown_entry" if start is None else "unusable_history"] += 1
                        inputs.append(None)
                        continue
                    forecast = Forecast(history,time_at(w),ZONES[cell])
                    scores = {}
                    for policy in PROFILE.grid:
                        schedule = forecast.schedule(policy)
                        previous = ends[arm].get(policy,start)
                        ends[arm][policy] = schedule[-1]
                        if actual.covered and actual.peaks:
                            scores[policy] = score(schedule,previous,actual,forecast.scale)
                    if not scores:
                        coverage[arm]["outcome_attrition"] += 1
                    inputs.append(scores)
                if not all(inputs):
                    for arm,scores in zip(arms,inputs):
                        if scores:
                            unmatched[arm].add(ident)
                    continue
                matched += 1
                for arm,scores in zip(arms,inputs):
                    for policy,result in scores.items():
                        totals[arm][str(policy)].update(reservation=result.r,excess=result.v,
                            hits=result.hits,instance_hours=result.count,changes=result.changes)
    return dict(**counts,coverage=coverage,matched_job_weeks=matched,
                unmatched_jobs={arm:len(ids) for arm,ids in unmatched.items()},grid_totals=totals)


def analyze(cell, directory, out, seal):
    if cell in set("defgh"):
        protocol.verify_freeze()
    if PROFILE.name != "memory":
        raise ValueError("memory sensitivity inputs differ")
    SCRATCH.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=SCRATCH) as tmp:
        work = Path(tmp)
        staged = work/"bundle"
        publish(staged,cell,directory,expected=seal)
        snap = staged/"memory/snapshot"
        report = dict(cell=cell,bundle_sha256=seal,cache=cache_replay(snap,work,cell),
                      oom_proxy=oom_proxy(snap/"memory-windows/*.parquet",work,cell))
    with out.open("x") as f:
        json.dump(report,f,indent=2,allow_nan=False)
        f.write("\n")


if __name__=="__main__":
    cell,directory,out,seal = sys.argv[1:]
    analyze(cell,Path(directory),Path(out),seal)
