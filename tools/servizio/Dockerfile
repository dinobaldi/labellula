# Relay dell'elaborazione remota di Labellula (solo libreria standard di Python).
#   docker build -t labellula-relay -f tools/servizio/Dockerfile .      (dalla cartella principale)
FROM python:3.12-slim
RUN useradd --create-home --uid 10001 relay && mkdir /dati && chown relay /dati
WORKDIR /app
COPY labellula/__init__.py labellula/__init__.py
COPY labellula/servizio/__init__.py labellula/servizio/relay.py labellula/servizio/
USER relay
ENV LABELLULA_DB=/dati/relay.sqlite3 PYTHONUNBUFFERED=1
EXPOSE 8790
HEALTHCHECK --interval=60s --timeout=5s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8790/salute', timeout=4)"
CMD ["python", "-m", "labellula.servizio.relay", "avvia", "--porta", "8790"]
