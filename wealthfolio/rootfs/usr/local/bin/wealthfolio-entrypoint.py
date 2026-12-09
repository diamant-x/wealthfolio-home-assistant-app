#!/usr/bin/env python3
import base64
import json
import os
import re
import secrets
import stat
import sys
from pathlib import Path

import yaml


DATA_DIR = Path("/data")
OPTIONS_FILE = DATA_DIR / "options.json"
ENV_FILE = Path("/config/environment.yaml")
SECRETS_FILE = Path("/homeassistant_config/secrets.yaml")
SERVER = "/usr/local/bin/wealthfolio-server"
APP_UID = 1000
APP_GID = 1000
MAX_CONFIG_BYTES = 65536
ENV_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
PROTECTED_NAMES = {
    "HOME",
    "LOGNAME",
    "PATH",
    "PWD",
    "SHELL",
    "USER",
    "WF_DATA_DIR",
    "WF_DB_PATH",
    "WF_LISTEN_ADDR",
}
OPTION_NAMES = {
    "WF_AUTH_REQUIRED",
    "WF_AUTH_PASSWORD_HASH",
    "WF_CORS_ALLOW_ORIGINS",
    "WF_AUTH_TOKEN_TTL_MINUTES",
    "WF_SECRET_KEY",
}
TRUTHY = {"1", "true", "yes", "on"}


class SecretReference:
    def __init__(self, name):
        self.name = name


class StrictSafeLoader(yaml.SafeLoader):
    pass


def construct_unique_mapping(loader, node, deep=False):
    mapping = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if not isinstance(key, str):
            raise yaml.constructor.ConstructorError(
                "while constructing a mapping",
                node.start_mark,
                "mapping keys must be strings",
                key_node.start_mark,
            )
        if key in mapping:
            raise yaml.constructor.ConstructorError(
                "while constructing a mapping",
                node.start_mark,
                "duplicate key",
                key_node.start_mark,
            )
        mapping[key] = loader.construct_object(value_node, deep=deep)
    return mapping


def construct_secret_reference(loader, node):
    return SecretReference(loader.construct_scalar(node))


StrictSafeLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, construct_unique_mapping
)
StrictSafeLoader.add_constructor("!secret", construct_secret_reference)


def fail(message):
    print(f"Wealthfolio configuration error: {message}", file=sys.stderr)
    raise SystemExit(1)


def read_yaml(path, optional=False):
    try:
        if path.is_symlink():
            fail(f"{path.name} must not be a symbolic link.")
        if not path.exists():
            if optional:
                return {}
            fail(f"Required file {path} does not exist.")
        if path.stat().st_size > MAX_CONFIG_BYTES:
            fail(f"{path.name} exceeds the {MAX_CONFIG_BYTES}-byte size limit.")
        with path.open("r", encoding="utf-8") as source:
            value = yaml.load(source, Loader=StrictSafeLoader)
    except yaml.YAMLError as error:
        mark = getattr(error, "problem_mark", None)
        location = (
            f" at line {mark.line + 1}, column {mark.column + 1}" if mark else ""
        )
        fail(f"{path.name} contains invalid YAML{location}.")
    except (OSError, UnicodeError):
        fail(f"Could not read {path}.")

    if value is None and optional:
        return {}
    if not isinstance(value, dict):
        fail(f"{path.name} must contain a YAML mapping.")
    return value


def scalar_to_string(value, key):
    if isinstance(value, SecretReference):
        secrets_map = read_yaml(SECRETS_FILE)
        if value.name not in secrets_map:
            fail(f"{key} references a missing secret in secrets.yaml.")
        value = secrets_map[value.name]
        if isinstance(value, SecretReference):
            fail(f"{key} must reference a plain scalar in secrets.yaml.")
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (str, int, float)):
        text = str(value)
        if "\x00" in text:
            fail(f"{key} contains a NUL character.")
        return text
    fail(f"{key} must have a scalar value.")


def load_app_options():
    if not OPTIONS_FILE.exists():
        return {}, {}
    try:
        with OPTIONS_FILE.open("r", encoding="utf-8") as source:
            options = json.load(source)
    except (OSError, UnicodeError, json.JSONDecodeError):
        fail("Could not read the Home Assistant app options file.")
    if not isinstance(options, dict):
        fail("The Home Assistant app options file must contain a JSON object.")

    raw_env_vars = options.get("env_vars", [])
    if not isinstance(raw_env_vars, list):
        fail("The env_vars app option must be a list.")
    env_vars = {}
    for entry in raw_env_vars:
        if not isinstance(entry, dict):
            fail("Each env_vars entry must contain a name and value.")
        name = entry.get("name")
        value = entry.get("value", "")
        if not isinstance(name, str) or not ENV_NAME.fullmatch(name):
            fail("An env_vars entry has an invalid environment variable name.")
        if name in PROTECTED_NAMES or name.startswith(("LD_", "PYTHON")):
            fail(f"{name} is reserved and cannot be set in env_vars.")
        if not isinstance(value, str):
            fail(f"The value for {name} in env_vars must be a string.")
        if name in env_vars:
            fail(f"env_vars contains more than one entry for {name}.")
        env_vars[name] = value

    converted = {}
    for key in OPTION_NAMES:
        if key not in options:
            continue
        value = options[key]
        if key == "WF_AUTH_REQUIRED":
            if not isinstance(value, bool):
                fail(f"{key} must be a boolean in the app options.")
            converted[key] = "true" if value else "false"
        elif key == "WF_AUTH_TOKEN_TTL_MINUTES":
            if not isinstance(value, int) or isinstance(value, bool):
                fail(f"{key} must be an integer in the app options.")
            if not 1 <= value <= 10080:
                fail(f"{key} must be between 1 and 10080.")
            converted[key] = str(value)
        else:
            if not isinstance(value, str):
                fail(f"{key} must be a string in the app options.")
            converted[key] = value
    return converted, env_vars


