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


if __name__=="__main__":
    for record in rows():
        print(json.dumps(record))

