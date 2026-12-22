> [!NOTE]
> **Superseded**: `local.yml` was removed in `eec193f`, and `repositories` and `desktop` were consolidated in `7cef064` and `2976531`. This audit is preserved for historical reference only.

# `local.yml` Redundancy, Overlap, and Scope Audit

- **Repository**: `/home/b08x/WorkspaceV3/Syncopated/ansibles/workstation`
- **Scope**: Autonomous local workstation pull/convergence via `local.yml` (10 runtime plays in `local.json`: Play 1 system provisioning, Plays 2–7 imported from `playbooks/desktop.yml`, Play 8 post-flight assessment, Play 9 imported from `playbooks/firstboot.yml`, Play 10 backup cleanup). Out of scope per repo boundaries: image building (`osbuild`), RPM packaging (`rpmbuild`/`rpmcraft`), and LLMOps services (`llmops`).
- **Verification**: All findings from the per-role JSON audit and a direct review of `local.yml`, `local.json`, `playbooks/desktop.yml`, `playbooks/firstboot.yml`, `playbooks/flatpak.yml`, `playbooks/tasks/repositories/*`, `playbooks/tasks/desktop/*`, and `playbooks/tasks/firstboot/assert.yml` were verified read-only against source lines.
- **Role with no findings**: `roles/networking` (verified clean: `debug`, `assert.yml`, and `packages.yml`).

---

## Executive Summary

| Priority | Count | Focus |
|---|---|---|
| **P1 — High** | 6 | Broken/fragile runtime behavior in `local.yml` (unprovisioned Flatpak calls, unpinned source compilation into `/usr`, `--tags repos` running full upgrade, Play 3 printing "Complete" before Plays 4–5, duplicate/unused GPU PCI probes, GPU RPM Fusion duplication bypassing EL GPG check) |
| **P2 — Medium** | 11 | Active duplicate package installs, redundant file/sysctl/group/stat tasks, and repeated pre-flight file/validation reads in `local.yml` runs |
| **P3 — Low** | 10 | Dormant or gated consolidation items (`*_manage_display_manager: false` paths, `argument_specs.yml` assertion mirrors, disabled feature flags, `/etc/skel` seeding, tag hygiene) |
| **Dropped** | 1 | `roles/gnome/tasks/assert.yml:4-70` (intentional per-role fail-fast convention per `AGENTS.md`) |

**Line-number corrections vs. input JSON:**
- `roles/tuning/defaults/main.yml`: `tuning_zram_packages` is at lines `117-118` (JSON cited `107-108`), and `vm.swappiness: 150` is at line `58` (JSON cited `50`).
- `roles/gnome/defaults/main.yml`: `gnome_extensions_enable` is at line `44` (JSON cited `45`).
- `roles/gnome/tasks/extensions_enable.yml`: `_gnome_system_extension_ids` is referenced on lines `44, 53, 57, 58` (JSON cited `43, 54-56`).
- `roles/sway/handlers/main.yml`: the non-interactive `debug` warning is at lines `32-45` (JSON cited `34-47`).
- `local.yml`: the 15-tag block is copy-pasted **9 times** in Play 1 `pre_tasks` (`35-51` through `248-264`).

---

## P1 — High Priority (Correctness, Scope, and Execution-Order Issues)

### P1.1 — Flatpak Ownership Fragmentation & Unprovisioned Calls (`gnome`, `cosmic`, `sway`)
- **Kind**: `overlap` + `out_of_scope` (runtime failure risk)
- **Locations**:
  - `roles/gnome/tasks/packages.yml:22-30` (`gnome_flatpaks` in `roles/gnome/defaults/main.yml:20-22`, `method: system`, `remote: flathub`)
  - `roles/cosmic/tasks/packages.yml:4-12` (`cosmic` Flatpak remote, `method: user`, `become: false`)
  - `roles/sway/tasks/packages.yml:54-78` (plus `flatpak` RPM in `roles/sway/defaults/main.yml:51` and `_sway_flatpaks` at lines `62-63`)
  - `playbooks/flatpak.yml:12-35` (dedicated system Flatpak playbook, **not imported** by `local.yml`)
