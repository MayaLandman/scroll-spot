.PHONY: install lint format typecheck test check serve eval docker

install:  ## Install with every extra and the dev tools
	pip install -e ".[all,dev]"
	pre-commit install

lint:
	ruff check .
	ruff format --check .

format:
	ruff check --fix .
	ruff format .

typecheck:
	mypy

test:
	pytest --cov

check: lint typecheck test  ## Everything CI runs

serve:
	scrollspot serve --reload

eval:  ## Accuracy on the synthetic set (needs an LLM backend)
	python scripts/make_synthetic_eval.py
	scrollspot eval examples/eval/synthetic/dataset.jsonl --no-transcribe --report report.json

docker:
	docker compose up --build
