# Public example only. Local therapy use runs natively with app.py.
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=5000 PUBLIC_DEMO=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py routes.py example.py ./
COPY config/ config/
COPY asr/ asr/
COPY summarizer/ summarizer/
COPY templates/ templates/
COPY static/style.css static/session.js static/pcm.js static/background.js static/
USER 65534:65534
EXPOSE 5000
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5000/health')"
CMD ["waitress-serve", "--listen=0.0.0.0:5000", "--max-request-body-size=4097", "app:app"]
