# Flutter web (mesma imagem pinada do CI GitLab): build da trilha FNO
# servida na raiz; API/login/processos seguem no FastAPI abaixo.
FROM ghcr.io/gmeligio/flutter-web:3.50.4 AS flutter-build
WORKDIR /build
ENV PUB_CACHE=/tmp/.pub-cache
# A imagem roda como `flutter`; sem --chown o COPY entrega tudo a root e o
# `flutter pub get` falha ao gravar no projeto.
COPY --chown=flutter:flutter apps/desenvolve_to_flutter/ ./
RUN flutter pub get \
 && flutter build web --release --no-pub --no-web-resources-cdn --base-href /flutter/

FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# libreoffice-calc-nogui: FILA-XLSX-01 — regrava o cache de fórmulas dos
# workbooks .xlsx via `soffice --headless --convert-to xlsx` antes do
# ZIP/export (src/xlsx_recalc.py). Sem o binário a etapa degrada fail-open.
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
    tesseract-ocr tesseract-ocr-por libreoffice-calc-nogui \
 && rm -rf /var/lib/apt/lists/* \
 && groupadd --system app && useradd --system --gid app --home /app app \
 && mkdir -p /app/estado && chown app:app /app/estado

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ ./src/
COPY --from=flutter-build /build/build/web/ ./flutter_web/
ENV FLUTTER_WEB_DIR=/app/flutter_web
COPY static/ ./static/
# FILA-RULES-01: ruleset normativo versionado (rules/fno/*.json + atos/
# oficiais hasheados) — src/rules_fno.py valida vigência + integridade.
COPY rules/ ./rules/

# SÓ STAGING, não mesclar: liga a CONAB (PR #160) no volume que já existe.
ENV CONAB_REFERENCIAS_ATIVA=true \
    CONAB_REFERENCIAS_PASTA=/app/estado/conab

USER app

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request,sys; r=urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4); sys.exit(0 if r.status==200 else 1)"

CMD ["uvicorn", "src.api:app", "--host", "0.0.0.0", "--port", "8000"]
