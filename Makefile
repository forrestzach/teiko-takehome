# Loblaw Bio miraclib analysis.
#   make setup      install dependencies (Python only, from requirements.txt)
#   make pipeline   build cell_counts.db and run every analysis (Parts 1-4)
#   make dashboard  start the dashboard server at http://localhost:8000
#   make test       run the test suite
#
# The dashboard's React frontend is committed already built (dashboard/dist),
# so none of the targets above need Node. After editing dashboard/src, run
# `make build-dashboard` (needs Node 20.19+) and commit dashboard/dist.

PYTHON ?= python3
PORT ?= 8000

.PHONY: setup pipeline dashboard test build-dashboard clean

setup:
	$(PYTHON) -m pip install -r requirements.txt

pipeline:
	$(PYTHON) load_data.py

# Intentionally fails if 'make pipeline' has not been run, no database to serve yet
dashboard:
	@test -f cell_counts.db || { echo "cell_counts.db not found. Run 'make pipeline' first."; exit 1; }
	@echo "Dashboard running at http://localhost:$(PORT)  (press Ctrl+C to stop)"
	$(PYTHON) -m uvicorn api.main:app --host 0.0.0.0 --port $(PORT)

test:
	$(PYTHON) -m pytest

build-dashboard:
	cd dashboard && npm ci && npm run build

clean:
	rm -f cell_counts.db
