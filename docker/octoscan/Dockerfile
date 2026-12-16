FROM golang:1.24-bookworm AS builder

ARG OCTOSCAN_VERSION=0.1.7
ARG OCTOSCAN_SHA256=8108b8e298333cc10ac47219fe871640ce8de05b86efab6a8f328fb13b5c27f3

RUN curl -fsSL "https://github.com/synacktiv/octoscan/archive/refs/tags/v${OCTOSCAN_VERSION}.tar.gz" -o /tmp/octoscan.tar.gz \
    && echo "${OCTOSCAN_SHA256}  /tmp/octoscan.tar.gz" | sha256sum -c - \
    && mkdir -p /src && tar -xzf /tmp/octoscan.tar.gz -C /src --strip-components=1 \
    && cd /src && CGO_ENABLED=0 go build -trimpath -o /usr/local/bin/octoscan .

FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates git \
    && rm -rf /var/lib/apt/lists/*
COPY --from=builder /usr/local/bin/octoscan /usr/local/bin/octoscan

WORKDIR /work
ENTRYPOINT ["octoscan"]
