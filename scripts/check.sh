#!/usr/bin/env sh
set -eu

python -m ruff check .
python -m ruff format --check .
python -m coverage run -m pytest -q
python -m coverage xml
python -m coverage report
