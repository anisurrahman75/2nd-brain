#!/usr/bin/env bash
# List collections that can never be eligible. A collection is dropped only when its
# lifecycle is fully bounded inside the trace and too short:
#   - its first collection event is after timestamp zero (not left-censored),
#   - its final collection event is a unique FAIL, FINISH, KILL or LOST (no tie at that time),
#   - and it ends less than 6 days after it appears (clipped to the 600 s trace origin).
# Eligibility needs an observed instance-hour in each of 7 lookback days plus exposure in
# the following week, so these collections contribute to no target, donor or prior.
# fetch.sh drops their instance_events and instance_usage rows.
#
# Version 1 (before 2026-11-28) ignored time-zero events and terminal ties, and wrongly
# dropped left-censored jobs. If processed/<cell>/short_collections.parquet came from v1,
# this script keeps it as short_collections.v1.parquet and writes
# recovered_collections.parquet (v1 minus v2) so their rows can be fetched again.
#
# Usage: droplist.sh [CELLS]   (requires processed/<cell>/collection_events)
set -euo pipefail
CELLS=${1:-a b c d e f g h}
HERE=$(cd "$(dirname "$0")" && pwd)
DUCKDB=${DUCKDB:-$(cd "$HERE/../../.." && pwd)/.state/bin/duckdb}
VERSION=3
for cell in $CELLS; do
  dir=$HERE/processed/$cell
  if [[ -s $dir/short_collections.parquet && ! -s $dir/short_collections.version ]]; then
    mv "$dir/short_collections.parquet" "$dir/short_collections.v1.parquet"
  fi
  if [[ -s $dir/short_collections.version && $(cat "$dir/short_collections.version") == 2 && ! -e $dir/short_collections.v2.parquet ]]; then
    cp "$dir/short_collections.parquet" "$dir/short_collections.v2.parquet"
  fi
  "$DUCKDB" -c "
    COPY (
      WITH ce AS (SELECT collection_id,time,type,missing_type,
                         min(time) OVER w first_raw,max(time) OVER w last_t
                  FROM read_parquet('$dir/collection_events/*.parquet')
                  WINDOW w AS (PARTITION BY collection_id))
      SELECT collection_id FROM ce GROUP BY collection_id,first_raw,last_t
      HAVING first_raw > 0 AND count(time)=count(*) AND count(type)=count(*)
        AND bool_and(coalesce(missing_type,0)=0)
        AND bool_and(type=0) FILTER (WHERE time=first_raw)
        AND count(DISTINCT type) FILTER (WHERE time=last_t)=1
        AND bool_and(type BETWEEN 5 AND 8) FILTER (WHERE time=last_t)
        AND last_t - greatest(first_raw, 600000000) < 6 * 86400000000
    ) TO '$dir/short_collections.parquet' (FORMAT parquet, COMPRESSION zstd);"
  echo "$VERSION" > "$dir/short_collections.version"
  if compgen -G "$dir/short_collections.v[12].parquet" >/dev/null; then
    "$DUCKDB" -c "
      COPY (SELECT collection_id FROM read_parquet('$dir/short_collections.v[12].parquet')
            EXCEPT SELECT collection_id FROM read_parquet('$dir/short_collections.parquet'))
      TO '$dir/recovered_collections.parquet' (FORMAT parquet, COMPRESSION zstd);"
    echo "$cell recovered $("$DUCKDB" -noheader -list -c "SELECT count(*) FROM read_parquet('$dir/recovered_collections.parquet')") collections dropped by v1"
  fi
  echo "$cell $("$DUCKDB" -noheader -list -c "SELECT count(*) FROM read_parquet('$dir/short_collections.parquet')") short collections"
done
