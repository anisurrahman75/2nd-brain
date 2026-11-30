"""Project the four paired E/P ratio estimators to the fixed confirmation cells."""
import csv
import json
from decimal import Decimal
from math import ceil, hypot, sqrt
from statistics import NormalDist, mean, stdev

from fractions import Fraction
from resources import PROFILE
from trace import HOUR, time_at

ENDPOINTS = ("Capacity reduction", "Excess shortfall frequency",
             "Volume (E − 1.10 P) / observed time", "Additional changes")


def dispersion(ledger):
    pairs = []
    with ledger.open() as stream:
        for line in stream:
            row = json.loads(line)
            if row.get("resource",PROFILE.name)!=PROFILE.name or row.get("unit",PROFILE.unit)!=PROFILE.unit:
                raise ValueError("pilot ledger resource differs")
            if row["cell"] != "a":
                raise ValueError("dispersion requires the isolated pilot")
            if row["issue"] != time_at(3) or row["disposition"] != "closed":
                continue
            e, p = (row["issued_scores"][method] for method in ("E", "P"))
            def volume(s):
                if s.get("volume_cpu_us") is not None:
                    return Fraction(s["volume_cpu_us"])/HOUR
                return Fraction(str(s["v"]))
            observed = (Fraction(p["observed_us"],HOUR) if p.get("observed_us") is not None
                        else Fraction(str(p["time"])))
            excess = (10*volume(e)-11*volume(p))/10
            def reserved(s):
                return Fraction(s["reservation_us"])/HOUR if s.get("reservation_us") is not None else Fraction(str(s["r"]))
            values = ((reserved(p) - reserved(e), reserved(p)), (e["hits"] - p["hits"], p["count"]),
                      (excess, observed), (e["changes"] - p["changes"], 1))
            pairs.append((-row["audit"]["prior_exposure"], row["id"], values))
    if not pairs:
        raise ValueError("no paired pilot closures at day 28")
    pairs.sort()
    trimmed = pairs[ceil(.1*len(pairs)):]
    return dict(resource=PROFILE.name,unit=PROFILE.unit,collections=len(pairs), endpoints=ratio_dispersion(pairs),
                trimmed_collections=len(trimmed), trimmed_endpoints=ratio_dispersion(trimmed))


def ratio_dispersion(pairs):
    estimates = {}
    for index, name in enumerate(ENDPOINTS):
        terms = [values[index] for _, _, values in pairs]
        denom = mean(y for _, y in terms) if terms else 0
        point = mean(x for x, _ in terms)/denom if denom else None
        # Paired ratio influence, in endpoint units per sampled collection.
        sd = stdev((a-point*b)/denom for a,b in terms) if denom and len(terms)>1 else None
        estimates[name] = dict(point=float(point) if point is not None else None, sd=sd)
    return estimates


def projection(pilot, funnels, resource=''):
    sizes = {}
    for cell in "defgh":
        with (funnels/cell/resource/"funnel.csv").open() as f:
            counts = [Decimal(row["count"]) for row in csv.DictReader(f)
                      if row["stage"] == "proxy_eligible_days7_28" and row["cell"] == cell]
        if len(counts)!=1 or counts[0]<=0 or counts[0]!=int(counts[0]):
            raise ValueError(f"missing or invalid day-28 proxy count for {cell}")
        sizes[cell] = int(counts[0])
    scale = sqrt(sum(1/n for n in sizes.values())) / len(sizes)
    kept = [n-ceil(.1*n) for n in sizes.values()]
    trimmed_scale = sqrt(sum(1/n for n in kept))/len(kept) if all(kept) else None
    z = NormalDist().inv_cdf
    table = ["# Projected day-28 precision for E versus P", "",
             f"Pilot paired collections: {pilot['collections']}. Planned proxy counts: " +
             ", ".join(f"{c}={n}" for c,n in sizes.items()) + ".", "",
             "| Endpoint | Quantity | All pairs | Largest decile removed | Shared shock scenario | Registered margin |",
             "|---|---|---:|---:|---:|---:|"]
    for index, name in enumerate(ENDPOINTS):
        sd = pilot["endpoints"][name]["sd"]
        capacity = index == 0
        factor = z(.975)+z(.8) if capacity else z(.95)
        unit = (" pp", " pp", f" {PROFILE.unit}", " changes/week")[index]
        def width(influence_sd, multiplier):
            if influence_sd is None or multiplier is None:
                return "unavailable"
            return f"{factor*multiplier*influence_sd*(100 if index<2 else 1):.5g}{unit}"
        trimmed_sd = pilot["trimmed_endpoints"][name]["sd"]
        trimmed = width(trimmed_sd, trimmed_scale)
        margin = (f"{100*PROFILE.min_reduction:g} pp", f"{100*PROFILE.harm_limits[0]:g} pp", f"0 {PROFILE.unit}", "1 change/week")[index]
        quantity = "80% power MDE" if capacity else "One-sided 95% half-width"
        table.append(f"| {name} | {quantity} | {width(sd, scale)} | {trimmed} | {width(sd, hypot(scale,.1))} | {margin} |")
    table += ["", "Normal approximation using pilot paired ratio influence SDs and equal cell weights. "
              "Capacity uses a two-sided 5% test against zero. The registered point threshold applies separately. "
              "The projection assumes independent collections, pilot-like dispersion and all proxy jobs surviving. "
              "The trimmed projection drops the top 10% by prior exposure. The illustrative shock adds an independent "
              "common-week shift with SD equal to 10% of the full pilot influence SD across all cells. "
              "Attrition can widen the intervals. Shared week shocks and between-cell variation cannot be estimated "
              "from cell a. Zero empirical spread indicates no observed pilot variation."]
    return "\n".join(table)+"\n"
