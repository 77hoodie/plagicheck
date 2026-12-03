FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY common common
COPY api api
COPY worker worker
COPY infra infra
ENV PYTHONUNBUFFERED=1
CMD ["python","-m","api.app"]
