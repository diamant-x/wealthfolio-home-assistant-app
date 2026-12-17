# FolioHome

**Based on [Wealthfolio](https://wealthfolio.app/).** FolioHome is an
independently maintained Home Assistant app that runs the official Wealthfolio
container with Home Assistant configuration and persistent storage. It is not
affiliated with or endorsed by the Wealthfolio project. “Wealthfolio” is a
trademark of Teymz Inc.

The repeatable `name`/`value` list in the app's **Configuration** view is the
preferred way to set additional environment variables. `environment.yaml` is
available as an advanced fallback, including for Home Assistant `!secret`
references.

The app publishes its web interface through Home Assistant's port mapping by
default and does not use Home Assistant ingress. Disable the port mapping when
direct access is not needed, or gate access through a reverse proxy. Configure
authentication before exposing the service beyond a trusted local network.

## Upstream source patch

The image starts from the official Wealthfolio image, but builds the server
from the matching upstream tag and applies the focused patch in `patches/`
before copying the server binary into the runtime image. The app frontend and
runtime remain from the official image. When updating `WEALTHFOLIO_VERSION` in
the Dockerfile, review the upstream source changes and confirm the patch still
applies before publishing.

The image build accepts the upstream `CONNECT_AUTH_URL` and
`CONNECT_AUTH_PUBLISHABLE_KEY` build arguments and the optional
`CONNECT_STORAGE_ALLOWED_HOSTS` BuildKit secret.

For a local Docker build from the repository root:

```bash
docker build -t foliohome:local -f wealthfolio/Dockerfile wealthfolio
```

Use `foliohome:local` as the image in your existing Compose service and run
`docker compose up -d`. Keep the same `/data` volume and environment settings
to retain the current database, encryption key, and login configuration.

See [`DOCS.md`](DOCS.md) for first-start authentication, configuration,
networking, backups, and troubleshooting.
