FROM python:3.13-slim-bookworm

ARG SEMGREP_VERSION=1.188.0

RUN pip install --no-cache-dir "semgrep==${SEMGREP_VERSION}"

ENV SEMGREP_SEND_METRICS=off \
    SEMGREP_ENABLE_VERSION_CHECK=0

WORKDIR /work
ENTRYPOINT ["semgrep"]