- **Evidence**:
  - `local.yml` omits `playbooks/flatpak.yml`, yet `roles/gnome` and `roles/cosmic` invoke `community.general.flatpak` / `community.general.flatpak_remote` without installing `flatpak` or configuring `flathub`.
  - In `playbooks/desktop.yml`, `roles/gnome` (Play 3) and `roles/cosmic` (Play 4) run **before** `roles/sway` (Play 5), so even on multi-desktop hosts `sway`'s `flatpak` install and `flathub` remote arrive too late for `gnome`.
  - `roles/cosmic/tasks/packages.yml:4-12` sets `method: user` with `become: false` inside a root-privileged play (`local.yml:22`, `playbooks/desktop.yml:4`), configuring **root's** user Flatpak remote rather than `workstation_user`'s or system-wide; nothing in the repo installs apps from that remote.
- **Recommendation**: Consolidate `flatpak` RPM installation, `flathub` remote setup, and system Flatpak app installation into one owner (`playbooks/flatpak.yml` or a single pre-desktop Flatpak step), and remove the root-user `cosmic` remote task from `roles/cosmic/tasks/packages.yml:4-12`.

### P1.2 — Unpinned Upstream Source Build of Yaru Theme into `/usr` (`theme`)
- **Kind**: `out_of_scope`
- **Location**: `roles/theme/tasks/yaru_source.yml:10-63` (with `theme_packages_yaru_el` in `roles/theme/defaults/main.yml:52-57`)
- **Evidence**: On AlmaLinux/Rocky, live convergence installs build toolchains (`gtk3-devel`, `sassc`, `meson`, `ninja-build`), clones unpinned `https://github.com/ubuntu/yaru.git` (`version: "master"`, lines `27-33`), runs `meson setup build` (lines `35-41`) and `ninja -C build install` directly into `/usr/share/themes/Yaru` (lines `43-47`), and mixes `become: false` (lines `25, 33, 41`) into a root play. This bypasses RPM/DNF tracking (including `playbooks/tasks/desktop/reconcile_removals.yml`) and violates the repo boundary placing RPM builds in `rpmbuild`/`rpmcraft` and image builds in `osbuild`.
- **Recommendation**: Package EL Yaru as an RPM in `rpmbuild`/`rpmcraft` (or bake at image build time in `osbuild`), install via DNF in `roles/theme`, and remove `yaru_source.yml`.

### P1.3 — `--tags repos` Triggers Full `dnf upgrade *` (`local.yml`)
- **Kind**: `overlap` (tag hazard)
- **Location**: `local.yml:414-420` (`Execute system package upgrade`)
- **Evidence**: `ansible.builtin.dnf` with `name: "*"`, `state: latest`, `update_cache: true`, `nobest: true` is tagged `["upgrade", "repos", "system"]`. Any operator running `local.yml --tags repos` to configure repositories unexpectedly executes a full system package upgrade.
- **Recommendation**: Drop `"repos"` from `local.yml:420` so the task uses `["upgrade", "system"]`.

### P1.4 — Play 3 (`Post-flight Assessment`) Runs Before Plays 4 and 5 (`local.yml`)
- **Kind**: `overlap` / ordering defect
- **Locations**: `local.yml:465-529` (`local.json` Play 8) vs. `local.yml:533-536` (`playbooks/firstboot.yml`, `local.json` Play 9) and `local.yml:541-551` (`cleanup_backups.yml`, `local.json` Play 10)
- **Evidence**: `Display completion summary` (`"Syncopated Workstation System Provisioning Complete (ansible-pull)"`) and pending-reboot checks execute before firstboot suite deployment and backup cleanup run. Play 3 also carries a drifted 14-tag list (`local.yml:475-490`) omitting `"assert"`, `"upgrade"`, `"dnf"`, `"mirrors"`, `"repositories"`, `"negativo17"`, `"virt"`, `"firstboot"`, `"cleanup"`, and `"sudoers"`.
- **Recommendation**: Move `Post-flight Assessment` after `playbooks/firstboot.yml` (and before or after backup cleanup as desired) and expand/share its tags with the rest of `local.yml`.

