.PHONY: help install lint test eval run web server docker-build secret-check clean

PYTHON ?= python3
PORT ?= 8080
IMAGE_NAME ?= voyage-culinary-concierge:latest

help: ## Show available developer and CI/CD commands
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-18s\033[0m %s\n", $$1, $$2}'

install: ## Install runtime and developer dependencies
	$(PYTHON) -m pip install --upgrade pip
	$(PYTHON) -m pip install -e ".[dev]"

lint: ## Run Ruff linter, formatter check, and syntax compilation
	$(PYTHON) -m compileall -q app tests
	ruff check app tests
	ruff format --check app tests

test: ## Run unit, guardrail, memory, observability, and orchestration tests
	$(PYTHON) -m pytest tests --ignore=tests/test_eval_suite.py

test-stdlib: ## Run offline test suite using Python standard library unittest
	$(PYTHON) -m unittest discover -s tests -p "test_*.py" -v

eval: ## Run live ADK trajectory & response evaluation suite (requires GOOGLE_API_KEY)
	adk eval app tests/eval/concierge_eval.test.json --config_file_path=tests/eval/test_config.json

web: ## Launch interactive ADK Developer Web UI locally
	adk web .

run: ## Run interactive CLI session with the Concierge Agent
	adk run app

server: ## Start production FastAPI + ADK API server with OpenTelemetry hooks
	uvicorn app.server:app --host 0.0.0.0 --port $(PORT) --reload

docker-build: ## Build production container image
	docker build -t $(IMAGE_NAME) .

secret-check: ## Verify no hardcoded credentials or internal URLs exist
	@! grep -rnE "AIza[0-9A-Za-z_-]{35}|BEGIN PRIVATE KEY|corp\.google\.com|googleplex\.com" app tests deployment docs README.md
	@echo "Security hygiene check passed."

clean: ## Remove build, test, and cache artifacts
	rm -rf build dist *.egg-info .pytest_cache .ruff_cache .mypy_cache .coverage
	find . -type d -name "__pycache__" -exec rm -rf {} +
