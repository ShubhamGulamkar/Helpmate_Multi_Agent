.PHONY: install test lint api ui mcp eval

install:
	pip install -e ".[dev]"
test:
	pytest -q
lint:
	ruff check src tests
api:
	uvicorn helpmate.api.app:app --reload
ui:
	streamlit run src/helpmate/ui/app.py
mcp:
	helpmate-mcp --transport streamable-http
eval:
	python -m evals.run_eval
