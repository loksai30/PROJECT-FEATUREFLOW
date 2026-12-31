FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY pyproject.toml requirements.txt ./
COPY featureflow ./featureflow
COPY featureflow_sdk ./featureflow_sdk
COPY dashboard ./dashboard
COPY examples ./examples
COPY migrations ./migrations
COPY alembic.ini ./
COPY scripts ./scripts
COPY tests ./tests
COPY .streamlit ./.streamlit
RUN pip install --no-cache-dir .
EXPOSE 8000 8501 8010
