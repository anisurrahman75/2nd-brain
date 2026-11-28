"""Close the previous issue before selecting and archiving the next one."""
from dataclasses import asdict, dataclass
from decimal import Decimal, ROUND_CEILING
from fractions import Fraction
from math import isfinite

from .inputs import SPAN, inventory, observations
from .paper import GRID, choose, policies, trace_time


@dataclass(frozen=True)
class Settings:
    shortfall_target: float = .05
    prior_strength: int = 2
    change_penalty: float = .005
    min_mcpu: int = 1
    max_mcpu: int = 4000

    def __post_init__(self):
        if not (0 <= self.shortfall_target <= 1 and type(self.prior_strength) is int
                and self.prior_strength >= 0 and isfinite(self.change_penalty)
                and self.change_penalty >= 0 and type(self.min_mcpu) is int
                and type(self.max_mcpu) is int and 0 <= self.min_mcpu <= self.max_mcpu):
            raise ValueError("Invalid policy settings")


def schedules(week, issue, cfg):
    forecast = policies.Forecast(week, trace_time(issue), "UTC")
    def bound(cpu):
        mcpu = int((Decimal(str(cpu))*1000).to_integral_value(rounding=ROUND_CEILING))
        return min(cfg.max_mcpu, max(cfg.min_mcpu, mcpu)) / 1000
    return [[bound(x) for x in forecast.schedule(p)] for p in GRID]


def vector(report, penalty):
    return {p: (Fraction(s["hits"], s["count"]),
                s["r"] / (report["scale"] * s["time"]) + penalty * s["changes"])
            for p, s in zip(GRID, report["scores"], strict=True)}


def select(own, peers, cfg):
    # Each other workload has one vote, regardless of its number of closed weeks.
    donors = [policies.average([vector(r, cfg.change_penalty) for r in history])
              for history in peers if history]
    prior = policies.average(donors) if donors else None
    pooled, pool_fallback = choose(prior, cfg.shortfall_target) if donors else (GRID[0], True)
    estimate = prior
    if own:
        personal = policies.average([vector(r, cfg.change_penalty) for r in own])
        # shrink accepts one update; n0/k reproduces n0 prior plus k reports.
        estimate = (policies.shrink(prior, personal, Fraction(cfg.prior_strength, len(own)))
                    if donors else personal)
    chosen, fallback = (choose(estimate, cfg.shortfall_target, pooled)
                        if estimate else (pooled, True))
    return dict(policy=chosen, pooled_policy=pooled, fallback=fallback,
                pooled_fallback=pool_fallback, closed_weeks=len(own), prior_workloads=len(donors),
                estimated_shortfall_risk=float(estimate[chosen][0]) if donors or own else None)


def evaluate(state, issue, namespace, cfg, prom, kube):
    scope = [namespace, cfg.min_mcpu, cfg.max_mcpu]
    if state and state["scope"] != scope:
        raise ValueError("Use a separate state directory for this namespace or CPU bounds")
    if state.get("issue", 0) >= issue:
        if state["issue"] == issue:
            return state["report"]
        raise ValueError("Issue predates saved state")
    workloads = inventory(kube)
    weeks = observations(prom, issue, workloads)
    histories = state.setdefault("history", {})
    pending = state.get("pending", {})
    closes = {}
    for key, archive in pending.items():
        w = weeks.get(key)
        if (archive["issue"] + SPAN != issue or w is None or not w.covered or
                workloads[key].uid != archive["uid"]):
            closes[key] = "skipped (gap, missing owner, owner replaced, or insufficient coverage)"
            continue
        scores = [asdict(policies.score(s, archive["start"], w, archive["scale"]))
                  for s in archive["schedules"]]
        for s in scores:
            s["cost"] = s["r"] / (archive["scale"] * s["time"]) + archive["change_penalty"] * s["changes"]
        histories.setdefault(archive["uid"], []).append(dict(issue=archive["issue"],
            scale=archive["scale"], scores=scores))
        closes[key] = "scored"
    pending = {}
    report = dict(issue=issue, namespace=namespace, settings=asdict(cfg), closes=closes, workloads={})
    for key, live in sorted(workloads.items()):
        w = weeks[key]
        row = report["workloads"][key] = dict(uid=live.uid, current_cores=live.request,
            replicas=live.replicas, observed_pod_hours=w.exposure, owner_pod_hours=w.running)
        if live.request is None or not w.usable:
            row["abstention"] = ("unknown, unsupported or heterogeneous requests" if live.request is None
                                 else "ineligible usage history")
            continue
        grid = schedules(w, issue, cfg)
        pending[key] = dict(issue=issue, uid=live.uid, start=live.request, scale=w.scale,
                            change_penalty=cfg.change_penalty, schedules=grid)
        row.update(select(histories.get(live.uid, []),
                          [v for uid, v in histories.items() if uid != live.uid], cfg))
        p = row["policy"]
        sched = grid[GRID.index(p)]
        width = 24//p[1]
        row.update(distinct_schedules=len({tuple(s) for s in grid}),
                   blocks=[dict(start_hour=h, end_hour=h+width, request_mcpu=round(sched[h]*1000))
                           for h in range(0, 168, width)],
                   changes=sum(a != b for a, b in zip([live.request] + sched, sched)),
                   expected_reserved_cpu_hours_saved=live.replicas*(168*live.request-sum(sched)))
    state.update(scope=scope, issue=issue, pending=pending, report=report)
    return report
