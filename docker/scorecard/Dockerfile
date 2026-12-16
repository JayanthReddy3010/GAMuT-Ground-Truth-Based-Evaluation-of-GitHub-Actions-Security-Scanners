FROM debian:bookworm-slim

ARG SCORECARD_VERSION=5.7.0
ARG SCORECARD_SHA256=3b08ec0a8681806c3e744ec9210742a502c7d66f06f25523b70f7128738235d3

RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl git \
    && rm -rf /var/lib/apt/lists/* \
    && curl -fsSL "https://github.com/ossf/scorecard/releases/download/v${SCORECARD_VERSION}/scorecard_${SCORECARD_VERSION}_linux_amd64.tar.gz" -o /tmp/scorecard.tar.gz \
    && echo "${SCORECARD_SHA256}  /tmp/scorecard.tar.gz" | sha256sum -c - \
    && tar -xzf /tmp/scorecard.tar.gz -C /usr/local/bin scorecard \
    && chmod 0755 /usr/local/bin/scorecard \
    && rm -f /tmp/scorecard.tar.gz

WORKDIR /work
ENTRYPOINT ["scorecard"]
