# Getting Started — Workstation Bootstrap

This chapter covers provisioning a fresh workstation across Ansible and Yadm. Prerequisites come first; the rest is one linear story — converging the machine through `playbooks/workstation.yml` — with two entry points depending on how the machine was started.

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
2. **Ansible provisioning bridge (`bootstrap.d/02-ansible-pull.sh`)**: Yadm executes the `02-ansible-pull` step, which invokes Ansible system provisioning ([`playbooks/workstation.yml`](../playbooks/workstation.yml)) before dotfiles are unpacked.
3. **System provisioning convergence**: Ansible discovers local hardware capabilities (KVM, GPU CUDA/Vulkan, desktop target), executes fail-fast assertions, installs host RPMs (via DNF/DNF5), configures system services and host binaries.
4. **User dotfiles convergence**: Control returns to Yadm to unpack dotfiles templates, install user Rust tools via `cargo`, user gems via `rbenv`, and user-space Flatpaks.

### Path 2: Standalone Convergence (System Provisioning Only)

Run [`playbooks/workstation.yml`](../playbooks/workstation.yml) directly to converge the host system without touching user dotfiles:

```bash
# Converge the system configuration layer from the cloned repository
ansible-playbook playbooks/workstation.yml -K --tags system

# Or converge the full workstation playbook
ansible-playbook playbooks/workstation.yml -K
```

---

## Validation & Dry-Run Operations

Validate system compatibility and simulate state transitions before executing changes on a live system.

### 1. Fail-Fast Assertion Checks (`< 1s`)

Execute pre-flight assertions across all roles without mutating any files or packages:

```bash
# Pre-flight assertion check (fail-fast, no mutations)
ansible-playbook playbooks/workstation.yml --tags assert --check
```

These assertions validate:

- Supported distribution: Fedora 44, AlmaLinux 10, Rocky Linux 10 (`RedHat` family).
- Package manager presence: DNF or DNF5.
- Elevation: effective root privilege (`id -u == 0`).
- Identity: workstation username resolution (`user.name`).

### 2. Full Dry-Run Check Mode

Simulate full playbook convergence to verify idempotency and see pending changes:

```bash
# Full dry-run check mode
ansible-playbook playbooks/workstation.yml -K --check
```

---

## Provisioning Workflows

### Workflow A: Orchestration (`playbooks/workstation.yml`)

Use [`playbooks/workstation.yml`](../playbooks/workstation.yml) for workstation provisioning across an inventory fleet or local host. It composes an import chain of plays targeting the `workstations` group:

| # | Play | Roles / content |
| --- | --- | --- |
| 1 | Distribution Repositories and System Update (`repositories.yml`) | Third-party repos (`negativo17`, COPR, EPEL/CRB), DNF speed settings, package upgrade (`upgrade`) |
| 2 | Base System Provisioning and CIS Hardening (`base.yml`) | Base configuration + `cis` role (CIS Level 2: `auditd`, `sshd`, crypto policies, PAM/limits), hardware probes, sudoers `requiretty` adjustments |
| 3 | System Configuration (`system.yml`) | `tuning`, `gpu`, `networking`, `containerd`, `libvirt` |
| 4 | Desktop Environments and Login Manager (`desktop.yml`) | `theme`/`gnome`/`cosmic`/`sway` via the `desktop_environment` SSOT (defaults `none` — headless), `login_manager` setup, and removed-desktop `reconcile` |
| 5 | System Flatpaks and Flathub (`flatpak.yml`) | Opt-in — gated on `flatpak_install_enabled` (default `false`) |
| 6 | Software KVM Sharing (rkvm, opt-in) | `rkvm` role, gated on `rkvm_enabled | default(false)` and `rkvm_mode != 'none'` |
| 7 | Post-flight Ansible Backup Cleanup (opt-in) | `tasks/cleanup_backups.yml`, gated on `cleanup=true` (default `false`), tagged `cleanup` |
| 8 | Post-flight Execution Assessment and Reboot Verification (`reboot-check.yml`) | Reboot assessment and verification summary |

```bash
# Orchestration across inventory (inventory/hosts.yml is the ansible.cfg default)
ansible-playbook playbooks/workstation.yml -K

# Orchestration in dry-run mode
ansible-playbook playbooks/workstation.yml -K --check

# Pre-flight assertion check only
ansible-playbook playbooks/workstation.yml --tags assert --check
```

Every role and task group carries a tag for Tag-as-Select filtering. The current vocabulary: `assert`, `always`, `base`, `cis`, `system`, `repos`, `repositories`, `upgrade`, `negativo17`, `desktop`, `theme`, `gnome`, `cosmic`, `sway`, `login_manager`, `reconcile`, `flatpak`, `rkvm`, `gpu`, `networking`, `containerd`, `libvirt`, `tuning`, `nas`, `cleanup`, `hardware`.

### Workflow B: Local Virtualization Testing (`Vagrantfile`)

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
