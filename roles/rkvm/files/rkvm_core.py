"""Manage only the inventory-assigned rkvm service and its local configuration."""

import copy
import fcntl
import json
import os
import pwd
import re
import subprocess
import tempfile
from contextlib import contextmanager
from pathlib import Path

import rkvm_settings

CONFIG = Path("/etc/rkvm")
PRIVATE = Path("/var/lib/rkvm-manager")
PUBLIC = Path("/var/lib/rkvm-public")
MANIFEST = CONFIG / "managed.json"
STATE = PRIVATE / "local.json"
SNAPSHOT = PUBLIC / "status.json"
PROGRAM = "/usr/local/bin/rkvm-manager"
ENV = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C", "SYSTEMD_COLORS": "0"}
MODES = ("server", "client")


def read_json(path, default):
    try:
        return json.loads(path.read_bytes())
    except FileNotFoundError:
        return default


def atomic(path, data, mode=0o600):
    if path.exists() and path.read_bytes() == data:
        if path.stat().st_mode & 0o777 == mode:
            return False
        path.chmod(mode)
        return True
    fd, name = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            os.fchmod(fd, mode)
            stream.write(data)
            stream.flush()
            os.fsync(fd)
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)
    return True


def store(path, data, mode=0o600):
    return atomic(path, (json.dumps(data, sort_keys=True) + "\n").encode(), mode)


def run(*argv, allowed=(0,), **kwargs):
    result = subprocess.run(argv, capture_output=True, text=True, env=ENV, timeout=30, **kwargs)
    if result.returncode not in allowed:
        # Report the operation without rendering argv or child output containing config values.
        raise RuntimeError(f"{Path(argv[0]).name} {argv[1]} failed (exit {result.returncode})")
    return result


