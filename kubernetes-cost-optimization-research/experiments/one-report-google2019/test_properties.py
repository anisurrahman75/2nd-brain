"""Seeded offline invariants on exported rows, issued actions and outcomes."""
import json
import os
from pathlib import Path
import random
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from policies import GRID
from run import METHODS, replay
from stats import ledger_entry
from synthetic import large_rows, row
from trace import ORIGIN, WINDOW, initial, load_rows, time_at, week


def fixture(seed):
    rng = random.Random(seed)
    # Keep the recurrent two-replica/one-replica families, discard dense services.
    records = [r for r in large_rows(38) if 33 <= r["collection_id"] <= 36]
    for r in records:
        if r["kind"] == "collection" and r["collection_id"]==35:
            r["payload"]["collection_logical_name"]="other-family"
        if r["kind"] == "usage":
            r["payload"]["cpu"] *= rng.uniform(.5, 2)
    rng.shuffle(records)
    return records


def ledger(rows):
    entries = {}
    def archive(t, cell, ident, rec):
        assert (t, ident) not in entries
        entries[t, ident] = ledger_entry(cell, ident, rec, True, "pilot")
    replay(load_rows(rows), archive=archive)
    return entries


class Properties(unittest.TestCase):
    def test_as_of_issuance(self):
        for seed in (12, 41, 82):
            rows = fixture(seed)
            original = ledger(rows)
            self.assertEqual(original[3,35]["audit"]["matched"][0][0],33)
            for t in (2, 3):
                cutoff = time_at(t)
                # Replace every future usage value, change future family information,
                # and remove most of one job's outcome (it still needs an issue record).
                twin = []
                for r in rows:
                    if r["kind"] == "usage" and r["payload"]["end_time"] > cutoff:
                        if r["collection_id"] == 33:
                            continue
                        r = dict(r, payload=dict(r["payload"], cpu=seed))
                    twin.append(r)
                twin.append(row(35,"collection",time=cutoff+1,user="changed",
                                collection_logical_name="new"))
                changed = ledger(twin)
                for ident in (33,35):
                    before, after = original[t,ident], changed[t,ident]
                    for key in ("issued", "grid"):
                        self.assertEqual(before[key], after[key])
                    self.assertEqual({k:v for k,v in before["audit"].items() if not k.startswith("O_")},
                                     {k:v for k,v in after["audit"].items() if not k.startswith("O_")})
                    self.assertEqual({k:v for k,v in before["policy"].items() if k != "O"},
                                     {k:v for k,v in after["policy"].items() if k != "O"})
                    if t == 2:
                        self.assertEqual(before["issued"]["E"], before["issued"]["P"])
                        self.assertEqual(before["policy"]["E"], before["policy"]["P"])
                        self.assertEqual(before["audit"]["starts"]["E"], before["audit"]["starts"]["P"])
                self.assertEqual(changed[t,33]["disposition"], "attrition")
                self.assertEqual(changed[t,33]["scores"], {})

    def test_matured_window_does_not_change_issues(self):
        cutoff = time_at(3)
        rows = fixture(12)
        for t,kind in [(cutoff-WINDOW//2,3),(cutoff+WINDOW//2,4)]:
            rows.append(row(35,"instance",time=t,type=kind,machine_id=4,instance_index=99))
        def replay_with(cpu):
            window = row(35,"usage",start_time=cutoff-WINDOW//2,end_time=cutoff+WINDOW//2,
                         machine_id=4,instance_index=99,cpu=cpu)
            issues = []
            _,records,_ = replay(load_rows(rows+[window]),issue_archive=issues.append)
            return issues,{(t,i):r for t,_,i,r in records}
        issues,low = replay_with(0)
        changed,high = replay_with(10)
        self.assertEqual(issues,changed)
        self.assertEqual(low[3,35].policy["E"],high[3,35].policy["E"])
        before,after = low[2,35],high[2,35]
        self.assertEqual(before.vector,after.vector)
        self.assertEqual(before.close_scores,after.close_scores)
        self.assertEqual(after.result["E"].hits,before.result["E"].hits+1)
        entry = ledger_entry("a",35,after,True,"pilot")
        self.assertEqual(entry["excluded_at_close_us"],WINDOW//2)
        self.assertAlmostEqual(entry["issued_scores"]["E"]["time"]-
                               entry["close_time_scores"]["E"]["time"],1/24)

    def test_unordered_shards_and_reproducible_files(self):
        records = fixture(23)
        start = time_at(4)-WINDOW//2
        records.extend([row(35,"instance",time=start,type=3,instance_index=99,machine_id=1),
                        row(35,"usage",start_time=start,end_time=start+WINDOW,
                            instance_index=99,machine_id=1,cpu=2)])
        # Match the exporter's TO_JSON_STRING and BigQuery stringified int64 IDs.
        for r in records:
            r.update(payload=json.dumps(r["payload"]), collection_id=str(r["collection_id"]))
        expected = ledger(records)
        with TemporaryDirectory() as tmp:
            directory = Path(tmp)
            shards = [directory/f"part-{i}" for i in range(2)]
            for i,path in enumerate(shards):
                path.write_text("".join(json.dumps(r)+"\n" for r in records[i::2]))
            outputs = []
            for seed in (3,91):
                out = directory/str(seed)
                subprocess.run([sys.executable, Path(__file__).with_name("run.py"),
                                "--input", *shards, "--out", out, "--draws","8"],
                               check=True, env=dict(os.environ, PYTHONHASHSEED=str(seed)))
                outputs.append({f.name:f.read_bytes() for f in out.iterdir()})
            self.assertEqual(*outputs)
            summary = json.loads(outputs[0]["summary.json"])
            sensitivity = summary["close_time_only"]
            self.assertEqual(sensitivity["excluded_us"], WINDOW//2)
            primary = summary["comparisons"]["P"]["totals"]["a"]
            close = sensitivity["comparisons"]["P"]["totals"]["a"]
            self.assertAlmostEqual(primary["instance_time"]-close["instance_time"],1/24)
            self.assertEqual(primary["instance_hours"]-close["instance_hours"],1)
            entries = [json.loads(line) for line in outputs[0]["ledger.ndjson"].splitlines()]
            self.assertEqual(len(entries), 4)
            self.assertEqual({(e["issue"],e["id"]) for e in entries},
                             {(time_at(t),i) for t,i in expected})
            for e in entries:
                t = 2 if e["issue"] == time_at(2) else 3
                self.assertEqual(e["issued"], expected[t,e["id"]]["issued"])
                self.assertEqual(set(e["issued"]), set(METHODS))
                self.assertEqual(set(e["issued_scores"]), set(METHODS))
                self.assertEqual(e["audit"]["seen_in_alloc"], e["id"] % 3 != 0)
                if t == 2:
                    self.assertEqual(e["issued_scores"]["E"], e["issued_scores"]["P"])
                self.assertEqual(set(e["audit"]["starts"]), set(METHODS))
                self.assertEqual(set(e["grid"]), {str(p) for p in GRID})
                self.assertEqual(set(e["scores"]), set(e["grid"]))
                for schedule in [*e["grid"].values(), *e["issued"].values()]:
                    hours = [h for h,x in schedule]
                    self.assertEqual(hours, sorted(set(hours)))
                    self.assertEqual(hours[0], 0)
                    self.assertLess(hours[-1], 168)

    def test_overlap_straddling_report_close(self):
        cutoff = time_at(2)
        for shift in (1, WINDOW//2, WINDOW-1):
            job = load_rows([row(1,"instance",time=0,type=3,machine_id=1,
                                 instance_index=0,request_cpu=.1)])["a",1]
            job.windows[0].add((cutoff-WINDOW, cutoff, 1, .2, 1))
            job.windows[0].add((cutoff-shift, cutoff-shift+WINDOW, 1, .3, 1))
            # Only the first report has closed at cutoff. By the next close
            # the crossing row is known to conflict with its predecessor.
            self.assertAlmostEqual(week(job,1).exposure, 1/12)
            self.assertEqual(week(job,2).exposure, 0)

    def test_exposure_under_duplicate_and_invalid_rows(self):
        for seed in range(12):
            rng = random.Random(seed)
            rows = []
            expected = 0
            for inst in range(2):
                host = inst + 1
                request = .5 if not seed%2 else .5 + inst
                rows.append(row(1,"instance",time=0,type=3,machine_id=host,
                                instance_index=inst,request_cpu=request))
                for step in range(30):
                    start = ORIGIN + step*WINDOW
                    if step == 10:
                        rows.append(row(1,"instance",time=start,type=4,machine_id=host,instance_index=inst))
                    if step == 11:
                        host += 100
                        rows.append(row(1,"instance",time=start,type=3,machine_id=host,instance_index=inst))
                    mode = rng.choice(("zero","missing","short","wrong","overlap","good"))
                    if mode == "missing":
                        continue
                    usage = row(1,"usage",start_time=start,end_time=start+WINDOW-(mode=="short"),
                                machine_id=host+(mode=="wrong"),instance_index=inst,
                                cpu=0 if mode=="zero" else .2)
                    rows.extend([usage,usage])
                    if mode == "overlap":
                        rows.append(dict(usage,payload=dict(usage["payload"],cpu=None)))
                    expected += step != 10 and mode in ("zero","good")
            rng.shuffle(rows)
            job = load_rows(rows)["a",1]
            self.assertEqual(initial(job,ORIGIN), None if seed%2 else .5)
            measured = week(job,0)
            self.assertAlmostEqual(measured.exposure,expected/12)
            self.assertAlmostEqual(sum(d for _,_,_,d in measured.pieces),expected/12)
            self.assertLessEqual(measured.exposure,measured.running)
            job.events[0].add((ORIGIN,10,1,1,.5))
            self.assertIsNone(initial(job,ORIGIN))
            self.assertGreater(week(job,0).audit["unknown_state_us"],0)


class ReviewProperties(unittest.TestCase):
    def test_preselection_audit(self):
        from contextlib import closing
        from spool import Spool
        from trace import HOUR
        def usage(inst, start, length=WINDOW, cpu=.2):
            return row(1,"usage",instance_index=inst,machine_id=1,
                       start_time=start,end_time=start+length,cpu=cpu)
        event=row(1,"instance",instance_index=0,time=0,machine_id=1,type=3,request_cpu=.1)
        raw=[event,event,usage(0,ORIGIN),usage(0,ORIGIN),usage(1,ORIGIN),usage(0,ORIGIN+WINDOW,0),
             usage(0,ORIGIN+2*WINDOW,100),usage(0,ORIGIN+3*WINDOW,cpu=None),
             usage(0,ORIGIN+4*WINDOW),usage(0,ORIGIN+4*WINDOW+1)]
        disk=Spool(':memory:',raw)
        with closing(disk.db):
            for job in (load_rows(raw)['a',1],next(disk.items_for('a'))[1]):
                w=week(job,0)
                a=w.audit
                self.assertEqual((a['input_rows'],a['input_us']), (8,6*WINDOW+100))
                self.assertEqual((a['duplicate_rows'],a['outside_episode'],a['nonpositive_rows'],
                                  a['wrong_duration_rows'],a['invalid_cpu_rows'],a['overlap_rows'],
                                  a['accepted_rows']), (1,1,1,1,1,2,1))
                self.assertEqual(a['duplicate_event_rows'],1)
                self.assertEqual(sum(a[k+'_us'] for k in ('accepted','duplicate','outside_episode',
                    'wrong_duration','invalid_cpu','overlap','late')),a['input_us'])
                self.assertAlmostEqual(w.exposure,WINDOW/HOUR)
                self.assertFalse(w.usable)

    def test_input_only_donor_and_exposure(self):
        from unittest.mock import patch
        from contextlib import closing
        from spool import Spool
        from diagnostics import diagnostics
        from trace import HOUR
        raw=[]
        # All three jobs run half an hour each day. Job 3 has no running time
        # on the last history day, but all its running time was measured.
        for i in (1,2,3):
            raw.append(row(i,"collection",time=0,user='team',collection_logical_name=str(i),
                           vertical_scaling=i))
            for day in range(28):
                if i==3 and day==20:
                    continue
                t=ORIGIN+day*24*HOUR
                for event,when in [(3,t),(4,t+HOUR//2)]:
                    raw.append(row(i,"instance",time=when,type=event,instance_index=0,machine_id=1,request_cpu=.2))
                for n in range(6):
                    raw.append(row(i,"usage",start_time=t+n*WINDOW,end_time=t+(n+1)*WINDOW,
                                   instance_index=0,machine_id=1,cpu=i/10))
        raw.append(row(1,"collection",time=time_at(2)+1,user='team',collection_logical_name='1',vertical_scaling=7))
        disk=Spool(':memory:',raw)
        with closing(disk.db), patch('run.score',side_effect=AssertionError):
            d=diagnostics(disk.items_for,'a',True)['a']
        target,donor=d['jobs'][1],d['jobs'][3]
        self.assertTrue(donor['closed'])
        self.assertFalse(donor['update'])
        self.assertEqual(target['unrelated'],1)
        self.assertEqual([target['issues'][t]['vertical_scaling'] for t in (2,3)],[1,7])
        self.assertEqual(target['issues'][3]['distinct'],1)
        self.assertEqual((target['weeks'][3]['instance_hours'],target['weeks'][3]['observed_us']),(7,7*HOUR//2))
        self.assertEqual(d['paired_job_share'],.5)
        self.assertAlmostEqual(d['paired_cpu_share'],.25)
        issues=[]
        replay(load_rows(raw),issue_archive=issues.append)
        abstention=next(e for e in issues if e['id']==3 and e['issue']==time_at(3))
        self.assertEqual(abstention['action'],'abstain')
        self.assertEqual(abstention['retained']['P'],.3)

    def test_cyclic_funnel_and_missing_report(self):
        """Execute the funnel graph, frontier step and donor counts on SQLite."""
        import sqlite3
        from contextlib import closing
        from render_sql import render
        from trace import identities
        sql=render('eligibility_funnel','a')
        def between(start,end):
            return sql.split(start,1)[1].split(end,1)[0]
        metadata=[(1,2,'one','a'),(1,3,'one','a'),(2,3,'two','b'),(3,1,'three','c'),
                  (4,0,'four','d'),(5,0,'four','d'),(6,0,'six',None),(6,0,None,'z')]
        jobs=load_rows([row(i,'collection',time=0,user=u,collection_logical_name=n,
                            parent_collection_id=p) for i,p,u,n in metadata])
        with closing(sqlite3.connect(':memory:')) as db:
            db.create_function('IF',3,lambda b,x,y:x if b else y)
            db.execute('create table collections(collection_id,parent_collection_id,user,collection_logical_name,collection_type,time)')
            db.executemany('insert into collections values (?,?,?,?,0,0)',metadata)
            graph=between('CREATE TEMP TABLE edges AS','WHILE EXISTS').replace(
                '`google.com:google-cluster-data.clusterdata_2019_a.collection_events`','collections').replace('UNION DISTINCT','UNION')
            db.executescript('create temp table edges as '+graph)
            step=between('TEMP TABLE improved AS',';')
            while True:
                changes=db.execute(step).fetchall()
                if not changes:
                    break
                db.execute('delete from frontier')
                db.executemany('insert into frontier values (?,?)',changes)
                db.executemany('update families set family=? where collection_id=?',[(f,i) for i,f in changes])
            actual=dict(db.execute('select * from families'))
            keys=identities(jobs,'a',time_at(3))
            self.assertEqual({i:actual.get(i,i) for i in keys},{i:v[1] for i,v in keys.items()})
            # Drop only BigQuery's array-valued scaling/alloc columns, unused here.
            meta=between('), meta AS (','), reports AS').split('    ARRAY_AGG')[0].rstrip().rstrip(',')
            meta=meta.replace('COUNTIF(', 'SUM(')+' FROM collections GROUP BY collection_id'
            db.execute('create table meta as '+meta)
            db.execute('create table reports(collection_id,next_history)')
            db.executemany('insert into reports values (?,1)',[(i,) for i in range(1,8)])
            donors=between('), donors AS (','), support AS').replace('m.* EXCEPT(collection_id)','m.usr,m.logical')
            db.execute('create table donors as '+donors)
            support=between('), support AS (','), metrics AS').replace('COUNTIF(identifiable)','SUM(identifiable)')
            counts={i:(u,r) for i,eligible,u,r in db.execute(support)}
            self.assertEqual(counts,{1:(0,0),2:(2,0),3:(2,0),4:(2,1),5:(2,1),6:(0,0),7:(0,0)})

    def test_sql_ticks_windows_and_coverage(self):
        import sqlite3
        from contextlib import closing
        from render_sql import render
        sql=render('eligibility_funnel','a')
        def cte(name,next_name):
            return sql.split(name+' AS (\n',1)[1].split('\n),\n'+next_name+' AS',1)[0]
        with closing(sqlite3.connect(':memory:')) as db:
            db.create_function('IS_INF',1,lambda x: False)
            db.create_function('IS_NAN',1,lambda x: False)
            db.execute('create table events(collection_id,instance_index,time,machine_id,type,missing_type,request_cpu)')
            db.executemany('insert into events values (1,0,?,1,3,0,?)',[(0,1),(10,.1),(10,.2)])
            ticks=cte('ticks','states').replace('ANY_VALUE','MIN').replace('COUNTIF','SUM')
            self.assertEqual([r[3] for r in db.execute(ticks)],[0,1])
            db.execute('create table raw_usage(collection_id,instance_index,machine_id,start_time,end_time,cpu,sample_rate)')
            t=time_at(1)
            db.execute('insert into raw_usage values (1,0,1,?,?,.1,1)',(t-WINDOW//2,t+WINDOW//2))
            db.execute('create table weeks(w,lo,hi)')
            db.executemany('insert into weeks values (?,?,?)',[(i,time_at(i),time_at(i+1)) for i in (0,1)])
            db.execute('create table episodes(collection_id,instance_index,machine_id,lo,hi)')
            db.execute('insert into episodes values (1,0,1,?,?)',(ORIGIN,time_at(2)))
            db.execute('create table ordered_usage as '+cte('ordered_usage','valid_usage'))
            accepted=db.execute(cte('valid_usage','running')).fetchall()
            self.assertEqual([(r[7],r[4]-max(r[3],r[8])) for r in accepted],[(1,WINDOW//2)])
            cond=sql.split('c.* EXCEPT(w,collection_id), COALESCE(',1)[1].split(',FALSE)',1)[0]
            for r,o,expected in [(0,0,0),(1,0,0),(1,1,1),(10,9,1),(11,9,0)]:
                actual,=db.execute('select '+cond+' from (select ? as observed_us) c,(select ? as running_us) r',(o,r)).fetchone()
                self.assertEqual(actual,expected)

    def test_original_decimal_and_last_close(self):
        from contextlib import closing
        from decimal import Decimal
        from diagnostics import diagnostics
        from policies import rounded
        from spool import Spool
        raw=[row(1,'instance',time=0,type=3,machine_id=1,instance_index=0,request_cpu=.1)]
        for t in (ORIGIN,time_at(4)-WINDOW//2):
            r=row(1,'usage',start_time=t,end_time=t+WINDOW,machine_id=1,instance_index=0,cpu='VALUE')
            r['payload']=json.dumps(r['payload']).replace('"VALUE"','0.200000000000000001')
            raw.append(r)
        disk=Spool(':memory:',raw)
        with closing(disk.db):
            for job in (next(disk.items_for('a'))[1],load_rows(raw)['a',1]):
                x=week(job,0).peaks[0,0]
                self.assertEqual(x,Decimal('0.200000000000000001'))
                self.assertEqual(rounded(x),.2001)
            d=diagnostics(disk.items_for,'a')['a']['jobs'][1]
            self.assertEqual(d['outside_closes'],dict(input_rows=1,input_us=WINDOW,before_final_close_us=WINDOW//2))

    def test_persisted_issue_survives_close_failure(self):
        from unittest.mock import patch
        import run
        raw=fixture(2)
        with TemporaryDirectory() as tmp:
            directory=Path(tmp)
            source=directory/'input'
            source.write_text(''.join(json.dumps(r)+'\n' for r in raw))
            def fail(job,t,**options):
                if t==2:
                    raise RuntimeError('failed scoring')
                return week(job,t,**options)
            with patch('sys.argv',['run.py','--input',str(source),'--out',tmp]),patch.object(run,'week',side_effect=fail):
                with self.assertRaisesRegex(RuntimeError,'failed scoring'):
                    run.main()
            issues=[json.loads(line) for line in (directory/'issues.ndjson').read_text().splitlines()]
            self.assertEqual(len(issues),1)
            self.assertEqual(len(issues[0]['grid']),12)
            self.assertEqual((directory/'closes.ndjson').read_text(),'')

    def test_manifest_population_and_sealed_cli(self):
        from collections import Counter
        from unittest.mock import patch
        import run
        raw=fixture(4)
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            source=root/'shards'
            manifest=root/'counts'
            counts={}
            with source.open('w') as out:
                for cell in 'bcdefgh':
                    counts[cell]=dict(Counter(r['kind'] for r in raw))
                    for r in raw:
                        print(json.dumps(dict(r,cell=cell)),file=out)
            manifest.write_text(json.dumps(counts))
            def invoke(dest,*flags):
                args=['run.py','--phase','confirm','--manifest',str(manifest),'--input',str(source),
                      '--out',str(dest),'--draws','4',*flags]
                with patch('sys.argv',args):
                    run.main()
            sealed=root/'sealed'
            with patch('run.score',side_effect=AssertionError):
                invoke(sealed,'--diagnostics-only')
            self.assertEqual([p.name for p in sealed.iterdir()],['diagnostics.json'])
            diagnostics=json.loads((sealed/'diagnostics.json').read_text())
            self.assertEqual(diagnostics['c']['development_eligible'],4)
            scored=root/'scored'
            invoke(scored)
            summary=json.loads((scored/'summary.json').read_text())
            self.assertEqual(summary['development'],{'b':4,'c':4})
            self.assertEqual(set(summary['comparisons']['P']['totals']),set('defgh'))
            counts['c']['usage']+=1
            manifest.write_text(json.dumps(counts))
            with self.assertRaisesRegex(ValueError,'manifest'):
                invoke(root/'truncated')

    def test_extract_preserves_raw_job_population(self):
        import sqlite3
        from contextlib import closing
        from render_sql import render
        # Execute each exported source population predicate independently of
        # BigQuery's JSON/STRUCT serializer.
        sql=render('extract_cohort','a')
        with closing(sqlite3.connect(':memory:')) as db:
            for table in ('instance_usage','instance_events','collection_events'):
                physical='`google.com:google-cluster-data.clusterdata_2019_a.'+table+'`'
                self.assertEqual(sql.count(physical),1)
                tail=sql.split('FROM '+physical,1)[1].split('UNION ALL',1)[0]
                db.execute('create table '+table+'(collection_id,collection_type,time,start_time,end_time)')
                db.executemany('insert into '+table+' values (?, ?,0,?,?)',
                               [(1,0,ORIGIN,ORIGIN),(1,0,ORIGIN,ORIGIN),(2,1,ORIGIN,ORIGIN),
                                (3,0,time_at(4)-1,time_at(4)+1)])
                ids=db.execute('select collection_id from '+table+tail).fetchall()
                self.assertEqual(ids,[(1,),(1,),(3,)])
