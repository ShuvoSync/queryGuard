FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app
ENV PYTHONPATH=/app

COPY requirements.txt .
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install -r requirements.txt

COPY . .

EXPOSE 8501

CMD ["sh", "-c", "if [ ! -f /app/data/sample.db ]; then python -m app.scripts.create_db || exit 1; fi; exec streamlit run app/main.py --server.port=8501 --server.address=0.0.0.0 --server.headless=true"]