SHELL := /bin/bash

.PHONY: install install-dev test format lint build clean uninstall coverage

install:
	uv sync

install-dev:
	uv sync --extra dev

format:
	uv run black src tests

lint:
	uv run black --check src tests
	uv run ruff check src tests

coverage:
	uv run pytest --cov=src --cov-report=term-missing --cov-fail-under=80

test: install-dev lint coverage

build:
	uv build

uninstall:
	uv pip uninstall yt-ccc

clean:
	rm -rf ./.venv build dist src/*.egg-info .pytest_cache .ruff_cache .mypy_cache __pycache__ src/**/__pycache__ tests/**/__pycache__ tests/__pycache__ .coverage dataset.json apm_modules
