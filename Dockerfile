FROM python:3.11-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

RUN useradd -m -u 10001 appuser
COPY --chown=appuser:appuser . .
USER appuser

EXPOSE 8501
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 echo   CMD python -c ...
CMD ["streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0"]
