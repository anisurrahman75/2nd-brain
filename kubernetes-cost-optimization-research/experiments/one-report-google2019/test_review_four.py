"""Review regressions on generated data and temporary directories."""
import json
import unittest
from contextlib import closing
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import cell_bundle
import memory_sensitivities as sensitivity
import run
from policies import kernel
from resources import CPU, MEMORY, development_profiles
from synthetic import row
from test_properties import fixture
from trace import initial, time_at


class ReviewFour(unittest.TestCase):
    def test_sparse_kernel(self):
        self.assertEqual(kernel([(1,(0,False)),(10,(11,False))],(12,False),.99,.001),10)

    def test_cpu_grid_order(self):
        self.assertEqual(development_profiles([dict(second=[24,1])],CPU)[0].second,(1,24))

    def test_present_invalid_request(self):
        for profile in (CPU,MEMORY):
            with self.subTest(resource=profile.name), TemporaryDirectory() as tmp:
                rows = [row(2,"instance",instance_index=0,time=i,type=3,machine_id=3,request_cpu=v)
                        for i,v in enumerate((.5,"NaN"))]
                spool = run.Spool(Path(tmp)/"rows",rows)
                with closing(spool.db):
                    _,job = next(spool.items_for("a"))
                    self.assertIsNone(initial(job,time_at(2)))

    def test_direct_analysis_freeze(self):
        for cell in "defgh":
            with patch("protocol.verify_freeze",side_effect=ValueError("sealed")), self.assertRaisesRegex(ValueError,"sealed"):
                sensitivity.analyze(cell,Path("absent"),None,"expected")

    def test_restore_checks_expected_staged_digest(self):
        with TemporaryDirectory() as tmp, patch.object(cell_bundle,"verify",return_value="B"):
            source = Path(tmp)/"source"
            source.mkdir()
            dest = Path(tmp)/"dest"
            with self.assertRaises(ValueError):
                cell_bundle.publish(dest,"a",source,expected="A")
            self.assertFalse(dest.exists())

    def test_split_and_fixed_reference(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg,src = root/"cfg",root/"rows"
            cfg.write_text('[{},{"second":[24]}]')
            rows = fixture(12)
            for r in rows:
                if r["kind"]=="collection":
                    r["payload"]["collection_logical_name"] = str(r["collection_id"])
            def sweep(rows):
                donors = {}
                decide = run.decide
                def track(ident,*args):
                    policy,meta = decide(ident,*args)
                    donors[ident] = meta["matched"]
                    return policy,meta
                src.write_text("".join(json.dumps(r)+"\n" for r in rows))
                with patch.object(run,"decide",side_effect=track):
                    run.main(["--fixture-input",str(src),"--configs",str(cfg),"--out",tmp,"--draws","2"])
                return json.loads((root/"tuning.json").read_text()),donors
            base,donors = sweep(rows)
            metadata = next(r["payload"] for r in rows if r["kind"]=="collection" and r["collection_id"]==34)
            changed = [r for r in rows if r["collection_id"]%2==0]
            changed.append(row(35,"collection",time=0,user=metadata["user"],
                               collection_logical_name=metadata["collection_logical_name"],parent_collection_id=36))
            twin,new_donors = sweep(changed)
            self.assertEqual(donors,new_donors)
            self.assertEqual(donors[34][0][0],36)
            self.assertEqual(base["input_sha256"],twin["input_sha256"])
            self.assertEqual(base["summaries"],twin["summaries"])
            first,second = (s["fixed"]["cpu"] for s in base["summaries"])
            for key in ("registered_P","original","observed_us","weeks"):
                self.assertEqual(first[key],second[key])
            self.assertEqual(first["trial_E"],base["summaries"][0]["comparison"]["totals"]["a"]["method_R"])

    def test_sensitivity_close_time_and_carried_changes(self):
        from trace import ORIGIN, WINDOW, HOUR
        from policies import Forecast
        from copy import deepcopy
        rows = []
        cutoff = time_at(3)
        for day in range(28):
            end = ORIGIN + (day+1)*24*HOUR
            start = end-12*WINDOW
            rows.append(row(2,"instance",instance_index=0,time=start,type=3,machine_id=1,request_cpu=2))
            rows.append(row(2,"instance",instance_index=0,time=end,type=4,machine_id=1))
            for t in range(start,end,WINDOW):
                rows.append(row(2,"usage",instance_index=0,machine_id=1,start_time=t,end_time=t+WINDOW,
                                cpu=3 if t+WINDOW==cutoff else 1,page_cache_memory=0))
        def replay(rows):
            issued = []
            def forecast(history,t,zone):
                f = Forecast(history,t,zone,MEMORY)
                issued.append(f.schedule((1,1)))
                return f
            with TemporaryDirectory() as tmp, patch.object(sensitivity,"PROFILE",MEMORY), patch.object(
                    sensitivity,"execute",side_effect=["{}","0"]), patch.object(
                    sensitivity,"local_rows",return_value=rows), patch.object(sensitivity,"Forecast",forecast):
                report = sensitivity.cache_replay(Path(tmp),Path(tmp),"a")
            return issued,report
        # At entry the fixture's trace is between placements. Issue from a
        # running replica at day 14 and allow its observed path to continue.
        rows.append(row(2,"instance",instance_index=1,time=time_at(2),type=3,machine_id=9,request_cpu=2))
        rows.append(row(2,"instance",instance_index=1,time=time_at(2)+1,type=4,machine_id=9))
        first,base = replay(rows)
        self.assertEqual(base["matched_job_weeks"],2)
        flat = deepcopy(rows)
        for r in flat:
            if r["kind"]=="usage":
                r["payload"]["cpu"] = 1
        _,flat_report = replay(flat)
        self.assertEqual(flat_report["grid_totals"]["peak"][str((.95,1.0))]["changes"],1)
        twin = deepcopy(rows)
        high = next(r for r in twin if r["kind"]=="usage" and r["payload"]["end_time"]==cutoff)
        high["payload"]["disposition"] = "overlap"
        twin.append(dict(high,payload=dict(high["payload"],start_time=cutoff-WINDOW+1,end_time=cutoff+1)))
        after,changed = replay(twin)
        self.assertEqual(first,after)
        self.assertEqual(base["coverage"]["peak"]["observed_us"]-
                         changed["coverage"]["peak"]["observed_us"],WINDOW)

    def test_compact_final_records(self):
        from trace import load_rows
        result = run._replay_cohort(load_rows(fixture(12)),[CPU],"a","a",0,None,None,{},
                                    False,False,False,compact=True)
        self.assertTrue(result[0][1])
        for _,_,_,rec in result[0][1]:
            self.assertFalse(hasattr(rec,"ends"))
            self.assertEqual(set(rec.result),{"P","E","matched","refresh"})

    def test_registered_cli_bytes(self):
        from test_memory import child
        for resource,digest in (("cpu","168308a47da675f85c19261f226f940f8cd792eeb36087e0f49a0398982f45c1"),
                                ("memory","c3e4f92e74e6d351cf1d0843d3e69a0f2e7be524a1c0ef99262d7dec1add182a")):
            child(f"""
                from test_review_four import *
                with TemporaryDirectory() as tmp:
                    src = Path(tmp)/'rows'
                    src.write_text(''.join(json.dumps(r)+'\\n' for r in fixture(12)))
                    run.main(['--fixture-input',str(src),'--out',tmp,'--draws','3'])
                    assert sha256((Path(tmp)/'ledger.ndjson').read_bytes()).hexdigest()=={digest!r}
            """,resource)

    def test_joint_cache_missing_exposure_is_charged(self):
        from collections import Counter
        from types import SimpleNamespace
        import tuning
        rows = fixture(12)
        removed = False
        for r in rows:
            if r["kind"]=="usage":
                p = r["payload"]
                p["page_cache_memory"] = 0
                if p["start_time"]>=time_at(3):
                    if r["collection_id"]==34 or r["collection_id"]==36 and not removed:
                        p["page_cache_memory"] = None
                        removed |= r["collection_id"]==36
        counts = {"a":dict(Counter(r["kind"] for r in rows))}
        configs = [{},{"joint":True,"memory":{"observation":"without_cache"}}]
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"passed.json").write_text("{}")
            digest = sha256()
            jobs = run.Spool(root/"cpu.db",tuning.input_hash(tuning.partition(rows,"even",counts),digest))
            args = SimpleNamespace(split="even",out=root,draws=3,pdt=False,shorter=False,full_hours=False,
                                   memory_extraction=[root],tuning_log=None)
            def selected(*args,**kwargs):
                self.assertTrue(kwargs["even_only"])
                return (r for r in rows if r["collection_id"]%2==0)
            with closing(jobs.db), patch("protocol.audit_dir",return_value=root), patch.object(
                    tuning,"memory_snapshots",return_value=({"a":root},counts)), patch.object(
                    tuning,"local_rows",side_effect=selected), patch.object(sensitivity,"cache_counts",
                    return_value={}), patch.object(sensitivity,"oom_proxy",return_value={}):
                tuning.sweep(jobs,configs,tuning.parse_configs(configs),counts,args,True,digest.hexdigest(),{},root,
                             run._replay_cohort)
            report = json.loads((root/"tuning.json").read_text())
            single,joint = report["summaries"]
            for resource in ("cpu","memory"):
                first,second = (s["fixed"][resource] for s in (single,joint))
                self.assertEqual(second["weeks"],2)
                self.assertEqual(second["fallback_weeks"],1)
                for key in ("registered_P","original","observed_us"):
                    self.assertEqual(first[key],second[key])
                self.assertEqual(second["harms"]["E"]["instance_hours"],first["harms"]["P"]["instance_hours"])
            self.assertGreater(joint["fixed"]["memory"]["trial_missing_us"],joint["fixed"]["cpu"]["trial_missing_us"])
            self.assertEqual(joint["reserved_objective"],joint["fixed"]["cpu"]["trial_E"]+
                             .5*joint["fixed"]["memory"]["trial_E"])
            eligible = [i for i,s in enumerate(report["summaries"]) if s["eligible_to_rank"]]
            self.assertEqual(report["ranking"],sorted(eligible,key=lambda i:report["summaries"][i]["reserved_objective"]))

    def test_episode_query_counts_empty_and_crossing(self):
        import sqlite3
        with closing(sqlite3.connect(":memory:")) as db:
            db.row_factory = sqlite3.Row
            db.executescript("""
                create table saved_episodes(collection_id,instance_index,machine,episode_start,episode_end);
                insert into saved_episodes values (2,0,1,0,10),(2,0,1,10,20),(2,0,1,20,30),(2,0,1,30,40);
                create table windows(collection_id,instance_index,machine_id,episode_start,episode_end,
                    start_time,end_time,peak,assigned_memory,terminal_known,terminal_type,terminal_time);
                insert into windows values (2,0,1,0,10,8,12,1,1,1,5,10),
                    (2,0,1,10,20,12,15,1,0,1,5,20),(2,0,1,30,40,31,36,1,1,1,5,40);
            """)
            db.create_function("isfinite",1,lambda x:x is not None)
            def query(sql,work):
                # Run the relational query unchanged apart from file I/O and
                # DuckDB's countif aggregate spelling.
                sql = sql.removeprefix("COPY (").split(") TO '/dev/stdout'")[0]
                sql = sql.replace("read_parquet('w')","windows").replace("read_parquet('e')","saved_episodes")
                sql = sql.replace("countif(","sum(")
                return "\n".join(json.dumps(dict(r)) for r in db.execute(sql))
            with patch.object(sensitivity,"snapshot_query",side_effect=query):
                report = sensitivity.oom_proxy(Path("w"),Path("."),"a",episodes=Path("e"))
            self.assertEqual(report["no_index_reasons"],{"no_valid_assignment":1,"no_contained_window":2})
            self.assertEqual(report["without_index_window"],3)
            self.assertEqual(report["high"]["events"],1)

    def test_original_request_inside_observed_window(self):
        from fractions import Fraction
        from trace import WINDOW, HOUR, load_rows, week
        from tuning_reference import original_request
        t = time_at(3)
        rows = [row(2,"instance",instance_index=0,machine_id=1,type=3,time=t,request_cpu=2),
                row(2,"instance",instance_index=0,machine_id=1,type=10,time=t+WINDOW//2,request_cpu=4),
                row(2,"usage",instance_index=0,machine_id=1,start_time=t,end_time=t+WINDOW,cpu=1)]
        job = load_rows(rows)["a",2]
        self.assertEqual(original_request(job,week(job,3,matured=True)),(Fraction(3*WINDOW,HOUR),0))
        rows[1]["payload"]["request_cpu"] = "NaN"
        job = load_rows(rows)["a",2]
        self.assertEqual(original_request(job,week(job,3,matured=True)),(Fraction(WINDOW,HOUR),WINDOW//2))
