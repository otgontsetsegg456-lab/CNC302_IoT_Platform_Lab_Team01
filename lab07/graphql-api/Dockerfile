FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY main.py .
EXPOSE 8000
HEALTHCHECK --interval=20s --timeout=5s --start-period=20s \
  CMD python -c "import httpx;httpx.get('http://localhost:8000/health',timeout=3)" || exit 1
# The browser WebSocket client can pass its token in the query string.
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
