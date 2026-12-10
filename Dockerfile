# syntax=docker/dockerfile:1
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt ./
RUN --mount=type=secret,id=ci_ca if [ -f /run/secrets/ci_ca ]; then export PIP_CERT=/run/secrets/ci_ca; fi && pip install -r requirements.txt "psycopg[binary]>=3.1,<4"
COPY pyproject.toml README.md LICENSE ./
COPY src ./src
COPY api ./api
COPY dashboard ./dashboard
COPY configs ./configs
COPY scripts ./scripts
COPY .streamlit ./.streamlit
COPY data/raw ./data/raw
COPY docs ./docs
COPY research ./research
COPY reports/benchmark_report.md ./reports/benchmark_report.md
COPY ARCHITECTURE.md TEST_RESULTS.md KNOWN_ISSUES.md ./
RUN --mount=type=secret,id=ci_ca if [ -f /run/secrets/ci_ca ]; then export PIP_CERT=/run/secrets/ci_ca; fi && pip install -e . && useradd -m omni && mkdir -p artifacts && chown -R omni /app
USER omni
EXPOSE 8501 8000
CMD ["streamlit", "run", "dashboard/app.py", "--server.port=8501", "--server.address=0.0.0.0"]
