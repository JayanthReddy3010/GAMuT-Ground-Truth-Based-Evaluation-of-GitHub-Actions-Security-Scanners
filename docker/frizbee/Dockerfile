FROM debian:bookworm-slim

ARG FRIZBEE_VERSION=0.1.12
ARG FRIZBEE_SHA256=feb47270e00843f96caf7b8790a51990eeef70199bc16fd0d3b1718d0f0994e6

RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl git \
    && rm -rf /var/lib/apt/lists/* \
    && curl -fsSL "https://github.com/stacklok/frizbee/releases/download/v${FRIZBEE_VERSION}/frizbee_${FRIZBEE_VERSION}_linux_amd64.tar.gz" -o /tmp/frizbee.tar.gz \
    && echo "${FRIZBEE_SHA256}  /tmp/frizbee.tar.gz" | sha256sum -c - \
    && tar -xzf /tmp/frizbee.tar.gz -C /usr/local/bin frizbee \
    && chmod 0755 /usr/local/bin/frizbee \
    && rm -f /tmp/frizbee.tar.gz

WORKDIR /work
ENTRYPOINT ["frizbee"]
