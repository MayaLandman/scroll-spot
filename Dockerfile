FROM python:3.12-slim

RUN apt-get update \
 && apt-get install -y --no-install-recommends ffmpeg \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY src ./src
RUN pip install --no-cache-dir ".[all]"

# Download the Whisper model at build time, somewhere the app user can read,
# so the first request is not slow.
ENV HF_HOME=/opt/hf
RUN python -c "from faster_whisper import WhisperModel; WhisperModel('small', compute_type='int8')" \
 && chmod -R a+rX /opt/hf

RUN useradd --create-home app && mkdir /data && chown app /data
USER app
ENV SCROLLSPOT_DATA_DIR=/data
VOLUME /data
EXPOSE 8000
CMD ["uvicorn", "scrollspot.api.app:app", "--host", "0.0.0.0", "--port", "8000"]
