"""Development options on deterministic observations. No observed trace inputs."""
from collections import Counter
from contextlib import closing
from dataclasses import replace
from decimal import Decimal
from fractions import Fraction
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from policies import Forecast, ZONES, choose, local, score
from resources import CPU, MEMORY
from run import PolicyRun, evaluator, issue_policy, main
from spool import Spool
from test_memory import child
from test_properties import fixture
from trace import HOUR, ORIGIN, Week, load_rows, time_at, week


def history(peaks):
    pieces = [(h,j,x,1) for (h,j),x in peaks.items()]
    samples = [((h+1)*HOUR,x,1) for h,j,x,_ in pieces]
    return Week(ORIGIN,pieces,peaks,len(peaks),len(peaks),Counter(),samples)


def forecast(h,p):
    return Forecast(h,time_at(1),ZONES["a"],p)


class Variants(unittest.TestCase):
    def test_registered_ledger_bytes(self):
        # Hashes captured from the pre-change replay on fixture(12).
        for resource,want in (("cpu","995ce540133a2db33a38f49484541f5452f4f6ca5653f849d4be11df1fc2add6"),
                              ("memory","5f5d9327280b6fabb1a6b28cc9261902f6112ee02302852eed40f87670819f5a")):
            child(f"""
                from test_properties import fixture, ledger
                import hashlib,json
                actual = json.dumps(list(ledger(fixture(12)).values()),sort_keys=True).encode()
                assert hashlib.sha256(actual).hexdigest() == {want!r}
            """,resource)

    def test_hourly_daily_and_forecaster(self):
        h = history({(i,0):1+(i%24>=12)+2*(i>=144) for i in range(168)})
        f = forecast(h,replace(CPU,bandwidth=.5,recent_shift=0))
        hourly,daily = (f.schedule((.5,k)) for k in (24,1))
        self.assertLess(score(hourly,1,h,h.scale).r,score(daily,1,h,h.scale).r)
        self.assertGreater(sum(forecast(h,CPU).schedule((.5,24))),sum(hourly))
        self.assertNotEqual(forecast(h,replace(CPU,bandwidth=2,recent_shift=0)).schedule((.5,24)),
                            f.schedule((.5,24)))
        # Weekend and weekday levels differ, so daily blocks save versus a weekly maximum.
        h = history({(i,0):1+5*local(i,ZONES["a"])[1] for i in range(168)})
        p = replace(MEMORY,bandwidth=.1,recent_shift=0)
        weekly = forecast(h,p).schedule((.9,1))
        daily = forecast(h,replace(p,memory_block_hours=24)).schedule((.9,1))
        self.assertLess(sum(daily),sum(weekly))
        self.assertGreater(score(daily,1,h,h.scale,p).changes,score(weekly,1,h,h.scale,p).changes)

    def test_instance_capacity_shortfall_and_transitions(self):
        h = history({(i,j):v for i in range(168) for j,v in enumerate((1,4))})
        f = forecast(h,replace(CPU,per_instance=True,recent_shift=0))
        sched = f.schedule((.95,1))
        truth = history({(i,j):v for i in range(168) for j,v in enumerate((2,4,3))})
        # The new replica uses the collection fallback. Both known replica
        # changes at issue count as one collection transition.
        result = score(sched,.5,truth,h.scale)
        self.assertEqual((result.r,result.hits,result.count,result.v,result.changes),(9*168,168,504,168,1))
        self.assertEqual(score(sched,sched.last(),truth,h.scale).changes,0)
        self.assertLess(result.r,score(forecast(h,replace(CPU,recent_shift=0)).schedule((.95,1)),.5,truth,h.scale).r)

    def test_cache_pair_uses_identical_complete_windows(self):
        rows = fixture(17)
        for r in rows:
            if r["kind"]=="usage":
                r["payload"]["page_cache_memory"] = str(Decimal(str(r["payload"]["cpu"]))/2)
        next(r for r in rows if r["kind"]=="usage")["payload"]["page_cache_memory"] = None
        with TemporaryDirectory() as tmp:
            spool = Spool(Path(tmp)/"cache.db",rows,"complete_peak")
            with closing(spool.db):
                _,job = next(spool.items_for("a"))
                peak = week(job,0)
                job.observation = "without_cache"
                adjusted = week(job,0)
                self.assertEqual(peak.observed_us,adjusted.observed_us)
                self.assertEqual(peak.peaks.keys(),adjusted.peaks.keys())
                self.assertLess(sum(forecast(adjusted,MEMORY).schedule((.95,1))),
                                sum(forecast(peak,MEMORY).schedule((.95,1))))

    def test_group_prior_changes_issue_and_missing_group_falls_back(self):
        job = next(iter(load_rows(fixture(17)).values()))
        job.meta = [(0,"alice","batch",0,0,0),(time_at(3)+1,"future","future",0,0,0)]
        for mode,key in (("user","alice"),("logical_name","batch")):
            p = replace(CPU,taus=(.8,.99),second=(1,),prior_pool=mode)
            high,low = p.grid
            safe = {high:(0,2),low:(0,1)}
            unsafe = {high:(0,2),low:(1,1)}
            run = PolicyRun(p,prior=unsafe,pooled=high,pool=safe)
            run.prev = {1:SimpleNamespace(vector=safe,feature=(1,1),
                close_scores={m:SimpleNamespace(pair=(Fraction(0),1)) for m in ("Q-grid","Q-cont")})}
            def choice():
                return issue_policy(run,job,1,"a",3,{1:(None,1)},[1,1])[0]["E"]
            run.groups = {("a",None):unsafe,("a",key):safe}
            self.assertEqual(choice(),low)
            f = forecast(history({(i,0):1+4*(i%10==0) for i in range(168)}),p)
            grouped_schedule = f.schedule(choice())
            del run.groups["a",key]
            self.assertEqual(choice(),high)
            self.assertLess(sum(grouped_schedule),sum(f.schedule(choice())))

    def test_group_minimum_counts_distinct_training_collections(self):
        from run import _replay_cohort
        rows = fixture(12)
        for r in rows:
            if r["kind"]=="collection":
                r["payload"]["user"] = "one owner"
        profiles = [replace(CPU,prior_pool="user",min_collections=k) for k in (2,3)]
        groups = {}
        def capture(run,*args):
            groups[run.profile.min_collections] = set(run.groups)
            return issue_policy(run,*args)
        with patch("run.issue_policy",side_effect=capture):
            _replay_cohort(load_rows(rows),profiles,"a","a",1,None,None,{},False,False,False)
        self.assertEqual(groups[2],{("a",None),("a","one owner")})
        self.assertEqual(groups[3],{("a",None)})

    def test_joint_capacity_objective_changes_policy(self):
        h = history({(i,0):1 for i in range(168)})
        f = forecast(h,CPU)
        # One brief small reduction costs more than its benefit in the
        # normalized registered objective, but saves a net unit-hour charge.
        reduced = (1.0,)*167+(.9,)
        flat = (1.0,)*168
        profile = replace(CPU,taus=(.8,.99),second=(1,))
        def pick(joint):
            evaluate = evaluator(f,h,joint)
            return choose({p:evaluate(s,1,profile).pair for p,s in zip(profile.grid,(flat,reduced))},
                          profile=profile)[0]
        self.assertEqual(pick(False),profile.grid[0])
        self.assertEqual(pick(True),profile.grid[1])

    def test_joint_sweep_and_append_log(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            shard = root/"rows"
            shard.write_text("".join(json.dumps(r)+"\n" for r in fixture(12)))
            cfg = root/"configs"
            cfg.write_text('[{},{"joint":true,"cpu":{"second":[1,24]},"memory":{"memory_block_hours":24}}]')
            for _ in range(2):
                main(["--fixture-input",str(shard),"--memory-fixture",str(shard),"--out",tmp,
                      "--configs",str(cfg),"--draws","3","--split","odd"])
            entries = [json.loads(line) for line in (root/"tuning-log.ndjson").read_text().splitlines()]
            self.assertEqual(len(entries),4)
            joint = entries[1]
            self.assertEqual(joint["config_sha256"],entries[3]["config_sha256"])
            self.assertEqual(set(joint["inputs"]),{"cpu","memory"})
            self.assertEqual(len(joint["gates"]),6)
            costs = [joint["resources"][p]["comparison"]["totals"]["a"]["method_R"] for p in ("cpu","memory")]
            self.assertAlmostEqual(joint["combined_reservation"]["E"],costs[0]+.5*costs[1])
