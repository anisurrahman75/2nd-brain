"""Group unordered export shards on local disk. Fetch usage one instance-week at a time."""
from collections import Counter
import json
import sqlite3
from decimal import Decimal

from trace import Job, load_rows


class StoredJob(Job):
    def __init__(self, db, cell, ident):
        super().__init__()
        self.db = db
        self.key = (cell, ident)

    def instances(self):
        usage = self.db.execute("select instance from instances where cell=? and id=?", self.key)
        return self.events.keys() | {i for i, in usage}

    def readings(self, instance, after, through, matured=False, shorter=False):
        query = """select start, finish, machine, cpu, rate from usage
                   where cell=? and id=? and instance=? and finish>? and finish<=?"""
        if matured:
            query += " and disposition >= " + ("1" if shorter else "2")
        rows = self.db.execute(query + " order by finish,seq", (*self.key, instance, after, through))
        counts = Counter((s,e,m,None if cpu is None else Decimal(cpu),rate) for s,e,m,cpu,rate in rows)
        self.multiplicities = {(instance,r):n for r,n in counts.items() if n>1}
        return counts.keys()


class Spool:
    def __init__(self, path, rows):
        self.db = sqlite3.connect(path)
        try:
            # Disposable database, rebuilt from the input after any interruption.
            self.db.execute("pragma journal_mode=off")
            self.db.execute("pragma cache_size=-8192")
            self.db.executescript("""
                create table usage(cell text, id integer, instance integer, finish integer,
                    seq integer, start integer, machine integer, cpu text, rate real, disposition integer,
                    primary key(cell,id,instance,finish,seq)) without rowid;
                create table metadata(cell text, id integer, kind text, seq integer, payload text,
                    primary key(cell,id,kind,seq)) without rowid;
                create table instances(cell text,id integer,instance integer,
                    primary key(cell,id,instance)) without rowid;
            """)
            self.counts = Counter()
            self.ids = set()
            def entries():
                previous = None
                for seq, row in enumerate(rows):
                    cell, ident, kind = row["cell"], int(row["collection_id"]), row["kind"]
                    self.ids.add((cell, ident))
                    self.counts[cell,kind] += 1
                    payload = row["payload"]
                    if kind in ("collection", "instance"):
                        if not isinstance(payload, str):
                            payload = json.dumps(payload, separators=(",", ":"))
                        self.db.execute("insert into metadata values (?,?,?,?,?)",
                                        (cell, ident, kind, seq, payload))
                        continue
                    if kind != "usage":
                        raise ValueError(f"Unknown record type {kind}")
                    f = json.loads(payload, parse_float=str) if isinstance(payload, str) else payload
                    key = cell, ident, int(f["instance_index"])
                    if key != previous:
                        self.db.execute("insert or ignore into instances values (?,?,?)", key)
                        previous = key
                    disposition = 2 if f.get("disposition","accepted")=="accepted" else int(bool(f.get("shorter_valid")))
                    cpu = f.get("cpu")
                    yield (*key, int(f["end_time"]), seq, int(f["start_time"]), f.get("machine_id"),
                           None if cpu is None else str(cpu), f.get("sample_rate"), disposition)

            with self.db:
                self.db.executemany("insert into usage values (?,?,?,?,?,?,?,?,?,?)", entries())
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
        kinds = ("collection",) if metadata else ("collection", "instance")
        for ident in sorted(i for c,i in self.ids if c == cell):
            if include is not None and not include(ident):
                continue
            job = StoredJob(self.db, cell, ident)
            for kind in kinds:
                sql = "select payload from metadata where cell=? and id=? and kind=? order by seq"
                records = (dict(cell=cell, collection_id=ident, kind=kind, payload=p)
                           for p, in self.db.execute(sql, (cell, ident, kind)))
                load_rows(records, {(cell, ident): job})
            yield (cell, ident), job
