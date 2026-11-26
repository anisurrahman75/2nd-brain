#!/usr/bin/env python3
"""Print one single-cell GoogleSQL statement. Never connect to BigQuery."""
import argparse
from pathlib import Path

SQL = Path(__file__).resolve().parent / "sql"


def render(query, cell):
    if cell not in tuple("abcdefgh") or query not in ("eligibility_funnel", "reproduce_van_loo", "extract_cohort"):
        raise ValueError("Unknown cell or query")
    if query == "reproduce_van_loo" and cell != "a":
        raise ValueError("The van Loo reproduction is pinned to cell a")
    statement = (SQL / (query + ".sql")).read_text()
    return statement.replace("-- INCLUDE cohort.inc.sql", (SQL / "cohort.inc.sql").read_text()).replace("CELL", cell)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query", choices=["eligibility_funnel", "reproduce_van_loo", "extract_cohort"])
    parser.add_argument("cell", choices=list("abcdefgh"))
    args = parser.parse_args()
    print(render(args.query, args.cell))