### P1.5 — Duplicate / Unused Hardware PCI Probes Force a Third Scan (`local.yml`, `gpu`)
- **Kind**: `overlap` + `redundant`
- **Locations**:
  - `local.yml:271-275` (`_preflight_default_target`), `local.yml:277-334` (`_preflight_cuda_stat`, `_preflight_vulkan_stat`), `local.yml:376-377` (`has_cuda_device`, `has_vulkan_device`)
  - `roles/gpu/tasks/assert_nvidia.yml:16-42` (fallback PCI sysfs scan when `detected_gpu_vendor is not defined`)
  - `playbooks/tasks/hardware_probes.yml:6-93` (existing reusable probe file not imported by `local.yml`)
- **Evidence**:
  - Verified via repo-wide grep: `has_cuda_device` and `has_vulkan_device` are **never referenced** outside `local.yml:376-377, 387`.
  - `local.yml:277-334` duplicates `playbooks/tasks/hardware_probes.yml:33-93` verbatim but omits the vendor probe (`hardware_probes.yml:6-27`), so `detected_gpu_vendor` stays undefined and `roles/gpu/tasks/assert_nvidia.yml:16-42` scans `/sys/bus/pci/devices/*` a third time whenever `gpu_install_nvidia: true`.
  - `_preflight_default_target` (`local.yml:271-275`) is only printed at `local.yml:385` (`"Default Target: ... -> Desktop: {{ auto_enable_desktop }}"`), even though `auto_enable_desktop` (`local.yml:365-374`) never reads it; `systemctl get-default` is then run again by `playbooks/tasks/desktop/dm_activate.yml:46-52`.
- **Recommendation**: Reuse `playbooks/tasks/hardware_probes.yml` in `local.yml` (exporting `detected_gpu_vendor` as `playbooks/tasks/hardware.yml:17` does), and remove or wire up `has_cuda_device`, `has_vulkan_device`, and `_preflight_default_target`.

### P1.6 — Duplicate RPM Fusion Installation Bypasses EL GPG Verification (`gpu`)
- **Kind**: `overlap`
- **Locations**: `roles/gpu/tasks/nvidia_repos.yml:4-35` (`gpu_nvidia_ensure_rpmfusion: true` at `roles/gpu/defaults/main.yml:100`) vs. `playbooks/tasks/repositories/Fedora.yml:20-36` and `playbooks/tasks/repositories/EL.yml:68-89` (included via `local.yml:397-407`)
- **Evidence**: Before `gpu` runs (`local.yml:432-435`), `local.yml` already installs RPM Fusion Free/Non-Free (setting repo priorities on Fedora and importing GPG keys with `localpkg_gpgcheck=1` on EL). `roles/gpu/tasks/nvidia_repos.yml:4-35` repeats the install on both Fedora and EL with `disable_gpg_check: true`. No other role under `roles/` manages RPM Fusion. `roles/gpu/vars/main.yml:6-8` already establishes the one-owner rule for Negativo 17 repos, and `roles/gpu/README.md:290` directs standalone `playbooks/nvidia.yml` users to run `playbooks/repositories.yml` first.
- **Recommendation**: Remove RPM Fusion tasks from `roles/gpu/tasks/nvidia_repos.yml:4-35` (or default `gpu_nvidia_ensure_rpmfusion: false`) so `playbooks/tasks/repositories/{Fedora,EL}.yml` is the sole owner.

---

## P2 — Medium Priority (Active Redundancies & Repeated Work)

