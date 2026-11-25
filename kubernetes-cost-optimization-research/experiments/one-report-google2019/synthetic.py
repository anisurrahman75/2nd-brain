#!/usr/bin/env python3
"""Emit the deterministic schema fixture as NDJSON. ID parity follows the pilot."""
import json
from trace import ORIGIN, HOUR, WINDOW


def row(i,kind,**p):
    return dict(cell="a",kind=kind,collection_id=i,payload=p)


def rows():
    for i in range(1,14):
        # 1 and 3 are separate executions of one named group, 5 and 7 share an alloc parent.
        yield row(i,"collection",time=0,user="laboratory",collection_logical_name=f"job{1 if i==3 else i}",
                  parent_collection_id=150 if i in (5,7) else 0,vertical_scaling=i%4,alloc_collection_id=0)
        yield row(i,"instance",time=0,type=3,instance_index=0,machine_id=4,
                  missing_type=0,request_cpu=.12)
        # A migrated instance with sparse request fields and a small genuine gap.
        for step in range(4*168*12):
            machine=4
            if i==9 and step>=1900:
                if step==1900:
                    yield row(i,"instance",time=ORIGIN+step*WINDOW,type=4,instance_index=0,
                              machine_id=4,missing_type=0,request_cpu=None)
                    continue
                machine=8
                if step==1901:
                    yield row(i,"instance",time=ORIGIN+step*WINDOW,type=3,instance_index=0,
                              machine_id=8,missing_type=0,request_cpu=None)
            # One forecast hour partly measured; drop a workload after it closes served as a donor.
            if i==1 and step==501 or i==13 and step>3*168*12+100:
                continue
            time=ORIGIN+step*WINDOW
            h=(step//12)%24
            baseline=.003*i
            x=baseline*(1+(.7 if 6<=h<15 else 0)+.04*((step//12)%5))
            if (step//12+7*i)%31==0:
                x *= 2
            if i%4==1 and step//12>=168*2:
                x *= 1.35
            yield row(i,"usage",instance_index=0,machine_id=machine,start_time=time,
                      end_time=time+WINDOW,cpu=round(x,6),sample_rate=1)
    # Unusable: conflicting same-time snapshots, absent observation. Kept to test rejection.
    for m in (4,5):
        yield row(21,"instance",time=0,type=3,machine_id=m,instance_index=0,missing_type=0,request_cpu=.04)


def large_rows(count):
    """Short jobs, recurrent daily bursts, and continuously running services."""
    for i in range(1, count + 1):
        family = (i - 1) // 4
        yield row(i, "collection", time=0, user=f"owner-{family % 17}",
                  collection_logical_name=f"batch-{family}", vertical_scaling=i % 4,
                  alloc_collection_id=10**9 + family if i % 3 else 0,
                  parent_collection_id=0)
        dense = (i - 1) % 256 < 2
        recurrent = (i - 1) % 32 < 4
        replicas = 24 if i == 257 else 1 + i % 3
        for inst in range(replicas):
            machine = 100 + inst
            request = round(.025 * (1 + i % 11) + (.02 * inst if i % 29 == 0 else 0), 4)
            if dense:
                spans = [(0, 1440), (1441, 4*168*12)]
            elif recurrent:
                spans = [(day*288, day*288 + 3 + i % 12) for day in range(28)]
            else:
                start = (i * 37) % 8000
                spans = [(start, start + 1 + i % 6)]
            for placement, (start, end) in enumerate(spans):
                host = machine + placement % 2
                yield row(i, "instance", time=ORIGIN+start*WINDOW, type=3,
                          machine_id=host, instance_index=inst, missing_type=0,
                          request_cpu=request if placement == 0 else None)
                for step in range(start, end):
                    if (step + inst + i) % 97 == 0:
                        continue
                    cpu = request * (.2 + (step//12 % 24)/40 + ((step + inst*7) % 11)/60)
                    yield row(i, "usage", start_time=ORIGIN+step*WINDOW,
                              end_time=ORIGIN+(step+1)*WINDOW, machine_id=host,
                              instance_index=inst, cpu=round(cpu, 6), sample_rate=1)
                yield row(i, "instance", time=ORIGIN+end*WINDOW, type=4,
                          machine_id=host, instance_index=inst, missing_type=0, request_cpu=None)


if __name__=="__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--large", metavar="COLLECTIONS", type=int)
    args = parser.parse_args()
    for record in rows() if args.large is None else large_rows(args.large):
        print(json.dumps(record))
