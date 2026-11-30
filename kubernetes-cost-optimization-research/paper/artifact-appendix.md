# Artifact evaluation appendix — weekly CPU request replay

**Evaluation status.** The event funnels and synthetic replay are available for inspection. The fixture exercises the pipeline locally. Reproduction of the empirical claims requires a passed full-cell audit, a dated pilot freeze, an observed confirmation release and separate service measurements. The current manuscript contains pending entries. These are evaluation instructions, not a claim of awarded badges or reproduced outcomes.

## Available — materials and resource budget

Use the research project directory containing `AGENTS.md` as the working directory. Archive the repository revision and any local source changes with the evaluation. The protocol register and cohort definition live in [the algorithm plan](../research/design/paper-algorithm-plan.md). The [experiment](../experiments/one-report-google2019/README.md) contains the SQL, Python replay, tests and results. Google distributes the May 2019 trace under CC BY 4.0 in eight public buckets. Preserve the dataset attribution and release reference in the [data README](../data/google-clusterdata-2019/v3/README.md). Large projected shards, spill files and replay snapshots live on local storage.

Use Linux x86-64, Bash, GNU coreutils/findutils, util-linux flock, curl, OpenSSL, Git, Make, Python 3.12 with SQLite and IANA timezone data, and the DuckDB 1.2.2 CLI with Parquet, JSON and timezone support available locally. The paper build needs acmart, its fonts, BibTeX and pdflatex or latexmk. The documented synthetic benchmark host used an AMD Ryzen 5 5500U. DuckDB uses six threads and a 12 GB limit for funnel and extraction. Allow additional memory for the OS, replay and the largest collection-week. Record the actual CPU, RAM, free disk and tool versions on the evaluating machine.

| Step | Time evidence and space to reserve |
|---|---|
| Fixture and synthetic replay | Current test suite and small fixture wall times TODO. Historical 2,048-collection synthetic benchmark took 17.85 s before review fixes. This measures a different workload from full-cell replay. |
| Inventory, event download, droplist, legacy recovery | Wall times TODO for each. The data README estimates 165 GB of event source across cells. Allow concurrent raw shards, projected events and, for legacy recovery, a second event projection. |
| Event funnel | Per-cell time and peak spill TODO. Process cells sequentially. Keep event projections, partition scratch and all eight candidate sets. |
| Usage download and receipt verification | Per-cell times TODO for the current CPU-and-memory projection. The historical cell-a usage log spans 00:19:37 to 13:01:27 between first and last shard messages. It measures an earlier projection. Each cell transfers about 340–446 GB before filtering. The historical projected-size estimate of 28% predates the expanded schema. |
| Extraction and full audit | Per-cell times and peak disk TODO. Budget for retained usage, population files, event and usage partitions, DuckDB spill, SQLite reconciliation and the permanent snapshot together. |
| Pilot, precision, freeze | Measured time for each TODO. Keep the audit snapshot, replay spool space, ledger and both journals. Freeze rereads and hashes evidence. |
| Confirmation and sensitivity runs | Measured time for each TODO. All seven audited snapshots must coexist with indexed input and outputs. Reserve separate destinations for variants. |
| Tables, figures and PDF | Measured rendering and manual transcription times TODO. Keep the summary, generated TeX, PDF and compilation log together. |
| Physical replay | At 15 wall seconds per trace hour, one trial schedules 42 minutes of load. Four repeats of six trials schedule 16 h 48 min, plus readiness, drains and setup. Measured elapsed time and log volume TODO. |

Measure peak scratch usage and free space during the first full cell before sizing the rest. The quoted source sizes are transfer volumes. Use `/usr/bin/time -v` around individual stages to record elapsed time and peak RSS.

## Functional — offline entry points

Run the shell blocks in one Bash session from the project root of a **separate evaluator copy**. The full rebuild below assumes empty processed data, fresh audit and replay destinations, and a manifest containing only its header. Keep any distributed manifest and outputs as comparison evidence outside those destinations. For a resumed dataset, retain its matching manifest, processed shards and receipts together.

```bash
set -euo pipefail
ROOT=$PWD
D=$ROOT/data/google-clusterdata-2019/v3
E=$ROOT/experiments/one-report-google2019
R=$E/results
S=$ROOT/.state
export DUCKDB=$S/bin/duckdb ONE_REPORT_RESOURCE=cpu PYTHONDONTWRITEBYTECODE=1
test -x "$DUCKDB"
git rev-parse HEAD
git status --short
"$DUCKDB" --version
python3 --version
lscpu
free -h
df -h "$ROOT"
python3 -B "$E/test_fetch_next.py" -v
make test-one-report
make one-report-synthetic
```

