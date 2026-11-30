# Google ClusterData2019 (trace v3)

This is a local copy of the eight-cell Borg trace from May 2019, taken from the public buckets `gs://clusterdata_2019_a` through `_h`. The data is CC-BY 4.0. Cite Tirmazi et al., "Borg: the Next Generation", EuroSys 2020, and the v3 format document. [Release notes](https://github.com/google/cluster-data/blob/master/ClusterData2019.md)

The buckets can be downloaded without an account or Google Group membership. [`fetch.sh`](fetch.sh) streams the `.parquet.gz` shards, which are plain Parquet despite the name, and checks each shard's MD5 against the bucket listing. It keeps only the columns the replay needs in `processed/<cell>/<table>/`, written as zstd Parquet, then deletes the raw shard. Each finished shard adds a row to `manifest.tsv` with its cell, table, shard, MD5, source size and row count. Re-running the script skips shards that are already finished.

```bash
./fetch.sh instance_events "a b c d e f g h" 4   # table, cells, parallel downloads
```

Collection events are complete. The v2 droplist retains time-zero collections and conflicting final event types. It drops collections with positive first event time and a single terminal event type less than six days after the clipped first event. The previous filter is `short_collections.v1.parquet`. Recovery projects the IDs in v1 minus v2 into `instance_events_recovered/`. The funnel and extraction combine both event directories after the last recovery-log line ends in `recover exit=0` and the two shard inventories reconcile. Only finished Parquet files contribute.

## Candidate usage and population totals

Preserve the exact previous candidate Parquet file before rerunning the funnel. For each cell, supply an independently obtained bucket inventory as a headerless TSV with five columns in order: cell, source table, shard basename (including `.parquet.gz`), base64 MD5 and source byte count. Include the complete listings for collection events, instance events and instance usage. The local projection manifest supplies the sixth column, kept rows, for legacy shards. A completion marker alone cannot establish completeness.

```bash
./fetch_usage.sh a /path/to/new/candidates.parquet /path/to/source-inventory.tsv \
  --old-candidates /path/to/old/candidates.parquet
./verify_provenance a /path/to/new/candidates.parquet /path/to/source-inventory.tsv
```

For cells with no legacy usage, omit `--old-candidates`. With a legacy filter, the downloader checks each existing shard against the checksum-verified source projected with that filter, including duplicate counts. It writes newly covered collections to `instance_usage_extra/`. For a source shard with no legacy projection, the supplement contains the full new candidate selection. This saves local projection space; obtaining population totals still requires reading each source shard. Use `--bucket /local/bucket` or a `file://` URL to read local sources.

Each usage shard has a JSON receipt beside its new projection. It binds the source listing, filter digest, exact columns, preprocessing scripts, legacy manifest entry when present, and hashes of projected and population files. Resume and verification check the receipts against the current inputs. `source-inventory.tsv` and the verified original candidate file are retained in the processed cell directory. Complete audit and freeze verify these bindings.

`usage_population/` contains per-shard raw observed microseconds and finite, nonnegative mean-CPU integrals, split at trace-day boundaries from 600 seconds. Rows are grouped by collection type, candidate membership, odd/even ID and zero, child or unknown alloc ID. These totals include source multiplicities. Accepted replay exposure is measured separately after window and machine validation.

Columns kept:

- `collection_events`, `machine_events`, `machine_attributes`: every column.
- `instance_events`: everything except `constraint`. `resource_request` is flattened to `request_cpus` and `request_memory`.
- `instance_usage`: window bounds, instance and alloc keys, `avg_cpu`, `max_cpu`, `sample_cpu` and `sample_rate`. The memory fields and CPU distributions are dropped. Rows are kept only for the collections in the offline funnel's `candidates.parquet` for that cell (override the directory with `CANDIDATES`).

Measured from the author's connection on 2026-11-26:

- Downloads run at about 5.6 MB/s. Reading only some columns does not reduce the bytes transferred.
- The event tables total about 165 GB of source data across all cells.
- `instance_usage` is 340–446 GB of source data per cell. The projected copy is about 28% of the source size, so download usage only for cells and collections that pass the eligibility funnel.

Open checks:

- Google never announced the Parquet shards, which appeared on 2023-04-28. Before relying on them, compare row counts with the JSON for one small table.
- See [Google cluster data group findings](../../../research/reports/Google%20cluster%20data%20group%20findings.md) for time origin, per-cell time zones, alloc double counting and request-join rules.
