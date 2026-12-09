ARG WEALTHFOLIO_VERSION=3.13.1
FROM wealthfolio/wealthfolio:${WEALTHFOLIO_VERSION}

USER root

RUN apk add --no-cache python3 py3-yaml \
    && mkdir -p /usr/local/bin

COPY rootfs/usr/local/bin/wealthfolio-entrypoint.py /usr/local/bin/wealthfolio-entrypoint
RUN chmod 0755 /usr/local/bin/wealthfolio-entrypoint

ENV WF_LISTEN_ADDR=0.0.0.0:8088 \
    WF_DATA_DIR=/data \
    WF_DB_PATH=/data/wealthfolio.db

ENTRYPOINT ["/usr/local/bin/wealthfolio-entrypoint"]