The downloader fixture creates a private temporary listing and Parquet shard and restricts curl to file URLs. Check that the tests actually run and pass. Rename, manifest-write and raw-cleanup faults must yield a failing process, suppress the final completion line and allow a successful retry with one manifest row. The synthetic replay writes an illustrative ledger, issue and close journals, diagnostics, report and summary in `results/synthetic/`.

## Reproduced — ordered procedure for an independent evaluation

**Seal.** Cell a is the isolated pilot (even IDs for fitting, odd IDs for evaluation). Cells b and c supply development fits in confirmation. Cells d through h supply the fixed held-out comparisons. Their event counts, candidate IDs and input audits may be prepared before freeze. Their policy choices, scores, contrasts, intervals and gate decisions stay sealed. Stop after the pilot for a scope decision if precision or the first-cell checks are inadequate. Only an authorized post-freeze evaluation enters the confirmation and service steps below.

### 1. Acquire and identify the input

For a fresh public-source reproduction, the following inventory command requires public object-list access. It enumerates every page independently of the downloader, writes one headerless TSV per cell, and preserves the source MD5 in base64. For offline evaluation, supply those same eight inventory files and an archived, matching processed dataset and proceed to verification. A TSV derived from the local manifest cannot serve as the independent inventory.

```bash
mkdir -p "$S/inventory"
python3 - "$S/inventory" <<'PY'
import csv, json, sys
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

for cell in "abcdefgh":
    rows = []
    for table in ("collection_events", "instance_events", "instance_usage"):
        params = {"prefix": table + "-", "fields": "nextPageToken,items(name,md5Hash,size)"}
        while True:
            url = f"https://storage.googleapis.com/storage/v1/b/clusterdata_2019_{cell}/o?"
            with urlopen(url + urlencode(params)) as response:
                page = json.load(response)
            rows.extend((cell, table, x["name"], x["md5Hash"], x["size"])
                        for x in page["items"] if x["name"].endswith(".parquet.gz"))
            if "nextPageToken" not in page:
                break
            params["pageToken"] = page["nextPageToken"]
    with (Path(sys.argv[1]) / f"{cell}.tsv").open("x", newline="") as out:
        csv.writer(out, delimiter="\t", lineterminator="\n").writerows(sorted(rows))
PY
cells='a b c d e f g h'
sha256sum "$D/fetch.sh.next" > "$S/event-downloader.sha256"
"$D/fetch.sh.next" collection_events "$cells" 4
"$D/droplist.sh" "$cells"
"$D/fetch.sh.next" instance_events "$cells" 4
```

Each worker checks the downloaded shard against the listing MD5, writes a zstd Parquet projection under `processed/CELL/TABLE/` and appends its source identity, byte size and retained row count to `manifest.tsv`. The v2 droplist writes `short_collections.parquet` and its version per cell. Machine tables are optional for this replay. Preserve the separate downloader digest with the reproduction since the existing automation binds the filename `fetch.sh` in its preprocessing records.

For **legacy v1 event projections only**, first finish the original base inventory. Run the v2 droplist for the affected cells; it preserves v1 and computes the collection IDs to recover. For example, with only cell a affected, the recovery sequence is:

```bash
legacy='a'
"$D/droplist.sh" "$legacy"
RECOVER=1 "$D/fetch.sh.next" instance_events "$legacy" 4 | tee -a "$S/gcd2019-recover.log"
echo 'recover exit=0' >> "$S/gcd2019-recover.log"
```

Set `legacy` to all affected cells before this block. With pipefail the marker is reached only on success. The funnel requires a successful final recovery marker and reconciles original and recovered shard names, MD5s, sizes and Parquet row counts. Clean v2 runs use the base event projections directly.

### 2. Build the funnel, project candidate usage and audit the pilot

```bash
python3 -B "$E/sql/duckdb/run.py" a b c d e f g h
usage_and_audit() {
    local c=$1
    local ids="$R/funnel-local/$c/candidates.parquet" inv="$S/inventory/$c.tsv"
    "$D/fetch_usage.sh" "$c" "$ids" "$inv" | tee -a "$S/gcd2019-usage.log" || return 1
    "$D/verify_provenance" "$c" "$ids" "$inv" || return 1
    python3 -B "$E/protocol.py" full-audit "$c" --completion-log "$S/gcd2019-usage.log"
}
usage_and_audit a
```

