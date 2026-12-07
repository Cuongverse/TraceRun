.PHONY: test eval ui lint

test: uv run pytest tests/ -v

eval: uv run python -m src.eval.runner

ui: uv run streamlit run ui/app.py

lint: uv run ruff check src/ tests/ ui/