@contextmanager
def locked():
    PRIVATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    PUBLIC.mkdir(mode=0o755, parents=True, exist_ok=True)
    with (PRIVATE / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def unit(mode):
    if mode not in MODES:
        raise ValueError("No assigned rkvm unit")
    return f"rkvm-{mode}.service"


def property_value(mode, key):
    return run("systemctl", "show", "-p", key, "--value", unit(mode)).stdout.strip()


def active(mode):
    return property_value(mode, "ActiveState") in ("active", "activating", "reloading")


def running_state(mode):
    state = property_value(mode, "ActiveState")
    return {"active": "running", "inactive": "stopped"}.get(state, state)


def connection(mode, state):
    if state not in ("running", "activating", "reloading"):
        return "disconnected"
    if mode == "server":
        return "listening" if state == "running" else "starting"
    invocation = property_value(mode, "InvocationID")
    if not re.fullmatch("[a-f0-9]{32}", invocation):
        return "unconfirmed"
    # A failed client exits and systemd gives its replacement a new invocation ID.
    query = run(
        "journalctl",
        "-q",
        "-u",
        unit(mode),
        f"_SYSTEMD_INVOCATION_ID={invocation}",
        "-o",
        "cat",
        "--no-pager",
        "-g",
        "Authenticated successfully",
        "-n",
        "1",
        allowed=(0, 1),
    )
    if (
        "Authenticated successfully" in query.stdout
        and property_value(mode, "InvocationID") == invocation
    ):
        return "connected"
    return "connecting" if os.geteuid() == 0 else "unconfirmed"


def status():
    view = read_json(SNAPSHOT, {"mode": "none", "settings": {}, "sources": {}, "paired_server": ""})
    mode = view["mode"]
    view["state"] = running_state(mode) if mode in MODES else "stopped"
    observed = connection(mode, view["state"]) if mode in MODES else "disconnected"
    if observed == "unconfirmed" and view.get("invocation") and mode == "client":
        if (
            view["invocation"] == property_value(mode, "InvocationID")
            and view.get("connection") == "connected"
        ):
            observed = "connected"
    view["connection"] = observed
    return view


def import_seed(managed, profile):
    path, user = managed.get("seed_path"), managed.get("seed_user")
    if not path or not user or profile.get("seed"):
        return
    account = pwd.getpwnam(user)
    if account.pw_uid == 0:
        raise ValueError("Seed user must be unprivileged")
    result = run(
        PROGRAM,
        "read-seed",
        path,
        user=account.pw_uid,
        group=account.pw_gid,
        extra_groups=[],
        cwd="/",
        allowed=(0, 3),
    )
    if result.returncode == 0:
        profile["seed"] = result.stdout


def boot(mode, wanted):
    enabled = property_value(mode, "UnitFileState") == "enabled"
    if enabled == wanted:
        return False
    run("systemctl", "enable" if wanted else "disable", unit(mode))
    return True


def retire(mode):
    if property_value(mode, "LoadState") == "not-found":
        return False
    changed = boot(mode, False)
    if active(mode):
        run("systemctl", "stop", unit(mode))
        changed = True
    return changed


def firewall(state, port):
    """Track permanent and runtime entries separately, including the original zone."""
    owned = state.setdefault("firewall", [])
    zone = run("firewall-cmd", "--get-default-zone").stdout.strip() if port else None
    desired = [[zone, port, scope] for scope in ("runtime", "permanent")] if port else []
    changed = False
    for entry in list(owned) + [rule for rule in desired if rule not in owned]:
        entry_zone, number, scope = entry
        args = [f"--zone={entry_zone}"]
        if scope == "permanent":
            args.append("--permanent")
        exists = (
            run("firewall-cmd", *args, f"--query-port={number}/tcp", allowed=(0, 1)).returncode == 0
        )
        if entry in desired:
            if exists:
                continue
            # Persist intent first so interruption between the command and save can be repaired.
            if entry not in owned:
                owned.append(entry)
                store(STATE, state)
            run("firewall-cmd", *args, f"--add-port={number}/tcp")
        else:
            if exists:
                run("firewall-cmd", *args, f"--remove-port={number}/tcp")
            owned.remove(entry)
            store(STATE, state)
        changed = True
    return changed


def publish(managed, settings, sources):
    mode = managed["mode"]
    view = {
        "mode": mode,
        "settings": {k: v for k, v in settings.items() if k != "password"},
        "sources": sources,
        "paired_server": managed.get("paired_server", ""),
    }
    if mode == "client":
        view["invocation"] = property_value(mode, "InvocationID")
        view["connection"] = connection(mode, running_state(mode))
    return store(SNAPSHOT, view, 0o644)


def lifecycle(managed, state, action, draft=None):
    mode = managed["mode"]
    if mode not in (*MODES, "none") or (mode == "none" and action != "converge"):
        raise ValueError("Workstation has no active rkvm assignment")
    original = copy.deepcopy(state)
    desired = copy.deepcopy(state.get("profiles", {}).get(mode, {}))
    settings, sources = {}, {}
    payload = None
    if mode in MODES:
        import_seed(managed, desired)
        if action == "apply":
            desired["overrides"] = rkvm_settings.changes(
                managed, desired.get("overrides", {}), draft
            )
        settings, sources = rkvm_settings.effective(managed, desired)
        payload = rkvm_settings.render(mode, settings)
    changed = False
    if state.get("mode") != mode:
        for other in MODES:
            if other != mode:
                changed |= retire(other)
        changed |= firewall(state, None)
    if mode == "none":
        state["mode"] = mode
        changed |= store(STATE, state)
        publish(managed, {}, {})
        return changed

    current = active(mode)
    config_path = CONFIG / f"{mode}.toml"
    previous = config_path.read_bytes() if config_path.exists() else None
    enabled_before = property_value(mode, "UnitFileState") == "enabled"
    if (
        action == "start"
        or current
        or (action == "apply" and "service_enabled" in draft.get("set", {}))
    ):
        desired["commissioned"] = True
    wanted = current if action in ("apply", "converge") else action == "start"
    target_port = (
        settings["listen_port"]
        if mode == "server" and wanted and settings["firewall_enabled"]
        else None
    )
    before_port = original.get("server_port")
    try:
        rendered = atomic(config_path, payload)
        changed |= rendered
        changed |= firewall(state, target_port)
        changed |= boot(mode, bool(desired.get("commissioned")) and settings["service_enabled"])
        if wanted != current:
            run("systemctl", "start" if wanted else "stop", unit(mode))
            changed = True
        elif current and (rendered or (action == "converge" and managed.get("force_reconfigure"))):
            run("systemctl", "restart", unit(mode))
            changed = True
        state.update(mode=mode, server_port=target_port)
        state.setdefault("profiles", {})[mode] = desired
        changed |= store(STATE, state)
        publish(managed, settings, sources)
        return changed
    except Exception:
        if previous is None:
            config_path.unlink(missing_ok=True)
        else:
            atomic(config_path, previous)
        # Restore effective settings and owned rules, even after a partially applied edit.
        live_rules = state.get("firewall", [])
        state.clear()
        state.update(original, firewall=live_rules)
        store(STATE, state)
        firewall(state, before_port)
        boot(mode, enabled_before)
        if current and previous is not None:
            run("systemctl", "restart", unit(mode))
        elif not current and active(mode):
            run("systemctl", "stop", unit(mode))
        raise


def load_managed():
    managed = read_json(MANIFEST, {"mode": "none"})
    if managed.get("mode") not in (*MODES, "none"):
        raise ValueError("Invalid inventory mode")
    return managed
