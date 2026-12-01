"""Sequential development search and held-out finalist check."""
import argparse
import fcntl
from hashlib import sha256
from itertools import product
import json
import os
from pathlib import Path
import subprocess
import sys

from protocol import audit_dir, replay_files
from resources import PROFILES
from synthetic import large_rows


HERE = Path(__file__).resolve().parent
STAGES = ("schedule", "risk", "prior", "forecaster", "method")


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def digest(path):
    with path.open("rb") as stream:
        h = sha256()
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            h.update(chunk)
        return h.hexdigest()


def save(path, value):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")
    tmp.replace(path)


def grid(**axes):
    return [dict(zip(axes, values)) for values in product(*axes.values())]


def configurations(stage, resource, parents, cap=None, paired=False, cache=False):
    cpu = resource == "cpu"
    profile = PROFILES[resource]
    taus = list(profile.taus)
    if stage == "schedule":
        finer = sorted(set(taus + ([.70, .75, .85, .975, .995] if cpu else [.96, .97, .98, .999])))
        axes = dict(taus=[taus, finer], second=[list(profile.second),
                    [1, 2, 3, 4, 6, 8, 24] if cpu else [1, 1.05, 1.1, 1.15, 1.2, 1.25, 1.3]])
        if not cpu:
            axes["memory_block_hours"] = [168, 84, 24]
        variants = grid(**axes)
    elif stage == "risk":
        variants = grid(eps=[.02, .035, .05, .075, .10] if cpu else [.005, .01, .015, .02],
                        gamma=[0, .005, .01, .02])
    elif stage == "prior":
        variants = grid(n0=[0, .5, 1, 2, 4, 8], eta=[.25, .5, 1, 2])
    elif stage == "forecaster":
        variants = grid(bandwidth=[.5, 1, 2], recent_shift=[0, .5, 1])
    elif stage == "method":
        variants = [{}, {"per_instance": True}, {"prior_pool": "user"}, {"prior_pool": "logical_name"}]
        if not cpu and cache:
            variants.extend(grid(observation=["complete_peak", "without_cache"]))
    else:
        raise ValueError(f"unknown stage {stage}")
    candidates = {}
    for parent in parents or [{}]:
        for variant in variants:
            config = parent.copy()
            for key, value in variant.items():
                default = getattr(profile, key)
                if isinstance(default, tuple):
                    default = list(default)
                elif key == "eps":
                    default = float(default)
                if value != default:
                    config[key] = value
            if config:
                candidates[canonical(config)] = config
        if stage == "method" and cpu and paired:
            joint = dict(joint=True, cpu=parent, memory={})
            candidates[canonical(joint)] = joint
    keys = sorted(candidates)
    if cap and len(keys) >= cap:
        keys = sorted(keys, key=lambda k: sha256(f"{stage}/{k}".encode()).digest())[:cap-1]
    return [{}] + [candidates[k] for k in keys]


def snapshots(paths, resource, cells):
    found = {}
    for path in paths or []:
        meta = json.loads((path/"snapshot.json").read_text())
        cell = meta["cell"]
        if cell not in set("abc") or cell in found:
            raise ValueError(f"unexpected or repeated local cell {cell}")
        if meta.get("resource", "cpu") != resource or meta["status"] != "complete":
            raise ValueError(f"expected complete {resource} snapshot at {path}")
        found[cell] = path.resolve()
    if set(found) != set(cells):
        raise ValueError(f"expected {resource} snapshots for cells {cells}")
    return {c: found[c] for c in cells}


def sources(args, cells, root):
    if args.synthetic_large is not None:
        # Use run.py's tagged fixture interface for paired resources and check cells.
        path = root/f"synthetic-{args.synthetic_large}-{cells}.ndjson"
        tmp = path.with_suffix(".tmp")
        with tmp.open("w") as stream:
            for cell in cells:
                for row in large_rows(args.synthetic_large):
                    print(canonical(dict(row, cell=cell)), file=stream)
        tmp.replace(path)
        identity = dict(synthetic_large=args.synthetic_large)
        return (["--fixture-input", path], ["--memory-fixture", path], identity)
    primary = snapshots(args.local_extraction, args.resource, cells)
    companion = snapshots(args.memory_extraction, "memory", cells) if args.memory_extraction else {}
    identity = {}
    for resource, paths in [(args.resource, primary), ("memory", companion)]:
        for cell, path in paths.items():
            identity[f"{resource}/{cell}"] = dict(path=str(path), audit=digest(audit_dir(cell, resource)/"passed.json"),
                files={str(p.relative_to(path)): digest(p) for p in replay_files(path)})
    return (["--local-extraction", *primary.values()], ["--memory-extraction", *companion.values()], identity)


def evaluate(root, stage, configs, args, source, code, mixed=False):
    primary, companion, identity = source
    paired = mixed or any(c.get("joint") for c in configs)
    signature = dict(stage=stage, configs=configs, resource=args.resource, split=args.split,
                     draws=args.draws, source=identity, code=code, paired=paired)
    key = sha256(canonical(signature).encode()).hexdigest()
    directory = root/stage/key
    directory.mkdir(parents=True, exist_ok=True)
    report = directory/"tuning.json"
    if not report.exists():
        save(directory/"configs.json", configs)
        cmd = [sys.executable, "-B", HERE/"run.py", "--configs", directory/"configs.json",
               "--draws", str(args.draws), "--out", directory, "--split", args.split,
               "--tuning-log", root/"tuning-log.ndjson", "--tuning-stage", stage, *primary]
        if paired:
            cmd.extend(companion)
        if mixed:
            cmd.append("--paired-reference")
        subprocess.run(cmd, env=dict(os.environ, ONE_REPORT_RESOURCE=args.resource), check=True)
    return json.loads(report.read_text())


