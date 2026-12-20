# Getting Started — Workstation Bootstrap

This chapter covers provisioning a fresh workstation across Ansible and Yadm. Prerequisites come first; the rest is one linear story — converging the machine exactly once through the same pull — with two entry points depending on how the machine was started.

## Prerequisites

Before starting bootstrap on a fresh installation:

1. **Supported Operating System**:
   - Fedora 44 (Workstation / Branched / Rawhide with DNF5).
   - AlmaLinux 10 or Rocky Linux 10 (Enterprise Linux 10 with DNF).
2. **Automation Runtimes & Tooling**:
   - Python: Python 3.14 (Fedora 44) or Python 3.12+ (Enterprise Linux 10).
   - Ansible: `ansible-core` >= 2.15 (verified up to 2.20).
   - Package Manager: DNF or DNF5.
3. **Elevation & Identity**:
   - User account with passwordless or standard `sudo` access.
   - `user.name` defined in inventory (`inventory/group_vars/all.yml`) or resolved via `workstation_user`.
4. **GPG Key Setup**: If your Yadm dotfiles use `yadm encrypt` (e.g. for SSH keys), import your private key:
  ```bash
  gpg --import private.key
  ```
5. **Network Access**: Outbound HTTPS access to GitLab (`gitlab.com/syncopatedX/workstation.git`) and distribution package repositories.

---

## The Lifecycle, and Where You Enter It

Both paths below end at the same place: a converged system (Ansible) and a yadm-ready user environment. They differ only in where you stand when it happens — Path 1 enters when an interactive user terminal already exists, and Path 2 converges system provisioning only.

### Path 1: Autonomous Yadm Bootstrap (Full Stack Convergence)

Use this path on systems with an interactive user terminal already configured. Yadm orchestrates both system provisioning (Ansible) and user dotfiles (yadm): clone your dotfiles, and the dotfiles' own bootstrap script pulls system provisioning before a single dotfile lands.

```bash
# 1. Clone your personal dotfiles repository via Yadm
yadm clone https://github.com/<your-username>/dotfiles.git

# 2. Execute Yadm bootstrap
yadm bootstrap
```

**Execution flow:**

1. **Clone**: Yadm pulls dotfiles and bootstrap scripts to `~/.config/yadm/`.
2. **Ansible pull bridge (`bootstrap.d/02-ansible-pull.sh`)**: Yadm executes the consolidated `02-ansible-pull` step, which conditionally invokes `ansible-pull` targeting [`local.yml`](../local.yml). The step runs a single privileged `ansible-pull` against `local.yml`; `SYNCOPATED_ANSIBLE_PULL_FORCE=1` is accepted for re-converging by name.
3. **System provisioning convergence**: Ansible discovers local hardware capabilities (KVM, GPU CUDA/Vulkan, desktop target), executes fail-fast assertions, installs host RPMs (via DNF/DNF5), configures system services and host binaries.
4. **User dotfiles convergence**: Control returns to Yadm to unpack dotfiles templates, install user Rust tools via `cargo`, user gems via `rbenv`, and user-space Flatpaks.

### Path 2: Standalone Local Convergence (System Provisioning Only)

Run [`local.yml`](../local.yml) directly to converge the host system without touching user dotfiles:

```bash
# Autonomous pull from git repository (system layer only)
sudo ansible-pull -U https://gitlab.com/syncopatedX/workstation.git --tags system local.yml

# Or converge system and user layers from an existing cloned repository
sudo ansible-playbook -i localhost, -c local local.yml
```

---

## Validation & Dry-Run Operations

Validate system compatibility and simulate state transitions before executing changes on a live system.

### 1. Fail-Fast Assertion Checks (`< 1s`)

Execute pre-flight assertions across all roles without mutating any files or packages:

```bash
# Via ansible-pull
sudo ansible-pull -U https://gitlab.com/syncopatedX/workstation.git --tags assert --check local.yml

# Via local playbook
sudo ansible-playbook -i localhost, -c local --tags assert --check local.yml
```

These assertions validate:

- Supported distribution: Fedora 44, AlmaLinux 10, Rocky Linux 10 (`RedHat` family).
- Package manager presence: DNF or DNF5.
- Elevation: effective root privilege (`id -u == 0`).
- Identity: workstation username resolution (`user.name`).

