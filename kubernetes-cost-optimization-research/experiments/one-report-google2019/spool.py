"""Group unordered export shards on local disk. Fetch usage one instance-week at a time."""
from collections import Counter
import json
import sqlite3
from decimal import Decimal

from trace import Job, load_rows, usage_window


class StoredJob(Job):
    def __init__(self, db, cell, ident):
        super().__init__()
        self.db = db
        self.key = (cell, ident)

    def instances(self):
        usage = self.db.execute("select distinct instance from records where cell=? and id=? and kind='usage'",self.key)
        return self.events.keys() | {i for i, in usage}

    def readings(self, instance, after, through, matured=False, shorter=False):
        rows = self.db.execute("""select payload from records where cell=? and id=?
            and kind='usage' and instance=? and finish>? and finish<=?""",
                               (*self.key, instance, after, through))
        fields = (json.loads(payload,parse_float=Decimal) for payload, in rows)
        if matured:
            fields = (p for p in fields if p.get("disposition","accepted")=="accepted"
                      or shorter and p.get("shorter_valid"))
        counts = Counter(usage_window(p) for p in fields)
        self.multiplicities = {(instance,r):n for r,n in counts.items() if n>1}
        return counts.keys()


class Spool:
    def __init__(self, path, rows):
        self.db = sqlite3.connect(path)
        try:
            # Disposable database, rebuilt from the input after any interruption.
            self.db.execute("pragma journal_mode=off")
            self.db.execute("pragma cache_size=-8192")
            self.db.execute("""create table records (
                cell text, id integer, kind text, instance integer, finish integer,
                seq integer, payload text,
                primary key(cell,id,kind,instance,finish,seq)) without rowid""")

            def entries():
                for seq, row in enumerate(rows):
                    payload = row["payload"]
                    if isinstance(payload, str):
                        fields = json.loads(payload)
                    else:
                        fields = payload
                        payload = json.dumps(fields, separators=(",", ":"))
                    kind = row["kind"]
                    if kind not in ("usage", "collection", "instance"):
                        raise ValueError(f"Unknown record type {kind}")
                    yield (row["cell"], int(row["collection_id"]), kind,
                           int(fields["instance_index"]) if kind == "usage" else 0,
                           int(fields["end_time"]) if kind == "usage" else 0, seq, payload)

            with self.db:
                self.db.executemany("insert into records values (?,?,?,?,?,?,?)", entries())
            self.db.execute("create index metadata on records(cell,id) where kind='collection'")
        except BaseException:
            self.db.close()
            raise

    def verify(self, manifest):
        kinds = {"collection","instance","usage"}
        if not isinstance(manifest,dict) or set(manifest)!=set("bcdefgh"):
            raise ValueError("manifest requires cells b through h")
        actual = {(c,k):n for c,k,n in self.db.execute(
            "select cell,kind,count(*) from records group by cell,kind")}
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
        query = "select distinct id from records where cell=? order by id"
        for ident, in self.db.execute(query, (cell,)):
            if include is not None and not include(ident):
                continue
            job = StoredJob(self.db, cell, ident)
            for kind in kinds:
                sql = "select payload from records where cell=? and id=? and kind=?"
                records = (dict(cell=cell, collection_id=ident, kind=kind, payload=p)
                           for p, in self.db.execute(sql, (cell, ident, kind)))
                load_rows(records, {(cell, ident): job})
            yield (cell, ident), job
