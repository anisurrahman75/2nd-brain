#!/usr/bin/env bash
set -euo pipefail

usage() {
  echo 'Usage: cost-guard.sh QUERY CELL [--maximum_bytes_billed BYTES] [--yes]' >&2
  exit 2
}
[[ $# -ge 2 ]] || usage
query=$1
cell=$2
shift 2
cap=''
yes=false
while (($#)); do
  case "$1" in
    --maximum_bytes_billed)
      [[ -z $cap && $# -ge 2 && $2 =~ ^[1-9][0-9]*$ ]] || usage
      cap=$2
      shift 2
      ;;
    --yes) yes=true; shift ;;
    *) usage ;;
  esac
done

sql=$(mktemp)
trap 'rm -f "$sql"' EXIT
"$(dirname "$0")/render_sql.py" "$query" "$cell" > "$sql"
# The CLI's pretty output reports a single integer byte count. Fail closed on format changes.
estimate=$(LC_ALL=C bq --format=pretty query --use_legacy_sql=false --dry_run < "$sql")
python3 - "$estimate" "$cap" "${USD_PER_TIB:-6.25}" <<'PY'
from decimal import Decimal
import re
import sys

message, cap, rate = sys.argv[1:]
counts = re.findall(r'\bprocess ([0-9]+) bytes\b', message)
if len(counts) != 1:
    sys.exit("Unrecognized BigQuery dry-run estimate: " + message)
size = int(counts[0])
rate = Decimal(rate)
if not rate.is_finite() or rate <= 0:
    sys.exit("USD_PER_TIB must be a positive finite decimal")
print(f"Estimated scan: {size} bytes; estimated on-demand analysis cost: "
      f"USD {size * rate / 2**40:.6f} at USD {rate}/TiB", file=sys.stderr)
if cap and size > int(cap):
    sys.exit("Estimate exceeds --maximum_bytes_billed")
PY
if [[ $yes == false || -z $cap ]]; then
  echo 'Dry run only. Execution requires --maximum_bytes_billed BYTES and --yes.' >&2
  [[ $yes == false ]]
  exit
fi
bq query --use_legacy_sql=false --maximum_bytes_billed="$cap" < "$sql"
