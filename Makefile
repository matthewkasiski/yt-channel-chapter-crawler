SHELL := /bin/bash

.PHONY: install install-dev test format lint typecheck build clean uninstall coverage

install:
	uv sync --locked

install-dev:
	uv sync --locked --extra dev

format:
	uv run black src tests

lint:
	uv run black --check src tests
	uv run ruff check src tests

typecheck:
	uv run mypy src tests

coverage:
	uv run pytest --cov=src --cov-report=term-missing --cov-fail-under=80

test: install-dev lint typecheck coverage

build:
	uv build

uninstall:
	uv pip uninstall yt-ccc

clean:
	rm -rf ./.venv build dist src/*.egg-info .pytest_cache .ruff_cache .mypy_cache __pycache__ src/**/__pycache__ tests/**/__pycache__ tests/__pycache__ .coverage dataset.json apm_modules
