FROM debian:bookworm-slim

ARG POUTINE_VERSION=1.1.6
ARG POUTINE_SHA256=abde716599a65608b023a69ed9316e5f083a7bca48612151c2720835883757ea

RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl git \
    && rm -rf /var/lib/apt/lists/* \
    && curl -fsSL "https://github.com/boostsecurityio/poutine/releases/download/v${POUTINE_VERSION}/poutine_Linux_x86_64.tar.gz" -o /tmp/poutine.tar.gz \
    && echo "${POUTINE_SHA256}  /tmp/poutine.tar.gz" | sha256sum -c - \
    && tar -xzf /tmp/poutine.tar.gz -C /usr/local/bin poutine \
    && chmod 0755 /usr/local/bin/poutine \
    && rm -f /tmp/poutine.tar.gz

WORKDIR /work
ENTRYPOINT ["poutine"]