### P2.1 — `dnf-plugins-core` Installed Up to 3× & Repeated Cache Refreshes (`local.yml`, `containerd`, `sway`)
- **Kind**: `overlap`
- **Locations**:
  - `dnf-plugins-core`: `playbooks/tasks/repositories/dnf.yml:11-14`, `playbooks/tasks/repositories/Fedora.yml:6-14` (or `EL.yml:16-24`), and `roles/containerd/tasks/docker.yml:2-5` (uses `rpm_key` and `yum_repository`, not `dnf config-manager`).
  - `dnf makecache` / `update_cache: true`: `playbooks/tasks/repositories/dnf.yml:58-64`, `Fedora.yml:75-83` / `EL.yml:135-143`, `negativo17.yml:78-87`, unconditional `local.yml:418`, and `roles/sway/tasks/packages.yml:51` (adds no DNF repo). (`roles/containerd/tasks/docker_packages.yml:15` and `roles/gpu/tasks/intel_oneapi.yml:25` follow newly added repos, so they are defensible for standalone runs.)
- **Recommendation**: Keep `dnf-plugins-core` installation solely in `playbooks/tasks/repositories/dnf.yml:11-14`, remove `roles/containerd/tasks/docker.yml:2-5`, remove `update_cache: true` from `roles/sway/tasks/packages.yml:51`, and consider deferring `dnf makecache` to a single refresh before `local.yml:414` (or letting `local.yml:418` cover it).

### P2.2 — Duplicate `audit` Package Install Bypasses `cis_packages_enabled` (`cis`)
- **Kind**: `redundant`
- **Location**: `roles/cis/tasks/auditd.yml:4-8` vs. `roles/cis/defaults/main.yml:11` and `roles/cis/tasks/packages.yml:7-10`
- **Evidence**: `audit` is installed by `packages.yml` (included at `roles/cis/tasks/main.yml:14-17`) and immediately reinstalled via `ansible.builtin.package` in `auditd.yml:4-8` even when `cis_packages_enabled: false`. By contrast, `roles/cis/tasks/sshd.yml` has no package task and relies on `packages.yml` for `openssh-server`.
- **Recommendation**: Remove `roles/cis/tasks/auditd.yml:4-8`, or guard it with `when: not (cis_packages_enabled | default(true) | bool)` if standalone `--tags auditd` runs require it.

### P2.3 — Duplicate `zram-generator` Package Install (`tuning`)
- **Kind**: `redundant`
- **Location**: `roles/tuning/tasks/zram.yml:4-9` (`tuning_zram_packages` at `roles/tuning/defaults/main.yml:117-118`) vs. `tuning_packages` (`roles/tuning/defaults/main.yml:11`, installed at `roles/tuning/tasks/packages.yml:14-18`)
- **Recommendation**: Remove `'zram-generator'` from `tuning_packages` (keeping it gated on `tuning_zram_enabled` in `zram.yml`), or remove `tuning_zram_packages` and `roles/tuning/tasks/zram.yml:4-9`.

### P2.4 — Duplicate `/etc/udev/rules.d` Directory Task (`tuning`)
- **Kind**: `redundant`
- **Location**: `roles/tuning/tasks/zram.yml:33-40` vs. `roles/tuning/tasks/udev.yml:4-11`
- **Evidence**: Identical `ansible.builtin.file` tasks (`state: directory`, `root:root`, `0755`). Note both files are independently gated (`tuning_zram_enabled` vs. `tuning_udev_enabled`).
- **Recommendation**: Remove the duplicate from `zram.yml:33-40` if `udev.yml` always runs, or create `/etc/udev/rules.d` once before both includes (or only in `zram.yml` when `not (tuning_udev_enabled | default(true) | bool)`).

