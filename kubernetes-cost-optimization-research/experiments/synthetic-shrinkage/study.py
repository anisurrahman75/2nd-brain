"""One completed report on generated, fully observed hourly CPU."""
import hashlib
import importlib.util
import json
import math
import random
import statistics
import sys
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
REFERENCE = HERE.parent / "one-report-google2019"
# The reference uses bare sibling imports, including run.py and trace.py.
# Load run under an alias and suppress bytecode writes in its source directory.
sys.dont_write_bytecode = True
sys.path.insert(0, str(REFERENCE))
spec = importlib.util.spec_from_file_location("reference_replay", REFERENCE / "run.py")
replay = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = replay
spec.loader.exec_module(replay)
sys.path.pop(0)
from policies import Forecast, GRID, average, choose, score
from stats import paired_vector, cell_stats
from trace import Week, HOUR, time_at

if replay.PROFILE.name != "cpu":
    raise ValueError("Synthetic CPU study requires ONE_REPORT_RESOURCE=cpu")

METHODS = ("P", "E", "refresh", "matched", "Q-grid", "Q-cont")
SCENARIOS = ("homogeneous", "heterogeneous", "freshness", "nonstationary")


def series(seed, cohort, job, week, scenario, heterogeneity):
    """Use common random numbers across scenarios. Freshness has only fleet shocks."""
    shared = scenario == "freshness"
    source = 0 if shared else job
    rng = random.Random(f"{seed}/{cohort}/{source}/{week}")
    sign = 1 if job % 2 else -1
    strength = heterogeneity if scenario in ("heterogeneous", "nonstationary") else 0
    # Weekly increments persist within a workload until the stress-test reversal.
    trend = sign * strength * .055
    shift = trend * (week if scenario != "nonstationary" or week < 3 else 1)
    if shared:
        shift = -.065 * max(0, week - 1)
    level = .45 + shift + rng.uniform(-.008, .008)
    values = []
    for h in range(168):
        weekday = (2 + h // 24) % 7 < 5  # Wednesday origin, Pacific time
        wave = .035 * math.cos((h % 24 - 14) * math.tau / 24)
        burst = rng.random() < .12
        values.append(round(level + wave + .025 * weekday + rng.uniform(-.025, .025)
                            + burst * rng.uniform(.07, .27), 4))
    return values


def make_week(values, index):
    pieces = [(h, 0, x, 1.) for h, x in enumerate(values)]
    return Week(time_at(index), pieces, {(h, 0): x for h, x in enumerate(values)},
                168, 168, Counter(), [((h+1)*HOUR, x, 1.) for h, x in enumerate(values)])


def simulate(seed, jobs, scenario, strength):
    digest = hashlib.sha256()

    def week(cohort, job, index):
        values = series(seed, cohort, job, index, scenario, strength)
        digest.update(json.dumps([cohort, job, index, values]).encode())
        return make_week(values, index)

    def issue(history, index):
        return Forecast(history, time_at(index), "America/Los_Angeles")

    dev = []
    scales = []
    for i in range(jobs):
        hist = week("dev", i, 0)
        fc = issue(hist, 1)
        for p in GRID:
            fc.schedule(p)
        truth = week("dev", i, 1)
        dev.append({p: s.pair for p, s in replay.audit_grid(fc, .5, truth).items()})
        scales.append(math.log(hist.scale))
    prior = average(dev)
    pooled, _ = choose(prior)
    prior_spread = statistics.pstdev(scales), 0.
    ids = {i: (f"job-{i}", i) for i in range(jobs)}
    prev, histories, ends = {}, {}, {}
    cold_equal = 0
    for i in range(jobs):
        hist = week("eval", i, 1)
        fc = issue(hist, 2)
        policies = dict.fromkeys(METHODS, pooled)  # reference replay's k=0 branch
        schedules = {m: fc.schedule(policies[m]) for m in METHODS}
        grid = {p: fc.schedule(p) for p in GRID}
        truth = week("eval", i, 2)
        closed = {m: score(s, .5, truth, fc.scale) for m, s in schedules.items()}
        assert policies["E"] == policies["P"] and schedules["E"] == schedules["P"]
        assert closed["E"] == closed["P"]
        cold_equal += 1
        prev[i] = SimpleNamespace(vector={p: score(s, .5, truth, fc.scale).pair
                                          for p, s in grid.items()},
                                  feature=(math.log(hist.scale), math.log(168)), close_scores=closed)
        histories[i], ends[i] = truth, schedules["P"][-1]
    pool = average([r.vector for r in prev.values()])
    scores = []
    winners = []
    for i in range(jobs):
        selected, info = replay.decide(i, prev, prior, pooled, pool, ids, prior_spread,
                                      dict.fromkeys(("Q-grid", "Q-cont"), pooled[0]))
        assert info["matched"] and info["matched"][0][0] != i
        fc = issue(histories[i], 3)
        schedules = {m: fc.schedule(selected[m]) for m in METHODS}
        grid = {p: fc.schedule(p) for p in GRID}
        truth = week("eval", i, 3)
        scores.append({m: score(s, ends[i], truth, fc.scale) for m, s in schedules.items()})
        # Descriptive held-out feasible winner. Never supplied to a selector.
        best, _ = choose({p: score(s, ends[i], truth, fc.scale).pair for p, s in grid.items()})
        winners.append(best)
    contrasts = {}
    for m, b in [(m, "P") for m in METHODS if m != "P"] + [("E", "refresh"), ("E", "matched")]:
        contrasts[m+"/"+b] = list(map(float, cell_stats([paired_vector(r[m], r[b]) for r in scores])))
    return dict(seed=seed, input_sha256=digest.hexdigest(), pooled=pooled, cold_equal=cold_equal,
                hindsight_winners=[list(p) for p in winners],
                hindsight_disagreement=sum(p != pooled for p in winners)/jobs,
                frequency={m: sum(r[m].hits for r in scores)/(jobs*168) for m in METHODS},
                contrasts=contrasts)
