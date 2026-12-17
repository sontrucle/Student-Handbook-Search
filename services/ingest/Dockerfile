FROM python:3.12-slim

WORKDIR /app
COPY packages/handbook /src/handbook
RUN pip install --no-cache-dir /src/handbook
COPY services/ingest/ingest.py .

CMD ["python", "ingest.py", "--handbooks", "/seed/handbooks", "--sources", "/seed/sources.yaml", "--db", "/data/handbooks.db", "--fresh"]