### P2.5 — `vm.swappiness: 150` Applied in Three Places (`tuning`)
- **Kind**: `redundant`
- **Location**: `roles/tuning/tasks/sysctl.yml:70-82` (`tuning_sysctl` at `roles/tuning/defaults/main.yml:58`) vs. `roles/tuning/templates/etc/udev/rules.d/30-zram.rules.j2:4` and `roles/tuning/templates/etc/tuned/profiles/tuned.conf.j2:34-36`
- **Evidence**: `tuning_sysctl` writes `vm.swappiness = 150` unconditionally to `/etc/sysctl.d/70-cachyos-settings.conf`, while `30-zram.rules.j2` sets it on `zram0` activation and `tuned.conf.j2` overrides it at `tuned` startup under `tuning_zram_enabled`.
- **Recommendation**: Remove `vm.swappiness` from `tuning_sysctl` (`roles/tuning/defaults/main.yml:58`) so `150` is only applied when `tuning_zram_enabled` is true.

### P2.6 — Duplicate NVIDIA Utilities Install Makes `gpu_nvidia_utils: false` a No-Op (`gpu`)
- **Kind**: `redundant`
- **Location**: `roles/gpu/tasks/nvidia_packages.yml:40-45` (`gpu_nvidia_utils_packages` at `roles/gpu/defaults/main.yml:95-97`) vs. `gpu_nvidia_negativo17_packages` (`roles/gpu/defaults/main.yml:118, 120`, installed at `nvidia_packages.yml:4-12`)
- **Evidence**: Both install `nvidia-settings` and `nvtop` (already documented in `roles/gpu/README.md:141-145`).
- **Recommendation**: Remove `Install NVIDIA utilities` and the `gpu_nvidia_utils*` toggles, or move `nvidia-settings`/`nvtop` out of `gpu_nvidia_negativo17_packages`.

### P2.7 — Duplicate `libvirt` Group Membership Assignment (`libvirt`)
- **Kind**: `redundant`
- **Location**: `roles/libvirt/tasks/config.yml:46-54` vs. `roles/libvirt/tasks/config.yml:37-44`
- **Evidence**: `libvirt_users` defaults to `['{{ user.name }}']` (`roles/libvirt/defaults/main.yml:25-26`) and is added to `libvirt` at lines `37-44`; lines `46-54` immediately loop `['libvirt', 'qemu']` for `{{ user.name }}`, assigning `libvirt` twice.
- **Recommendation**: Remove `- libvirt` from line `52` of `roles/libvirt/tasks/config.yml` so lines `46-54` only manage `qemu`.

### P2.8 — Duplicate Yaru Presence Gate Breaks `theme_force_install: true` on EL (`theme`)
- **Kind**: `redundant` (defect)
- **Location**: `roles/theme/tasks/yaru_source.yml:4-11` vs. `roles/theme/tasks/yaru.yml:4-9, 34-40`
- **Evidence**: `yaru.yml` stats `/usr/share/themes/Yaru` and gates `yaru_source.yml` on `(not _theme_yaru_stat.stat.exists | default(false)) or (theme_force_install | default(false) | bool)`. Inside `yaru_source.yml`, a second `stat` on `/usr/share/themes/Yaru/index.theme` gates the build block on `not _theme_yaru_installed.stat.exists` without checking `theme_force_install`, silently defeating forced rebuilds.
- **Recommendation**: Remove the second `stat` and `when` gate in `yaru_source.yml:4-11` (or move the `index.theme` check into `yaru.yml:4-9`). Superseded if P1.2 removes `yaru_source.yml` altogether.

