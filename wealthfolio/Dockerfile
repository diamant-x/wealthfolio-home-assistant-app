# syntax=docker/dockerfile:1
ARG WEALTHFOLIO_VERSION=3.14.1
ARG RUST_IMAGE=rust:1.99.1-alpine

FROM --platform=$BUILDPLATFORM tonistiigi/xx:1.10.0 AS xx

FROM --platform=$BUILDPLATFORM ${RUST_IMAGE} AS server-builder
COPY --from=xx / /
ARG TARGETPLATFORM
ARG WEALTHFOLIO_VERSION
ARG CONNECT_AUTH_URL=
ARG CONNECT_AUTH_PUBLISHABLE_KEY=

WORKDIR /app

RUN apk add --no-cache clang lld build-base git file pkgconfig perl
RUN xx-apk add --no-cache musl-dev gcc openssl-dev openssl-libs-static sqlite-dev
RUN rustup target add $(xx-cargo --print-target-triple)

ENV CARGO_REGISTRIES_CRATES_IO_PROTOCOL=sparse \
    OPENSSL_STATIC=1 \
    CONNECT_AUTH_URL=${CONNECT_AUTH_URL} \
    CONNECT_AUTH_PUBLISHABLE_KEY=${CONNECT_AUTH_PUBLISHABLE_KEY}

RUN git clone --depth 1 --branch "v${WEALTHFOLIO_VERSION}" \
    https://github.com/wealthfolio/wealthfolio.git /app
COPY patches/custom-scraper-latest-quotes.patch /tmp/custom-scraper-latest-quotes.patch
RUN git apply --check /tmp/custom-scraper-latest-quotes.patch \
    && git apply /tmp/custom-scraper-latest-quotes.patch

RUN --mount=type=secret,id=connect-storage-hosts \
    if [ -s /run/secrets/connect-storage-hosts ]; then \
      export CONNECT_STORAGE_ALLOWED_HOSTS="$(cat /run/secrets/connect-storage-hosts)"; \
      if [ -z "$(printf '%s' "$CONNECT_STORAGE_ALLOWED_HOSTS" | tr -d '[:space:],')" ]; then \
        echo "The connect-storage-hosts override must contain approved hosts" >&2; exit 1; \
      fi; \
    fi && \
    xx-cargo build --locked --release --manifest-path apps/server/Cargo.toml && \
    cp target/$(xx-cargo --print-target-triple)/release/wealthfolio-server /wealthfolio-server

FROM wealthfolio/wealthfolio:${WEALTHFOLIO_VERSION} AS runtime

USER root

COPY --from=server-builder /wealthfolio-server /usr/local/bin/wealthfolio-server

RUN apk add --no-cache python3 py3-yaml \
    && mkdir -p /usr/local/bin

COPY rootfs/usr/local/bin/wealthfolio-entrypoint.py /usr/local/bin/wealthfolio-entrypoint
RUN chmod 0755 /usr/local/bin/wealthfolio-entrypoint

ENV WF_LISTEN_ADDR=0.0.0.0:8088 \
    WF_DATA_DIR=/data \
    WF_DB_PATH=/data/wealthfolio.db

ENTRYPOINT ["/usr/local/bin/wealthfolio-entrypoint"]
