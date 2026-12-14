# Convenience targets for local development (Python 3.11+ with a virtualenv active).
.PHONY: install sample pipeline dbt test lint fmt e2e up down clean

export SOURCE_MODE ?= sample
export WAREHOUSE ?= duckdb
export DBT_PROFILES_DIR := $(CURDIR)/dbt/cdebite
export DUCKDB_PATH ?= $(CURDIR)/data/warehouse/cdebite.duckdb
export LAKE_URI ?= $(CURDIR)/data/lake
export SAMPLE_ROOT ?= $(CURDIR)/data/sample_sources

install:            ## install the package, dbt and dev tools
	pip install -e ".[dev]" "dbt-core~=1.12.0" "dbt-duckdb~=1.11.0" "dbt-snowflake~=1.12.0"
	cd dbt/cdebite && dbt deps

sample:             ## generate synthetic source data
	python scripts/generate_sample_data.py --out $(SAMPLE_ROOT)

pipeline:           ## extract every source into the lake and load the warehouse
	cdebite run --all

dbt:                ## build and test all dbt models
	cd dbt/cdebite && dbt build

e2e: sample pipeline dbt   ## full local run on synthetic data

test:               ## unit tests
	pytest -q

lint:               ## python + SQL lint
	ruff check . && ruff format --check .
	sqlfluff lint dbt/cdebite/models dbt/cdebite/tests

fmt:
	ruff format . && ruff check --fix .

up:                 ## start the Airflow stack (needs .env)
	docker compose up -d --build

down:
	docker compose down

clean:
	rm -rf data/lake data/warehouse dbt/cdebite/target