### P2.9 — Duplicate Desktop Package Ownership: `kvantum`, `gnome-tweaks`, `gdm`, `cosmic-greeter` (`theme`, `sway`, `gnome`, `cosmic`)
- **Kind**: `overlap`
- **Locations**:
  - `kvantum`: `roles/theme/defaults/main.yml:41` (`roles/theme/tasks/toolkits.yml:16-21`, Fedora) vs. `roles/sway/defaults/main.yml:43` (`roles/sway/tasks/packages.yml:45-51`).
  - `gnome-tweaks` and `gtk3-devel`: `roles/theme/defaults/main.yml:53-54` (`theme_packages_yaru_el`) vs. `roles/gnome/defaults/main.yml:10` (`gnome_packages`) and `roles/theme/defaults/main.yml:33` (`theme_packages_gtk`).
  - `gdm`: `roles/gnome/defaults/main.yml:9` (`roles/gnome/tasks/packages.yml:12-20`) vs. `playbooks/tasks/desktop/dm_configure.yml:4-13` (installed even when `gnome_manage_display_manager: false`).
  - `cosmic-greeter`: `roles/cosmic/defaults/main.yml:24` (`roles/cosmic/tasks/packages.yml:23-28`) vs. `playbooks/tasks/desktop/dm_configure.yml:4-13` (installed even when `cosmic_manage_display_manager: false` or GDM is selected for GNOME+COSMIC).
- **Recommendation**: Assign one owner per package: keep `kvantum` in `roles/theme` on Fedora (add to `roles/sway/vars/AlmaLinux.yml` only if EL needs it); remove `gnome-tweaks` and duplicate `gtk3-devel` from `theme_packages_yaru_el`; split `gdm` and `cosmic-greeter` out of default desktop package lists and gate them on `*_manage_display_manager` (matching `roles/sway/tasks/packages.yml:22-26`).

### P2.10 — Duplicate `~/.config/kanshi` Directory Creation (`sway`)
- **Kind**: `redundant`
- **Location**: `roles/sway/tasks/config_eww.yml:33-37` vs. `roles/sway/tasks/systemd.yml:13-20`
- **Evidence**: Both create `{{ user.home | default('/home/' ~ user.name) }}/.config/kanshi` (`mode: "0755"`, owner/group `{{ user.name }}`) whenever `sway_bar_engine == 'eww'`.
- **Recommendation**: Remove lines `33-37` from `roles/sway/tasks/config_eww.yml` and keep `roles/sway/tasks/systemd.yml:13-20` as the single owner.

### P2.11 — Repeated `group_vars`, `/etc/syncopated-user.conf`, and Desktop Selection Checks (`local.yml`, `playbooks/desktop.yml`, `playbooks/firstboot.yml`, `theme`)
- **Kind**: `overlap`
- **Locations**:
  - `inventory/group_vars/all.yml` `stat` + `include_vars`: `local.yml:53-100`, `playbooks/desktop.yml:15-26`, `playbooks/firstboot.yml:86-100`.
  - `/etc/syncopated-user.conf` `stat` + `slurp`: `local.yml:105-160`, `playbooks/firstboot.yml:102-138`, `playbooks/tasks/firstboot/assert.yml:98-111` (when `firstboot_enabled: true`). Note `local.yml:201-205` only sets `user.name`, while `firstboot.yml:122-129` also sets `user.home`.
  - `desktop_environments` / `desktop_environment` assertions: `local.yml:336-359`, `playbooks/tasks/desktop/resolve_selection.yml:2-25`, and `roles/theme/tasks/assert.yml:53-76`.
- **Recommendation**: Keep standalone fallbacks only behind `is not defined` host-fact checks (e.g., skip `/etc/syncopated-user.conf` re-read in `firstboot.yml` and `firstboot/assert.yml` when `workstation_user` is already resolved, or extract a shared user-resolution task file), and remove the duplicated Tier 1 desktop selection assertions from `roles/theme/tasks/assert.yml:53-76` (and optionally `local.yml:336-359` if `resolve_selection.yml` owns validation).

---

## P3 — Low Priority (Dormant Paths, Consolidation, and Tag Hygiene)

