# Melbourne CBD Footfall pipeline
PY ?= python
export FOOTFALL_WAREHOUSE ?= $(CURDIR)/data/warehouse.duckdb
DBT = cd dbt && dbt --no-use-colors

.PHONY: help install test sample backfill daily transform insights dashboard clean

help:            ## list commands
	@grep -E '^[a-z]+:.*##' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-11s %s\n", $$1, $$2}'

install:         ## install Python dependencies
	$(PY) -m pip install -r requirements.txt

test:            ## unit and integration tests for the ingestion layer
	$(PY) -m pytest -q

sample:          ## build everything from the committed real data extract (no network needed)
	rm -f $(FOOTFALL_WAREHOUSE)
	$(PY) -m ingestion.run load --landing data/sample/landing
	$(MAKE) transform insights

backfill:        ## pull the full two year history live from the APIs
	$(PY) -m ingestion.run extract --start $$(date -d '-730 days' +%F 2>/dev/null || date -v-730d +%F)
	$(PY) -m ingestion.run load
	$(MAKE) transform

daily:           ## incremental run: re-pull the last few days and merge
	$(PY) -m ingestion.run extract --incremental
	$(PY) -m ingestion.run load
	$(MAKE) transform

transform:       ## dbt seed, snapshot, models and tests
	
	$(DBT) build --profiles-dir .

insights:        ## regenerate charts and docs/findings.md
	$(PY) analysis/insights.py

dashboard:       ## open the Streamlit dashboard
	streamlit run dashboard/app.py

clean:
	rm -rf data/warehouse.duckdb data/landing dbt/target dbt/logs
