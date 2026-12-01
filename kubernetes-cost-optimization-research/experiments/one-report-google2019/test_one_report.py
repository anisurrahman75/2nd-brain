"""Coverage, structure, gates and trace-time regression tests."""
from collections import Counter
from pathlib import Path
from functools import lru_cache
from statistics import mean
import unittest

from trace import HOUR, ORIGIN, WINDOW, Job, Week, identities, initial, load_rows, matured_outcome, states, time_at, week
from policies import EPS, Forecast, GRID, ZONES, choose, local, score, shrink, snap, track
from render_sql import render
from run import replay
from stats import cell_stats, compare, estimate
from synthetic import rows


class Basic(unittest.TestCase):
    def test_inclusive_volume_margin(self):
        rows = [(1,1,0,1,1.243,1.13,1,0,1)]
        self.assertEqual(cell_stats(rows)[2],0)

    def test_gate_decisions(self):
        from stats import gate_decision
        limits = [0,0,0]
        self.assertEqual(gate_decision(.06,[-.01,.12],limits,limits,True),"inconclusive")
        self.assertEqual(gate_decision(.04,[.01,.1],limits,limits,True),"point_criterion_unmet")
        self.assertEqual(gate_decision(.06,[.01,.1],[.02,0,0],[.03,0,0],True),"excess_harm")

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

    def test_snap_midpoints(self):
        from math import nextafter
        for midpoint, lower, upper in [(.85, .8, .9), (.925, .9, .95), (.97, .95, .99)]:
            self.assertEqual(snap(nextafter(midpoint, 0)), lower)
            self.assertEqual(snap(midpoint), upper)
            self.assertEqual(snap(nextafter(midpoint, 1)), upper)
        self.assertEqual(snap(.8499999999999), .80)

    def test_recent_calendar_keys(self):
        from decimal import Decimal
        from statistics import median
        from unittest.mock import patch
        from policies import kernel, rounded

        zone = ZONES["a"]
        peaks = {(h, j): Decimal((h % 24) + 3*j + 7*(h >= 144)) / 100
                 for h in range(168) for j in range(1 + h % 3)}
        history = Week(ORIGIN, [], peaks, len(peaks), len(peaks), Counter(),
                       samples=[(168*HOUR, .3, 1)])
        samples = sorted((x, local(h, zone)) for (h, j), x in peaks.items())
        early = sorted((x, local(h, zone)) for (h, j), x in peaks.items() if h < 144)
        late = [(x, local(h, zone)) for (h, j), x in peaks.items() if h >= 144]
        delta = median(x - kernel(early, key, .5) for x, key in late)
        with patch("policies.kernel", wraps=kernel) as calls:
            fit = Forecast(history, time_at(1), zone)
        self.assertCountEqual([call.args[1] for call in calls.call_args_list],
                              {key for _, key in late})
        self.assertEqual(fit.delta, delta)
        for q, blocks in GRID:
            width = 24 // blocks
            hourly = [max(0, kernel(samples, local(168+h, zone), q) + delta) for h in range(168)]
            expected = tuple(rounded(max(hourly[i:i+width]))
                             for i in range(0, 168, width) for _ in range(width))
            self.assertEqual(fit.schedule((q, blocks)), expected)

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

    def test_van_loo_horizons(self):
        import sqlite3
        from contextlib import closing

        with self.assertRaises(ValueError):
            render("reproduce_van_loo", "b")
        sql = render("reproduce_van_loo", "a")
        table = "`google.com:google-cluster-data.clusterdata_2019_a.collection_events`"
        end = ORIGIN + 31 * 24 * HOUR
        last = end - 2000 * 10**6
        rows = [
            (1, 0, 3, 0), (1, last, 6, 0), (1, last, 10, 0),  # terminal tie
            (2, 0, 3, 0), (2, 2**63-1, 7, 0),                # open at end
            (3, last-100*10**6, 4, 0),                        # final eviction
            (4, 0, 3, 0), (4, ORIGIN+1000*10**6, 5, 0),
            (5, ORIGIN, 3, 0), (5, ORIGIN+99*10**6, 8, 0),
            (6, 0, 3, 1), (7, 0, 7, 0),                      # alloc, pre-trace end
            (8, end-3000*10**6+1, 0, 0),                     # just below 1000s at max event
        ]
        with closing(sqlite3.connect(":memory:")) as db:
            db.execute(f"CREATE TABLE {table} (collection_id, time, type, collection_type, vertical_scaling)")
            db.executemany(f"INSERT INTO {table} VALUES (?,?,?,?,NULL)", rows)
            counts = {(dimension, category): (jobs, maximum, diff)
                      for _, dimension, category, jobs, _, maximum, diff in db.execute(sql)}
            self.assertEqual(counts["whole_trace", "true"], (1, 2, -1))
            self.assertEqual(counts["duration_seconds", "[0,100)"], (1, 1, 0))
            self.assertEqual(counts["duration_seconds", "[100,1000]"], (1, 3, -2))
            # An open job starting exactly 1000s before the documented end.
            db.execute(f"INSERT INTO {table} VALUES (9,?,3,0,NULL)", (end-1000*10**6,))
            counts = {(dimension, category): jobs for _, dimension, category, jobs, *_ in db.execute(sql)}
            self.assertEqual(counts["duration_seconds", "[100,1000]"], 2)


