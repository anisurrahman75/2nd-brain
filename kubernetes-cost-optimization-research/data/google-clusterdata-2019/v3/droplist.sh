#!/usr/bin/env bash
# List collections that can never be eligible: they end (FAIL, FINISH, KILL or LOST
# as their final collection event) less than 6 days after they appear (clipped to
# the 600 s trace origin). Eligibility needs an observed instance-hour in each of
# 7 lookback days, so these collections contribute to no target, donor or prior.
# fetch.sh drops their instance_events and instance_usage rows.
#
# Usage: droplist.sh [CELLS]   (requires processed/<cell>/collection_events)
set -euo pipefail
CELLS=${1:-a b c d e f g h}
HERE=$(cd "$(dirname "$0")" && pwd)
DUCKDB=${DUCKDB:-$(cd "$HERE/../../.." && pwd)/.state/bin/duckdb}
for cell in $CELLS; do
  "$DUCKDB" -c "
    COPY (
      SELECT collection_id FROM (
        SELECT collection_id,
               greatest(coalesce(min(time) FILTER (WHERE time > 0), 600000000), 600000000) AS first_t,
               max(time) AS last_t, arg_max(type, time) AS last_type
        FROM read_parquet('$HERE/processed/$cell/collection_events/*.parquet')
        GROUP BY collection_id)
      WHERE last_type BETWEEN 5 AND 8 AND last_t - first_t < 6 * 86400000000
    ) TO '$HERE/processed/$cell/short_collections.parquet' (FORMAT parquet, COMPRESSION zstd);"
  echo "$cell $("$DUCKDB" -noheader -list -c "SELECT count(*) FROM read_parquet('$HERE/processed/$cell/short_collections.parquet')") short collections"
done
