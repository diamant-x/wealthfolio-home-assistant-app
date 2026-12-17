# Home Assistant Apps by diamant-x

**FolioHome** is an independent Home Assistant app based on the official
[Wealthfolio](https://wealthfolio.app) self-hosted application. It adds
Home Assistant configuration support and persistent storage; it is not
affiliated with or endorsed by the Wealthfolio project. “Wealthfolio” is a
trademark of Teymz Inc.

## Install

Add this repository to the Home Assistant App Store:

```text
https://github.com/diamant-x/wealthfolio-home-assistant-app
```

Then install **FolioHome**. Read
[`wealthfolio/DOCS.md`](wealthfolio/DOCS.md) for first-start authentication,
configuration, backups, networking, and security guidance.

Set additional environment variables in the app's **Configuration** view using
the repeatable `name`/`value` list. Editing `environment.yaml` is an advanced
fallback, not the normal setup method.

The app supports `amd64` and `aarch64`. It does not use Home Assistant ingress;
the published port mapping can be disabled or put behind a reverse proxy.
Configure authentication before exposing the service beyond a trusted local
network.

For the Wealthfolio application itself, see the
[upstream project](https://github.com/wealthfolio/wealthfolio). For this
Home Assistant packaging, use the
[repository issues](https://github.com/diamant-x/wealthfolio-home-assistant-app/issues).

## Maintainer notes

The GitHub Actions workflow validates the Home Assistant app configuration,
builds the custom image from Wealthfolio's official image, and publishes
`amd64` and `aarch64` images to GHCR. On first publish, GHCR creates the image
package as private. Before installing, change its visibility to **Public** in
[the package settings](https://github.com/users/diamant-x/packages/container/wealthfolio-home-assistant-app/settings).

When releasing, keep the app version, image metadata, workflow tags, and
changelog synchronized. The upstream Wealthfolio version is pinned in the app
Dockerfile; its matching source tag is patched and built into the image, while
the upstream runtime image remains the base. Review upstream changes and
confirm the patch applies before updating that version. Preserve the
persistent data directory during updates.

## Repository layout

- `repository.yaml`: Home Assistant repository title and maintainer.
- `wealthfolio/config.yaml`: app metadata, options, ports, and persistent data
  and app-configuration mappings.
- `wealthfolio/translations/en.yaml`: user-facing labels and descriptions for
  the Configuration view.
- `wealthfolio/Dockerfile`: builds the patched server from pinned upstream
  source and adds the configuration feeder to the official runtime image.
- `wealthfolio/rootfs/usr/local/bin/wealthfolio-entrypoint.py`: validates and
  loads extra environment variables, then starts Wealthfolio as its
  unprivileged runtime user.
- `.github/workflows/publish.yaml`: validates and publishes the app image.

This project is maintained independently and is not affiliated with or
endorsed by the Wealthfolio project.