### 2. Full Dry-Run Check Mode

Simulate full playbook convergence to verify idempotency and see pending changes:

```bash
# Check-mode dry run via ansible-pull
sudo ansible-pull -U https://gitlab.com/syncopatedX/workstation.git --check local.yml

# Check-mode dry run locally
sudo ansible-playbook -i localhost, -c local --check local.yml
```

---

## Provisioning Workflows

### Workflow A: Autonomous Pull Bootstrap (`local.yml`)

The root [`local.yml`](../local.yml) playbook is designed for local workstation convergence via `ansible-pull`. It implements the 15 Ansible Design Patterns and composes these plays, in order:

| Play | Tags | What it does |
| --- | --- | --- |
| System Provisioning (`become: true`) | `system` | Hardware probes (KVM, display, containers, CUDA/Vulkan GPU), fail-fast assertions, repositories, base + CIS hardening, `tuning`/`gpu`/`networking`/`containerd`/`libvirt` roles, post-flight reboot assessment |
| Desktop Environments and Login Manager | `desktop` | Imports [`playbooks/desktop.yml`](../playbooks/desktop.yml); dispatches `theme`/`gnome`/`cosmic`/`sway` roles per the `desktop_environment` SSOT |
| Post-flight Ansible Backup Cleanup (opt-in) | `cleanup` | Removes Ansible backup files when `cleanup=true` (default `false`) |

The system play probes before it mutates: KVM virtualization via `/dev/kvm`, the graphical display target via `systemctl get-default`, container runtime support, and GPU hardware accelerators — CUDA via `/dev/nvidia*` / PCI `0x10de`, Vulkan physical GPUs via `vulkaninfo` / DRM render nodes. The resulting facts (`has_cuda_device`, `has_vulkan_device`) report GPU availability to interested consumers. Every role then executes frontloaded fail-fast assertions (`tasks/assert.yml`: platform compatibility, package managers, effective root permissions `id -u == 0`, identity prerequisites), targeted or skipped via `--tags assert` / `--skip-tags assert` or gated individually via `<role>_assert_enabled: true/false`.

Desktop convergence is opt-in through the `desktop_environment` SSOT: it defaults to `none` (headless) in `inventory/group_vars/all.yml`, and `auto_enable_desktop` is derived from `desktop_environment`/`desktop_environments` during pre-flight. Select a desktop with `-e desktop_environment=gnome|cosmic|sway`. There is no single desktop role — the desktop play dispatches the `theme`, `gnome`, `cosmic`, and `sway` roles based on the selection. Every pre-flight probe and post-flight assessment runs with `check_mode: false`, and the play closes with a reboot assessment — `needs-restarting -r` (EL/Fedora) and `/var/run/reboot-required` (Debian) — reported as a formatted status summary.

#### Standalone execution

```bash
# Pull and apply system configuration (root privileged)
sudo ansible-pull -U https://gitlab.com/syncopatedX/workstation.git --tags system local.yml

# Dry-run check mode across all plays
sudo ansible-pull -U https://gitlab.com/syncopatedX/workstation.git --check local.yml

# Validate prerequisites across all roles (dry-run pre-flight check)
sudo ansible-pull -U https://gitlab.com/syncopatedX/workstation.git --tags assert --check local.yml

# Selective execution (e.g. skip virtualization)
sudo ansible-pull -U https://gitlab.com/syncopatedX/workstation.git --skip-tags virt local.yml
```

#### Integrated with the Yadm bootstrap

Yadm's bootstrap pipeline executes the consolidated `bootstrap.d/02-ansible-pull.sh` step, which invokes `ansible-pull` against `local.yml`:

- The step computes hardware- and desktop-aware default tags (`gpu` only with a GPU, `libvirt` only with KVM, `theme,gnome,cosmic,sway,desktop` only on a graphical desktop) and runs one privileged `ansible-pull` (`--ask-become-pass`) against `https://gitlab.com/syncopatedX/workstation.git` / `local.yml`; override the tag CSV with `SYNCOPATED_ANSIBLE_TAGS`, force the desktop environment with `SYNCOPATED_DESKTOP_ENVIRONMENT`.

Choosing which yadm bootstrap steps run:

