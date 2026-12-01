"""Development objective on the registered peak replay's matured population."""
from bisect import bisect_right
from collections import defaultdict
from fractions import Fraction
from math import isfinite
from types import SimpleNamespace

from policies import score
from stats import compare, reservation
from trace import HOUR, frequency_hours, week


def original_request(job, truth):
    """Integrate event-time requests across observed pieces, including mid-window updates."""
    paths = {}
    for replica,events in job.events.items():
        groups = defaultdict(list)
        for timestamp,*fields in events:
            groups[timestamp].append(fields)
        times = sorted(groups)
        levels = [None]
        for t in times:
            kind,_,flag,request = groups[t][0]
            if len(groups[t])!=1 or flag or kind is None:
                level = None
            elif request is None:
                level = levels[-1]
            else:
                level = Fraction(str(request)) if isfinite(request) and request>=0 else None
            levels.append(level)
        paths[replica] = times,levels
    total = unknown = 0
    for (hour,replica,_,duration),(_,start,_) in zip(truth.pieces,truth.measurements,strict=True):
        start = max(start,truth.start + hour*HOUR)
        end = start + round(duration*HOUR)
        times,levels = paths[replica]
        i = bisect_right(times,start)
        while start<end:
            stop = min(end,times[i]) if i<len(times) else end
            if levels[i] is None:
                unknown += stop-start
            else:
                total += levels[i]*(stop-start)
            i += 1
            start = stop
    return total/HOUR,unknown


class FixedPopulation:
    def __init__(self,profile,bank,shorter,full_hours):
        self.profile = profile
        self.bank = bank
        self.shorter = shorter
        self.full_hours = full_hours
        self.reference = {}
        self.pooled = None

    def register(self,profile,cell,ident,job,rec):
        original,unknown = original_request(job,rec.actual)
        self.reference[cell,ident] = rec.result["P"],original,unknown

    def evaluate(self,cell,ident,rec,observation):
        if (cell,ident) not in self.reference:
            return
        truth = rec.actual
        if observation!="peak":
            truth = week(self.bank.job(cell,ident),3,self.shorter,matured=True)
            if self.full_hours:
                truth.peaks = frequency_hours(truth)
        if truth is rec.actual:
            return {m:rec.result[m] for m in ("E","refresh","matched")}, truth.observed_us
        scores = {m:score(rec.sched[m],rec.metrics["starts"][m],truth,rec.forecast.scale,self.profile)
                  for m in ("E","refresh","matched")}
        return scores,rec.actual.observed_us

    def report(self,keys,trial,draws):
        paired = []
        original = unknown = lost = fallbacks = observed = 0
        for key in keys:
            pooled,human,missing = self.reference[key]
            entry = trial.get(key)
            if entry is None:
                fallbacks += 1
                scores = dict.fromkeys(("E","refresh","matched"),pooled)
                exposure = 0
            else:
                scores,exposure = entry
            scores = dict(scores,P=pooled)
            paired.append((*key,SimpleNamespace(result=scores)))
            original += human
            unknown += missing
            observed += pooled.observed_us
            lost += pooled.observed_us-exposure
        e,p = (sum(reservation(r.result[m]) for _,_,r in paired) for m in ("E","P"))
        contrasts = {m:compare(paired,m,draws,profile=self.profile) for m in ("P","refresh","matched")} if paired else {}
        harms_pass = bool(contrasts) and all(all(u is not None and u<=Fraction(str(limit))
            for u,limit in zip(c["upper"],self.profile.harm_limits)) for c in contrasts.values())
        return dict(weeks=len(keys),observed_us=observed,fallback_weeks=fallbacks,
                    trial_missing_us=lost,registered_policy=self.pooled,trial_E=e,registered_P=p,
                    original=None if unknown else original,unknown_original_us=unknown,
                    pct_vs_P=100*(p-e)/p if p else None,
                    pct_vs_original=100*(original-e)/original if original and not unknown else None,
                    harms={m:dict(hits=sum(r.result[m].hits for _,_,r in paired),
                                  instance_hours=sum(r.result[m].count for _,_,r in paired),
                                  excess=sum(r.result[m].v for _,_,r in paired),
                                  changes=sum(r.result[m].changes for _,_,r in paired)) for m in ("E","P")},
                    comparisons=contrasts,pass_harms=harms_pass)
