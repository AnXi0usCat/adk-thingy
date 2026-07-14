FROM ghcr.io/astral-sh/uv:python3.14-bookworm-slim

ENV UV_SYSTEM_PYTHON=1
WORKDIR /opt/app

# Copy dependency metadata first for better Docker layer caching
COPY pyproject.toml uv.lock ./

# Install deps first
RUN uv sync --locked --no-dev --no-install-project

# Copy app source
COPY src .

# Install the project itself
RUN uv sync --locked --no-dev

EXPOSE 8000

CMD ["uv", "run", "python", "main.py"]
