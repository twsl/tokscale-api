# Build stage
FROM python:3.12-slim AS builder

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app

# Copy all project files
COPY pyproject.toml uv.lock README.md ./
COPY src/ src/

# Build wheel and install
RUN uv build --wheel --out-dir /dist && \
    uv venv && \
    uv pip install /dist/*.whl


# Production stage
FROM python:3.12-slim

# Install uv for runtime (optional, for debugging)
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# Create non-root user
RUN useradd --create-home --shell /bin/bash appuser

WORKDIR /app

# Copy virtual environment from builder
COPY --from=builder /app/.venv /app/.venv

# Create data directory for SQLite database
RUN mkdir -p /app/data && chown appuser:appuser /app/data

# Set environment variables
ENV PATH="/app/.venv/bin:$PATH"
ENV PYTHONUNBUFFERED=1
ENV TOKSCALE_HOST="0.0.0.0"
ENV TOKSCALE_DATABASE_URL="sqlite:////app/data/tokscale-api.db"

# Switch to non-root user
USER appuser

# Expose port
EXPOSE 3000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import httpx2; httpx2.get('http://localhost:3000/health').raise_for_status()" || exit 1

# Run the application
CMD ["tokscale-api"]
