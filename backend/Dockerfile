FROM python:3.12-slim

WORKDIR /app

# Install system deps, uv, clone repo, sync deps, clean caches — ALL IN ONE LAYER
# This minimizes peak disk usage during build
RUN apt-get update && apt-get install -y --no-install-recommends \
        git ffmpeg curl \
    && rm -rf /var/lib/apt/lists/* \
    && curl -LsSf https://astral.sh/uv/install.sh | sh \
    && export PATH="/root/.local/bin:$PATH" \
    && git clone --depth 1 https://github.com/ACE-Step/ACE-Step-1.5.git /app/ACE-Step-1.5 \
    && cd /app/ACE-Step-1.5 \
    && uv sync \
    && rm -rf /root/.cache/uv /root/.cache/pip /tmp/* \
    && find /app/ACE-Step-1.5/.venv -name "*.pyc" -delete \
    && find /app/ACE-Step-1.5/.venv -name "__pycache__" -type d -exec rm -rf {} + 2>/dev/null || true

ENV PATH="/root/.local/bin:/app/ACE-Step-1.5/.venv/bin:$PATH"

WORKDIR /app/ACE-Step-1.5

ENV ACESTEP_API_PORT=8000
ENV ACESTEP_API_HOST=0.0.0.0
ENV ACESTEP_DEVICE=auto
ENV ACESTEP_CONFIG_PATH=acestep-v15-turbo
ENV ACESTEP_LM_MODEL_PATH=acestep-5Hz-lm-0.6B
ENV ACESTEP_LM_BACKEND=pt
ENV ACESTEP_OFFLOAD_TO_CPU=false
ENV ACESTEP_INIT_LLM=auto

EXPOSE 8000

CMD ["uv", "run", "acestep-api"]
