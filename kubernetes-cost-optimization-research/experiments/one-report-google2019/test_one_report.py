"""Coverage, structure, gates and trace-time regression tests."""
from collections import Counter
from pathlib import Path
from statistics import mean
import unittest

from trace import HOUR, ORIGIN, WINDOW, Job, Week, identities, initial, load_rows, states, time_at, week
from policies import EPS, Forecast, GRID, ZONES, choose, local, score, shrink, snap, track
from render_sql import render
from run import replay
from stats import cell_stats, compare, estimate
from synthetic import rows


class Basic(unittest.TestCase):
    def test_exposure_example(self):
        def score_cpu(x, n, bins, start=.5):
            peaks={(0,i):x for i in range(n)}
            points=[(0,i,x,1/12) for _ in range(bins) for i in range(n)]
            w=Week(ORIGIN,points,peaks,n,n*bins/12,Counter())
            return score((.5,)*168,start,w,.5)
        a,b=score_cpu(.4,2,12),score_cpu(.6,1,6,.25)
        self.assertAlmostEqual(a.r,1)
        self.assertAlmostEqual(b.r,.25)
        self.assertAlmostEqual(b.v,.05)
        self.assertEqual(a.v,0)
        self.assertAlmostEqual(mean([a.pair[0],b.pair[0]]),.5)
        self.assertAlmostEqual((a.hits+b.hits)/(a.count+b.count),1/3)
        self.assertEqual((a.changes,b.changes),(0,1))
        self.assertAlmostEqual(b.cost,1.005)

    def test_asof(self):
        job=Job()
        first=(0,0,0,0,.1)
        second=(ORIGIN,3,8,0,None)
        later=(ORIGIN+HOUR,10,8,0,.2)
        job.events[0]={first,second,later}
        self.assertEqual(initial(job,ORIGIN),.1)
        self.assertEqual(initial(job,ORIGIN+HOUR),.2)
        job.events[0].add((ORIGIN+HOUR,10,8,0,.3))
        self.assertIsNone(initial(job,ORIGIN+HOUR))
        # A measurement has no physical right to a previous placement.
        before,move=ORIGIN,ORIGIN+2*HOUR
        job.events[0]={(0,3,1,0,1),(move,3,2,0,None)}
        for j in (1,2): job.windows[0].add((move,move+WINDOW,j,.5,1.))
        # Both conflicting readings quarantined, even when one matches the successor.
        job.windows[0].add((before,before+WINDOW,1,0.,1.))
        r=week(job,0)
        self.assertEqual(r.peaks,{(0,0):0})
        self.assertEqual(r.audit["invalid_or_overlapping_windows"],2)
        self.assertNotEqual(r.exposure,r.running)

    def test_carry_changes(self):
        w=Week(ORIGIN,[(0,0,.1,1)],{(0,0):.1},1,1,Counter())
        self.assertEqual(score((.4,)*12+(.3,)*156,.3,w,.1).changes,2)
        self.assertEqual(score((.4,)*12+(.3,)*156,.4,w,.1).changes,1)

    def test_split(self):
        job=Job()
        job.events[3]={(0,3,7,0,None)}
        t=ORIGIN+HOUR
        job.windows[3]={(t-WINDOW//2,t+WINDOW//2,7,.4,.5)}
        r=week(job,0)
        self.assertEqual(len(r.peaks),2)
        self.assertAlmostEqual(r.exposure,1/12)

    def test_repeated_ids(self):
        jobs={("a",1):Job(meta=[(0,"x","task",0,0)]),
              ("a",2):Job(meta=[(0,"x","task",7,0)]),
              ("a",3):Job(meta=[(1,"q","y",7,0)])}
        keys=identities(jobs,"a",1)
        self.assertEqual(len({r for _,r in keys.values()}),1)
        self.assertNotEqual(keys[2][0],keys[3][0])
        self.assertIsNone(identities(jobs,"a",0)[3][0])

    def test_clock(self):
        self.assertEqual(local(0,ZONES["a"]),(3,False))
        self.assertEqual(local(69,ZONES["a"]),(0,True))
        self.assertEqual(time_at(3),1815000000000)
        self.assertEqual(local(0,ZONES["e"]),(10,False))

    def test_ties(self):
        vec=dict.fromkeys(GRID,(.04,1))
        self.assertEqual(choose(vec),((.99,1),False))
        self.assertEqual(snap(.85),.9)
        self.assertAlmostEqual(track(.9,1),.99)
        self.assertEqual(choose(shrink(vec,dict.fromkeys(GRID,(1.,4))),(.9,2)),((.9,2),True))

    def test_unit_estimate(self):
        a={"a":[(2,4,0,1,1,1,1,0,1)],"b":[(2,2,1,1,0,1,2,3,1)]}
        self.assertEqual(estimate(a)[0],.25)
        self.assertAlmostEqual(estimate(a)[2],(-.1-.55)/2)

    def test_sql(self):
        for n in ("eligibility_funnel","reproduce_van_loo","extract_cohort"):
            s=render(n,"a")
            self.assertNotIn("INCLUDE",s)
            self.assertIn("clusterdata_2019_a",s)
        with self.assertRaises(ValueError):
            render("extract_cohort","x")


class Run(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.jobs=load_rows(rows())
        cls.policy,cls.data,cls.cover=replay(cls.jobs)

    def test_twin_without_future(self):
        # Any future perturbation must leave all day-14 decisions unaffected.
        job=self.jobs["a",1]
        early=Job(meta=job.meta,events=job.events)
        for j,r in job.windows.items():
            early.windows[j]={x for x in r if x[1]<=time_at(2)}
        f0=Forecast(week(early,1),time_at(2),ZONES["a"])
        rec=next(r for t,c,i,r in self.data if t==2 and i==1)
        self.assertEqual(rec.sched["P"],f0.schedule(self.policy))
        with self.assertRaises(ValueError): Forecast(week(early,1),time_at(1),ZONES["a"])
        for t,c,i,r in self.data:
            if t==2: self.assertEqual(r.sched["P"],r.sched["E"])

    def test_candidates(self):
        for t,c,i,r in self.data:
            for p in GRID:
                a=r.forecast.schedule(p)
                self.assertEqual(len(a),168)
                for h in range(1,168):
                    if h%(24//p[1]): self.assertEqual(a[h],a[h-1])
            if t==3:
                ids=identities(self.jobs,c,r.metrics["issue"])
                for j,d in r.metrics["matched"]:
                    self.assertNotEqual(ids[j][1],ids[i][1])
                self.assertIn("O",r.result)

    def test_dropout(self):
        self.assertIn((3,13),[(t,i) for _,i,t,how,x,y in self.cover if how=="attrition"])
        for t,c,i,r in self.data:
            if i==1 and t==3:
                self.assertEqual(r.metrics["related"][0][0],3)
        result=compare([(c,i,r) for t,c,i,r in self.data if t==3],"P",32)
        self.assertTrue(result["reduction_interval"][0]<=result["reduction_interval"][1])


class Baselines(unittest.TestCase):
    def test_history_weights(self):
        from policies import decayed_percentile
        # A low aged by one half-life has 1/3 of total. At 24h its share
        # increases to .414. A large future report can change neither.
        sample=[(0,.001,1), (12*HOUR,.1,1), (14*HOUR,9,10000)]
        self.assertEqual(decayed_percentile(sample,12*HOUR,12,.4,False), .1)
        self.assertEqual(decayed_percentile(sample,12*HOUR,24,.4,False), .001)
        self.assertEqual(decayed_percentile(sample,12*HOUR,24,.4,True), .1)

    def test_five_minute_baselines(self):
        from policies import histogram_targets
        from trace import WEEK
        # Twenty-one measurements have .01, one .5: a .5 measurement has
        # under 5% frequency but retains most of the load.
        data = [(WEEK-WINDOW,.01,21),(WEEK,.5,1)]
        output=histogram_targets(data)
        self.assertEqual(output["VPA-style"],(.0115,)*168)
        self.assertEqual(output["Autopilot-style"],(.575,)*168)

    def test_autopilot_latches_max_in_last_hour(self):
        from policies import histogram_targets
        from trace import WEEK
        data=[(WEEK-2*WINDOW,.5,1),(WEEK,.01,4000)]
        self.assertEqual(histogram_targets(data)["Autopilot-style"][0],.575)
        self.assertEqual(histogram_targets([(WEEK,0,1)])["Autopilot-style"][0],0)

    def test_one_interval_one_sample(self):
        job=Job()
        job.events[0]={(0,3,1,0,1)}
        t=ORIGIN+HOUR
        job.windows[0]={(t-WINDOW//2,t+WINDOW//2,1,.2,1)}
        h=week(job,0)
        self.assertEqual(len(h.pieces),2)
        self.assertEqual(h.samples,[(t+WINDOW//2-ORIGIN,.2,1.)])

    def test_selector_never_reads_oracle(self):
        # Run with and without hindsight; every action of every job is identical.
        # Assert in the feedback phase too, so removing O from the table is caught.
        from unittest.mock import patch
        from tempfile import TemporaryDirectory
        from run import METHODS
        from stats import report
        jobs=load_rows(rows())
        data = replay(jobs)
        with patch("run.score_hindsight") as no_oracle:
            alt = replay(jobs)
        self.assertTrue(no_oracle.called)
        self.assertEqual(list(self._issued(data)), list(self._issued(alt)))
        self.assertNotIn("O", METHODS)
        with TemporaryDirectory() as out:
            p, entries, coverage = data
            report(Path(out),p,entries,coverage,10,True,"fixture","pilot")
            line = next(l for l in (Path(out)/"report.md").read_text().splitlines() if "Methods scored" in l)
            names=set(line.split("|")[2].strip().split(", "))
            self.assertEqual(names,set(METHODS)|{"O"})

    def _issued(self, run):
        for period,cell,ident,item in run[1]:
            self.assertNotIn("O",item.sched)
            self.assertNotIn("O",item.vector)
            self.assertNotIn("O",item.metrics["starts"])
            yield (period,cell,ident,item.sched,item.vector)
