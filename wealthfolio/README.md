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

See [`DOCS.md`](DOCS.md) for first-start authentication, configuration,
networking, backups, and troubleshooting.
