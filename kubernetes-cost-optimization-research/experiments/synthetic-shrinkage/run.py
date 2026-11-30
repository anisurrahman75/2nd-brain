"""Run paired synthetic fleets and bootstrap independent seed-level estimates."""
import argparse
import hashlib
import json
import platform
import random
from statistics import mean
import study
from stats import interval
from trace import quantile

CONFIG = {"small": (8, 6, 2000), "large": (48, 24, 10000)}
METRICS = ("capacity_reduction", "frequency_difference", "volume_margin_per_hour", "extra_changes")


def summarize(rows, indices):
    draws = [sum(rows[i] for i in sample)/len(rows) for sample in indices]
    return dict(mean=mean(rows), ci95=interval(draws), upper95=quantile(draws, .95))


def main():
    from resources import active
    if active().name != 'cpu':
        raise ValueError('shrinkage study requires CPU')
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config", choices=CONFIG, default="small")
    p.add_argument("--heterogeneity", type=float, default=1.)
    p.add_argument("--first-seed", type=int, default=20261124)
    a = p.parse_args()
    if not 0 <= a.heterogeneity <= 1:
        p.error("heterogeneity must be in [0, 1]")
    seeds, jobs, draws = CONFIG[a.config]
    rng = random.Random(20261124)
    indices = [rng.choices(range(seeds), k=seeds) for _ in range(draws)]
    results, raw = {}, {}
    for scenario in (*study.SCENARIOS, "heterogeneous_midpoint"):
        midpoint = scenario == "heterogeneous_midpoint"
        generator = "heterogeneous" if midpoint else scenario
        strength = a.heterogeneity / 2 if midpoint else a.heterogeneity
        rows = [study.simulate(a.first_seed+i, jobs, generator, strength) for i in range(seeds)]
        raw[scenario] = rows
        results[scenario] = dict(
            contrasts={key: {metric: summarize([r["contrasts"][key][j] for r in rows], indices)
                             for j, metric in enumerate(METRICS)} for key in rows[0]["contrasts"]},
            frequency={m: summarize([r["frequency"][m] for r in rows], indices) for m in study.METHODS},
            hindsight_disagreement=mean(r["hindsight_disagreement"] for r in rows))
    delta = summarize([a["contrasts"]["E/P"][0]-b["contrasts"]["E/P"][0]
                       for a,b in zip(raw["heterogeneous"], raw["homogeneous"])], indices)
    out = study.HERE / "results"
    out.mkdir(exist_ok=True)
    sources = [study.HERE / n for n in ("study.py", "run.py")]
    sources.extend(study.REFERENCE / n for n in ("policies.py", "run.py", "stats.py", "trace.py", "resources.py"))
    payload = dict(resource=active().name,label="SYNTHETIC", config=vars(a), jobs_per_cohort=jobs, seeds=seeds,
                   bootstrap_draws=draws, bootstrap_seed=20261124, python=platform.python_version(),
                   source_sha256={str(f.relative_to(study.HERE.parent)): hashlib.sha256(f.read_bytes()).hexdigest()
                                  for f in sources}, heterogeneity_gain_difference=delta,
                   summary=results, per_seed=raw)
    name = f"{a.config}-h{a.heterogeneity:g}-s{a.first_seed}.json"
    (out/name).write_text(json.dumps(payload, sort_keys=True, indent=2)+"\n")
    print(out/name)


if __name__ == "__main__":
    main()