def finalists(report):
    return [report["summaries"][i] for i in report["ranking"][:5]]


def gain(fixed):
    weights = {r: .5 if r == "memory" and len(fixed) == 2 else 1 for r in fixed}
    pooled = sum(weights[r]*v["registered_P"] for r, v in fixed.items())
    e = sum(weights[r]*v["trial_E"] for r, v in fixed.items())
    return 100*(pooled-e)/pooled if pooled else None


def complexity(config):
    if config.get("joint"):
        return 1 + len(config["cpu"]) + len(config["memory"])
    return len(config)


def decision(search, check):
    rows = []
    for trial in check["summaries"]:
        cfg = trial["config"]
        original = next(t for t in search["summaries"] if t["config"] == cfg)
        baseline = gain(original["fixed"])
        gains = {c: gain(fixed) for c, fixed in trial["fixed_by_cell"].items()}
        eligible = original["eligible_to_rank"] and trial["eligible_to_rank"] and all(
            r["pass_harms"] for fixed in trial["fixed_by_cell"].values() for r in fixed.values())
        stable = baseline is not None and all(g is not None and g >= baseline/2 for g in gains.values())
        rows.append(dict(config=cfg, search_gain_pct=baseline, check_gain_pct=gains,
                         eligible=eligible, retains_half=stable))
    ranked = [rows[i] for i in check["ranking"] if rows[i]["eligible"]]
    winner = next(iter(ranked), None)
    reason = "lowest eligible check reservation" if winner else "no eligible finalist or registered comparator"
    if winner and not winner["retains_half"]:
        simpler = [r for r in ranked if complexity(r["config"]) < complexity(winner["config"])]
        if simpler:
            winner = min(simpler, key=lambda r: (not r["retains_half"], complexity(r["config"])))
            reason = "preferred simpler configuration after check gain fell below half"
    return dict(selected=winner["config"] if winner else None, reason=reason, trials=rows)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    subs = p.add_subparsers(dest="command", required=True)
    for command in ("search", "check"):
        sub = subs.add_parser(command)
        sub.add_argument("--resource", choices=PROFILES, required=True)
        sub.add_argument("--out", type=Path, required=True)
        inputs = sub.add_mutually_exclusive_group(required=True)
        inputs.add_argument("--local-extraction", type=Path, nargs="+")
        inputs.add_argument("--synthetic-large", type=int)
        sub.add_argument("--memory-extraction", type=Path, nargs="+")
        sub.add_argument("--draws", type=int, default=10000)
        split = "even" if command == "search" else "odd"
        sub.add_argument("--split", choices=[split], default=split)
        if command == "search":
            sub.add_argument("--stages", type=int, choices=range(1, 6), default=5)
            sub.add_argument("--max-configs-per-stage", type=int)
    args = p.parse_args(argv)
    if args.draws < 1 or (args.synthetic_large is not None and args.synthetic_large < 16):
        p.error("use positive draws and at least 16 synthetic collections")
    if args.memory_extraction and (args.synthetic_large or args.resource != "cpu"):
        p.error("--memory-extraction takes local memory companions for a CPU search")
    if getattr(args, "max_configs_per_stage", None) is not None and args.max_configs_per_stage < 1:
        p.error("cap must be positive")
    root = args.out.resolve()
    root.mkdir(parents=True, exist_ok=True)
    with (root/".sweep.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            p.error(f"a sweep is already running in {root}")
        run_stages(args, root, p)


def run_stages(args, root, parser):
    search = args.command == "search"
    try:
        source = sources(args, "a" if search else "abc", root)
    except ValueError as exc:
        parser.error(str(exc))
    code = {path.name: digest(path) for path in HERE.glob("*.py")}
    pointer = root/"finalists.json"
    if search:
        parents = [{}]
        for stage in STAGES[:args.stages]:
            configs = configurations(stage, args.resource, parents, args.max_configs_per_stage,
                                     bool(args.memory_extraction or args.synthetic_large), bool(args.local_extraction))
            report = evaluate(root, stage, configs, args, source, code)
            parents = [trial["config"] for trial in finalists(report)]
        shortlisted = [t for t in report["summaries"] if t["config"] in [{}] + parents]
        selection = dict(resource=args.resource, stage=stage, configs=parents, source=source[2],
             code=code, mixed=len(report["reference_inputs"]) == 2,
             summaries=[{k: t[k] for k in ("config", "fixed", "eligible_to_rank")} for t in shortlisted])
        if not pointer.exists() or json.loads(pointer.read_text()) != selection:
            (root/"check-summary.json").unlink(missing_ok=True)
            save(pointer, selection)
    else:
        if not pointer.exists():
            parser.error(f"no completed search in {root}")
        saved = json.loads(pointer.read_text())
        if (saved["resource"] != args.resource or saved["code"] != code or
                any(source[2].get(k) != v for k, v in saved["source"].items())):
            parser.error("check requires the same search resource, code and cell a input")
        configs = [{}] + [c for c in saved["configs"] if c]
        mixed = saved["mixed"]
        report = evaluate(root, "check", configs, args, source, code, mixed)
        save(root/"check-summary.json", decision(saved, report))


if __name__ == "__main__":
    main()
