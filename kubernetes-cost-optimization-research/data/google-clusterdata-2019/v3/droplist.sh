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
VERSION=2
for cell in $CELLS; do
  dir=$HERE/processed/$cell
  if [[ -s $dir/short_collections.parquet && ! -s $dir/short_collections.version ]]; then
    mv "$dir/short_collections.parquet" "$dir/short_collections.v1.parquet"
  fi
  "$DUCKDB" -c "
    COPY (
      WITH ce AS (SELECT collection_id, time, type
                  FROM read_parquet('$dir/collection_events/*.parquet')),
      g AS (SELECT collection_id, min(time) AS first_raw, max(time) AS last_t
            FROM ce GROUP BY collection_id),
      last_ev AS (SELECT c.collection_id, count(DISTINCT c.type) AS n_types, min(c.type) AS last_type
                  FROM ce c JOIN g USING (collection_id) WHERE c.time = g.last_t
                  GROUP BY c.collection_id)
      SELECT collection_id FROM g JOIN last_ev USING (collection_id)
      WHERE first_raw > 0 AND n_types = 1 AND last_type BETWEEN 5 AND 8
        AND last_t - greatest(first_raw, 600000000) < 6 * 86400000000
    ) TO '$dir/short_collections.parquet' (FORMAT parquet, COMPRESSION zstd);"
  echo "$VERSION" > "$dir/short_collections.version"
  if [[ -s $dir/short_collections.v1.parquet ]]; then
    "$DUCKDB" -c "
      COPY (SELECT collection_id FROM read_parquet('$dir/short_collections.v1.parquet')
            EXCEPT SELECT collection_id FROM read_parquet('$dir/short_collections.parquet'))
      TO '$dir/recovered_collections.parquet' (FORMAT parquet, COMPRESSION zstd);"
    echo "$cell recovered $("$DUCKDB" -noheader -list -c "SELECT count(*) FROM read_parquet('$dir/recovered_collections.parquet')") collections dropped by v1"
  fi
  echo "$cell $("$DUCKDB" -noheader -list -c "SELECT count(*) FROM read_parquet('$dir/short_collections.parquet')") short collections"
done
