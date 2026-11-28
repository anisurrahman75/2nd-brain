#!/usr/bin/env bash
# Stream ClusterData2019 parquet shards from the public GCS buckets, verify each
# shard's MD5 against the bucket listing, keep only the columns the replay needs,
# and delete the raw shard. Re-running skips finished shards.
#
# Usage: fetch.sh TABLE [CELLS] [JOBS]
#   TABLE  collection_events | instance_events | machine_events | machine_attributes | instance_usage
#   CELLS  default "a b c d e f g h"
#   JOBS   parallel downloads, default 4
set -euo pipefail

TABLE=${1:?table}
CELLS=${2:-a b c d e f g h}
JOBS=${3:-4}
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../../.." && pwd)
DUCKDB=${DUCKDB:-$ROOT/.state/bin/duckdb}
OUT=$HERE/processed
# RECOVER=1 refetches only the collections that droplist.sh v1 wrongly dropped, into
# processed/<cell>/<table>_recovered/ (instance_events only).
SUFFIX=""
if [[ ${RECOVER:-0} == 1 ]]; then
  [[ $TABLE == instance_events ]] || { echo "RECOVER=1 supports instance_events only" >&2; exit 2; }
  SUFFIX=_recovered
fi
# instance_usage keeps only the offline funnel's candidate collections for each cell.
CANDIDATES=${CANDIDATES:-$ROOT/experiments/one-report-google2019/results/funnel-local}
TMP=$HERE/raw/tmp
mkdir -p "$OUT" "$TMP"

case $TABLE in
  instance_events)
    COLS="time,type,collection_id,scheduling_class,missing_type,collection_type,priority,
          alloc_collection_id,instance_index,machine_id,alloc_instance_index,
          resource_request.cpus AS request_cpus,resource_request.memory AS request_memory" ;;
  instance_usage)
    COLS="start_time,end_time,collection_id,instance_index,machine_id,alloc_collection_id,
          alloc_instance_index,collection_type,average_usage.cpus AS avg_cpu,
          maximum_usage.cpus AS max_cpu,random_sample_usage.cpus AS sample_cpu,sample_rate" ;;
  collection_events|machine_events|machine_attributes) COLS="*" ;;
  *) echo "unknown table $TABLE" >&2; exit 2 ;;
esac

one() {  # cell name md5 size
  set -euo pipefail
  local cell=$1 name=$2 md5=$3 size=$4
  local dest="$OUT/$cell/$TABLE$SUFFIX/${name%.parquet.gz}.parquet"
  [[ -s $dest ]] && return 0
  mkdir -p "$(dirname "$dest")"
  local raw="$TMP/$cell-$name"
  for try in 1 2 3 4 5; do
    if curl -sSf --retry 5 --retry-all-errors -o "$raw" "https://storage.googleapis.com/clusterdata_2019_$cell/$name" &&
       [[ $(openssl dgst -md5 -binary "$raw" | base64) == "$md5" ]]; then break; fi
    rm -f "$raw"; sleep $((try * 10))
  done
  [[ -s $raw ]] || { echo "FAILED $cell $name" >&2; return 1; }
  local rows where=""
  if [[ -n $SUFFIX ]]; then
    local keep="$OUT/$cell/recovered_collections.parquet"
    [[ -s $keep ]] || { echo "missing $keep: run droplist.sh $cell first" >&2; return 1; }
    where="WHERE collection_id IN (SELECT collection_id FROM read_parquet('$keep'))"
  elif [[ $TABLE == instance_usage ]]; then
    local keep="$CANDIDATES/$cell/candidates.parquet"
    [[ -s $keep ]] || { echo "missing $keep: run the offline funnel for $cell first" >&2; return 1; }
    where="WHERE collection_id IN (SELECT collection_id FROM read_parquet('$keep'))"
  elif [[ $TABLE == instance_* ]]; then
    local drop="$OUT/$cell/short_collections.parquet"
    [[ -s $drop ]] || { echo "missing $drop: run droplist.sh $cell first" >&2; return 1; }
    where="WHERE collection_id NOT IN (SELECT collection_id FROM read_parquet('$drop'))"
  fi
  rows=$("$DUCKDB" -noheader -list -c "COPY (SELECT $COLS FROM read_parquet('$raw') $where) TO '$dest.part' (FORMAT parquet, COMPRESSION zstd);
                                     SELECT count(*) FROM read_parquet('$dest.part');")
  [[ $rows =~ ^[0-9]+$ ]] || { echo "FAILED $cell $name: bad row count '$rows'" >&2; rm -f "$dest.part"; return 1; }
  mv "$dest.part" "$dest"
  rm -f "$raw"
  printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$cell" "$TABLE$SUFFIX" "$name" "$md5" "$size" "$rows" >> "$HERE/manifest.tsv"
  echo "$(date +%T) $cell $name rows=$rows"
}
export -f one
export TABLE COLS OUT TMP DUCKDB HERE CANDIDATES SUFFIX

for cell in $CELLS; do
  tok=""
  while :; do
    url="https://storage.googleapis.com/storage/v1/b/clusterdata_2019_$cell/o?prefix=$TABLE-&maxResults=1000&fields=nextPageToken,items(name,md5Hash,size)"
    [[ -n $tok ]] && url="$url&pageToken=$tok"
    page=$(curl -sSf --retry 5 "$url")
    "$DUCKDB" -noheader -csv -c "SELECT '$cell', name, md5Hash, size FROM (SELECT unnest(items, recursive:=true) FROM read_json_auto('/dev/stdin')) WHERE name LIKE '%.parquet.gz'" <<<"$page"
    tok=$(sed -n 's/.*"nextPageToken": *"\([^"]*\)".*/\1/p' <<<"$page")
    [[ -z $tok ]] && break
  done
done | tr ',' ' ' | xargs -P "$JOBS" -L 1 bash -c 'one "$@" || exit 255' _ ||
  { echo "FAILED $TABLE$SUFFIX $CELLS: at least one shard failed; rerun to resume" >&2; exit 1; }
echo "done $TABLE$SUFFIX $CELLS"
