CLUSTER := infrastructure/non-prod/scripts/cluster.sh
RUFF := uvx ruff@0.17.6

.PHONY: help up down status worker sql test test-api test-runner test-web screenshots demo book lint format

help: ## Show this list
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | sed -E 's/:.*## /\t/' | expand -t 14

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

test-api: ## Test the API (starts a Postgres container for it)
	scripts/test-api.sh

test-runner: ## Test the runner, with the Python packages of the Flink image
	uv run --no-project --python 3.12 --with-requirements infrastructure/flink/requirements.txt --with pytest \
	  pytest -p no:cacheprovider apps/runner/tests

test-web: ## Test the web app in a browser, on the running platform (deletes its tables and worksheets)
	cd apps/web && npm ci --no-audit --no-fund && npx playwright install chromium && npm run e2e

screenshots: ## Take the pictures in docs/images again, on the running platform (deletes as test-web does)
	cd apps/web && npm ci --no-audit --no-fund && npx playwright install chromium && npm run screenshots

demo: ## Film docs/guides/demo.md, on the running platform (deletes as test-web does). Needs ffmpeg
	cd apps/web && npm ci --no-audit --no-fund && npx playwright install chromium && npm run demo
	python3 scripts/demo_film.py

book: ## Make the e-book from docs/book, in dist/. Needs pandoc
	cd apps/web && npm ci --no-audit --no-fund
	node scripts/build_book.mjs

lint: ## Everything CI checks without Docker images
	python3 scripts/check_structure.py
	python3 scripts/check_styles.py
	$(RUFF) check .
	$(RUFF) format --check .
	uvx --from shellcheck-py shellcheck $$(git ls-files '*.sh')
	cd apps/web && npm ci --no-audit --no-fund && npm run lint && npx tsc --noEmit

format: ## Format the Python and TypeScript code
	$(RUFF) check --fix .
	$(RUFF) format .
	cd apps/web && npm run format
