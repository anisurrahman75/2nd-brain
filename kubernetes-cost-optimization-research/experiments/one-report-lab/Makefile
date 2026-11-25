.PHONY: check plan up smoke run analyze down
export PYTHONDONTWRITEBYTECODE = 1
NAME ?= replay
ARGS ?=

check:
	bash -n cluster.sh
	python3 -m unittest -v test-lab
	python3 check.py

plan:
	./run.py --name $(NAME) --plan-only $(ARGS)

up:
	./cluster.sh up

smoke:
	./run.py --name $(NAME)-smoke --smoke $(ARGS)

run:
	./run.py --name $(NAME) $(ARGS)

analyze:
	./analyze.py ../../.state/one-report-lab/$(NAME)

down:
	./cluster.sh down
