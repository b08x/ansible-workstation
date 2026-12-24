# Ansible Role: tuning

Comprehensive workstation system tuning combining low-latency realtime audio optimizations with CachyOS performance enhancements, dynamic ZRAM memory management, udev hardware rules, and systemd manager profile drop-ins across Fedora and Enterprise Linux (AlmaLinux, Rocky Linux).

---

## Overview & Architecture

The `tuning` role establishes the performance baseline of the host operating system. It prepares the kernel, memory subsystem, block devices, and systemd managers for high-performance audio workloads, local LLM inference, and multi-tenant developer workflows.

```
+--------------------------------------------------------------------------+
|                        High-Performance Workloads                        |
|        Realtime Audio (DAWs, PipeWire, JACK), Local LLMs, Compilers      |
+--------------------------------------------------------------------------+
                                    |
                                    v
+--------------------------------------------------------------------------+
|                          roles/tuning (Ansible)                          |
|   - Realtime PAM Security Limits (/etc/security/limits.d/41-realtime.conf)|
|   - CachyOS Sysctl Profile (/etc/sysctl.d/70-cachyos-settings.conf)      |
|   - ZRAM Generator (zstd, ram size) & Dynamic Swappiness udev Rule (150) |
|   - Udev Rules: SATA Power, Dynamic I/O Schedulers, Audio PM, Timers     |
|   - Systemd Manager Timeouts (15s/10s) & User NOFILE Limits              |
|   - Tuned Custom Profile (workstation-tuning) & CPU Frequency Bounds      |
|   - Realtime IRQ Prioritization (rtirq) & Realtime Scheduling (rtkit)    |
|   - Audio Group User Membership                                          |
+--------------------------------------------------------------------------+
                                    |
                                    v
+--------------------------------------------------------------------------+
|                      Host Operating System & Kernel                      |
|             Linux Kernel, Block Devices, CPU Power Governors             |
|             Fedora 40+, AlmaLinux 9/10, Rocky Linux 9/10                 |
+--------------------------------------------------------------------------+
```

> [!NOTE]
> **Physical Host vs. Virtual Machine Capabilities**: CPU scaling governors and hardware frequency controls (`tuned` custom profile `[cpu]`/`[sysfs]` and optional `cpupower`) are physical bare-metal host capabilities requiring direct access to CPU performance scaling drivers (`intel_pstate`, `amd_pstate`, or ACPI `cpufreq`). Virtual machine guests do not have direct access to hardware frequency scaling and delegate CPU frequency management entirely to the underlying hypervisor. The role accounts for this distinction dynamically via `ansible_facts['virtualization_role']`.

### Design Patterns Implemented

The role adheres strictly to the **15 Ansible Design Patterns** established for this repository:

