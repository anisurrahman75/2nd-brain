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
                    self.assertEqual({k:v for k,v in before["audit"].items() if k != "O_start"},
                                     {k:v for k,v in after["audit"].items() if k != "O_start"})
                    self.assertEqual({k:v for k,v in before["policy"].items() if k != "O"},
                                     {k:v for k,v in after["policy"].items() if k != "O"})
                    if t == 2:
                        self.assertEqual(before["issued"]["E"], before["issued"]["P"])
                        self.assertEqual(before["policy"]["E"], before["policy"]["P"])
                        self.assertEqual(before["audit"]["starts"]["E"], before["audit"]["starts"]["P"])
                self.assertEqual(changed[t,33]["disposition"], "attrition")
                self.assertEqual(changed[t,33]["scores"], {})

    def test_unordered_shards_and_reproducible_files(self):
        records = fixture(23)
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
