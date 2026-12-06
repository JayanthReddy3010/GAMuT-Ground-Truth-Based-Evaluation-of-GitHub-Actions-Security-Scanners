FROM debian:bookworm-slim

ARG ZIZMOR_VERSION=1.33.1
ARG ZIZMOR_SHA256=3e6a301c7a820a2501915f5a9de8c0486da82bdec7965f068477538a98743d43

RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl git \
    && rm -rf /var/lib/apt/lists/* \
    && curl -fsSL "https://github.com/zizmorcore/zizmor/releases/download/v${ZIZMOR_VERSION}/zizmor-x86_64-unknown-linux-gnu.tar.gz" -o /tmp/zizmor.tar.gz \
    && echo "${ZIZMOR_SHA256}  /tmp/zizmor.tar.gz" | sha256sum -c - \
    && tar -xzf /tmp/zizmor.tar.gz -C /usr/local/bin zizmor \
    && chmod 0755 /usr/local/bin/zizmor \
    && rm -f /tmp/zizmor.tar.gz

WORKDIR /work
ENTRYPOINT ["zizmor"]
