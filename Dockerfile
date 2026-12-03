FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN python -m pip install --no-cache-dir --timeout 60 --retries 5 -r requirements.txt \
    && python -m pip check
COPY common common
COPY api api
COPY worker worker
COPY infra infra
ENV PYTHONUNBUFFERED=1
CMD ["python","-m","api.app"]
