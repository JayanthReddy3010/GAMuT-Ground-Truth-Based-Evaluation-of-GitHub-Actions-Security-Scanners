FROM debian:bookworm-slim

ARG SCHARF_VERSION=1.4.2
ARG SCHARF_SHA256=616b6978e0ab39a344868c01623da1f9c4ba1aac653caa3c2fec4f12cbb99083

RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl git unzip \
    && rm -rf /var/lib/apt/lists/* \
    && curl -fsSL "https://github.com/cybrota/scharf/releases/download/v${SCHARF_VERSION}/scharf_Linux_x86_64.zip" -o /tmp/scharf.zip \
    && echo "${SCHARF_SHA256}  /tmp/scharf.zip" | sha256sum -c - \
    && unzip -j /tmp/scharf.zip scharf -d /usr/local/bin \
    && chmod 0755 /usr/local/bin/scharf \
    && rm -f /tmp/scharf.zip

WORKDIR /work
ENTRYPOINT ["scharf"]
