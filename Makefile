CLUSTER := infrastructure/non-prod/scripts/cluster.sh
RUFF := uvx ruff@0.17.6

.PHONY: help up down status worker sql test lint format

help: ## Show this list
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | sed -E 's/:.*## /\t/' | expand -t 10

up: ## Start the local cluster: master, two workers, storage, Kafka with sample orders
	$(CLUSTER) up

down: ## Stop the local cluster and delete its data
	$(CLUSTER) down

status: ## List the containers of the local cluster
	$(CLUSTER) status

worker: ## Add a worker: make worker N=3
	$(CLUSTER) worker-up $(N)

sql: ## Open a SQL prompt on the live cluster, with the table "orders" ready
	$(CLUSTER) sql

test: ## Test the running local cluster (kills and restarts parts of it)
	uv run --no-project --python 3.13 --with pytest pytest

lint: ## Everything CI checks without Docker images
	python3 scripts/check_structure.py
	$(RUFF) check .
	$(RUFF) format --check .
	uvx --from shellcheck-py shellcheck $$(git ls-files '*.sh')

format: ## Format the Python code
	$(RUFF) check --fix .
	$(RUFF) format .