- On a terminal, `yadm bootstrap` shows a multi-select menu of every step (preflight, shell, decrypt, alternates and each `bootstrap.d` script). All steps start selected; unselected steps are reported as "not run".
- `yadm bootstrap --all` skips the menu and runs every step. Without a terminal the menu is also skipped.
- `yadm bootstrap --only cargo,ruby` runs just the named steps; an unknown name exits with status 2 and lists the valid names.
- Each installable item (crate, gem, flatpak, VS Code extension, toolchain) runs under a spinner titled with its readable name. Installer output goes to `~/.bootstrap.log` and is shown only when the item fails.
- When a selected step needs `sudo`, bootstrap runs `sudo -v` once before the first spinner.

### Workflow B: Push Orchestration (`playbooks/workstation.yml`)

Use [`playbooks/workstation.yml`](../playbooks/workstation.yml) for remote orchestration across an inventory fleet or centralized workstation management. It composes an import chain of plays targeting the `workstations` group:

| # | Play | Roles / content |
| --- | --- | --- |
| 1 | Distribution Repositories and System Update (`repositories.yml`) | Third-party repos, DNF upgrade |
| 2 | Base Provisioning and CIS Hardening (`base.yml`) | Base configuration + `cis` role (CIS Level 2: `auditd`, `sshd`, crypto policies, PAM/limits), hardware probes, sudoers `requiretty` adjustments |
| 3 | Terminal CLI Tools (`cli-tools.yml`) | Distribution CLI tool packages |
| 4 | System Development Toolchains (`dev-tools.yml`) | Development toolchain packages |
| 5 | System Configuration (`system.yml`) | `tuning`, `gpu`, `networking`, `containerd`, `libvirt` |
| 6 | Desktop Environments and Login Manager (`desktop.yml`) | `theme`/`gnome`/`cosmic`/`sway` via the `desktop_environment` SSOT (defaults `none` — headless) |
| 7 | System Flatpaks and Flathub (`flatpak.yml`) | Opt-in — gated on `flatpak_install_enabled` (default `false`) |
| 8 | Software KVM Sharing (rkvm, opt-in) | `rkvm` role, gated on `rkvm_enabled | default(false)` and `rkvm_mode != 'none'` |
| 9 | Post-flight Ansible Backup Cleanup (opt-in) | `tasks/cleanup_backups.yml`, gated on `cleanup=true` (default `false`), tagged `cleanup` |
| 10 | Post-flight reboot check (`reboot-check.yml`) | Reboot assessment and verification summary |

```bash
# Push orchestration across inventory (inventory/hosts.yml is the ansible.cfg default)
ansible-playbook playbooks/workstation.yml -K

# Push orchestration in dry-run mode
ansible-playbook playbooks/workstation.yml -K --check

# Push pre-flight assertion check only
ansible-playbook playbooks/workstation.yml -K --tags assert --check
```

Every role carries a primary tag for Tag-as-Select filtering. The current vocabulary: `assert`, `always`, `base`, `cis`, `cli-tools`, `dev-tools`, `system`, `repositories`, `desktop`, `theme`, `gnome`, `cosmic`, `sway`, `flatpak`, `rkvm`, `gpu`, `networking`, `containerd`, `libvirt`, `tuning`, `nas`, `cleanup`, `hardware`.

### Workflow C: Local Virtualization Testing (`Vagrantfile`)

Use the Fedora workstation definition in the [`Vagrantfile`](../Vagrantfile) — libvirt/KVM — for isolated local test cycles:

```bash
# Start and bootstrap the Fedora workstation test VM
vagrant up fedora

# Re-run Ansible convergence inside the VM
vagrant provision fedora

# Target specific tags or check mode during provisioning
ANSIBLE_TAGS="system" vagrant provision fedora
ANSIBLE_CHECK=1 vagrant provision fedora

# Connect to the running test VM
vagrant ssh fedora
```

The Fedora VM defaults to `fedora/41-cloud-base`; point it at custom or newer images by exporting `FEDORA_BOX` (e.g. `FEDORA_BOX="fedora/rawhide-cloud-base"` or a custom build). Pre-installed prerequisites, sudo permissions, SSH authorized keys, and SPICE graphics are automatically configured for graphical and headless testing.
