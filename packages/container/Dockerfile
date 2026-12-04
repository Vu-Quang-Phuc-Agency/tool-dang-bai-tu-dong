# syntax=docker/dockerfile:1
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HOST=0.0.0.0 \
    PORT=5050 \
    THREADS_STUDIO_DATA_DIR=/data \
    THREADS_STUDIO_CAPTION_FILE=/app/02_Caption_tuyen_creator.md

WORKDIR /app

COPY tool/requirements.txt /app/tool/requirements.txt
RUN pip install --no-cache-dir -r /app/tool/requirements.txt

COPY tool/app.py tool/core.py tool/generator.py tool/threads_bot.py tool/post_scheduled.py tool/platforms.py tool/yt_auth.py tool/tiktok_auth.py /app/tool/
COPY tool/static /app/tool/static
COPY tool/README.md /app/tool/README.md
COPY 02_Caption_tuyen_creator.md /app/02_Caption_tuyen_creator.md

RUN useradd --create-home --uid 1000 appuser \
    && mkdir -p /data \
    && chown -R appuser:appuser /data /app
USER appuser

VOLUME ["/data"]
EXPOSE 5050

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5050/api/settings', timeout=3)" || exit 1

CMD ["python", "/app/tool/app.py", "--no-browser"]