Per cell, `results/funnel-local/CELL/` receives `funnel.csv` (event-based eligibility upper bounds), `candidates.parquet`, `candidate-exposure.csv`, `candidate-binding.json` and `provenance.txt`. The binding hashes candidate IDs, exposure, event projections, event manifest rows, filters and generating source. Regenerate these before fetching usage on a clean run. The usage fetch streams every source shard, checks its size and MD5, retains candidate rows with CPU and memory columns, writes raw population totals in `usage_population/`, and saves the source inventory. Use fresh usage destinations for legacy CPU-only inputs. Verification recomputes SHA-256 for candidates, scripts, inventory and both Parquet outputs against the per-shard JSON receipts and checks the complete shard sets.

`full-audit` includes extraction. It partitions by instance, reconstructs event state, joins usage to running episodes and machines, and splits intervals at request and day boundaries. Its permanent `.state/` snapshot name is recorded in `results/extraction-audit-CELL/passed.json`. The snapshot contains collection metadata, instance transitions, replay usage, weighted pieces and `snapshot.json`. Audit evidence includes `usage-shards.csv`, `counts.csv`, `days.csv`, `integrals.csv`, `population.csv`, `usage-population.csv` and `input-manifest.tsv`. Check duration conservation, instance-day coverage, `proxy-check.csv` for zero weekly differences and `matured-check.csv` for agreement of reader duration and CPU integrals by instance-week. Follow the [migration and first-cell checks](../experiments/one-report-google2019/first-cell-checklist.md). A completion log line alone cannot pass the audit.

For an optional partial input rehearsal, after some pilot usage shards are present, use the following fresh destinations. This produces a diagnostic snapshot and reader smoke output. The full-audit command above is the publication path for scoring.

```bash
python3 -B "$E/sql/duckdb/extract.py" a --out "$S/preview-a" --audit "$S/preview-a-audit"
python3 -B "$E/run.py" --local-extraction "$S/preview-a" --input-smoke \
    --smoke-collection 104019651467 --out "$S/preview-a-smoke"
```

### 3. Pilot, freeze and verify

```bash
python3 -B "$E/protocol.py" pilot a
python3 -B "$E/protocol.py" precision
```

Inspect `results/pilot-a/` for the issue and close journals, ledger, diagnostics, development fit, summary, report, dispersion, precision projection and `pilot-input.json`. The precision command prints the projection again. Review the decision against the registered gates before proceeding.

```bash
sha256sum -c "$S/event-downloader.sha256"
python3 -B "$E/protocol.py" freeze
(cd "$E" && python3 -B -c 'from protocol import verify_freeze; print(verify_freeze())')
```

Freeze rechecks the pilot source and output bindings, candidate and replay file hashes, passed audit, audit evidence and source manifest rows. It recomputes dispersion from the ledger and precision from dispersion and funnel counts. It publishes `results/protocol-freeze.json` exclusively, recording UTC time, Git revision and dirty flag, plan, register, cohort, assignments, extraction SQL, code and evidence digests, plus the length and SHA-256 of the downloader manifest through its last complete line. Verification hashes the canonical JSON record, rereads that exact manifest prefix and reconstructs the bound inputs. Later cells may append manifest rows. Retain the printed digest independently with the evaluation record.

### 4. Confirmation and sensitivity analyses

Run this block only after the accepted freeze. For each cell, the same acquisition, receipt verification and full extraction checks must pass. Confirmation verifies the freeze and per-cell audits, reconciles reader counts, fits on b–c and evaluates d–h with the registered seed and 10,000 paired draws.

```bash
for c in b c d e f g h; do usage_and_audit "$c"; done
python3 -B "$E/protocol.py" confirm
python3 - "$R" <<'PY'
import json, sys
from pathlib import Path
r = Path(sys.argv[1])
freeze = json.loads((r / "protocol-freeze.json").read_text())
binding = json.loads((r / "confirmation/protocol.json").read_text())
assert binding["freeze_sha256"] == freeze["sha256"]
PY
snaps=()
for c in b c d e f g h; do
    name=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["snapshot"])' \
        "$R/extraction-audit-$c/passed.json")
    snaps+=("$S/$name")
done
for variant in full-hours shorter pdt; do
    python3 -B "$E/run.py" --phase confirm --local-extraction "${snaps[@]}" \
        "--$variant" --out "$R/sensitivity-$variant"
done
```

`results/confirmation/` contains `summary.json`, `report.md`, `diagnostics.json`, `development.json`, `issues.ndjson`, `closes.ndjson`, `ledger.ndjson` and `protocol.json`. Match cell, collection and issue timestamp across the journals. The issue records the action visible at cutoff; the close journal distinguishes feedback at close, matured outcomes and retrospective scores. Preserve the undefined-draw counts, reached gates, exposure denominators and input fingerprint when comparing runs.

### 5. Manuscript tables and figures

