"""Validate and render the configuration understood by rkvm 0.7.1."""

import ipaddress
import json
import os
import re
import stat
from pathlib import Path

COMMON = {"listen_port", "password", "tls_enabled", "tls_cert_path", "service_enabled"}
FIELDS = {
    "server": COMMON | {"listen_address", "switch_keys", "tls_key_path", "firewall_enabled"},
    "client": COMMON | {"server_host", "output_mode"},
}
BOOLS = {"tls_enabled", "service_enabled", "firewall_enabled"}


def changes(managed, overrides, draft):
    if not isinstance(draft, dict) or set(draft) - {"set", "reset"}:
        raise ValueError("Invalid settings request")
    updates, resets = draft.get("set", {}), draft.get("reset", [])
    if not isinstance(updates, dict) or not isinstance(resets, list):
        raise ValueError("Invalid settings request")
    allowed = FIELDS[managed["mode"]].copy()
    if managed.get("paired_server"):
        allowed.discard("server_host")
    if not all(isinstance(k, str) and k in allowed for k in [*updates, *resets]):
        raise ValueError("Unknown or inventory-managed field")
    if set(updates).intersection(resets):
        raise ValueError("A field cannot be changed and reset together")
    new = overrides.copy()
    for field in resets:
        new.pop(field, None)
    for field, value in updates.items():
        if field == "password" and value == "":
            continue
        if field in {"tls_cert_path", "tls_key_path"}:
            if not isinstance(value, str) or not Path(value).resolve().is_relative_to("/etc/rkvm"):
                raise ValueError("Select an existing certificate or key under /etc/rkvm")
        new[field] = value
    return new


def string(value):
    if not isinstance(value, str) or not value or len(value) > 4096:
        raise ValueError("A required text value is missing or too long")
    if any(ord(c) < 32 or ord(c) == 127 for c in value):
        raise ValueError("Control characters are unsupported")
    return value


def keys(values):
    if not isinstance(values, list) or not 1 <= len(values) <= 16:
        raise ValueError("Provide a switch chord of 1 to 16 key names")
    normalized = [re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "-", string(k)).lower() for k in values]
    key_list = Path("/usr/share/doc/rkvm-server/switch-keys.md")
    if key_list.is_file():
        supported = set(re.findall(r"^- `([a-z0-9-]+)`$", key_list.read_text(), re.M))
        if not set(normalized) <= supported:
            raise ValueError("Unknown rkvm switch key")
    elif not all(re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", k) for k in normalized):
        raise ValueError("Invalid rkvm switch key")
    if len(set(normalized)) != len(normalized):
        raise ValueError("Duplicate switch key")
    return normalized


def endpoint(host, port, server):
    string(host)
    try:
        addr = ipaddress.ip_address(host)
        return f"[{addr}]:{port}" if addr.version == 6 else f"{addr}:{port}"
    except ValueError:
        if (
            server
            or len(host) > 253
            or not all(
                re.fullmatch(r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?", part)
                for part in host.rstrip(".").split(".")
            )
        ):
            raise ValueError("Invalid server address") from None
        return f"{host}:{port}"


def tls_file(value):
    path = Path(string(value))
    if not path.is_absolute() or not path.is_file():
        raise ValueError("The selected TLS file does not exist")
    real = path.resolve(strict=True)
    for item in [real, *real.parents, path, *path.parents]:
        info = item.stat()
        if info.st_uid or info.st_mode & (stat.S_IWGRP | stat.S_IWOTH):
            raise ValueError("TLS files and their directories must be managed by root")
    return str(real)


def effective(managed, profile):
    mode = managed["mode"]
    fields = FIELDS[mode]
    settings = {k: managed["settings"][k] for k in fields}
    sources = dict.fromkeys(fields, "inventory")
    if profile.get("seed"):
        settings["password"] = profile["seed"]
        sources["password"] = "yadm"
    for k, value in profile.get("overrides", {}).items():
        if k in fields and not (k == "server_host" and managed.get("paired_server")):
            settings[k] = value
            sources[k] = "local"
    for field in fields & BOOLS:
        if type(settings[field]) is not bool:
            raise ValueError(f"{field} must be true or false")
    port = settings["listen_port"]
    if type(port) is not int or not 1 <= port <= 65535:
        raise ValueError("Port must be between 1 and 65535")
    string(settings["password"])
    # Validate inactive TLS paths as ordinary strings; enabling TLS also checks the files.
    for k in fields & {"tls_cert_path", "tls_key_path"}:
        string(settings[k])
    if mode == "server":
        settings["switch_keys"] = keys(settings["switch_keys"])
    elif settings["output_mode"] not in ("uinput", "usb"):
        raise ValueError("Output mode must be uinput or usb")
    return settings, sources


def render(mode, settings):
    server = mode == "server"
    address = endpoint(
        settings["listen_address" if server else "server_host"], settings["listen_port"], server
    )
    lines = {"listen" if server else "server": address, "password": settings["password"]}
    if server:
        lines["switch-keys"] = settings["switch_keys"]
    if settings["tls_enabled"]:
        lines["certificate"] = tls_file(settings["tls_cert_path"])
        if server:
            lines["key"] = tls_file(settings["tls_key_path"])
    # JSON quoted strings and lists are valid TOML basic strings / arrays for these values.
    content = [f"{k} = {json.dumps(v, ensure_ascii=False)}" for k, v in lines.items()]
    if not server:
        content.extend(["", "[output]", f'mode = "{settings["output_mode"]}"'])
    return ("\n".join(content) + "\n").encode()


def read_seed(path):
    """This function runs after the process has dropped to the inventory user's UID."""
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError("Seed must be a private regular file owned by its user")
        raw = stream.read(4097)
    if len(raw) > 4096:
        raise ValueError("Password seed is too long")
    return string(raw.decode().removesuffix("\n").removesuffix("\r"))
