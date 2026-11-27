# Google ClusterData2019 (trace v3)

This is a local copy of the eight-cell Borg trace from May 2019, taken from the public buckets `gs://clusterdata_2019_a` through `_h`. The data is CC-BY 4.0. Cite Tirmazi et al., "Borg: the Next Generation", EuroSys 2020, and the v3 format document. [Release notes](https://github.com/google/cluster-data/blob/master/ClusterData2019.md)

The buckets can be downloaded without an account or Google Group membership. [`fetch.sh`](fetch.sh) streams the `.parquet.gz` shards, which are plain Parquet despite the name, and checks each shard's MD5 against the bucket listing. It keeps only the columns the replay needs in `processed/<cell>/<table>/`, written as zstd Parquet, then deletes the raw shard. Each finished shard adds a row to `manifest.tsv` with its cell, table, shard, MD5, source size and row count. Re-running the script skips shards that are already finished.

```bash
./fetch.sh instance_events "a b c d e f g h" 4   # table, cells, parallel downloads
```

Rows kept: `collection_events` are complete, so collection-level counts such as the van Loo reproduction are unaffected. [`droplist.sh`](droplist.sh) lists collections whose final collection event is FAIL, FINISH, KILL or LOST less than 6 days after they appear. Eligibility needs an observed instance-hour in each of 7 lookback days, so these collections can never be a target, donor or prior. `fetch.sh` removes their `instance_events` and `instance_usage` rows. In cell a this keeps 22,645 of 5.2 million collections, and about 55% of instance-event rows in the earliest shards. Run `droplist.sh` after `collection_events` finishes and before downloading instance tables. The `kept_rows` column in `manifest.tsv` counts rows after this filter.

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
