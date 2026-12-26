# FolioHome

**Based on [Wealthfolio](https://wealthfolio.app/).** FolioHome is an
independently maintained Home Assistant app that packages the official
Wealthfolio container with Home Assistant configuration and persistent storage.
It is not affiliated with or endorsed by the Wealthfolio project. “Wealthfolio”
is a trademark of Teymz Inc.

The app publishes its web interface through Home Assistant's port mapping by
default and does not use Home Assistant ingress. You can disable the published
port when it is not needed, or put access behind a reverse proxy. Configure
authentication before exposing the service beyond a trusted local network.

## First start

1. Install the app and open **Configuration** before starting it.
2. Authentication is enabled by default. Choose one of these methods:
   - **Password:** generate a complete Argon2id PHC hash and paste it into
     **Password hash** (`WF_AUTH_PASSWORD_HASH`).
   - **OIDC:** use the repeatable **Additional environment variables**
     (`env_vars`) list described below to add the OIDC settings required by
     Wealthfolio, including the issuer URL and client ID. Configure the matching
     callback URL at your identity provider:
     `https://<your-host>/api/v1/auth/oidc/callback`.
3. Set **Allowed browser origins** (`WF_CORS_ALLOW_ORIGINS`) to the exact
   origin you will use, including protocol, hostname, and port, but not a path.
   The default is `http://homeassistant.local:8088`. Do not use `*` while
   authentication is enabled.
4. Save the settings, start the app, and open the web interface.

For password login, generate a hash with the `argon2` CLI and OpenSSL. Enter
your password at the hidden prompt:

```bash
read -r -s -p "Password: " WF_PASSWORD; printf '\n'
printf '%s' "$WF_PASSWORD" | argon2 "$(openssl rand -hex 16)" -id -e
unset WF_PASSWORD
```

Copy the entire output, including its version, parameters, salt, and digest.
A value that only starts with `$argon2id$` is not a complete hash.

## Configuration options

The **Configuration** tab contains guided settings for the common options:

| Setting | Purpose | Default / format |
| --- | --- | --- |
| Require authentication (`WF_AUTH_REQUIRED`) | Require password or OIDC authentication. | Enabled |
| Password hash (`WF_AUTH_PASSWORD_HASH`) | Argon2id PHC hash for password login. | Blank; configure this or OIDC when authentication is required. |
| Allowed browser origins (`WF_CORS_ALLOW_ORIGINS`) | Exact comma-separated browser origins allowed by Wealthfolio. | `http://homeassistant.local:8088`; use the browser's actual origin. |
| Authentication token lifetime (`WF_AUTH_TOKEN_TTL_MINUTES`) | Token lifetime in minutes. | `60`; integer from 1 to 10080. |
| Encryption key (`WF_SECRET_KEY`) | Optional encryption key override. | Blank; a persistent key is generated automatically. |
| Additional environment variables (`env_vars`) | Repeatable list of extra variable names and values, including OIDC settings. | Add one item for each variable. |

### Preferred way to set environment variables

Use the repeatable **Additional environment variables** list in the Home
Assistant app's **Configuration** view. Select **Add item**, enter the
environment variable `name` and `value`, and repeat for each variable. For
example, add separate items for `WF_OIDC_ISSUER_URL`,
`WF_OIDC_CLIENT_ID`, `WF_OIDC_REDIRECT_URL`, and any other settings required by
your Wealthfolio identity-provider setup. Save and restart the app to apply
changes.

This list is the preferred method for environment variables; editing
`environment.yaml` is an advanced fallback, not the normal setup path.

### How values take precedence

- The guided fields for `WF_AUTH_REQUIRED`, `WF_AUTH_PASSWORD_HASH`,
  `WF_CORS_ALLOW_ORIGINS`, `WF_AUTH_TOKEN_TTL_MINUTES`, and `WF_SECRET_KEY`
  override matching values from `environment.yaml` when the guided value is
  non-empty. The authentication toggle always overrides the file.
- For other environment variables, a value in `environment.yaml` overrides the
  same name in the repeatable `env_vars` list.
- A blank optional guided text field does not replace a value set in
  `environment.yaml`.
- Changes take effect after restart, not immediately.

For example, an OIDC issuer entered in both the `env_vars` list and
`environment.yaml` will use the file's value. A non-empty guided password hash
will take precedence over a hash in the file.

## Advanced: `environment.yaml` and Home Assistant secrets

Use this file only if you need YAML-based configuration for an existing setup,
migration, or a Home Assistant `!secret` reference. At startup, the app creates
`environment.yaml` in its app configuration directory, mounted inside the
container at `/config/environment.yaml`. In Home Assistant OS it is typically
under `/app_configs/<repository-id>_wealthfolio/environment.yaml`. Edit it
with a file editor or another tool that can access app configuration files,
then restart the app.

Use a YAML mapping with scalar values. Quote strings containing YAML
punctuation, including generated password hashes:

```yaml
WF_OIDC_ISSUER_URL: "https://login.example.com"
WF_OIDC_CLIENT_ID: wealthfolio
WF_OIDC_REDIRECT_URL: "https://wealthfolio.example.com/api/v1/auth/oidc/callback"
WF_OIDC_ALLOWED_EMAILS: "you@example.com"
WF_AUTH_PASSWORD_HASH: "$argon2id$v=19$m=...,t=...,p=...$<salt>$<digest>"
```

The hash above shows the PHC structure only; generate a real hash using the
command in [First start](#first-start). Docker Compose dollar-sign escaping
does not apply.

The file also supports references to top-level Home Assistant
`/config/secrets.yaml`:

```yaml
WF_AUTH_PASSWORD_HASH: !secret wealthfolio_password_hash
```

The app maps the Home Assistant configuration directory read-only to resolve
these references; it never writes to that directory. Protect both files as
credential files. The loader accepts YAML mappings with scalar values only and
rejects duplicate keys, invalid variable names, malformed YAML, and attempts
to set process-critical variables such as `PATH`. Do not use the YAML file as
the normal configuration interface; Home Assistant does not validate these
values through the Configuration form.

## Network and authentication

The app maps container port 8088 by default and does not use Home Assistant
ingress. Disable the port mapping in the app's network settings if direct
access is not needed. Alternatively, configure a reverse proxy to gate access;
use HTTPS and preserve the original browser origin. The app's authentication
still needs to be configured unless an equivalent access-control layer is
deliberately provided.

When authentication is disabled, any device that can reach the published port
or proxy can access the web interface. When authentication is enabled,
`WF_CORS_ALLOW_ORIGINS` must exactly match the browser origin (scheme, hostname,
and port). Update it if any of those change. Do not use `*` with authentication.

## Data locations and backups

- Databases, profile data, and the generated master key persist in app data at
  `/data`; the default database is `/data/wealthfolio.db`.
- When `WF_SECRET_KEY` and `WF_SECRET_KEY_FILE` are not set, the app generates
  a 32-byte key at `/data/.wealthfolio-secret-key`.
- Guided settings and the repeatable `env_vars` list are stored as Home
  Assistant app options.
- `environment.yaml` is stored separately in the app configuration directory.
- Home Assistant's configuration directory is mounted read-only at
  `/homeassistant_config` for `!secret` resolution.

Back up the app data directory, including `.wealthfolio-secret-key`, as well as
the app configuration and any referenced Home Assistant secrets. Losing the
master key makes previously encrypted provider credentials unrecoverable. Keep
backups private and restore them before starting the app on a new system.

## Updating

The app uses a pinned version of the official Wealthfolio container. Check the
[upstream Wealthfolio project](https://github.com/wealthfolio/wealthfolio) for
release information. Do not replace or reset the persistent data directory
during an update.

Updating to Wealthfolio 3.14 migrates the database and recalculates history on
first start, so totals can take a while to settle. Back up `/data` first: an
upgraded database must not be opened by 3.13.1. Other synced Wealthfolio
devices must also be updated to keep syncing.

Wealthfolio 3.14.1 does not add a database schema migration. It changes how
some derived holdings snapshots and performance results are calculated. If
returns are still missing after updating, or an account with many closed
positions has an unusually large database, open the Dashboard's Investments
view, choose **More options** (`⋮`), and select **Refresh full history**. This
rebuilds the calculated portfolio history from the existing activities and
price history. It preserves activities, manual prices and broker prices, but
replaces affected derived snapshots. Back up `/data` before starting the
refresh.

The refresh is separate from deleting an asset's individual history entry or
resetting provider history. Those actions remove stored price records and are
not required for this update. Users of the Dividends Importer add-on should
also review London-listed GBP dividends imported by earlier versions: correct
or delete affected entries that were stored at 100 times their actual value.

## Troubleshooting

- **The app stops because authentication is not configured:** with
  `WF_AUTH_REQUIRED` enabled, set a complete password hash or provide both
  `WF_OIDC_ISSUER_URL` and `WF_OIDC_CLIENT_ID`. Check the **Configuration**
  view and restart.
- **Authentication fails due to an origin error:** set
  `WF_CORS_ALLOW_ORIGINS` to the exact browser origin, including protocol and
  port, without a path. Avoid `*`; save and restart.
- **An environment-variable entry is rejected:** give each variable a valid
  unique name and a text value. Do not set protected process variables such as
  `PATH`, or names beginning with `LD_` or `PYTHON`. Correct the repeatable list
  and restart.
- **The app reports invalid YAML or a missing secret:** validate
  `environment.yaml` as a mapping with unique string keys and scalar values.
  Check that every `!secret` name exists as a plain scalar in Home Assistant's
  `secrets.yaml`, then restart.
- **The app reports it cannot read its options or configuration file:** avoid
  manually editing Home Assistant's generated `options.json`; use the
  Configuration view. Check file access and restart after correction.
- **The master key is invalid or both key settings are present:** set only one
  of `WF_SECRET_KEY` and `WF_SECRET_KEY_FILE`. If using the generated key,
  restore the intact `/data/.wealthfolio-secret-key` from backup rather than
  deleting it; restart after correction.

For app packaging or Home Assistant integration issues, use the
[Home Assistant Apps by diamant-x repository](https://github.com/diamant-x/wealthfolio-home-assistant-app).
For issues in Wealthfolio itself, use the
[upstream Wealthfolio project](https://github.com/wealthfolio/wealthfolio).
