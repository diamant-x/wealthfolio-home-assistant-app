# Wealthfolio Home Assistant app

This app builds on the official `wealthfolio/wealthfolio:3.13.1` container,
adding Home Assistant configuration support. Its custom image is published to
GHCR and stores Wealthfolio data under `/data`. It supports Home Assistant
`amd64` and `aarch64` systems.

## First start

1. Install the app and open **Configuration** before starting it. Authentication
   is enabled by default, so provide either a password hash or OIDC settings.
2. For password login, set `WF_AUTH_PASSWORD_HASH` to an Argon2id PHC hash. To
   generate one with the `argon2` CLI and OpenSSL, enter your password at the
   hidden prompt:

   ```bash
   read -r -s -p "Password: " WF_PASSWORD; printf '\n'
   printf '%s' "$WF_PASSWORD" | argon2 "$(openssl rand -hex 16)" -id -e
   unset WF_PASSWORD
   ```

   Copy the entire resulting hash to the app option. It must be a complete
   Argon2id PHC string, with a version, parameters, salt, and digest; its shape
   is `$argon2id$v=19$m=...,t=...,p=...$<salt>$<digest>`. A fragment that only
   starts with `$argon2id$` is not a valid hash. Paste the generated value
   directly into the Home Assistant app option; Docker Compose dollar-sign
   escaping does not apply. If setting it in `environment.yaml` instead, quote
   the complete value as a YAML string, for example
   `WF_AUTH_PASSWORD_HASH: "$argon2id$v=19$m=...,t=...,p=...$<salt>$<digest>"`.
   OIDC users should add the required OIDC variables to `environment.yaml` and
   configure the redirect URL at their identity provider.
3. If you open Wealthfolio at a different address than
   `http://homeassistant.local:8088`, change `WF_CORS_ALLOW_ORIGINS` to the
   exact origin used in your browser, such as
   `http://192.168.1.20:8088` or `https://wealthfolio.example.com`. Do not use
   `*` with authentication.
4. Start the app and open its web interface.

When `WF_SECRET_KEY` is blank and no `WF_SECRET_KEY_FILE` is supplied in the
extra environment file, the app generates a random 32-byte key and keeps it in
`/data/.wealthfolio-secret-key`. This key is required to decrypt saved provider
credentials and sign sessions. Preserve it in backups; losing it makes
previously encrypted provider credentials unrecoverable.

## Extra environment variables

At startup, the app creates `environment.yaml` in the app configuration
directory, mounted in the container at `/config/environment.yaml`. In Home
Assistant OS, this is typically under
`/app_configs/<repository-id>_wealthfolio/environment.yaml`. Edit it with a
Home Assistant file editor or another tool that can edit app configuration
files, then restart Wealthfolio to apply changes.

Use a YAML mapping. String values containing YAML punctuation should be quoted.
For example, quote the complete generated password hash; the quotes are YAML
syntax, and no Docker Compose `$` escaping is needed:

```yaml
WF_OIDC_ISSUER_URL: "https://login.example.com"
WF_OIDC_CLIENT_ID: wealthfolio
WF_OIDC_REDIRECT_URL: "https://wealthfolio.example.com/api/v1/auth/oidc/callback"
WF_OIDC_ALLOWED_EMAILS: "you@example.com"
WF_AUTH_PASSWORD_HASH: "$argon2id$v=19$m=...,t=...,p=...$<salt>$<digest>"
```

The hash above shows the PHC structure only; generate a real hash with the
command in [First start](#first-start). Alternatively, use the `!secret`
example below.

```yaml
WF_AUTH_PASSWORD_HASH: !secret wealthfolio_password_hash
```

`!secret` references are resolved from the top-level Home Assistant
`/config/secrets.yaml` file. The app maps Home Assistant configuration
read-only for this purpose; it does not write to that directory. Secret values
and environment values are never written to the app log. Protect
`environment.yaml` and `secrets.yaml` as credential files.

The feeder accepts YAML mappings with scalar values only. It rejects duplicate
keys, invalid environment-variable names, malformed YAML, and attempts to
override process-critical variables such as `PATH`. Guided app options are
read from Home Assistant's `options.json` and take precedence over the same
key in `environment.yaml`. The **env_vars** app option also accepts a repeatable
list of `name` and `value` entries for additional environment variables; it is
applied before `environment.yaml`, so the file wins if both set the same name.
Guided options still take precedence over both. An empty optional text option
(such as the password hash or secret key) can be supplied through the extra
file instead. Changes apply on restart, not live.

The default `WF_CORS_ALLOW_ORIGINS` is `http://homeassistant.local:8088`.
Because Wealthfolio requires an exact browser origin when authentication is
enabled, replace this default if you use a different hostname, protocol, or
port.

## Data locations and backup

- Wealthfolio databases, profile data, and its generated master key persist in
  the app data directory.
- `environment.yaml` persists separately in the app configuration directory.
- The app maps this directory at `/data`; `WF_DATA_DIR` is `/data` and the
  default database is `/data/wealthfolio.db`.
- The Home Assistant configuration directory is mounted read-only at
  `/homeassistant_config` so the feeder can resolve `!secret` references.

Back up the app data directory, including `.wealthfolio-secret-key`, and retain
the app configuration file plus any referenced Home Assistant secrets. Keep
these backups private. Restore them before starting the app on a new system.

## Network and authentication

The app publishes TCP port 8088 and does not use Home Assistant ingress. When
authentication is disabled, any device that can reach this port may access
Wealthfolio. Restrict network access or enable password/OIDC authentication and
configure the matching CORS origin before exposing it through a proxy or over
the internet. Configure the reverse proxy to use HTTPS and preserve the
original browser origin.

## Updating

The repository's GitHub Actions workflow validates the app configuration, then
builds the image for `amd64` and `aarch64` and publishes it to GHCR. GHCR creates
the package as private on its first publish. Before installing the app, change
the package visibility to **Public** in [the package settings](https://github.com/users/diamant-x/packages/container/wealthfolio-home-assistant-app/settings)
so Home Assistant can pull the image. Keep the image tag in this app's
`config.yaml` and the version tag in the workflow synchronized when releasing
a new app version.

The base Wealthfolio image is pinned in the app Dockerfile. Review upstream
release notes before changing `WEALTHFOLIO_VERSION`; never replace or reset the
persistent data directory during an update.
