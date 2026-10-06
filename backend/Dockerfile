FROM python:3.11-slim

# Install uv binary from official image
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app

# Install system dependencies for OpenCV and builds
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# Copy dependency configuration files
COPY pyproject.toml uv.lock ./

# Install dependencies using uv sync (cached layer)
RUN uv sync --frozen --no-install-project

# Copy project source code
COPY . .

# Final sync
RUN uv sync --frozen

EXPOSE 8000

# Run application using uv
CMD ["uv", "run", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