@lru_cache(None)
def standard_fixture():
    jobs=load_rows(rows())
    return jobs,replay(jobs)


class Run(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.jobs,(cls.policy,cls.data,cls.cover)=standard_fixture()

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


class Review(unittest.TestCase):
    def test_exact_feasibility(self):
        from fractions import Fraction
        from policies import average
        v = dict.fromkeys(GRID, (.06, 4))
        a, b = GRID[:2]
        v[a], v[b] = (.05, 1), (.049, 2)
        for n in (0, 2):
            for f, winner in [(Fraction(1,20), a), (Fraction(1,20)+Fraction(1,10**18), b)]:
                u = dict(v)
                u[a] = f, 1
                self.assertEqual(choose(shrink(average([v,v]), u, n))[0], winner)

    def test_kernel_boundary(self):
        from policies import kernel
        from math import nextafter
        for q in (.5,.8):
            for p, rank in [(nextafter(q,0),int(10*q)),(q,int(10*q)),(nextafter(q,1),int(10*q)+1)]:
                self.assertEqual(kernel([(x,(3,True)) for x in range(10)],(5,True),p),rank-1)

    def test_decimal_forecast(self):
        from unittest.mock import patch
        for final, wanted in [(.4,.2),(.400000000000001,.2001),(.399999999999999,.2)]:
            h = Week(ORIGIN,[],{(a,0):(.3 if a<144 else final) for a in range(168)},168,168,Counter())
            with patch('policies.histogram_targets',return_value={}), patch('policies.kernel',side_effect=lambda s,k,q,bandwidth=1: .3 if q==.5 else .1):
                self.assertEqual(Forecast(h,time_at(1),ZONES['a']).schedule((.8,1))[0],wanted)

    def test_microsecond_coverage(self):
        for running, observed, covered in [(1,0,False),(0,0,False),(10,9,True),(11,9,False)]:
            self.assertEqual(Week(0,[],{},running/HOUR,observed/HOUR,Counter()).covered,covered)
        sql = render('eligibility_funnel','a').lower()
        self.assertIn('is_inf(request_cpu)',sql)
        self.assertIn('is_nan(request_cpu)',sql)

    def test_excess_votes(self):
        job=Job()
        job.events[0].add((0,3,1,0,1))
        for i in range(19):
            job.windows[0].add((ORIGIN+i*WINDOW,ORIGIN+(i+1)*WINDOW,1,1.,1))
        t=ORIGIN+2*HOUR-WINDOW//2
        job.windows[0].add((t,t+WINDOW,1,3.,1))
        self.assertEqual(score((0.,)*168,0,week(job,0),1).excess95,1.)

    def test_maturation_retracts_overlap(self):
        job = Job()
        job.events[0].add((0,3,1,0,1))
        cutoff = time_at(4)
        for end in (cutoff, cutoff+WINDOW//2):
            job.windows[0].add((end-WINDOW,end,1,.2,1))
        closed = week(job,3)
        self.assertEqual(closed.observed_us,WINDOW)
        self.assertEqual(matured_outcome(job,closed).observed_us,0)

    def test_late_exposure(self):
        job=Job()
        job.events[0].add((0,3,1,0,1))
        t=time_at(1)
        job.windows[0].add((t-WINDOW//2,t+WINDOW//2,1,.2,1))
        closed = week(job,0)
        first = matured_outcome(job,closed)
        second = week(job,1)
        self.assertEqual(closed.observed_us,0)
        self.assertEqual((first.observed_us,second.observed_us),(WINDOW//2,WINDOW//2))
        for w,request,hour in [(first,.1,167),(second,.3,0)]:
            self.assertEqual(w.peaks,{(hour,0):.2})
            value = score((request,)*168,request,w,1)
            self.assertAlmostEqual(value.r, request/24)
            self.assertAlmostEqual(value.v,max(0,.2-request)/24)
            self.assertAlmostEqual(value.excess95,max(0,.2-request))
            self.assertEqual(value.hits,int(.2>request))
        self.assertEqual(second.audit['late_us'],WINDOW//2)

    def test_ambiguous_bridge(self):
        jobs={('a',1):Job(meta=[(0,'u',None,3),(1,None,'n',4)]),
              ('a',3):Job(meta=[(0,'x','y',0)]),('a',4):Job(meta=[(0,'z','q',0)]),
              ('a',5):Job(meta=[(0,'u',None,0),(1,None,'n',0)])}
        ids=identities(jobs,'a',2)
        self.assertIsNone(ids[5][0])
        self.assertEqual(ids[3][1],ids[4][1])

    def test_undefined_draw(self):
        from types import SimpleNamespace
        from policies import Score
        data=[]
        for i in (0,1):
            s=Score(i,0,1,0,1,0,0,0)
            data.append(('a',i,SimpleNamespace(result={'E':s,'P':s})))
        r=compare(data,'P',32)
        self.assertEqual(r['point'][0],0)
        self.assertIsNone(r['reduction_interval'])
        self.assertGreater(r['undefined_draws']['a'],0)
        self.assertEqual(r['equal_collection_n'],1)
        self.assertEqual(r['upper'],[0,0,0])

    def test_absent_metadata(self):
        from spool import Spool
        from contextlib import closing
        from test_properties import fixture
        raw=[r for r in fixture(2) if (r['collection_id'],r['kind'])!=(33,'collection')]
        disk=Spool(':memory:',raw)
        with closing(disk.db):
            for jobs in (load_rows(raw),disk):
                _,rec,_=replay(jobs)
                r=next(r for t,c,i,r in rec if (t,i)==(3,33))
                self.assertTrue(r.metrics['matched_fallback'])
                self.assertEqual(r.policy['P'],r.policy['matched'])

    def test_manifest_strata(self):
        from spool import Spool
        from contextlib import closing
        disk=Spool(':memory:',[])
        with closing(disk.db):
            manifest={c:dict(collection=0,instance=0,usage=0) for c in 'bcdefgh'}
            with self.assertRaisesRegex(ValueError,'manifest'):
                disk.verify(dict(manifest,c=dict(manifest['c'],usage=1)))
            with self.assertRaisesRegex(ValueError,'development.*b.*c'):
                replay(disk,False,manifest=manifest)

    def test_issue_before_failure(self):
        from unittest.mock import patch
        from test_properties import fixture
        import run
        issues=[]
        def fail(job,t,**kw):
            if t==2:
                raise RuntimeError('truth')
            return week(job,t,**kw)
        with patch.object(run,'week',side_effect=fail), self.assertRaisesRegex(RuntimeError,'truth'):
            replay(load_rows(fixture(2)),issue_archive=issues.append)
        self.assertTrue(issues[0]['grid'])
        self.assertEqual(issues[0]['issue'],time_at(2))

    def test_hand_paired_bootstrap_and_oracle(self):
        from types import SimpleNamespace
        from policies import Score
        from unittest.mock import patch
        from fractions import Fraction
        data=[]
        for cell,i,e,p,hits in [('a',1,0,1,1),('a',2,9,9,0),('b',1,1,2,0)]:
            def observation(r,h):
                return Score(r,h,1,h,1,h,0,h)
            data.append((cell,i,SimpleNamespace(result={'E':observation(e,hits),'P':observation(p,0)})))
        # 20 draws: AA once, AB eighteen times, BB once. Cell b is fixed.
        picks=iter([[0,0]]+[[0,1]]*18+[[1,1]])
        def choices(population,k):
            return [population[i] for i in next(picks)] if k==2 else population[:]
        with patch('random.Random.choices',side_effect=choices):
            result=compare(data,'P',20)
        self.assertAlmostEqual(result['point'][0],.3)
        self.assertEqual(result['reduction_interval'],[.25,.75])
        self.assertEqual(result['upper'],[.25,.25,.25])
        self.assertAlmostEqual(result['equal_collection'],.5)
        self.assertEqual(result['totals']['a']['baseline_R'],10)

        _,(_,data,_)=standard_fixture()
        records={(t,i):r for t,c,i,r in data}
        oracle=records[3,1]
        self.assertEqual(oracle.policy['O'],(.99,4))
        self.assertEqual(oracle.metrics['O_path_starts'],[.12,.0071])
        self.assertEqual(records[3,11].metrics['matched'][0][0],13)
        self.assertNotIn((3,13),records)
        # Evaluate the actual closed pool including 13 against the pool of
        # survivors. The saved refresh input must use the first population.
        target=records[3,11]
        closed=[r.vector[GRID[0]][0] for (t,i),r in records.items() if t==2]
        survivors=[records[2,i].vector[GRID[0]][0] for t,i in records if t==3]
        self.assertNotEqual(mean(closed),mean(survivors))
        self.assertEqual(target.metrics['refresh_frequency'][str(GRID[0])],float(mean(closed)))

    def test_sensitivity_and_equivalence(self):
        from tempfile import TemporaryDirectory
        from stats import report
        from trace import WEEK
        from test_properties import fixture
        import json
        tiny=Job()
        tiny.events[0].add((0,3,1,0,.1))
        tiny.windows[0].add((ORIGIN,ORIGIN+WINDOW//2,1,.1,1))
        self.assertEqual(week(tiny,0).observed_us,0)
        self.assertEqual(week(tiny,0,shorter=True).observed_us,WINDOW//2)
        _,rec,_=replay(load_rows(fixture(3)),pdt=True)
        forecast=next(r.forecast for t,c,i,r in rec if t==2)
        self.assertEqual(forecast.target[0],local(336,'America/Los_Angeles'))
        # The primary and full-hour frequencies differ on a partly observed hour.
        from run import frequency_hours
        w=Week(ORIGIN,[(0,0,.2,1),(1,0,.3,.5)],{(0,0):.2,(1,0):.3},1.5,1.5,Counter())
        self.assertEqual(frequency_hours(w),{(0,0):.2})
        with TemporaryDirectory() as directory:
            _,(policy,data,cover)=standard_fixture()
            report(Path(directory),policy,data,cover,20,True,'fixture','pilot')
            result=json.loads((Path(directory)/'summary.json').read_text())
        eq=result['equivalence']
        d=[r for t,c,i,r in data if t==3]
        common=sum(r.result['P'].r for r in d)
        diff=sum(r.result['E'].r-r.result['Q-grid'].r for r in d)/common
        self.assertAlmostEqual(eq['forward']['point'][0],diff)
        self.assertAlmostEqual(eq['reverse']['point'][0],-diff)
        self.assertEqual(eq['forward']['point'][1],-eq['reverse']['point'][1])
        self.assertEqual(result['supported']['matched']['n'],6)
        self.assertEqual(result['cell_exposure_share'],{'a':1})
        self.assertIn('E/matched-next',result['secondary'])
        self.assertEqual(set(result['family_bootstrap']),{'P','refresh','matched'})

    def test_kernel_high_precision_reference(self):
        from decimal import Decimal,localcontext
        from math import nextafter
        from policies import kernel
        # Matching calendar mixtures on both sides of the median yield an
        # exact half despite unequal individual weights and repeated peaks.
        samples=[(x,(h,False)) for x in (1,2) for h in (0,2,5)]
        with localcontext() as ctx:
            ctx.prec=75
            weights=[(-Decimal(h)/12).exp() for _,(h,_) in samples]
            half=sum(weights[:3])
            for q in [nextafter(.5,0),.5,nextafter(.5,1)]:
                expected=1 if half >= Decimal(str(q))*(2*half) else 2
                self.assertEqual(kernel(samples,(0,False),q),expected)

    def test_split_excess_across_changed_request(self):
        job=Job()
        job.events[0].add((0,3,1,0,.1))
        for i in range(19):
            job.windows[0].add((ORIGIN+i*WINDOW,ORIGIN+(i+1)*WINDOW,1,1.,1))
        start=ORIGIN+2*HOUR-WINDOW//2
        job.windows[0].add((start,start+WINDOW,1,4.,1))
        # The final measurement has two distinct request segments (excess 4
        # and 3). Its contribution to the integrated volume is time-weighted.
        w=week(job,0)
        result=score((0.,0.)+(1.,)*166,0,w,1)
        self.assertEqual(result.excess95,3)
        self.assertAlmostEqual(result.v,(19+3.5)/12)

    def test_undefined_contrast_leaves_other_reports(self):
        from dataclasses import replace
        from tempfile import TemporaryDirectory
        from stats import report
        import json
        _,(policy,records,cover)=standard_fixture()
        altered=[]
        for t,c,i,r in records:
            scores=dict(r.result)
            scores["P"]=replace(scores["P"],r=0,reservation_us="0")
            altered.append((t,c,i,replace(r,result=scores)))
        with TemporaryDirectory() as tmp:
            report(Path(tmp),policy,altered,cover,12,True,'fixture','pilot')
            summary=json.loads((Path(tmp)/'summary.json').read_text())
        for result in (summary['comparisons']['P'],summary['largest_decile_excluded']):
            self.assertIsNone(result['point'][0])
            self.assertEqual(result['gate_status'],'inconclusive')
            self.assertIsNone(result['equal_collection'])
            self.assertEqual(result['undefined_draws'],{'a':12})
            self.assertEqual(result['totals']['a']['baseline_R'],0)
            self.assertEqual(len(result['upper']),3)
        refresh=summary['comparisons']['refresh']
        self.assertIsNotNone(refresh['reduction_interval'])
        self.assertFalse(refresh['gate_reached'])
