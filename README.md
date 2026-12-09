# Wealthfolio Home Assistant app

This repository provides a Home Assistant app for the official
[Wealthfolio](https://wealthfolio.app) self-hosted application. It runs the
upstream container, maps persistent data, exposes first-run authentication
settings, and supports additional environment variables from a YAML file.
Extra variables can also be added as repeatable `name`/`value` entries in app
configuration.

## Install

Add this repository to the Home Assistant App Store:

```text
https://github.com/diamant-x/wealthfolio-home-assistant-app
```

Then install **Wealthfolio** from the repository. See
[`wealthfolio/DOCS.md`](wealthfolio/DOCS.md) for first-run setup, environment
variables, secrets, storage, and security guidance.

The app image publishes multi-architecture builds for `amd64` and `aarch64`.
The web interface uses TCP port 8088.

The repository's GitHub Actions workflow builds the custom app image from
Wealthfolio's official image, validates the Home Assistant app configuration,
and publishes `amd64` and `aarch64` images to GHCR. On first publish, GHCR
creates the image package as private. Before installing, change its visibility
to **Public** in [the package settings](https://github.com/users/diamant-x/packages/container/wealthfolio-home-assistant-app/settings).

## Repository layout

- `repository.yaml`: Home Assistant source manifest.
- `wealthfolio/config.yaml`: app metadata, options, ports, and persistent data
  and app-configuration mappings.
- `wealthfolio/Dockerfile`: adds the configuration feeder to the official
  Wealthfolio image.
- `wealthfolio/rootfs/usr/local/bin/wealthfolio-entrypoint.py`: validates and
  loads extra environment variables, then starts Wealthfolio as its
  unprivileged runtime user.
- `.github/workflows/publish.yaml`: builds and publishes the app image to GHCR.

This project is maintained independently and is not affiliated with or
endorsed by the Wealthfolio project.
