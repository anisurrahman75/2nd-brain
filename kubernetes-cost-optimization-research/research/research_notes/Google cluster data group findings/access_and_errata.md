# Google ClusterData2019 (trace v3): access routes, announcements, and known errata

Research date: 2026-11-26. Sources: googleclusterdata-discuss threads, github.com/google/cluster-data (docs and commit history), and an anonymous, free listing of the public GCS buckets through the JSON API (`https://storage.googleapis.com/storage/v1/b/clusterdata_2019_<cell>/o`). No BigQuery queries were run.

## Access: BigQuery, GCS download, permissions, costs, membership

### Takeaway
The 2019 trace has two access routes. Route 1 is the BigQuery project `google.com:google-cluster-data`; queries must run and bill in **your own** GCP project. Route 2 is free, anonymous download from eight public GCS buckets, `gs://clusterdata_2019_a` … `_h`, plus `gs://clusterdata_2019_schema`. The buckets hold gzipped newline-delimited JSON (Aug 2020) and, alongside it, `.parquet.gz` shards (created 2023-04-28). Group membership is not needed for either route. Membership only gates posting to the list, and you must fill in a "reason" to join.

### Cited Findings
**Original access model (BigQuery only)**
- John Wilkes announced the trace on **2 Apr 2020**. Access was through Google BigQuery, which needs a Google account; he noted this "may cause issues" for some people. He also warned: "Be careful about making queries across the entire dataset to avoid racking up too many Cloud charges." — [Announcement thread](https://groups.google.com/g/googleclusterdata-discuss/c/XNNNggYJ2TU)
- On 3 Apr 2020 a user asked to download the data, as was possible for 2011. Wilkes replied that the traces are about 2.8 TiB, so "downloading them is not the best option". On 4 Apr 2020 he added that downloading "isn't possible right now" and suggested the 2011 traces instead. The user had said Google is not reachable from China. — [Announcement thread](https://groups.google.com/g/googleclusterdata-discuss/c/XNNNggYJ2TU)
- ClusterData2019.md **still says today**: "Because of it's size (about 2.4TiB compressed), we are only making the trace data available via Google BigQuery". The README was last changed on 2020-05-01, so it was never updated for the GCS route. It defers to the "Google cluster-usage traces v3" document (a Google Drive PDF, id `10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9`) for "download and access instructions". — [ClusterData2019.md](https://github.com/google/cluster-data/blob/master/ClusterData2019.md); commit history (2020-04-01 #20, 2020-04-22, 2020-05-01) via [GitHub API](https://api.github.com/repos/google/cluster-data/commits?path=ClusterData2019.md)

**BigQuery permissions error**
- google/cluster-data issue #25 (around Jan 2021; GitHub issues are now disabled, so this was seen only through a mirror) reported "User does not have bigquery.jobs.create permission in project google.com:google-cluster-data". The answer was that the project only hosts the data and does not run jobs: you must create or select your own billing-enabled project and query the public tables from it. The same issue lists datasets `clusterdata_2019_a` … `clusterdata_2019_h` in that project. — [githubhot mirror of issue #25](https://githubhot.com/repo/google/cluster-data/issues/25) (fetch failed on a TLS error; content comes from the search-result summary only, so treat it as moderately reliable)
- Google's own BigQuery docs list "User does not have bigquery.jobs.create permission in project" as a common IAM access-denied error. — [BigQuery troubleshoot access control](https://docs.cloud.google.com/bigquery/docs/troubleshoot-access-control)

**Cost of BigQuery**
- Nan Deng (Google), 11 Aug 2020: "We learned that querying BigQuery, although convenient, is expensive to many people". He gave this as the reason for adding a non-BigQuery download. — [Update on the cluster trace v3](https://groups.google.com/g/googleclusterdata-discuss/c/WuRDhbI8YzA)
- Nan Deng, 29 Aug 2020: "The 2.4T number is estimated by BigQuery", and GCS sizes are "in the range of several hundreds GiB to 1 TiB per cell". — [Clusterdata 2019 traces thread](https://groups.google.com/g/googleclusterdata-discuss/c/gEpxlK__80g)

**GCS download (JSON), announced 11 Aug 2020**
- Each cell has its own bucket, `clusterdata_2019_${CELL}`, holding 5 tables. Files are GZIP-compressed, newline-separated JSON. Int64 fields are encoded as **strings** in the JSON. Schemas are in the separate bucket `clusterdata_2019_schema`. Download with `gsutil cp`. — [Update on the cluster trace v3](https://groups.google.com/g/googleclusterdata-discuss/c/WuRDhbI8YzA)
- Per-cell JSON totals from `gsutil du -s gs://clusterdata_2019_*`, posted by Nan Deng on 29 Aug 2020 (bytes): a 1,016,104,602,188; b 941,194,260,195; c 1,077,091,693,570; d 1,027,676,999,793; e 819,120,728,912; f 1,035,719,917,889; g 879,672,273,744; h 928,295,684,735; schema 6,396. That is about 7.7 TB in all. — [Clusterdata 2019 traces thread](https://groups.google.com/g/googleclusterdata-discuss/c/gEpxlK__80g)
- On 17 Jan 2022 a community member shared a GCS browser link, said the files can be downloaded directly or by script, and noted they are JSON, with eight cells a–h. — [Request for Datasets](https://groups.google.com/g/googleclusterdata-discuss/c/R2hpPURhyUc)
- On 8–9 Dec 2022 a user said research was "stuck due to the unavailability of clusterdata-2019". Wilkes pointed them to the instructions in ClusterData2019.md. — [clusterdata-2019 trace dataset thread](https://groups.google.com/g/googleclusterdata-discuss/c/An9ATNclkW8)
- The google/cluster-data repo migrated its `gsutil` usage to `gcloud storage` on 2026-02-17 (commit #38). — [GitHub commits](https://github.com/google/cluster-data/commits/master)

**Bucket layout, verified directly on 2026-11-26 with anonymous unauthenticated JSON-API listing at no cost**
- All 8 buckets and `clusterdata_2019_schema` can be listed anonymously. Each cell bucket holds 5 tables: `collection_events`, `instance_events`, `instance_usage`, `machine_events`, `machine_attributes`. Each table exists as `<table>-NNNNNNNNNNNN.json.gz` (created 2020-08-07/08) **and** as `<table>-NNNNNNNNNNNN.parquet.gz` (created 2023-04-28). — [clusterdata_2019_a listing](https://storage.googleapis.com/storage/v1/b/clusterdata_2019_a/o?maxResults=50)
- The schema bucket holds `collection_events.schema.json`, `instance_events.schema.json`, `instance_usage.schema.json`, `machine_attributes.schema.json` and `machine_events.schema.json`, all created 2020-08-08. — [clusterdata_2019_schema listing](https://storage.googleapis.com/storage/v1/b/clusterdata_2019_schema/o)
- Shard counts and sizes per cell (JSON / parquet):

| Cell | instance_usage JSON | instance_usage parquet | instance_events JSON | instance_events parquet | collection_events JSON / parquet | bucket total |
|---|---|---|---|---|---|---|
| a | 1556 files, 915.6 GiB | 12085, 407.5 GiB | 57, 29.4 GiB | 1718, 19.7 GiB | 10 / 25 | 1374.4 GiB |
| b | 1463, 850.3 | 11428, 386.4 | 49, 25.8 | 1427, 16.4 | 4 / 11 | 1279.7 |
| c | 1617, 929.7 | 12580, 446.1 | 151, 71.0 | 3414, 45.4 | 14 / 36 | 1495.8 |
| d | 1579, 915.6 | 12241, 422.5 | 84, 40.8 | 2123, 24.2 | 5 / 12 | 1404.1 |
| e | 1302, 737.7 | 9782, 340.0 | 51, 25.0 | 1524, 15.9 | 1 / 6 | 1119.0 |
| f | 1575, 922.7 | 12259, 416.6 | 239, 41.6 | 1180, 13.1 | 1 / 6 | 1394.5 |
| g | 1390, 795.3 | 10914, 360.6 | 45, 23.7 | 1530, 16.8 | 1 / 6 | 1196.8 |
| h | 1271, 836.0 | 11179, 382.1 | 1090, 28.1 | 1210, 12.1 | 1 / 14 | 1259.0 |

  Source: my own listing of `https://storage.googleapis.com/storage/v1/b/clusterdata_2019_{a..h}/o`. `machine_events` and `machine_attributes` are one file each per format. — [bucket a listing](https://storage.googleapis.com/storage/v1/b/clusterdata_2019_a/o?maxResults=50)
- Every object's listing includes an **`md5Hash`** (base64) and a size, which serve as per-shard checksums. Example: `collection_events-000000000000.json.gz` in cell a has md5 `XWYyLf0GfH73SLAquvx1jQ==` and is 133,462,892 bytes. Google publishes no separate checksum manifest that I found. — [bucket a listing](https://storage.googleapis.com/storage/v1/b/clusterdata_2019_a/o?maxResults=50)
- A 2026 paper fetched parquet with `gsutil -m cp gs://clusterdata_2019_b/instance_events*.parquet.gz` and reported the full instance_events set as ≈163 GB in 14,127 parquet files. — [Springer, Computing 2026](https://link.springer.com/article/10.1007/s00607-026-01718-w). My listing totals 14,126 instance_events parquet shards and about 163.6 GiB, consistent within one file.

**Group membership**
- Since **15 Oct 2015**, joining requires a membership request instead of automatic joining, as an anti-spam measure. "Legitimate requests" are approved quickly. The thread is locked. — [signup for this group now requires asnwering a question](https://groups.google.com/g/googleclusterdata-discuss/c/a4e4MfKtuwA)
- ClusterData2019.md: "you MUST fill out the 'reason' field, or your application will be rejected." — [ClusterData2019.md](https://github.com/google/cluster-data/blob/master/ClusterData2019.md)
- Many 2025 threads are titled "Request for Access to ClusterData 2019 Dataset via BigQuery" (13 May 2025) or similar. These had no visible replies, which suggests people wrongly believe access is granted per person. — [zWRVe72obRo](https://groups.google.com/g/googleclusterdata-discuss/c/zWRVe72obRo); thread list on the [group page](https://groups.google.com/g/googleclusterdata-discuss) (other examples: /c/0zn3dZMxB4U, /c/LHV93apRkqU, /c/fkxHqtKR0hA)

### Inferences
- Joining the group is not technically required to read the data. The buckets are publicly listable without credentials. Whether the BigQuery tables are public was not tested, because running BigQuery was out of scope. Issue #25 suggests anyone can query them from their own project.
- The JSON shards have not been rewritten since August 2020. Cell a's JSON tables sum to about 946.2 GiB (1.016e12 bytes), which matches Nan Deng's 29 Aug 2020 `gsutil du` figure for cell a, and the JSON `timeCreated` dates are all 2020-08-07/08.
- The parquet shards are a 2023 re-export, probably straight from the BigQuery tables. They are about 2.2–2.6x smaller than the JSON. Downloading them costs nothing to the requester: the buckets are not requester-pays, since anonymous listing worked. Expect normal internet egress throughput limits.
- Doc versus reality gap: the GitHub README still says "only … BigQuery", so researchers who read only the README miss the GCS route. This likely explains the steady flow of "request access" posts.
- The 2.4 TiB (README), 2.8 TiB (Wilkes, Apr 2020) and ~7.7 TB (JSON on GCS) figures measure different encodings: BigQuery-compressed storage versus gzipped JSON. They do not contradict each other.

### Gaps
- No Google post announcing the 2023-04-28 parquet shards was found in the group or the repo. Whether parquet content is row-for-row identical to the BigQuery tables and JSON is **unverified**. No official statement exists, and I did not compare contents. The schema of the parquet files (for example int64 typing as opposed to strings) was not inspected.
- The exact current BigQuery cost of a full scan is unknown. No thread quotes a dollar figure. Users would apply standard on-demand pricing to the scanned bytes.
- The Drive-hosted v3 PDF (the "download and access instructions") could not be fetched. Its exact current wording on the GCS and parquet routes is unknown. A copy attached to the group as "Google cluster-usage traces v3_gg.pdf" also exists ([group attachment](https://02075833655549046200.googlegroups.com/attach/610d690a6080d/Google%20cluster-usage%20traces%20v3_gg.pdf?part=0.1)).
- I found no reports of corrupt or failed shard downloads in the group.

## Announcements, versions, and doc revisions

### Takeaway
Timeline: v3 trace announced 2 Apr 2020 (BigQuery). Proto schema added 1 May 2020. Fix release and JSON-on-GCS on 10–12 Aug 2020, with the doc updated and corrected again 19 Aug 2020. Parquet shards added silently 28 Apr 2023. Power traces announced 28 Feb 2024. No re-release of the core data has been announced since Aug 2020.

### Cited Findings
- **2 Apr 2020**: "A new Google cluster trace of 8 clusters from May 2019 is now available". The announcement covers 8 Borg cells for May 2019, 5-minute CPU usage histograms, alloc sets, and job-parent links. The citation requested is Tirmazi et al., "Borg: the Next Generation", EuroSys '20, DOI 10.1145/3342195.3387517. — [XNNNggYJ2TU](https://groups.google.com/g/googleclusterdata-discuss/c/XNNNggYJ2TU)
- **1 May 2020**: `clusterdata_trace_format_v3.proto` added to the repo. — [GitHub commits](https://github.com/google/cluster-data/commits/master)
- **10 Aug 2020**: proto updated (#23): "changes all uint64 fields to int64 so that it is easier to export the data to other format, e.g. AVRO, using BigQuery". — [commit b3b63fb4](https://github.com/google/cluster-data/commit/b3b63fb4)
- **11 Aug 2020**: "Update on the cluster trace v3", from Nan Deng. It announced minor fixes (see Errata below) and JSON on GCS. **12 Aug 2020**: Wilkes said "The documentation has also been updated to reflect these changes", including new information on Borg priority values. — [WuRDhbI8YzA](https://groups.google.com/g/googleclusterdata-discuss/c/WuRDhbI8YzA)
- **12 Aug 2020**: ClusterData2019 Colab with example queries and graphs added; minor update on 17 Aug 2020. — [GitHub commits](https://github.com/google/cluster-data/commits/master)
- **19 Aug 2020**: Wilkes: "The documentation has been updated", correcting the file-extension error. — [WuRDhbI8YzA](https://groups.google.com/g/googleclusterdata-discuss/c/WuRDhbI8YzA)
- **28 Apr 2023**: `.parquet.gz` shards created in all 8 buckets (object `timeCreated`). There was no announcement. — [bucket a listing](https://storage.googleapis.com/storage/v1/b/clusterdata_2019_a/o?maxResults=50)
- **27 Feb 2024 (repo) / 28 Feb 2024 (group)**: "2019 Power Traces Now Available", posted by Jyotsna Prakash. It covers 57 power domains for May 2019 and is available via BigQuery or CSV. 55 of the domains belong to the eight 2019 cells and 2 are medium-voltage power-plane cells. Details are in PowerData2019.md and `power_trace_documentation.pdf`, and the post links a Colab. — [VzC1BONPvlE](https://groups.google.com/g/googleclusterdata-discuss/c/VzC1BONPvlE); [PowerData2019.md](https://github.com/google/cluster-data/blob/master/PowerData2019.md)
- Later repo commits through 2026-08-07 are bibliography additions and the gsutil to gcloud migration only. They contain no data or schema change. — [GitHub commits](https://github.com/google/cluster-data/commits/master)

### Inferences
- Any analysis that predates Aug 2020 used data where `collection_events.user` was empty and timestamps were uint64.
- The v3 PDF has at least three revisions: Apr 2020, about 12 Aug 2020, and 19 Aug 2020. It is hosted on Drive without visible version numbers.

### Gaps
- PDF revision identifiers or dates after Aug 2020 could not be confirmed.
- A question about the location of the power-trace cells (21 Apr 2025, [qqImhARalR4](https://groups.google.com/g/googleclusterdata-discuss/c/qqImhARalR4)) was not read in detail.

## Errata and known data issues

### Takeaway
Only two Google-confirmed data defects exist, and both were fixed in the Aug 2020 update: the empty `collection_events.user` field, and the uint64 to int64 timestamp type change. There was one documentation erratum, the wrong `.json.gzip` extension, corrected 19 Aug 2020. The 2025 "Instance_events table issue" and "Error with Event Type" threads are not trace bugs. The second was explicitly attributed to user software, and the first received no reply.

### Cited Findings
- **Empty user field (fixed)**: the `collection_events` "user" field was empty because of a bug and now holds the obfuscated owner name. Announced 11 Aug 2020. — [WuRDhbI8YzA](https://groups.google.com/g/googleclusterdata-discuss/c/WuRDhbI8YzA)
- **Timestamp type (changed)**: all timestamps moved from uint64 to int64 with unchanged values, for AVRO compatibility. Nan Deng said this should not break anyone. — [WuRDhbI8YzA](https://groups.google.com/g/googleclusterdata-discuss/c/WuRDhbI8YzA); [commit b3b63fb4](https://github.com/google/cluster-data/commit/b3b63fb4)
- **JSON int64 encoding**: int64 fields appear as strings in the JSON shards. This is a parsing gotcha, not a bug. — [WuRDhbI8YzA](https://groups.google.com/g/googleclusterdata-discuss/c/WuRDhbI8YzA)
- **Doc erratum (fixed)**: the documented pattern `${TABLE}-*.json.gzip` caused "CommandException: No URLs matched" (reported 17 Aug 2020). Nan Deng: "You are right. It should be .json.gz." The doc was updated 19 Aug 2020. — [WuRDhbI8YzA](https://groups.google.com/g/googleclusterdata-discuss/c/WuRDhbI8YzA)
- **"Error with Event Type when Testing Random Day" (29 Jun – 3 Jul 2025)**: a simulation started mid-trace saw a KILL for a task submitted the previous day. Wilkes said the error is in the user's software, not the trace. You must replay all start and stop events before the window to know the running set ("the only way to avoid surprises like the one you encountered"), or treat a kill for an unseen task as a task already running. — [zTtOxPd8yCY](https://groups.google.com/g/googleclusterdata-discuss/c/zTtOxPd8yCY)
- **"Instance_events table issue" (4 Aug 2025)**: a PhD student found that most jobs had fewer than 3 tasks, an average of 3–7 per file, and about 5% of jobs with more than 100 tasks. They asked whether this distribution is real or their own bug. The thread has no reply. — [coVE5udbrvQ](https://groups.google.com/g/googleclusterdata-discuss/c/coVE5udbrvQ)
- **JSON to CSV "extra data" error (Jun–Jul 2022)**: this comes from parsing newline-delimited JSON as a single JSON document. It is a user-side issue. — [R2hpPURhyUc](https://groups.google.com/g/googleclusterdata-discuss/c/R2hpPURhyUc)
- **Completeness worry (Aug 2020)**: a user who had downloaded about 1 T was unsure it was complete. Nan Deng explained the size difference between BigQuery and GCS and posted per-cell byte totals for verification. — [gEpxlK__80g](https://groups.google.com/g/googleclusterdata-discuss/c/gEpxlK__80g)

### Inferences
- The low task-per-job counts in the 2025 thread are plausibly genuine. Many 2019 collections are single-task, and the user processed instance_events shard by shard, which can split jobs across files. Neither point was confirmed in the thread, so treat it as an open question and not as an erratum.
- Researchers can verify their downloads against each object's `md5Hash` and against the 2020 per-cell `du` totals.

### Gaps
- I found no group reports of duplicated records, corrupt shards, or time gaps in particular cells. I cannot rule them out, because several group thread pages were truncated by the fetcher and the GitHub issue tracker is disabled.
- Nobody has documented whether the 2023 parquet re-export introduced or fixed any differences.

## Rules: licence, citation, reporting papers

### Takeaway
The data and the documentation are licensed CC-BY 4.0. Cite Tirmazi et al., EuroSys 2020, "Borg: the Next Generation". Google asks users to tell the mailing list about their work, and papers are collected in the repo's `bibliography.bib`.

### Cited Findings
- "The data and trace documentation are made available under the CC-BY license. By downloading it or using them, you agree to the terms of this license" (links CC BY 4.0). — [ClusterData2019.md](https://github.com/google/cluster-data/blob/master/ClusterData2019.md)
- The requested citation is Tirmazi et al., "Borg: the Next Generation", EuroSys '20, DOI 10.1145/3342195.3387517. ClusterData2019.md also points to the 2015 Borg paper for background. — [XNNNggYJ2TU](https://groups.google.com/g/googleclusterdata-discuss/c/XNNNggYJ2TU); [ClusterData2019.md](https://github.com/google/cluster-data/blob/master/ClusterData2019.md)
- The power trace is also CC-BY. Its doc says "If you use this data we'd appreciate if you cite the paper and let us know about your work! The best way to do so is through the mailing list." — [PowerData2019.md](https://github.com/google/cluster-data/blob/master/PowerData2019.md)
- Licence terms were added to the repo on 2018-11-27. The repo's bibliography (`bibliography.bib`) is updated through PRs, most recently 2026-08-07 (#39, "Add Yildiz et al. 2024–2026 papers (v3 trace usage)"). — [GitHub commits](https://github.com/google/cluster-data/commits/master)

### Inferences
- The way to report a paper is a PR adding a bibtex entry to `bibliography.bib`, or a mailing-list post.

### Gaps
- The exact wording of any citation or acknowledgement requirement inside the v3 PDF was not verified, because the PDF was not fetched.
