FROM python:3.12-slim

WORKDIR /app

# System dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc g++ curl \
    && rm -rf /var/lib/apt/lists/*

# Python dependencies (core — fast, using Tsinghua mirror)
COPY agent/requirements.txt /app/agent/
RUN pip config set global.index-url https://pypi.tuna.tsinghua.edu.cn/simple && \
    pip install --no-cache-dir -r /app/agent/requirements.txt && \
    pip install --no-cache-dir fastapi uvicorn pymysql

# Heavy deps (reranker + eval — install separately, cached)
RUN pip install --no-cache-dir sentence-transformers ragas || echo "Heavy deps skipped, rerank will degrade"

# Application code
COPY app/ /app/app/
COPY agent/ /app/agent/
COPY database/ /app/database/
COPY mock_data/ /app/mock_data/
COPY data/ /app/data/

# Working directory for uvicorn
WORKDIR /app/app

# Environment
ENV PYTHONPATH=/app/agent:/app/app
ENV PYTHONUNBUFFERED=1

EXPOSE 5001

CMD ["python", "-u", "-m", "uvicorn", "app_main:app", "--host", "0.0.0.0", "--port", "5001"]
