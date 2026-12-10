# syntax=docker/dockerfile:1
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY . .
RUN --mount=type=secret,id=ci_ca \
    if [ -f /run/secrets/ci_ca ]; then export PIP_CERT=/run/secrets/ci_ca; fi \
    && apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/* \
    && python -m pip install --no-compile --upgrade pip==26.3.1 \
    && pip install --no-compile -e . "psycopg[binary]>=3.1,<4" \
    && useradd -m omni \
    && install -d -o omni -g omni artifacts data/sample data/synthetic data/processed
USER omni
EXPOSE 8501 8000
CMD ["streamlit", "run", "dashboard/app.py", "--server.port=8501", "--server.address=0.0.0.0"]
