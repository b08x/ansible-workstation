#!/usr/bin/env python3
"""Read-only baseline capture and before/after comparison for workstation tuning.

Never modifies system settings, services, or sysfs values.

Usage:
    ./scripts/tuning_baseline.py snapshot before.json [--bench]
    ./scripts/tuning_baseline.py snapshot after.json [--bench]
    ./scripts/tuning_baseline.py compare before.json after.json
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

SYSCTL_KEYS = (
    "vm.swappiness",
    "vm.vfs_cache_pressure",
    "vm.dirty_bytes",
    "vm.dirty_background_bytes",
    "vm.page-cluster",
    "vm.dirty_writeback_centisecs",
    "kernel.nmi_watchdog",
    "kernel.hardlockup_panic",
    "kernel.softlockup_panic",
    "kernel.panic",
    "kernel.sysrq",
    "net.core.netdev_max_backlog",
    "fs.file-max",
    "fs.inotify.max_user_watches",
)

CPUFREQ_FILES = (
    "scaling_driver",
    "scaling_governor",
    "scaling_available_governors",
    "scaling_min_freq",
    "scaling_max_freq",
    "energy_performance_preference",
)

SERVICES = ("tuned", "thermald", "cpupower", "irqbalance")
SLICES = ("system.slice", "user.slice", "machine.slice")
USER_SLICES = ("session.slice", "app.slice", "background.slice")


def _read_text(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8").strip()
    except OSError:
        return None


def _run(cmd: list[str], timeout: int = 30) -> tuple[int, str]:
    try:
        proc = subprocess.run(
            cmd,
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return proc.returncode, (proc.stdout or proc.stderr).strip()
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 1, str(exc)


def collect_cpufreq() -> dict[str, Any]:
    base = Path("/sys/devices/system/cpu/cpu0/cpufreq")
    data: dict[str, Any] = {}
    for name in CPUFREQ_FILES:
        data[name] = _read_text(base / name)
    data["epb"] = _read_text(Path("/sys/devices/system/cpu/cpu0/power/energy_perf_bias"))
    data["package_throttle_count"] = _read_text(
        Path("/sys/devices/system/cpu/cpu0/thermal_throttle/package_throttle_count")
    )
    return data


def collect_sysctl() -> dict[str, str | None]:
    out: dict[str, str | None] = {}
    for key in SYSCTL_KEYS:
        path = Path("/proc/sys") / key.replace(".", "/")
        out[key] = _read_text(path)
    return out


def collect_io_schedulers() -> dict[str, str]:
    schedulers: dict[str, str] = {}
    block_dir = Path("/sys/block")
    if not block_dir.is_dir():
        return schedulers
    for dev in sorted(block_dir.iterdir()):
        if dev.name.startswith(("loop", "ram", "zram")):
            continue
        raw = _read_text(dev / "queue/scheduler")
        if raw:
            match = re.search(r"\[([^\]]+)\]", raw)
            schedulers[dev.name] = match.group(1) if match else raw
    return schedulers


def collect_zram() -> dict[str, str | None]:
    zram0 = Path("/sys/block/zram0")
    return {
        "comp_algorithm": _read_text(zram0 / "comp_algorithm"),
        "disksize": _read_text(zram0 / "disksize"),
    }


def collect_services() -> dict[str, dict[str, str]]:
    result: dict[str, dict[str, str]] = {}
    for svc in SERVICES:
        _, active = _run(["systemctl", "is-active", svc], timeout=5)
        _, enabled = _run(["systemctl", "is-enabled", svc], timeout=5)
        result[svc] = {"active": active, "enabled": enabled}
    return result


def collect_slices(slices: tuple[str, ...] = SLICES, user: bool = False) -> dict[str, dict[str, str]]:
    result: dict[str, dict[str, str]] = {}
    base_cmd = ["systemctl", "--user", "show"] if user else ["systemctl", "show"]
    for slc in slices:
        rc, out = _run(
            [
                *base_cmd,
                slc,
                "-p",
                "CPUWeight",
                "-p",
                "IOWeight",
                "-p",
                "MemoryLow",
            ],
            timeout=5,
        )
        props: dict[str, str] = {}
        if rc == 0:
            for line in out.splitlines():
                if "=" in line:
                    k, v = line.split("=", 1)
                    props[k] = v
        result[slc] = props
    return result


def collect_tuned() -> dict[str, Any]:
    rc, active = _run(["tuned-adm", "active"], timeout=10)
    return {
        "active": active if rc == 0 else None,
        "active_profile_file": _read_text(Path("/etc/tuned/active_profile")),
    }


def run_benchmarks() -> dict[str, Any]:
    results: dict[str, Any] = {}
    if not shutil.which("sysbench"):
        results["sysbench"] = "skipped (not installed)"
        return results

    threads = str(os.cpu_count() or 1)
    rc, out = _run(
        ["sysbench", "cpu", f"--threads={threads}", "--time=5", "run"],
        timeout=30,
    )
    if rc == 0:
        m_eps = re.search(r"events per second:\s+([0-9.]+)", out)
        m_p95 = re.search(r"95th percentile:\s+([0-9.]+)", out)
        results["sysbench_cpu_events_per_sec"] = float(m_eps.group(1)) if m_eps else None
        results["sysbench_cpu_p95_ms"] = float(m_p95.group(1)) if m_p95 else None
    else:
        results["sysbench_cpu_error"] = out

    rc, out = _run(
        ["sysbench", "memory", f"--threads={threads}", "--time=5", "run"],
        timeout=30,
    )
    if rc == 0:
        m_mib = re.search(r"\(([0-9.]+)\s+MiB/sec\)", out)
        results["sysbench_mem_mib_per_sec"] = float(m_mib.group(1)) if m_mib else None
    else:
        results["sysbench_mem_error"] = out

    return results


def flatten(data: dict[str, Any], prefix: str = "") -> dict[str, Any]:
    flat: dict[str, Any] = {}
    for key, val in data.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(val, dict):
            flat.update(flatten(val, path))
        else:
            flat[path] = val
    return flat


def cmd_snapshot(args: argparse.Namespace) -> int:
    payload: dict[str, Any] = {
        "captured_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "hostname": platform.node(),
        "kernel": platform.release(),
        "tuned": collect_tuned(),
        "services": collect_services(),
        "cpufreq": collect_cpufreq(),
        "sysctl": collect_sysctl(),
        "zram": collect_zram(),
        "io_schedulers": collect_io_schedulers(),
        "slices": collect_slices(SLICES),
        "user_slices": collect_slices(USER_SLICES, user=True),
    }
    if args.bench:
        payload["benchmarks"] = run_benchmarks()

    out_path = Path(args.output)
    out_path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Wrote baseline snapshot to {out_path}")
    return 0


def _format_delta(before: Any, after: Any) -> str:
    if isinstance(before, (int, float)) and isinstance(after, (int, float)) and before != 0:
        diff = after - before
        pct = (diff / before) * 100.0
        return f"{diff:+.2f} ({pct:+.1f}%)"
    return "changed"


def cmd_compare(args: argparse.Namespace) -> int:
    before = flatten(json.loads(Path(args.before).read_text(encoding="utf-8")))
    after = flatten(json.loads(Path(args.after).read_text(encoding="utf-8")))
    skip_keys = {"captured_at"}
    keys = sorted((set(before) | set(after)) - skip_keys)

    diffs = [(k, before.get(k), after.get(k)) for k in keys if before.get(k) != after.get(k)]
    if not diffs:
        print("No differences detected.")
        return 0

    print(f"{'METRIC':<45} {'BEFORE':<24} {'AFTER':<24} DELTA")
    print("-" * 110)
    for key, b_val, a_val in diffs:
        print(f"{key:<45} {str(b_val):<24} {str(a_val):<24} {_format_delta(b_val, a_val)}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Read-only workstation tuning baseline and diff tool."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_snap = sub.add_parser("snapshot", help="Capture a read-only tuning snapshot to JSON.")
    p_snap.add_argument("output", help="Destination JSON file path.")
    p_snap.add_argument(
        "--bench",
        action="store_true",
        help="Run optional read-only sysbench CPU/memory checks if installed.",
    )
    p_snap.set_defaults(func=cmd_snapshot)

    p_cmp = sub.add_parser("compare", help="Compare two snapshot JSON files.")
    p_cmp.add_argument("before", help="Before snapshot JSON file.")
    p_cmp.add_argument("after", help="After snapshot JSON file.")
    p_cmp.set_defaults(func=cmd_compare)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
