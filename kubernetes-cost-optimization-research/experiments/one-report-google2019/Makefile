.PHONY: test benchmark
COLLECTIONS ?= 2048
OUT ?= ../../.state/one-report/scale

test:
	python3 -B -m unittest discover

benchmark:
	/usr/bin/time -v ./run.py --synthetic-large $(COLLECTIONS) --out "$(OUT)"
