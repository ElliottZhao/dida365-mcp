FROM python:3.12-slim

WORKDIR /app

# Install dependencies first (layer caching)
COPY pyproject.toml ./
RUN pip install --no-cache-dir .

# Copy source
COPY src/ ./src/

EXPOSE 7860

CMD ["uvicorn", "dida365_mcp.server:app", "--host", "0.0.0.0", "--port", "7860"]