The following commands regenerate every scripted display and compile all manuscript tables. Supply the observed summary explicitly since the Makefile defaults to a different directory. The existence test prevents a missing summary from silently yielding a placeholder in a reproduction build.

```bash
summary="$R/confirmation/summary.json"
test -s "$summary"
make -C paper -B funnel
make -C paper figures SUMMARY="$summary"
make -C paper manuscript SUMMARY="$summary"
```

The output is `paper/manuscript/.build/main.pdf`; consult `main.log` for compilation diagnostics. Use the following map when assessing the PDF. Only the funnel table and the two figures have data-to-TeX generators. The other results tables in `results.tex` compile their existing cells, including literal pending entries. Completing those tables requires transcription or additional analyses and review against the released evidence.

| Manuscript label | Evidence and generation |
|---|---|
| `tab:prior-work` | Authored comparison in `related-work.tex`, citations in `paper/references.bib`. The manuscript target typesets it. |
| `tab:funnel` | `make -C paper -B funnel` reads the eight event CSVs by stage key via `figures/funnel.py` and writes `.build/funnel.tex`. Retain the distinction between proxy eligibility and audited exposure. |
| `tab:audit` | Transcribe the full per-cell audit CSVs, coverage and initial-request exclusions from replay diagnostics, and the validated migration example. Identify counts and affected duration separately. |
| `tab:pilot` | Use the pilot report, ledger, diagnostics, dispersion and precision, the freeze decision and subsequent cold-start equality check. |
| `tab:primary` | Use confirmation summary `comparisons` for P, refresh and matched in registered order, with harm bounds, capacity intervals, undefined draws and gate status. Use paired method scores for achieved levels. |
| `tab:cells` | Use the per-cell totals in those comparisons, `cell_exposure_share`, paired job counts and undefined-draw breakdowns. Keep normalized CPU-hours and observed instance-hours distinct. |
| `fig:cells` | `figures/cells.py` reads `comparisons.P`, including cell and aggregate estimates, equal-cell interval and leave-one-cell-out values. The figures target writes `.build/cells.tex`. |
| `tab:methods` | Use `secondary`, `supported`, `equivalence` in both directions, paired method metrics and the issue/close ledger for donor support, reuse, ages and fallbacks. Rows lacking a released paired contrast require separate analysis. |
| `fig:equiv` | `figures/equivalence.py` plots `equivalence.forward` against the registered margins. The figures target writes `.build/equivalence.tex`. Both renderers require an observed confirmation label. |
| `tab:sensitivity` | Use `close_time_only`, largest-decile exclusions, supported subsets, second-nearest donor and `family_bootstrap` from confirmation. Use the three separate variant summaries above for full hours, shorter windows and Pacific time. Coverage, scale, strata, same-week donors, parameter sweeps and cross-cell transfer require their own released estimates wherever the harness lacks the requested contrast. Keep missing rows pending. |
| `tab:lab` | Requires physical trial logs and paired analysis for the same issued schedules. See the independent service evaluation below. |

### Independent service evaluation for the lab table

An authorized service evaluator uses `experiments/one-report-lab/` on a dedicated Linux Docker/cgroup-v2 host with kind, kubectl, PyYAML, an idle worker CPU and separate capacity for the client and control plane. Use the pinned environment and fixed load shape in the [lab README](../experiments/one-report-lab/README.md). The release must supply the selected cell, collection ID, issue timestamp, CPU conversion and worker CPU. With those values exported, the physical replay sequence is:

```bash
(
    cd experiments/one-report-lab
    : "${CELL:?}" "${COLLECTION:?}" "${ISSUE_US:?}" "${CORES_PER_UNIT:?}" "${WORKER_CPU:?}"
    args="--ledger $R/confirmation/ledger.ndjson --cell $CELL --collection $COLLECTION"
    args+=" --issue $ISSUE_US --cores-per-unit $CORES_PER_UNIT --shape load.csv"
    args+=" --seconds-per-hour 15 --reps 4 --seed 20261124"
    make plan NAME=selected-week ARGS="$args"
    WORKER_CPU="$WORKER_CPU" make up
    make run NAME=selected-week ARGS="$args"
    python3 -B analyze.py "$S/one-report-lab/selected-week" > "$S/one-report-lab/selected-week/analysis.json"
)
```

Four repeats are the lab README's example design; use the released repetition count for a matched reproduction. Archive the plan with ledger and load hashes, randomized order, host configuration, arrivals, resize events and counter samples. Verify each repeat contains P, Q-grid and E in each resource arm. Use the run-level metrics and within-repeat contrasts in `analysis.json`; retain failed or unresolved attempts and inspect raw timing for dispatch lag and block fractions. A synthetic plan or successful PDF build supplies no empirical service measurements.
