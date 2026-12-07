FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app
COPY pyproject.toml uv.lock* ./
RUN uv sync --no-dev

COPY src/ src/
COPY ui/ ui/
COPY benchmarks/ benchmarks/

EXPOSE 8501
CMD ["uv", "run", "streamlit", "run", "ui/app.py", "--server.address=0.0.0.0"]