def load_extra_environment(initial_environment):
    if ENV_FILE.is_symlink():
        fail("environment.yaml must not be a symbolic link.")
    try:
        if not ENV_FILE.exists():
            ENV_FILE.write_text(
                "# Add extra environment variables as YAML key/value pairs.\n"
                '# Example: WF_OIDC_ISSUER_URL: "https://login.example.com"\n'
                "# Home Assistant secrets are supported: API_TOKEN: !secret api_token\n",
                encoding="utf-8",
            )
            os.chmod(ENV_FILE, 0o600)
    except OSError:
        fail(f"Could not create {ENV_FILE}.")

    entries = read_yaml(ENV_FILE, optional=True)
    extra = {}
    for key, value in entries.items():
        if not isinstance(key, str) or not ENV_NAME.fullmatch(key):
            fail("environment.yaml contains an invalid environment variable name.")
        if key in PROTECTED_NAMES or key.startswith(("LD_", "PYTHON")):
            fail(f"{key} is reserved and cannot be set in environment.yaml.")
        extra[key] = scalar_to_string(value, key)

    os.environ.update(extra)
    for key in OPTION_NAMES:
        option_value = initial_environment.get(key)
        if option_value is not None and (option_value != "" or key == "WF_AUTH_REQUIRED"):
            os.environ[key] = option_value
    return len(extra)


def ensure_master_key():
    key = os.environ.get("WF_SECRET_KEY", "").strip()
    key_file = os.environ.get("WF_SECRET_KEY_FILE", "").strip()
    if key and key_file:
        fail("Set only one of WF_SECRET_KEY and WF_SECRET_KEY_FILE.")
    if key:
        return
    if key_file:
        return

    generated_key_file = DATA_DIR / ".wealthfolio-secret-key"
    if generated_key_file.is_symlink():
        fail("The persistent master-key path must not be a symbolic link.")
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        descriptor = os.open(
            generated_key_file,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL,
            0o600,
        )
        with os.fdopen(descriptor, "w", encoding="utf-8") as output:
            output.write(base64.b64encode(secrets.token_bytes(32)).decode("ascii"))
            output.write("\n")
    except FileExistsError:
        pass
    except OSError:
        fail(f"Could not create the persistent master-key file in {DATA_DIR}.")

    try:
        if generated_key_file.is_symlink() or not stat.S_ISREG(
            generated_key_file.stat().st_mode
        ):
            fail("The persistent master-key path must be a regular file.")
        stored_key = base64.b64decode(
            generated_key_file.read_text(encoding="utf-8").strip(),
            validate=True,
        )
        if len(stored_key) != 32:
            fail("The persistent master-key file does not contain a 32-byte key.")
        os.chown(generated_key_file, APP_UID, APP_GID)
        os.chmod(generated_key_file, 0o600)
    except (OSError, UnicodeError, ValueError):
        fail("The persistent master-key file is invalid or could not be secured.")
    os.environ["WF_SECRET_KEY_FILE"] = str(generated_key_file)
    os.environ.pop("WF_SECRET_KEY", None)


def validate_authentication():
    required = os.environ.get("WF_AUTH_REQUIRED", "false").strip().lower() in TRUTHY
    if not required:
        return
    password_hash = os.environ.get("WF_AUTH_PASSWORD_HASH", "").strip()
    oidc_ready = bool(
        os.environ.get("WF_OIDC_ISSUER_URL", "").strip()
        and os.environ.get("WF_OIDC_CLIENT_ID", "").strip()
    )
    if not password_hash and not oidc_ready:
        fail(
            "WF_AUTH_REQUIRED is enabled, but no password hash or complete OIDC "
            "configuration is set."
        )
    origins = os.environ.get("WF_CORS_ALLOW_ORIGINS", "").strip()
    if not origins or "*" in {origin.strip() for origin in origins.split(",")}:
        fail(
            "Set WF_CORS_ALLOW_ORIGINS to the exact browser origin when "
            "authentication is enabled."
        )


def main():
    initial_environment = os.environ.copy()
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        os.chown(DATA_DIR, APP_UID, APP_GID)
    except OSError:
        fail(f"Could not prepare persistent data directory {DATA_DIR}.")

    app_options, env_vars = load_app_options()
    os.environ.update(env_vars)
    os.environ.update(app_options)
    initial_environment.update(env_vars)
    initial_environment.update(app_options)
    count = load_extra_environment(initial_environment)
    validate_authentication()
    ensure_master_key()

    if count:
        print(
            f"Loaded {count} extra environment variable(s) from "
            f"{ENV_FILE.name}. Values are not logged.",
            file=sys.stderr,
        )

    try:
        os.setgid(APP_GID)
        os.setuid(APP_UID)
    except OSError:
        fail("Could not drop privileges to the Wealthfolio runtime user.")
    os.execve(SERVER, [SERVER], os.environ)


if __name__ == "__main__":
    main()