| ID | Role / File | Kind | Location | Summary & Recommendation |
|---|---|---|---|---|
| P3.1 | `cis`, `cosmic`, `theme` | `redundant` | `roles/cis/tasks/assert.yml:62-88`, `roles/cosmic/tasks/assert.yml:73-81`, `roles/theme/tasks/assert.yml:56, 78-85` | Choice/type assertions mirror `meta/argument_specs.yml` (`cis`: lines `9-62, 107-118`; `cosmic`: lines `16-22` + `resolve_selection.yml:27-35`; `theme`: lines `12-33`). Only needed for direct `tasks_from: assert.yml` calls that bypass the `main` entrypoint; remove if relying on `argument_specs.yml`. |
| P3.2 | `gnome`, `cosmic`, `sway` | `overlap` | `roles/gnome/tasks/gdm.yml:4-48`, `roles/cosmic/tasks/greeter_{cosmic,gdm}.yml:4-74`, `roles/sway/tasks/greetd.yml:4-97` | Display manager, competing-DM teardown, and `graphical.target` setup overlap each other and `playbooks/tasks/desktop/login_manager.yml`. All three are bypassed under `local.yml` via `*_manage_display_manager: false` (`playbooks/desktop.yml:50, 62, 74`). Keep strictly for standalone role runs or deprecate in favor of `login_manager.yml`; also note `roles/sway/tasks/main.yml:48` already gates `greetd.yml`, so lines `83-97` only need guarding for direct `tasks_from: greetd.yml`. |
| P3.3 | `cosmic` | `redundant` | `roles/cosmic/tasks/greeter_cosmic.yml:4-30` & `greeter_gdm.yml:4-30` | Four verbatim duplicate tasks (`systemctl get-default`, `set-default`, stat `cosmic-greeter.service`, stat `gdm.service`). Consolidate into a shared greeter file if retaining standalone DM support. |
| P3.4 | `tuning` | `redundant` | `roles/tuning/tasks/cpupower.yml:35-42` vs. `roles/tuning/tasks/assert.yml:81-89` | Repeats `tuning_cpupower_governor` assertion inside `tuning_cpupower_enabled` block (default `false`). Remove from `cpupower.yml`. |
| P3.5 | `libvirt` | `overlap` | `roles/libvirt/tasks/assert.yml:78-83` vs. `local.yml:267-271` | Re-stats `/dev/kvm` only when `libvirt_require_kvm: true` (default `false`). Retain for standalone playbooks; optionally guard with `_preflight_kvm_stat is not defined`. |
| P3.6 | `gnome` | `redundant` | `roles/gnome/tasks/extensions.yml:11-16` | Unconditionally computes `_gnome_system_extension_ids`, used only in `extensions_enable.yml:44, 53, 57, 58` (gated on `gnome_extensions_enable`, default `false`). Move into `extensions_enable.yml` or add `when: gnome_extensions_enable | default(false) | bool`. |
| P3.7 | `gnome` | `redundant` | `roles/gnome/tasks/main.yml:27-29` | Unconditional `meta: flush_handlers`; only `gdm.yml:23` notifies a handler (`Restart GDM`), and `playbooks/desktop.yml:50` disables `gdm.yml`. Guard with `gnome_manage_display_manager` or move to end of `gdm.yml`. |
| P3.8 | `gnome` | `out_of_scope` | `roles/gnome/tasks/extensions_enable.yml:11-72` | Dormant (`gnome_extensions_enable: false`), but when enabled it runs user `gsettings`/`dconf` without checking for an active user D-Bus session bus and prints manual `extensions.gnome.org` install instructions. Move user-session setup out of the pull role. |
| P3.9 | `gnome` | `out_of_scope` | `roles/gnome/handlers/main.yml:30-50` & `roles/gnome/defaults/main.yml:11` | Interactive `zenity --info` popup against `DISPLAY=:0` (never notified under `local.yml`) plus `zenity` RPM installed solely for it. Replace with a `debug` warning (matching `roles/sway/handlers/main.yml:32-45`) and drop `zenity` from `gnome_packages`. |
| P3.10 | `cosmic` | `out_of_scope` | `roles/cosmic/tasks/environment.yml:52-86` | Seeds `/etc/skel/.config/cosmic`, which only affects future `useradd -m` accounts and does not converge the existing workstation user. Leave `/etc/skel` defaults in `osbuild` (or converge under `user.home` if active-user seeding is intended). |

