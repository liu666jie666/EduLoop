FROM python:3.12-slim
ENV PYTHONUTF8=1 PYTHONDONTWRITEBYTECODE=1 EDU_HOME=/data
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-chi-sim tesseract-ocr-eng && rm -rf /var/lib/apt/lists/*
WORKDIR /opt/edu
COPY requirements.lock .
RUN pip install --no-cache-dir -r requirements.lock && pip check && useradd -M -u 10001 edu && mkdir /data && chown edu:edu /data
COPY *.py ./
COPY static ./static
COPY content ./content
USER edu
EXPOSE 8080
CMD ["python","serve.py"]
