"""Group unordered export shards on local disk. Fetch usage one instance-week at a time."""
from collections import Counter
import json
import math
import sqlite3
from decimal import Decimal
from functools import lru_cache

from trace import WINDOW, Job, instance_event, load_rows, number


class StoredJob(Job):
    def __init__(self, db, cell, ident, observation="peak"):
        super().__init__()
        self.observation = observation
        self.db = db
        self.key = (cell, ident)

    def instances(self):
        usage = self.db.execute("select instance from instances where cell=? and id=?", self.key)
        return self.events.keys() | {i for i, in usage}

    def readings(self, instance, after, through, matured=False, shorter=False):
        extra = ", cache_value, cache_linked" if self.observation != "peak" else ""
        query = f"""select coalesce(start, finish-?), finish, machine, cpu, rate{extra} from usage
                   where stream=(select rowid from instances where cell=? and id=? and instance=?)
                   and finish>? and finish<=?"""
        if matured:
            query += " and disposition >= " + ("1" if shorter else "2")
        rows = self.db.execute(query + " order by finish,seq", (WINDOW, *self.key, instance, after, through))
        if self.observation == "peak":
            counts = Counter((s,e,m,None if cpu is None else Decimal(cpu),rate) for s,e,m,cpu,rate in rows)
        else:
            counts = Counter()
            self.cache_values = {}
            for s,e,m,cpu,rate,value,linked in rows:
                window = (s,e,m,None if cpu is None else Decimal(cpu),rate)
                counts[window] += 1
                if window in self.cache_values and self.cache_values[window] != (value,linked):
                    value = None
                self.cache_values[window] = value,linked
        self.multiplicities = {(instance,r):n for r,n in counts.items() if n>1}
        return counts.keys()


class Spool:
    def __init__(self, path, rows, observation="peak"):
        self.observation = observation
        self.db = sqlite3.connect(path)
        try:
            # Disposable database, rebuilt from the input after any interruption.
            self.db.execute("pragma journal_mode=off")
            self.db.execute("pragma cache_size=-8192")
            self.db.executescript("""
                create table usage(stream integer, finish integer,
                    seq integer, start integer, machine integer, cpu text, rate real, disposition integer,
                    primary key(stream,finish,seq)) without rowid;
                create table events(cell text, id integer, seq integer, instance integer, time integer,
                    type integer, machine integer, missing integer, request real,
                    primary key(cell,id,seq)) without rowid;
                create table metadata(cell text, id integer, seq integer, payload text,
                    primary key(cell,id,seq)) without rowid;
                create table instances(cell text,id integer,instance integer,
                    unique(cell,id,instance));
            """)
            if observation != "peak":
                self.db.execute("alter table usage add column cache_value text")
                self.db.execute("alter table usage add column cache_linked integer")
            self.counts = Counter()
            self.ids = set()
            # Wide source IDs occur once per instance. The bounded cache also
            # handles exports that interleave several instances in each shard.
            @lru_cache(maxsize=16384)
            def stream_id(cell, ident, instance):
                key = cell, ident, instance
                self.db.execute("insert or ignore into instances values (?,?,?)", key)
                return self.db.execute(
                    "select rowid from instances where cell=? and id=? and instance=?", key
                ).fetchone()[0]

            def entries():
                for seq, row in enumerate(rows):
                    cell, ident, kind = row["cell"], int(row["collection_id"]), row["kind"]
                    self.ids.add((cell, ident))
                    self.counts[cell,kind] += 1
                    payload = row["payload"]
                    if kind == "collection":
                        if not isinstance(payload, str):
                            payload = json.dumps(payload, separators=(",", ":"))
                        self.db.execute("insert into metadata values (?,?,?,?)",
                                        (cell, ident, seq, payload))
                        continue
                    f = json.loads(payload, parse_float=str) if isinstance(payload, str) else payload
                    if kind == "instance":
                        instance, event = instance_event(f)
                        if event[-1] is not None and math.isnan(event[-1]):
                            event = (*event[:-1], "NaN")
                        self.db.execute("insert into events values (?,?,?,?,?,?,?,?,?)",
                                        (cell, ident, seq, instance, *event))
                        continue
                    if kind != "usage":
                        raise ValueError(f"Unknown record type {kind}")
                    stream = stream_id(cell, ident, int(f["instance_index"]))
                    start, finish = int(f["start_time"]), int(f["end_time"])
                    disposition = 2 if f.get("disposition","accepted")=="accepted" else int(bool(f.get("shorter_valid")))
                    cpu = f.get("cpu")
                    record = (stream, finish, seq, None if finish-start == WINDOW else start,
                           number(f.get("machine_id"), int),
                           None if cpu is None else str(cpu), number(f.get("sample_rate"), float), disposition)

                    if observation != "peak":
                        value = f.get("page_cache_memory")
                        record += (None if value is None else str(value),f.get("cache_linked",True))
                    yield record

            placeholders = ",".join(["?"] * (8 if observation == "peak" else 10))
            with self.db:
                self.db.executemany(f"insert into usage values ({placeholders})", entries())
        except BaseException:
            self.db.close()
            raise

    def verify(self, manifest):
        kinds = {"collection","instance","usage"}
        if not isinstance(manifest,dict) or set(manifest)!=set("bcdefgh"):
            raise ValueError("manifest requires cells b through h")
        actual = self.counts
        expected = {}
        for c, counts in manifest.items():
            if not isinstance(counts,dict) or set(counts)!=kinds:
                raise ValueError("manifest requires all record kinds")
            for k,n in counts.items():
                if type(n) is not int or n<0:
                    raise ValueError("invalid manifest count")
                if n:
                    expected[c,k] = n
        if actual != expected:
            raise ValueError(f"manifest differs from loaded counts: expected {expected}, loaded {actual}")

    def items_for(self, cell, metadata=False, include=None):
        for ident in sorted(i for c,i in self.ids if c == cell):
            if include is not None and not include(ident):
                continue
            yield (cell,ident), self.job(cell,ident,metadata)

    def job(self,cell,ident,metadata=False):
        job = StoredJob(self.db, cell, ident,self.observation)
        sql = "select payload from metadata where cell=? and id=? order by seq"
        records = (dict(cell=cell, collection_id=ident, kind="collection", payload=p)
                   for p, in self.db.execute(sql, job.key))
        load_rows(records, {job.key: job})
        if not metadata:
            events = """select instance,time,type,machine,missing,request from events
                        where cell=? and id=? order by seq"""
            for instance, *fields in self.db.execute(events, job.key):
                if fields[-1]=="NaN":
                    fields[-1] = float("nan")
                event = tuple(fields)
                job.events[instance].add(event)
                job.event_copies[instance,event] += 1
        return job
