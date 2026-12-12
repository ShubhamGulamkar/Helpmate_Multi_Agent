FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir -e .
COPY data ./data
RUN useradd -m app && mkdir -p var && chown app var
USER app
EXPOSE 8000
CMD ["uvicorn", "helpmate.api.app:app", "--host", "0.0.0.0", "--port", "8000"]
