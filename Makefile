PYTHON ?= python
BENCHMARK_API_URL ?= 
BENCHMARK_COMMIT ?=
BENCHMARK_CLIENT ?= Local dev container on Mac, calling the Hostinger VPS over HTTPS
BENCHMARK_IMAGE ?= src/dashboard/components/viewer/assets/sample-xray.png
BENCHMARK_OUTPUT ?= docs/performance/prediction-latency.md
.DEFAULT_GOAL := help

.PHONY: help install lint lint-fix format format-check typecheck test check dashboard api docker-build docker-up docker-down docker-logs download-models sample-dicom check-model-scores record-model-scores

help:
	@echo "Usage: make <command>"
	@echo ""
	@echo "Setup"
	@echo "  install       Install project dependencies"
	@echo "  download-models  Download the production model bundle into models/"
	@echo "  record-model-scores  Save the bundle's scores for the sample X-ray"
	@echo "  check-model-scores   Compare the bundle's scores with the saved ones"
	@echo "  sample-dicom     Recreate samples/sample-xray.dcm from the PNG sample"
	@echo ""
	@echo "Quality checks"
	@echo "  lint          Check Python lint rules"
	@echo "  lint-fix      Automatically fix supported lint issues"
	@echo "  format        Format Python files"
	@echo "  format-check  Check formatting without changing files"
	@echo "  typecheck     Check types in src/"
	@echo "  test          Run tests in tests/"
	@echo "  check         Run all quality checks and tests"
	@echo ""
	@echo "Local development"
	@echo "  dashboard     Start Streamlit dashboard on port 8501"
	@echo "  api           Start FastAPI on port 8000 with auto-reload"
	@echo ""
	@echo "Docker (requires Docker to be running)"
	@echo "  docker-build  Build service images"
	@echo "  docker-up     Build and start services in the background"
	@echo "  docker-down   Stop and remove containers and networks"
	@echo "  docker-logs   Follow service logs (Ctrl+C to exit)"
	@echo "Performance"
	@echo "  benchmark-api Run deployed API benchmark and generate a report"
	@echo "                Requires BENCHMARK_COMMIT=<deployed SHA>"
	@echo ""
	@echo "  help          Show this help"

install:
	$(PYTHON) -m pip install -r requirements.txt

download-models:
	bash scripts/download_models.sh

check-model-scores:
	$(PYTHON) -m src.models.score_check

record-model-scores:
	$(PYTHON) -m src.models.score_check --record

lint:
	$(PYTHON) -m ruff check .

lint-fix:
	$(PYTHON) -m ruff check . --fix

format:
	$(PYTHON) -m ruff format .

format-check:
	$(PYTHON) -m ruff format --check .

typecheck:
	$(PYTHON) -m mypy src

test:
	$(PYTHON) -m pytest tests

check:
	$(MAKE) lint
	$(MAKE) format-check
	$(MAKE) typecheck
	$(MAKE) test

dashboard:
	python -m streamlit run src/dashboard/app.py --server.address=0.0.0.0 --server.port=8501

api:
	$(PYTHON) -m uvicorn src.api.main:app --reload --host 0.0.0.0 --port 8000

docker-build:
	docker compose build

docker-up:
	docker compose up -d --build

docker-down:
	docker compose down

docker-logs:
	docker compose logs -f

benchmark-api:
	@test -n "$(API_URL)" || { echo "Set API_URL to the API endpoint to benchmark."; exit 1; }
	@test -n "$(BENCHMARK_COMMIT)" || { echo "Set BENCHMARK_COMMIT to the deployed commit SHA."; exit 1; }
	$(PYTHON) scripts/benchmark_prediction.py \
		--url "$(API_URL)" \
		--commit "$(BENCHMARK_COMMIT)" \
		--client "$(BENCHMARK_CLIENT)" \
		--image "$(BENCHMARK_IMAGE)"

sample-dicom:
	$(PYTHON) scripts/make_sample_dicom.py
