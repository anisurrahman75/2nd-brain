"""Seal, verify and restore one audited cell without changing downloader inputs."""
import argparse
import csv
import json
from hashlib import sha256
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

import protocol as p
from sql.duckdb.run import ZONES, candidate_binding


def payload(directory):
    files = []
    for path in directory.rglob("*"):
        if path.is_symlink() or not (path.is_file() or path.is_dir()):
            raise ValueError(f"invalid bundle entry: {path}")
        if path.is_file() and path != directory/"manifest.json":
            files.append(path)
    return p.hashes(directory, files)


def verify(directory, cell):
    if directory.is_symlink() or (directory/"manifest.json").is_symlink():
        raise ValueError("invalid bundle symlink")
    manifest = (directory/"manifest.json").read_bytes()
    seal = json.loads(manifest)
    if seal.get("version") != 1 or seal.get("cell") != cell or seal["files"] != payload(directory):
        raise ValueError(f"sealed bundle hashes differ for {cell}")
    # Cross-check the audit receipts as well as the transport hashes. A seal
    # made from incomplete evidence cannot substitute for a passed audit.
    receipts = sha256()
    with (directory/"source-inventory.tsv").open() as f:
        usage = sorted(r for r in csv.reader(f,delimiter="\t") if r[:2]==[cell,"instance_usage"])
    if not usage:
        raise ValueError("empty bundled usage inventory")
    for row in usage:
        name = Path(row[2]).with_suffix("").with_suffix(".json").name
        path = directory/"receipts"/name
        record = p.read(path)
        if (record["source"] != row or record["inventory"] != seal["files"]["source-inventory.tsv"]
            or record["candidates"] != seal["files"]["funnel/candidates.parquet"]):
            raise ValueError("bundled source receipt differs")
        receipts.update(path.read_bytes())
    for resource in p.PROFILES:
        passed = p.read(directory/resource/"audit/passed.json")
        for folder, key in (("snapshot","files"),("audit","evidence")):
            prefix = f"{resource}/{folder}/"
            contents = {name.removeprefix(prefix):value for name,value in seal["files"].items()
                        if name.startswith(prefix) and name != prefix+"passed.json"}
            if contents != passed[key]:
                raise ValueError(f"bundled {resource} {folder} differs from audit")
        if passed["resource"]!=resource or passed["cell"]!=cell or passed["provenance_sha256"]!=receipts.hexdigest():
            raise ValueError("bundled audit provenance differs")
    return sha256(manifest).hexdigest()


def funnel_files(folder):
    yield folder/"candidate-binding.json"
    yield folder/"candidates.parquet"
    for resource in p.PROFILES:
        for name in ("candidates.parquet","funnel.csv","candidate-exposure.csv"):
            yield folder/resource/name


def copy_files(source, target, paths):
    for path in paths:
        dest = target/path.relative_to(source)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path,dest)


def check_live(directory, cell):
    receipts, shards = p.verify_provenance(cell)
    base = p.DATA/"processed"/cell
    if p.digest(base/"source-inventory.tsv") != p.digest(directory/"source-inventory.tsv"):
        raise ValueError("source inventory differs")
    receipt_hash = sha256()
    for shard in shards:
        receipt = directory/"receipts"/shard.with_suffix(".json").name
        receipt_hash.update(receipt.read_bytes())
    if receipt_hash.hexdigest() != receipts:
        raise ValueError("source receipts differ")
    live_funnels = p.RESULTS/"funnel-local"
    for resource in p.PROFILES:
        live = p.RESULTS/resource/f"extraction-audit-{cell}"
        audit = directory/resource/"audit"
        snap = directory/resource/"snapshot"
        passed = p.read(audit/"passed.json")
        with (audit/"input-manifest.tsv").open() as f:
            rows = list(csv.reader(f,delimiter="\t"))
        if (passed["cell"] != cell or passed["resource"] != resource
            or p.read(snap/"snapshot.json") != p.read(audit/"snapshot.json")
            or p.read(snap/"snapshot.json")["status"] != "complete"
            or p.read(snap/"snapshot.json")["resource"] != resource
            or p.read(snap/"snapshot.json")["candidates_sha256"] != p.digest(directory/"funnel"/resource/"candidates.parquet")
            or p.read(snap/"snapshot.json")["cell"] != cell or rows != p.manifest_rows(cell)
            or passed["extraction_sha256"] != p.extraction_sources()
            or passed["provenance_sha256"] != receipts
            or passed["files"] != p.hashes(snap,p.replay_files(snap))
            or passed["evidence"] != p.hashes(audit,(f for f in audit.iterdir() if f.name!="passed.json"))
            or p.hashes(audit,audit.iterdir()) != p.hashes(live,live.iterdir())):
            raise ValueError(f"live audit differs for {cell}/{resource}")
    if not any((directory/"memory/snapshot/memory-windows").glob("*.parquet")):
        raise ValueError("missing memory sensitivity inputs")
    for c in ZONES if cell=="a" else [cell]:
        live = live_funnels/c
        if cell=="a":
            p.extract.require_recovery(p.DATA,c,p.SCRATCH/"gcd2019-recover.log")
            p.inventory(p.SCRATCH,c,p.manifest_rows(c))
        if p.read(live/"candidate-binding.json") != candidate_binding(c,live/"candidates.parquet"):
            raise ValueError(f"planning funnel provenance differs for {c}")
        targets = ([directory/"planning"/c] if cell=="a" else []) + ([directory/"funnel"] if c==cell else [])
        for target in targets:
            if p.hashes(target,funnel_files(target)) != p.hashes(live,funnel_files(live)):
                raise ValueError(f"bundled funnel differs for {c}")
    if cell=="a":
        saved = (directory/"downloader.tsv").read_bytes()
        with (p.DATA/"manifest.tsv").open("rb") as f:
            if f.read(len(saved)) != saved:
                raise ValueError("downloader manifest prefix changed")


