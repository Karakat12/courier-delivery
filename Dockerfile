# ---------- 1-кезең: тәуелділіктерді жинау ----------
FROM python:3.12.7-slim-bookworm AS builder
WORKDIR /build
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# ---------- 2-кезең: жұмыс образы ----------
FROM python:3.12.7-slim-bookworm
LABEL org.opencontainers.image.title="courier-delivery" \
      org.opencontainers.image.description="Курьерлік жеткізу қызметінің ақпараттық жүйесі"
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
# ОЖ пакеттерінің қауіпсіздік жаңартулары (Trivy есебі бойынша) + root емес пайдаланушы
RUN apt-get update && apt-get -y upgrade && rm -rf /var/lib/apt/lists/* && \
    groupadd --system --gid 10001 app && \
    useradd --system --uid 10001 --gid app --no-create-home app
WORKDIR /app
COPY --from=builder /install /usr/local
COPY --chown=app:app app/ ./app/
USER app
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8000/health', timeout=2).status == 200 else 1)"
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "2", "--access-logfile", "-", "app.main:app"]
