# Architecture Notes & Entry Points

A stock Fedora Server install is the starting point this repository assumes:

```
[ Vanilla Fedora Server install — nothing pre-baked ]
        │
        ▼  (one curl call)
[ bootstrap.sh — a simple bash script that makes sure yadm is installed ]
        │
        ▼  (yadm bootstrap — second or third step)
[ ansible-pull -U <this repository> local.yml ]
        │
        ▼
[ Fourteen modular roles converge the workstation ]
```

## Entry points

- [local.yml](../../local.yml) — The root-level `ansible-pull` entry point for autonomous local convergence. Implements two decoupled plays:
  - **Play 1: System Provisioning** (`become: true`, `--tags system`): Runs as root. Frontloads hardware auto-detection (KVM virtualization via `/dev/kvm`, graphical display target via `systemctl get-default`, container engines, and discrete CUDA/Vulkan GPUs via PCI vendor IDs `0x10de`, `0x8086`, `0x1002`). Executes system roles (`repos`, `cis`, `tuning`, `gpu`, `networking`, `containerd`, `libvirt`, `theme`, `gnome`, `cosmic`, `sway`, `tools`), runs pre-flight assertions, and performs post-task reboot assessment (`needs-restarting -r`).
  - **Play 2: User Provisioning** (`become: false`, `become_user: workstation_user`, `--tags user`): Runs in unprivileged user space. Configures the user environment via `uv`, `bun`, `go`, `cargo`, GNOME extensions, and VS Code extensions without root contamination.
  - **The Pristine Checkpoint**: Play 1 and Play 2 are decoupled from the yadm-managed user dotfiles. The single writer of `~/.initial-firstboot` is `roles/user/tasks/firstboot.yml`, deployed at the conclusion of a full-tag run.
- [playbooks/base.yml](../../playbooks/base.yml) — Standalone system baseline playbook: hardware auto-detection (`playbooks/tasks/hardware.yml`), locale/hostname/timezone, and sudoers `requiretty` configuration.
- [playbooks/workstation.yml](../../playbooks/workstation.yml) — Multi-host orchestration playbook. Imports [playbooks/repositories.yml](../../playbooks/repositories.yml) first, then targets the `workstations` inventory group across four modular plays.
- [playbooks/repositories.yml](../../playbooks/repositories.yml) — Standalone package manager and DNF repository configuration across Fedora and EL10 distributions, including the Negativo 17 NVIDIA/multimedia repositories posted by default (`enable_negativo17: true`) with per-host Drop-in exclusion (`playbooks/files/90-negativo17-overrides.repo`).
- [playbooks/cli-tools.yml](../../playbooks/cli-tools.yml) — Standalone CLI utilities playbook (`gitflow`, `inxi`, `yadm`, and baseline CLI packages).
- [playbooks/dev-tools.yml](../../playbooks/dev-tools.yml) — Standalone developer tooling playbook (compilers, SDKs, and workstation dev packages).
- [playbooks/flatpak.yml](../../playbooks/flatpak.yml) — Standalone Flatpak remote and application provisioning playbook.
- [playbooks/nvidia.yml](../../playbooks/nvidia.yml) — Standalone NVIDIA driver + CUDA + container-toolkit provisioning against the `workstations` group; relies on `playbooks/repositories.yml` having posted the Negativo 17 repositories first.
- [playbooks/nas.yml](../../playbooks/nas.yml) — Network-attached storage services (NFSv4, Samba, Rsync, firewalld) against `hosts: all`.
- [playbooks/tts.yml](../../playbooks/tts.yml) — Local speech synthesis (Whisper / Piper) against `hosts: workstations`.

## Variable architecture

- **Two-Tier Variable Separation**:
  - *Tier 1 (Host & Domain Scope)*: Semantic, unprefixed Single Source of Truth keys (`user.name`, `user.home`, `desktop_environment`, `enable_third_party_repos`, `workstation_path_dirs`, `workstation_prompt_reboot`) housed in `inventory/group_vars/` and `inventory/host_vars/`. These represent physical hardware and user identity. Artificial role prefixes are explicitly forbidden (`var-naming[no-role-prefix]` is skipped).
  - *Tier 2 (Role Scope)*: Variables defined in role `defaults/main.yml`, `vars/main.yml`, and `set_fact` must be role-prefixed (`<role>_*`) to maintain clean namespaces and prevent host variable leakage.
  - *Registered Variables*: Variables created via `register:` must be role-prefixed (`_<role>_*`) because registered variables possess global host scope in Ansible and collide if left generic.
- **Idempotency Overrides**: Skipped installations provide explicit `*_force_install` override toggles (`user_bun_force_install`, `theme_force_install`, `tools_yadm_force_install`).