def build(directory, cell):
    base = p.DATA/"processed"/cell
    _, shards = p.verify_provenance(cell)
    copy_files(base/"instance_usage",directory/"receipts",(s.with_suffix(".json") for s in shards))
    shutil.copyfile(base/"source-inventory.tsv",directory/"source-inventory.tsv")
    live = p.RESULTS/"funnel-local"/cell
    copy_files(live,directory/"funnel",funnel_files(live))
    if cell=="a":
        with (p.DATA/"manifest.tsv").open("rb") as f:
            contents = f.read()
        (directory/"downloader.tsv").write_bytes(contents[:contents.rfind(b"\n")+1])
        for c in ZONES:
            folder = live.parent/c
            copy_files(folder,directory/"planning"/c,funnel_files(folder))
    for resource in p.PROFILES:
        audit = p.RESULTS/resource/f"extraction-audit-{cell}"
        snap = p.SCRATCH/p.read(audit/"passed.json")["snapshot"]
        shutil.copytree(audit,directory/resource/"audit")
        copy_files(snap,directory/resource/"snapshot",p.replay_files(snap))
    check_live(directory,cell)
    p.writejson(directory/"manifest.json",dict(version=1,cell=cell,files=payload(directory)))


def publish(dest, cell, source=None, expected=None):
    if source and source in dest.parents:
        raise ValueError("restore outside the sealed directory")
    if dest.exists():
        raise FileExistsError(dest)
    dest.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=dest.parent,prefix=".bundle-") as tmp:
        stage = Path(tmp)/cell
        if source:
            seal = expected or verify(source,cell)
            shutil.copytree(source,stage)
        else:
            stage.mkdir()
            build(stage,cell)
            seal = p.digest(stage/"manifest.json")
        if verify(stage,cell) != seal:
            raise ValueError("bundle changed during publication")
        stage.rename(dest)
    return seal


def reaudit(directory, cell, resource):
    verify(directory,cell)
    source = directory/resource/"audit"
    snap = directory/resource/"snapshot"
    if p.read(source/"passed.json")["extraction_sha256"] != p.extraction_sources():
        raise ValueError("audited extraction sources changed")
    p.SCRATCH.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=p.SCRATCH) as tmp:
        work = Path(tmp)
        evidence = work/"audit"
        evidence.mkdir()
        for name in ("days.csv","snapshot.json"):
            shutil.copyfile(source/name,evidence/name)
        p.reconcile_matured(work,snap,evidence,cell)
        p.check_saved_exposure(cell,work,evidence,directory/"funnel"/resource/"candidates.parquet")
        for name in ("proxy-check.csv","matured-check.csv"):
            if p.digest(evidence/name) != p.digest(source/name):
                raise ValueError(f"restored audit differs: {name}")
    return source


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command",choices=["seal","verify","verify-live","restore","sensitivities"])
    parser.add_argument("cell",choices=ZONES)
    parser.add_argument("directory",type=Path)
    parser.add_argument("--out",type=Path)
    parser.add_argument("--sha256",help="expected SHA-256 of the independently retained seal")
    args = parser.parse_args()
    if args.command=="sensitivities" and args.cell in "defgh":
        p.verify_freeze()
    directory = args.directory.resolve()
    if args.sha256 and p.digest(directory/"manifest.json") != args.sha256:
        raise ValueError("bundle seal differs from expected SHA-256")
    if args.command=="seal":
        print(publish(directory,args.cell))
    elif args.command=="restore":
        if not args.out:
            parser.error("restore requires --out")
        print(publish(args.out.resolve(),args.cell,directory,args.sha256))
    else:
        seal = verify(directory,args.cell)
        if args.command=="verify-live":
            check_live(directory,args.cell)
        elif args.command=="sensitivities":
            if not args.out:
                parser.error("sensitivities requires --out")
            subprocess.run([sys.executable,"-B",Path(__file__).with_name("memory_sensitivities.py"),
                            args.cell,directory,args.out,args.sha256 or seal],check=True,
                           env=dict(os.environ,ONE_REPORT_RESOURCE="memory"))
        print(seal)


if __name__=="__main__":
    main()