1. **Task Dispatcher Pattern**: `tasks/main.yml` acts as the primary dispatcher routing execution to composable subtask modules (`assert.yml`, `packages.yml`, `user_groups.yml`, `limits.yml`, `sysctl.yml`, `zram.yml`, `udev.yml`, `systemd.yml`, `tuned.yml`, `rtirq.yml`, `cpupower.yml`) gated by explicit boolean feature flags (`tuning_<subsystem>_enabled | default(true) | bool`).
2. **Distro-Switching Pattern (Dialect A with `first_found`)**: Dynamic OS variable inclusion utilizing `lookup('ansible.builtin.first_found')` prioritizing major-version-specific files (e.g., `Rocky-9.yml` vs `Rocky-10.yml`) before falling back to distro-wide (`Fedora.yml`, `AlmaLinux.yml`, `Rocky.yml`) or `default.yml`.
3. **Pre-flight Capability Checks & Virtualization Awareness**: [sysctl.yml](tasks/sysctl.yml) inspects `/proc/sys/` knob existence on the active kernel before applying parameters (`tuning_sysctl_optional`). Unsupported hardware-dependent keys (`dev.hpet.max-user-freq`, `kernel.unprivileged_userns_clone`, `kernel.nmi_watchdog`, `kernel.hardlockup_panic`, `kernel.softlockup_panic`) are probed via `/proc/sys`, skipped when the host lacks them, and pruned from the existing `/etc/sysctl.d/70-cachyos-settings.conf` drop-in before a single reload — without `ignore_errors: true` masks, so a misspelled or unsupported key still fails the run. Furthermore, hardware power management is virtualization-aware: `cpupower.service` activation in [cpupower.yml](tasks/cpupower.yml#L65-L71) and service restart handlers in [main.yml](handlers/main.yml#L26-L33) are conditionally gated by `ansible_facts['virtualization_role'] != 'guest'` to prevent failed unit states on virtual machine hypervisor guests.
4. **Tag-as-Select Pattern**: Every task and include is tagged with the primary `tuning` tag and granular subsystem tags (`sysctl`, `zram`, `udev`, `systemd`, `tuned`, `cpupower`, `rtirq`, `limits`, `groups`, `packages`).
5. **Backup-on-Write Pattern**: All templated and written configuration files (`41-realtime.conf`, `70-cachyos-settings.conf`, `zram-generator.conf`, `/etc/tuned/profiles/<name>/tuned.conf`, udev rules, systemd drop-ins) set `backup: true` to protect manual configurations.
6. **Handler Notification Pattern**: Changes to udev rules notify `Reload udev rules` and `Trigger udev rules`; changes to systemd drop-ins notify `Reload systemd`; service configurations notify respective restarts (`Restart tuned`, `Restart cpupower`, `Restart rtirq`, `Restart rtkit`). There is deliberately no `Restart zram` handler: the kernel rejects `comp_algorithm` writes (EBUSY) while the device is initialized, and a restart must first swap off live pages, so ZRAM configuration changes defer to the next boot. At role exit, `ansible.builtin.meta: flush_handlers` flushes pending handlers immediately before downstream roles execute.
7. **Two-Tier Variable Scoping**: Clean separation between Tier 1 host identity variables (`user.name`) and Tier 2 role-namespaced variables (`tuning_*`).
8. **Block-as-Unit Pattern (Shape 1: Context Re-raise)**: `tasks/sysctl.yml` wraps sysctl operations in a block-rescue structure that catches task failures, emits actionable diagnostic guidance regarding kernel parameters and optional key configuration, and cleanly re-raises the failure via `ansible.builtin.fail`.
9. **Fail-Fast Precondition Assertions (`tasks/assert.yml`)**: Pre-flight validation executed at role entry (`tuning_assert_enabled`) asserting RedHat OS family support, effective root privileges (`id -u == 0`), active systemd init manager, container virtualization isolation, and target user identity definition. Also available for standalone invocation via `tasks_from: assert.yml`.
10. **State Convergence & Asynchronous Daemon Polling (`tasks/tuned.yml`, `tasks/packages.yml`)**: Explicit upfront package dependency installation via `tasks/packages.yml` paired with a DBus readiness poll loop on `tuned-adm active` (`retries: 6, delay: 2`) preventing asynchronous startup race conditions on first run, and automatic `tuned-adm profile` re-application whenever the custom `tuned.conf` template changes (`_tuning_tuned_custom_conf.changed`).

---

## Core Components & Optimizations

### 1. CachyOS Sysctl Profile (`tasks/sysctl.yml`)
Deploys `/etc/sysctl.d/70-cachyos-settings.conf` with balanced workstation throughput and responsiveness:
- **Memory & VFS**:
  - `vm.swappiness = 150`: High swappiness working in tandem with ZRAM compressed RAM.
  - `vm.vfs_cache_pressure = 50`: Retains directory and inode caches longer.
  - `vm.dirty_bytes = 268435456` (256 MB) & `vm.dirty_background_bytes = 67108864` (64 MB): Enforces absolute dirty byte writeback limits instead of percentage ratios, preventing multi-second I/O stalls during large file writes.
  - `vm.page-cluster = 0`: Disables swap page read-ahead for zero-latency random swap reads from ZRAM.
  - `vm.dirty_writeback_centisecs = 1500`: Flushes dirty pages every 15 seconds.
- **Kernel, Security, & IPC**:
  - `kernel.nmi_watchdog = 0`: Disables NMI watchdog to save power and eliminate latency jitter.
  - `kernel.unprivileged_userns_clone = 1`: Permits rootless container and Flatpak sandboxes.
  - `kernel.printk = "3 3 3 3"`: Suppresses low-priority kernel messages from spamming the console.
  - `kernel.kptr_restrict = 2`: Hardens kernel pointer exposure.
  - `kernel.sysrq = 1`: Retains emergency Magic SysRq access.
- **Networking & Filesystem**:
  - `net.core.netdev_max_backlog = 4096`: Increases network packet backlog queue.
  - `fs.file-max = 2097152`: Raises maximum open file descriptors.
  - `fs.inotify.max_user_watches = 524288`: Prevents inotify exhaustion in large codebases.

### 2. ZRAM Generator & Dynamic Swappiness (`tasks/zram.yml`)
- Deploys `/etc/systemd/zram-generator.conf` configuring `zram0` with `compression-algorithm = zstd` and `zram-size = ram`.
- Deploys `/etc/udev/rules.d/30-zram.rules`: Automatically triggers upon ZRAM block device initialization to boost `vm.swappiness` to `150` and disable kernel `zswap` to avoid double-compression overhead.

### 3. Hardware Udev Rules (`tasks/udev.yml`)
- **SATA Link Power** (`50-sata.rules`): Sets `power/control = on` and `link_power_management_policy = max_performance` to eliminate disk spin-up pauses.
- **Dynamic I/O Schedulers** (`60-ioschedulers.rules`):
  - Rotational HDDs: `bfq` (fair queuing and low interactive latency)
  - SATA SSDs: `mq-deadline` (deterministic multi-queue latency)
  - NVMe SSDs: `kyber` (adaptive queuing based on read/write latency targets)
- **Audio Power Management** (`20-audio-pm.rules` & `/usr/local/bin/audio-pm-ctl`): Disables `snd-hda-intel` power-saving cracks while connected to AC power and restores power saving on battery.
- **Timer Permissions** (`40-timer-permissions.rules`): Grants the `audio` group read/write access to `/dev/rtc0` and `/dev/hpet` for high-resolution MIDI and audio clocking.

### 4. Realtime Security Limits (`tasks/limits.yml`)
Configures PAM limits in `/etc/security/limits.d/41-realtime.conf` for the `audio` group:
- `rtprio: 98`: Enables SCHED_FIFO / SCHED_RR realtime thread priority.
- `memlock: unlimited`: Permits memory locking to eliminate page-fault buffer underruns (xruns).
- `nice: -20`: Grants maximum process execution priority.

### 5. Systemd Manager Settings (`tasks/systemd.yml`)
- Deploys drop-ins in `/etc/systemd/system.conf.d/00-timeout.conf` and `/etc/systemd/user.conf.d/00-timeout.conf` reducing `DefaultTimeoutStartSec` to `15s` and `DefaultTimeoutStopSec` to `10s` to eliminate hung shutdown waits.
- Configures user file descriptor limits in `/etc/systemd/user.conf.d/10-limits.conf` (`DefaultLimitNOFILE=1024:1048576`).
- **Systemd Slice & Resource Control Tuning** (`tuning_systemd_resource_tuning_enabled: true`):
  - Computes non-Core-0 logical CPUs dynamically from `/sys/devices/system/cpu/online` minus `/sys/devices/system/cpu/cpu0/topology/thread_siblings_list` (overridable via `systemd_user_allowed_cpus`), isolating Core 0 and its SMT siblings for system/IRQ/realtime workloads while allowing `user.slice` and `machine.slice` on the remaining CPUs.
  - Detects whether `[bfq]` is active on the root block device (`/sys/block/*/queue/scheduler`); `IOWeight` is included only on BFQ hosts and omitted on `kyber` hosts.
  - Deploys `/etc/systemd/system/system.slice.d/10-resource-tuning.conf` (`CPUWeight=500`, `MemoryLow=1G`, optional `IOWeight=500`, no `AllowedCPUs`), `/etc/systemd/system/user.slice.d/10-resource-tuning.conf` (`AllowedCPUs`, `CPUWeight=100`, `MemoryLow=4G`, optional `IOWeight=100`), `/etc/systemd/system/machine.slice.d/10-resource-tuning.conf` (`AllowedCPUs`, `CPUWeight=50`, no `MemoryHigh`), `/etc/systemd/system/user-.slice.d/10-resource-tuning.conf` (`MemoryLow=4G`), and `/etc/systemd/system/user@.service.d/10-resource-tuning.conf` (`MemoryLow=4G`).
  - Deploys global user-manager slice drop-ins under `/etc/systemd/user/` (`session.slice.d`, `app.slice.d`, `background.slice.d`).
- **Low-Priority Scope Wrapper (`/usr/local/bin/lowprio`)** (`tuning_lowprio_enabled: true`):
  - Runs heavy background jobs in a throttled user scope (`CPUWeight=20`, `MemoryHigh=50%`, plus `IOWeight=20` on BFQ hosts).
  - On `kyber` NVMe hosts where `IOWeight` is omitted, cap disk-hammering jobs explicitly with `IOWriteBandwidthMax`:

    ```bash
    systemd-run --user --scope -p IOWriteBandwidthMax="/dev/nvme0n1 100M" -- <command>
    ```

### 6. Tuned Profile & CPU Governor ([tuned.yml](tasks/tuned.yml), [cpupower.yml](tasks/cpupower.yml))
- **Tuned Custom Profile (`workstation-tuning`)**: By default (`tuning_tuned_custom_profile_enabled: true`), [tuned.yml](tasks/tuned.yml) deploys `/etc/tuned/profiles/{{ tuning_tuned_custom_profile_name }}/tuned.conf` from [tuned.conf.j2](templates/etc/tuned/profiles/tuned.conf.j2) and activates it via `tuned-adm profile`.
  - **Parent Inheritance**: Inherits all non-CPU tuning (`[vm]`, `[disk]`, `[sysctl]`, `[acpi]`, `[video]`) from `_tuning_effective_tuned_parent_profile` (`tuning_tuned_profile`, defaulting to `recommended_tuned_profile` or `throughput-performance`) via `include=`.
  - **`[cpu]` Override (`replace=1`)**: Replaces the parent `[cpu]` section (preventing `throughput-performance` from forcing `min_perf_pct=100` and `governor=performance`) and applies `tuning_cpupower_governor`, `tuning_tuned_cpu_epb`, `tuning_tuned_cpu_epp`, optional `min_perf_pct` / `max_perf_pct`, and `boost=1`.
  - **`[sysfs]` Frequency Bounds**: When `tuning_cpupower_min_freq` or `tuning_cpupower_max_freq` are set, converts `Hz`/`kHz`/`MHz`/`GHz` values to kHz and enforces `/sys/devices/system/cpu/cpu*/cpufreq/scaling_min_freq` and `scaling_max_freq` so `tuned` and `tuned-adm verify` remain the single source of truth.
- **CPU Power Service (`cpupower.yml`, opt-in fallback)**: Disabled by default (`tuning_cpupower_enabled: false`) so `cpupower.service` does not race with `tuned.service` at boot. When `false`, [cpupower.yml](tasks/cpupower.yml) stops and disables `cpupower.service` (and removes EL unit/config files). When explicitly enabled (`tuning_cpupower_enabled: true`):
  - **Standardized Uppercase Variables**: Deploys configuration to `/etc/default/cpupower` (or `/etc/cpupower-service.conf` on Fedora via `defaults/main.yml`) exporting uppercase variables (`GOVERNOR`, `MIN_FREQ`, `MAX_FREQ`) matching `/usr/libexec/cpupower`.
  - **Fedora RPM Unit Preservation**: Preserves `/usr/lib/systemd/system/cpupower.service` on Fedora (`when: ansible_facts['distribution'] != 'Fedora'`), while templating [cpupower.service.j2](templates/usr/lib/systemd/system/cpupower.service.j2) on Enterprise Linux (AlmaLinux, Rocky Linux).
  - **Virtualization Guest Awareness**: Skips `cpupower.service` enablement/start (`state: started`) and handler notifications on VM guests (`when: ansible_facts['virtualization_role'] != 'guest'`).

> **License credit.** The templated unit [`cpupower.service.j2`](templates/usr/lib/systemd/system/cpupower.service.j2) carries its upstream license header: GPL-2.0-or-later, Copyright (C) 2012-2020 Sébastien Luttringer, Copyright (C) 2024-2025 Francesco Poli <invernomuto@paranoici.org>.

### 7. Realtime IRQ Prioritization (`tasks/rtirq.yml`)
- Deploys `/etc/rtirq.conf` to prioritize sound card hardware IRQs (`snd`, `usb`) ahead of storage and network adapters.
- Enables `rtirq.service` and `rtkit-daemon.service`.

---

## Distribution & Platform Matrix

| Feature / Capability | Fedora (40+) | AlmaLinux (9 & 10) | Rocky Linux (9 & 10) |
|---|---|---|---|
| **Distro Variable Loading** | `vars/Fedora.yml` | `vars/AlmaLinux.yml` | `vars/Rocky-*.yml` & `vars/Rocky.yml` |
| **ZRAM Generator** | `zram-generator` | `zram-generator` (EPEL) | `zram-generator` (EPEL) |
| **CachyOS Sysctl Profile** | Complete | Complete (with knob probe) | Complete (with knob probe) |
| **I/O Schedulers** | `kyber`, `mq-deadline`, `bfq` | `kyber`, `mq-deadline`, `bfq` | `kyber`, `mq-deadline`, `bfq` |
| **Tuned Service** | `tuned` + custom profile (`/etc/tuned/profiles/`) | `tuned` + custom profile (`/etc/tuned/profiles/`) | `tuned` + custom profile (`/etc/tuned/profiles/`) |
| **CPU Power Service** | Opt-in (`tuning_cpupower_enabled: false` by default); native RPM unit & `/etc/cpupower-service.conf` (physical hosts) | Opt-in (`tuning_cpupower_enabled: false` by default); templated unit & `/etc/default/cpupower` (physical hosts) | Opt-in (`tuning_cpupower_enabled: false` by default); templated unit & `/etc/default/cpupower` (physical hosts) |
| **Realtime Limits** | `/etc/security/limits.d/` | `/etc/security/limits.d/` | `/etc/security/limits.d/` |

---

## Role Variables

### Tier 1: Host & Domain Scope Variables

These variables represent machine hardware, system capabilities, or user identity (SSOT) defined in `group_vars/` or `host_vars/`:

| Variable | Default | Description |
|---|---|---|
| `user.name` | `ansible_user_id` | Primary workstation user account name (SSOT) added to the `audio` group. |

### Tier 2: Role Defaults (`defaults/main.yml`)

These variables are namespaced with `tuning_*` and control role-specific behavior:

#### Subsystem Activation Flags
| Variable | Default | Description |
|---|---|---|
| `tuning_assert_enabled` | `true` | Enable pre-flight environment, platform, and privilege assertions. |
| `tuning_allow_containers` | `false` | Permit execution inside container guests (skips host kernel check). |
| `tuning_packages_enabled` | `true` | Enable distribution package dependency installation. |
| `tuning_groups_enabled` | `true` | Enable user group membership tasks. |
| `tuning_limits_enabled` | `true` | Enable realtime security limits configuration. |
| `tuning_udev_enabled` | `true` | Enable udev hardware and power optimization rules. |
| `tuning_sysctl_enabled` | `true` | Enable CachyOS sysctl parameter application. |
| `tuning_zram_enabled` | `true` | Enable ZRAM configuration and udev dynamic swappiness. |
| `tuning_systemd_enabled` | `true` | Enable systemd manager timeout and limit drop-ins. |
| `tuning_tuned_enabled` | `true` | Enable Tuned service and profile enforcement. |
| `tuning_rtirq_enabled` | `true` | Enable rtirq IRQ thread prioritization. |
| `tuning_rtkit_enabled` | `true` | Enable rtkit-daemon service. |
| `tuning_cpupower_enabled` | `false` | Enable standalone `cpupower.service` management (disabled by default because `tuned` manages CPU governor, EPP/EPB, and frequency bounds; when `false`, stops/disables `cpupower.service`). |
| `tuning_irqbalance_enabled`| `false` | Enable/disable irqbalance service. |

#### Sysctl & Memory Configuration
| Variable | Default | Description |
|---|---|---|
| `tuning_sysctl_file` | `/etc/sysctl.d/70-cachyos-settings.conf` | Path to the managed sysctl drop-in file. |
| `tuning_sysctl_optional` | `['dev.hpet.max-user-freq', 'kernel.unprivileged_userns_clone', 'kernel.nmi_watchdog', 'kernel.hardlockup_panic', 'kernel.softlockup_panic']` | Sysctl keys permitted to be absent on the target host (skipped and pruned from the drop-in when `/proc/sys` lacks them). |
| `tuning_sysctl` | *(see defaults/main.yml)* | Dictionary of sysctl parameter key-value pairs. |
| `tuning_zram_device` | `"zram0"` | Name of the ZRAM device. |
| `tuning_zram_compression_algorithm` | `"zstd"` | Compression algorithm for ZRAM. |
| `tuning_zram_size` | `"ram"` | ZRAM capacity calculation formula. |
| `tuning_zram_swappiness` | `150` | Swappiness value injected upon ZRAM initialization. |

#### Hardware, Power & Systemd Configuration
| Variable | Default | Description |
|---|---|---|
| `tuning_udev_sata_enabled` | `true` | Enable SATA link power management rule. |
| `tuning_udev_sata_policy` | `"max_performance"` | SATA link power policy. |
| `tuning_udev_iosched_enabled` | `true` | Enable dynamic I/O schedulers based on drive type. |
| `tuning_udev_audio_pm_enabled` | `true` | Enable audio AC power management rule. |
| `tuning_systemd_timeout_start_sec` | `"15s"` | Systemd unit start timeout limit. |
| `tuning_systemd_timeout_stop_sec` | `"10s"` | Systemd unit stop timeout limit. |
| `tuning_systemd_user_limit_nofile` | `"1024:1048576"` | Systemd user NOFILE file descriptor limits. |
| `tuning_systemd_resource_tuning_enabled` | `true` | Enable systemd slice and user-manager resource control drop-ins. |
| `systemd_user_allowed_cpus` | `""` (computed non-Core-0) | Override for `user.slice` and `machine.slice` `AllowedCPUs` (defaults to online CPUs minus Core 0 and its SMT siblings). |
| `systemd_user_memory_low` | `"4G"` | `MemoryLow` protection for `user.slice`, `user-.slice`, and `user@.service`. |
| `tuning_lowprio_enabled` | `true` | Deploy `/usr/local/bin/lowprio` `systemd-run --user --scope` wrapper script. |
| `tuning_lowprio_path` | `/usr/local/bin/lowprio` | Target path for the `lowprio` wrapper script. |
| `tuning_tuned_profile` | `{{ recommended_tuned_profile | default('throughput-performance') }}` | Parent tuned profile when `tuning_tuned_custom_profile_enabled` is `true`, or active profile otherwise. |
| `tuning_tuned_custom_profile_enabled` | `true` | Deploy and activate a custom tuned profile inheriting `tuning_tuned_profile` with CPU governor and frequency overrides. |
| `tuning_tuned_custom_profile_name` | `"workstation-tuning"` | Custom tuned profile directory name under `/etc/tuned/profiles/`. |
| `tuning_tuned_additional_profiles` | `[{'name': 'workstation-throughput', 'parent': 'throughput-performance'}]` | Additional custom tuned profiles (`name`/`parent` dicts) deployed alongside the active custom profile. |
| `tuning_tuned_cpu_epp` | `{{ 'performance' if tuning_cpupower_governor == 'performance' else 'balance_performance' }}` | Energy Performance Preference (EPP) for the custom profile `[cpu]` section. |
| `tuning_tuned_cpu_epb` | `{{ 'performance' if tuning_cpupower_governor == 'performance' else 'balance-performance' }}` | Energy Performance Bias (EPB) for the custom profile `[cpu]` section. |
| `tuning_tuned_cpu_min_perf_pct` | `""` | Optional `intel_pstate` `min_perf_pct` percentage (`0`–`100`) for `[cpu]`. |
| `tuning_tuned_cpu_max_perf_pct` | `""` | Optional `intel_pstate` `max_perf_pct` percentage (`0`–`100`) for `[cpu]`. |
| `tuning_cpupower_config_file` | `/etc/cpupower-service.conf` (Fedora) / `/etc/default/cpupower` (EL) | Path to cpupower configuration file derived in `defaults/main.yml` from `ansible_facts['distribution']` (used when `tuning_cpupower_enabled: true`). |
| `tuning_cpupower_governor` | `"powersave"` | Active CPU scaling governor (`powersave`, `performance`, `ondemand`, `conservative`, `userspace`, `schedutil`), consumed by the custom `tuned` profile (and `cpupower` if enabled). |
| `tuning_cpupower_min_freq` | `""` | Optional minimum CPU frequency boundary limit (e.g., `"800MHz"`, `"1.2GHz"`), applied via `tuned` `[sysfs]` in kHz (and `cpupower` if enabled). |
| `tuning_cpupower_max_freq` | `""` | Optional maximum CPU frequency boundary limit (e.g., `"3.8GHz"`), applied via `tuned` `[sysfs]` in kHz (and `cpupower` if enabled). |

---

## Tags

Use tags with `--tags` or `--skip-tags` for targeted execution:

| Tag | Scope | Description |
|---|---|---|
| `tuning` | Role | Applies to all tasks within the `tuning` role. |
| `system` | Playbook | System configuration group tag shared across system provisioning roles. |
| `groups` | Feature | Manages workstation user membership in the `audio` group. |
| `limits` | Feature | Configures PAM realtime limits in `/etc/security/limits.d/`. |
| `sysctl` | Feature | Deploys CachyOS sysctl profile and tests kernel knobs. |
| `zram` | Feature | Configures `zram-generator` and dynamic swappiness udev rules. |
| `udev` | Feature | Configures SATA, I/O scheduler, audio PM, and timer udev rules. |
| `systemd` | Feature | Deploys systemd manager timeout and limit drop-ins. |
| `tuned` | Feature | Manages tuned service and active profile. |
| `cpupower` | Feature | Deploys cpupower service and CPU governor configurations. |
| `rtirq` | Feature | Manages rtirq and rtkit realtime audio thread daemons. |
| `always` | System | Preamble debug statements and OS variable inclusion. |

---

## Playbook Integration & Usage

### 1. Inclusion in Orchestration Playbooks

Included in [`playbooks/system.yml`](../../playbooks/system.yml) (imported by [`playbooks/workstation.yml`](../../playbooks/workstation.yml) as the "System Configuration" play) as the first system role:

```yaml
- name: System Configuration
  hosts: "{{ target_hosts | default('workstations') }}"
  become: true
  gather_facts: false
  roles:
    - role: tuning
      tags: ["tuning", "system"]
    - role: gpu
      tags: ["gpu", "system"]
    - role: networking
      tags: ["networking", "system"]
    - role: containerd
      tags: ["containerd", "virt"]
    - role: libvirt
      tags: ["libvirt", "virt"]
```

### 2. Execution Commands

Run full system tuning:

```bash
ansible-playbook playbooks/workstation.yml --tags "tuning"
```

---

## Verification & Health Checks

After role convergence, verify system tuning status:

### 1. Sysctl & Memory Verification

```bash
# Check active swappiness and dirty bytes
sysctl vm.swappiness vm.dirty_bytes vm.dirty_background_bytes

# Verify ZRAM device status and compression
zramctl

# Check active swap devices
swapon --show
```

### 2. Udev & Hardware Rules Verification

```bash
# Check active I/O schedulers across block devices
cat /sys/block/*/queue/scheduler

# Check SATA link power management policy
cat /sys/class/scsi_host/host*/link_power_management_policy

# Check RTC timer permissions
ls -l /dev/rtc0 /dev/hpet
```

### 3. Realtime Limits & User Group Verification

```bash
# Verify user limits as target user
su - {{ user.name }} -c "ulimit -r -l -e"
# Expected: rtprio 98, memlock unlimited, nice -20

# Verify group membership
groups {{ user.name }} | grep audio
```

### 4. CPU Governor & Tuned Verification

```bash
# Check active Tuned profile (reports workstation-tuning by default)
tuned-adm active

# Verify live kernel/sysfs state matches the active Tuned profile
sudo tuned-adm verify

# Inspect active CPU governor and frequency policy across cores (physical hosts)
cpupower frequency-info
```

> [!NOTE]
> **Virtual Machine Guests (`ansible_facts['virtualization_role'] == 'guest'`)**:
> Virtual machines delegate hardware CPU power and frequency scaling to the underlying hypervisor. Running `cpupower frequency-info` on a VM guest is expected to report:
> ```text
> analyzing CPU 0:
>   no or unknown cpufreq driver is active on this CPU
>   boost state support:
>     Supported: no
>     Active: no
> ```
> This is normal and expected behavior. The role automatically skips `cpupower.service` enablement and restart handlers on VM guests, ensuring idempotent runs without failed service states.

---

## Testing & Linting

Verify role syntax and standards using `ansible-lint`:

```bash
ansible-lint roles/tuning
```

Execute role unit testing via the provided test play:

```bash
ansible-playbook roles/tuning/tests/test.yml -i roles/tuning/tests/inventory --check
```

---

## License

MIT

## Author Information

Syncopated Workstation Team