### `local.yml` Tag & Boilerplate Hygiene (Low Priority)
- **9× copy-pasted 15-tag list** in Play 1 `pre_tasks` (`local.yml:35-51, 58-74, 81-97, 110-126, 134-150, 161-177, 184-200, 207-223, 248-264`) and a 14-tag subset in Play 3 (`475-490`): replace with a YAML anchor (`&pull_tags`) to prevent drift.
- **`--tags assert --check` side effects**: `"assert"` on `Pre-flight capability detection` (`local.yml:248-264`) causes `--tags assert --check` to execute shell PCI scans and `systemctl get-default`.
- **Nested redundant tags**: `local.yml:347, 358` repeat `["always", "assert", "desktop"]` inside a block already tagged with `"assert"` and `"desktop"` (only `"always"` adds behavior).
- **Tag mismatch on `dnf.yml`**: `local.yml:393-395` tags `["dnf", "mirrors", "repos", "system"]` (missing `"repositories"`), while `playbooks/tasks/repositories/dnf.yml:9` uses `["dnf", "mirrors", "repos", "repositories"]`.
- **Always-evaluated cleanup include**: `local.yml:551` tags `cleanup_backups.yml` with `["cleanup", "always"]`, so Ansible evaluates the task condition on every `--tags` run even though `cleanup: false`.
- **Minor cross-entrypoint note**: `local.yml:27-30` (`Ensure facts are gathered`) duplicates `gather_facts: true` (`local.yml:24`), and `local.yml:228-243` (`requiretty`, `/etc/system-release`) mirrors `playbooks/base.yml:13-40` (not imported by `local.yml`, so not a runtime duplicate inside a `local.yml` run).

---

## Dropped False Positives / Intentional Conventions

- **`roles/gnome/tasks/assert.yml:4-70` (dropped from `overlap`)**: The input JSON flagged `gnome`'s platform, package-manager, init-system, and `id -u == 0` checks as overlapping `local.yml` and sibling roles. Per `AGENTS.md` / `GEMINI.md`, modular `tasks/assert.yml` with those exact checks is an **intentional repo-wide fail-fast convention** supporting standalone `--tags assert` and `tasks_from: assert.yml` execution across every role (`cis`, `tuning`, `gpu`, `networking`, `containerd`, `libvirt`, `theme`, `gnome`, `cosmic`, `sway`). Only role-specific assertions that duplicate `meta/argument_specs.yml` or Tier 1 `resolve_selection.yml` are retained above (P2.11, P3.1).

---

## Recommended Fix Order

1. **Unblock fresh-host runs & fix `local.yml` hazards**: P1.1 (Flatpak consolidation + drop root-user `cosmic` remote), P1.3 (remove `"repos"` from `dnf upgrade *`), P1.4 (move Play 3 after firstboot/cleanup).
2. **Eliminate build/repo violations & duplicate scans**: P1.2 (move EL Yaru out of `local.yml`), P1.5 (reuse `hardware_probes.yml`, export `detected_gpu_vendor`, drop unused probes), P1.6 (single RPM Fusion owner).
3. **Clean up active duplicates**: P2.1–P2.11 (`dnf-plugins-core`, `makecache`, `audit`, `zram-generator`, `/etc/udev/rules.d`, `vm.swappiness`, `nvidia-settings`/`nvtop`, `libvirt` group, `yaru_source.yml` double-stat, desktop package ownership, `kanshi` dir, repeated pre-flight reads).
4. **Opportunistic consolidation & hygiene**: P3.1–P3.10 and the `local.yml` YAML-anchor tag cleanup.
