"""Run two weekly issues using only the checked-in synthetic API responses."""
import argparse
import gzip
import json
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from weekly_rightsizer.__main__ import run
from weekly_rightsizer.engine import Settings
from weekly_rightsizer.inputs import Prometheus, SPAN, STEP
from weekly_rightsizer.storage import JsonStore

FIXTURES = Path(__file__).parent / "fixtures"
FIRST = 1796169600  # 2026-12-02 00:00 UTC


class FixtureKubernetes:
    def __init__(self):
        self.resources = json.loads((FIXTURES / "kubernetes.json").read_text())

    def items(self, resource):
        return iter(self.resources[resource])


class FixturePrometheus(Prometheus):
    def __init__(self):
        super().__init__("http://fixture.invalid", "demo", fetch=self.fetch_matrix)

    def fetch_matrix(self, url):
        request = urlsplit(url)
        assert request.path == "/api/v1/query_range"
        params = parse_qs(request.query)
        end = int(params["end"][0])
        assert int(params["start"][0]) == end - SPAN + STEP
        assert params["step"] == [str(STEP)]
        key = next(k for k, query in self.queries.items() if params["query"] == [query])
        with gzip.open(FIXTURES / (key + ".json.gz"), "rt") as handle:
            response = json.load(handle)
        for series in response["data"]["result"]:
            for point in series["values"]:
                point[0] += end - FIRST
        return response


def issue(directory, when, cfg=Settings()):
    return run(JsonStore(directory), directory, when, "demo", cfg,
               FixturePrometheus(), FixtureKubernetes(), metrics=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    for when in (FIRST, FIRST + SPAN):
        issue(args.directory, when)
        print(args.directory / "reports" / str(when) / "report.md")
