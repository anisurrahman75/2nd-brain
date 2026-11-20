.DEFAULT_GOAL := help
.PHONY: help build collector test image report routing-lab paper

help:
	@printf '%s\n' 'build, collector  Build the Linux collector' 'test              Check Go, scripts and Python entry points' 'image             Package the collector for the local lab' 'report            Refresh local research evidence' 'routing-lab       Run the two-zone experiment' 'paper             Generate a manuscript using the configured model'

build: collector

collector:
	CGO_ENABLED=0 GOOS=linux GOARCH=amd64 go build -trimpath -o collector/collector ./collector

image: collector
	docker build --provenance=false --platform=linux/amd64 -t k8s-cost-research:local collector

test:
	go test ./...
	go vet ./...
	bash -n run-research.sh
	bash -n experiments/two-zone-routing/run.sh
	python3 analysis/analyze.py --help >/dev/null
	python3 experiments/codef-cpu/backtest.py --help >/dev/null

report:
	./run-research.sh

routing-lab:
	./experiments/two-zone-routing/run.sh

paper:
	./run-research.sh --paper
