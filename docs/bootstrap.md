# Getting Started — Workstation Bootstrap

This chapter covers provisioning a fresh workstation across Ansible and Yadm. Prerequisites come first; the rest is one linear story — converging the machine exactly once through the same pull — with three entry points depending on how the machine was started.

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

## The Provisioning Taxonomy

The project separates immutable base images (OSBuild, Layer 0), host-level provisioning (Ansible, Layer 1), and unprivileged user configuration (yadm, Layer 2). The full taxonomy and its ownership matrix live in [`layering-architecture.md`](layering-architecture.md).

---

## The Lifecycle, and Where You Enter It

All three paths below end at the same place: a converged Layer 1 and a yadm-ready Layer 2. They differ only in who starts the machine and where you stand when it happens — Path 1 enters at first console login on an ISO-built machine, Path 2 enters when an interactive user terminal already exists, and Path 3 converges the host layer only.

The lifecycle is a two-stage firstboot convergence:

- **Stage 1** — console (tty1) system convergence: network wait, `dnf upgrade`, language toolchains, and (when the image is armed) one privileged `ansible-pull` against [`local.yml`](../local.yml), which converges Layer 1 and writes the machine pull marker `~/.initial-firstboot` (see the marker contract below) — then sets the default target to `graphical.target` and offers a reboot.
- **Stage 2** — fires at the first graphical login via the XDG autostart entry and offers to auto-run `yadm clone --bootstrap` (the yadm bootstrap orchestrator owns the drift preflight and the step registry), silencing itself with the per-user `~/.local/state/syncopated/firstboot-stage2.done` marker.

Both stages stay runnable by name (`syncopated-firstboot --stage 1|2`); the markers gate only the automatic triggers.

**The firstboot suite is deployed by the standalone playbook [`playbooks/firstboot.yml`](../playbooks/firstboot.yml)** — imported by both [`local.yml`](../local.yml) and [`playbooks/workstation.yml`](../playbooks/workstation.yml), and runnable standalone. It installs the 7-file suite from [`files/firstboot/`](../files/firstboot/) to `root:root` system locations: `syncopated-firstboot`, `-launcher`, `-toolchains` to `/usr/local/bin/`, the autostart entry to `/etc/xdg/autostart/`, and three profile scripts (`syncopated-firstboot.sh`, `syncopated-path.sh`, `rbenv.sh`) to `/etc/profile.d/`.

**The firstboot suite is disabled by default.** Every task and block in the playbook is gated on `firstboot_enabled | default(false) | bool`. To deploy it, enable the gate with an extra var or a `host_vars`/`group_vars` override:

```bash
# Enable firstboot deployment during a convergence run
ansible-playbook playbooks/workstation.yml -e firstboot_enabled=true

# Or run the suite standalone
ansible-playbook playbooks/firstboot.yml -e firstboot_enabled=true
```

The playbook's pre-flight contract assertions live in [`playbooks/tasks/firstboot/assert.yml`](../playbooks/tasks/firstboot/assert.yml), gated on `firstboot_assert_enabled` (default `true`, tags `["firstboot", "assert", "always"]`).

### The marker contract

The pull-success marker `~/.initial-firstboot` (primary workstation user's home, `root:root`, `0644`, one ISO-8601 timestamp — world-readable so non-root code can `test -f` it without `sudo`) is written **only** when both conditions hold:

1. `firstboot_enabled` is `true`, and
2. the convergence run is a full-tag run. The marker is written only when the selected tags cover the machine tag set (`firstboot_marker_machine_tags`: `system`, `repos`, `base`, `cis`, `tuning`, `networking`, `gpu`, `containerd`, `libvirt`, `theme`, `gnome`, `cosmic`, `sway`, `desktop`, `tools`). Partial-tag runs deliberately do not write the marker.

Control the marker with `firstboot_marker_write` (default `true`), `firstboot_marker_force` (default `false`), and `firstboot_marker_machine_tags`. The stage-2 marker `~/.local/state/syncopated/firstboot-stage2.done` is per-user and silences only the autostart trigger.

### Path 1: ISO Two-Stage Firstboot (Fresh Installs from an osbuild Image)

Use this path on machines installed from a Syncopated ISO (Layer 0 built by the osbuild repository). The kickstart boots the installed system to `multi-user.target`, so first login happens on tty1 — no curl-pipe-bash, no staged runner.

The image already carries everything stage 1 needs:

- the 7-file firstboot suite (`/usr/local/bin/syncopated-firstboot`, `-launcher`, `-toolchains`, `/etc/xdg/autostart/syncopated-firstboot.desktop`, `/etc/profile.d/syncopated-firstboot.sh`, `syncopated-path.sh`, `rbenv.sh`);
- `/etc/syncopated-ansible-pull.conf` (`ANSIBLE_PULL_REPO=https://gitlab.com/syncopatedX/workstation.git`, `ANSIBLE_PULL_ARGS` incl. `-C development`), read by stage 1's `ansible_pull` step;
- `/etc/syncopated-user.conf` (`WORKSTATION_USER=<name>`), read by `local.yml`'s pre-flight to resolve the install-time user deterministically.

**Lifecycle stages:**

1. **Stage 1 (tty1 system convergence — `syncopated-firstboot --stage 1`, fired by `/etc/profile.d/syncopated-firstboot.sh`)**:
   - The hook triggers only on an interactive, non-root, non-SSH login shell on `/dev/tty1`, and only while `~/.initial-firstboot` is absent.
   - Waits for the network, performs a full system upgrade via `sudo dnf -y upgrade --refresh`, and sets up the language toolchains (`syncopated-toolchains`).
   - Runs `sudo ansible-pull -U "$ANSIBLE_PULL_REPO" $ANSIBLE_PULL_ARGS` (skipped with `RC_SKIPPED` when the conf is missing/incomplete or `ansible-pull` is not installed). The pull converges [`local.yml`](../local.yml); with `firstboot_enabled` on, it redeploys the 7-file firstboot suite through the imported [`playbooks/firstboot.yml`](../playbooks/firstboot.yml) and — on a full-tag run — writes `~/.initial-firstboot` per the marker contract above. Partial-tag runs deliberately do not write the marker.
   - Verifies the marker after a successful pull (warns when a partial-tag run left it absent), sets the default boot target to `graphical.target` when a display manager is installed, and offers a reboot when updates were installed.
2. **Stage 2 (graphical autostart — `syncopated-firstboot --stage 2`, fired by `/etc/xdg/autostart/syncopated-firstboot.desktop` via the launcher)**:
   - The launcher opens a terminal running stage 2 unless the per-user `~/.local/state/syncopated/firstboot-stage2.done` marker exists (the legacy `firstboot.done` marker from the single-stage splash also counts as done — read-compat only, so already-onboarded users are never nagged).
   - Offers `Run yadm setup now` / `Show commands` / `Skip for this machine`. Running installs yadm when missing and executes exactly `yadm clone --bootstrap $DOTFILES_URL` — drift preflight, the bootstrap step registry, and retry/skip/abort handling belong to the yadm orchestrator (Layer 2), never reimplemented here.
   - Writing the stage-2 marker (completed or declined) silences only the autostart trigger; `syncopated-firstboot --stage 2` by name always shows the offer and commands.

### Path 2: Autonomous Yadm Bootstrap (Full Stack Convergence)

Use this path on systems with an interactive user terminal already configured. Yadm orchestrates both Layer 1 (system) and Layer 2 (user space): clone your dotfiles, and the dotfiles' own bootstrap script pulls the system layer before a single dotfile lands.

```bash
# 1. Clone your personal dotfiles repository via Yadm
yadm clone https://github.com/<your-username>/dotfiles.git

# 2. Execute Yadm bootstrap
yadm bootstrap
```

**Execution flow:**

1. **Clone**: Yadm pulls dotfiles and bootstrap scripts to `~/.config/yadm/`.
2. **Layer 1 bridge (`bootstrap.d/02-ansible-pull.sh`)**: Yadm executes the consolidated `02-ansible-pull` step, which conditionally invokes `ansible-pull` targeting [`local.yml`](../local.yml). The step checks the machine pull marker at the top of its `main()` (plain `test -f ~/.initial-firstboot`, no sudo — the marker is world-readable in the primary user's home, and `/root` is unstat-able by non-root users): when it exists (the machine was already converged through stage 1 or an earlier bootstrap) the step logs the skip and returns `RC_SKIPPED`; when absent it runs the single privileged pull. `SYNCOPATED_ANSIBLE_PULL_FORCE=1` re-converges by name regardless of the marker.
3. **Layer 1 convergence**: Ansible discovers local hardware capabilities (KVM, GPU CUDA/Vulkan, desktop target), executes fail-fast assertions, installs host RPMs (via DNF/DNF5), configures system services and host binaries, and — through the imported [`playbooks/firstboot.yml`](../playbooks/firstboot.yml), when `firstboot_enabled` is on — redeploys the same 7-file firstboot suite an ISO path plants, then writes `~/.initial-firstboot` after a full-tag run per the marker contract.
4. **Layer 2 convergence**: Control returns to Yadm to unpack dotfiles templates, install user Rust tools via `cargo`, user gems via `rbenv`, and user-space Flatpaks.

### Path 3: Standalone Local Convergence (Host Layer 1 Only)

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
| System Provisioning (`become: true`) | `system` | Hardware probes (KVM, display, containers, CUDA/Vulkan GPU), fail-fast assertions, repositories, base + CIS hardening, `tuning`/`gpu`/`networking`/`containerd`/`libvirt` roles |
| Desktop Environments and Login Manager | `desktop` | Imports [`playbooks/desktop.yml`](../playbooks/desktop.yml); dispatches `theme`/`gnome`/`cosmic`/`sway` roles per the `desktop_environment` SSOT |
| Host Tools & Post-flight | `tools` | Host binaries and post-flight summaries |
| User Provisioning (runs as the unprivileged workstation user) | `user` | User directories, path environments, Python toolchains via `uv python install {{ user_uv_python_version }}` |
| Two-Stage Firstboot Suite | `firstboot` | Imports [`playbooks/firstboot.yml`](../playbooks/firstboot.yml) — **disabled by default** (`firstboot_enabled | default(false)`) |
| AI Review & Terminal Multiplexer (opt-in) | `ai-review` | `herdr`/`plannotator` roles, gated on `herdr_enabled`/`plannotator_enabled` (default false) |

The system play probes before it mutates: KVM virtualization via `/dev/kvm`, the graphical display target via `systemctl get-default`, container runtime support, and GPU hardware accelerators — CUDA via `/dev/nvidia*` / PCI `0x10de`, Vulkan physical GPUs via `vulkaninfo` / DRM render nodes. The resulting facts (`has_cuda_device`, `has_vulkan_device`) report GPU availability to interested consumers; transcribe.cpp is built by the opt-in standalone [`playbooks/transcribe-cpp.yml`](../playbooks/transcribe-cpp.yml) playbook, which runs its own probes and honors these exported facts when invoked. Every role then executes frontloaded fail-fast assertions (`tasks/assert.yml`: platform compatibility, package managers, effective root permissions `id -u == 0`, identity prerequisites), targeted or skipped via `--tags assert` / `--skip-tags assert` or gated individually via `<role>_assert_enabled: true/false`.

Desktop convergence is opt-in through the `desktop_environment` SSOT: it defaults to `none` (headless) in `inventory/group_vars/all.yml`, and `auto_enable_desktop` is derived from `desktop_environment`/`desktop_environments` during pre-flight. Select a desktop with `-e desktop_environment=gnome|cosmic|sway`. There is no single desktop role — the desktop play dispatches the `theme`, `gnome`, `cosmic`, and `sway` roles based on the selection. Every pre-flight probe and post-flight assessment runs with `check_mode: false`, and the play closes with a reboot assessment — `needs-restarting -r` (EL/Fedora) and `/var/run/reboot-required` (Debian) — reported as a formatted status summary.

#### Standalone execution

```bash
# Pull and apply system configuration (root privileged)
sudo ansible-pull -U https://gitlab.com/syncopatedX/workstation.git --tags system local.yml

# Pull and apply user space configuration (unprivileged)
ansible-pull -U https://gitlab.com/syncopatedX/workstation.git --tags user local.yml

# Dry-run check mode across all plays
sudo ansible-pull -U https://gitlab.com/syncopatedX/workstation.git --check local.yml

# Validate prerequisites across all roles (dry-run pre-flight check)
sudo ansible-pull -U https://gitlab.com/syncopatedX/workstation.git --tags assert --check local.yml

# Selective execution (e.g. skip virtualization)
sudo ansible-pull -U https://gitlab.com/syncopatedX/workstation.git --skip-tags virt local.yml
```

#### Integrated with the Yadm bootstrap

Yadm's bootstrap pipeline executes the consolidated `bootstrap.d/02-ansible-pull.sh` step. It is conditional on the machine pull marker `~/.initial-firstboot` (primary workstation user's home):

- When the marker exists, the step logs `firstboot ansible-pull already completed; skipping` (naming the marker path) and returns `RC_SKIPPED` (2) — bootstrap continues its remaining steps.
- When the marker is absent, the step computes hardware- and desktop-aware default tags (`gpu` only with a GPU, `libvirt` only with KVM, `theme,gnome,cosmic,sway,desktop` only on a graphical desktop) and runs one privileged `ansible-pull` (`--ask-become-pass`) against `https://gitlab.com/syncopatedX/workstation.git` / `local.yml`; override the tag CSV with `SYNCOPATED_ANSIBLE_TAGS`, force the desktop environment with `SYNCOPATED_DESKTOP_ENVIRONMENT`.
- `SYNCOPATED_ANSIBLE_PULL_FORCE=1` runs the pull despite the marker (re-converge by name); `SYNCOPATED_ANSIBLE_PULL_FIRSTBOOT_MARKER` overrides the marker path for testing.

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
| 7 | Host Tools (`tools.yml`) | `tools` role: VS Code, input-remapper |
| 8 | System Flatpaks and Flathub (`flatpak.yml`) | Opt-in — gated on `tools_install_flatpaks` (default `false`) |
| 9 | User Workstation Setup (`user.yml`) | `user` role, runs as the unprivileged workstation user (`become_user: {{ user.name }}`), after Host Tools so user-space toolchains build against freshly installed system packages |
| 10 | Two-Stage Firstboot Suite (`firstboot.yml`) | **Disabled by default** — gated on `firstboot_enabled` |
| 11 | AI Review & Terminal Multiplexer (opt-in) | `herdr`/`plannotator`, gated on `herdr_enabled`/`plannotator_enabled`, tagged `ai-review` |
| 12 | Software KVM Sharing (rkvm, opt-in) | `rkvm` role, gated on `rkvm_enabled | default(false)` and `rkvm_mode != 'none'` |
| 13 | Post-flight reboot check (`reboot-check.yml`) | Reboot assessment and verification summary |

```bash
# Push orchestration across inventory (inventory/hosts.yml is the ansible.cfg default)
ansible-playbook playbooks/workstation.yml -K

# Push orchestration in dry-run mode
ansible-playbook playbooks/workstation.yml -K --check

# Push pre-flight assertion check only
ansible-playbook playbooks/workstation.yml -K --tags assert --check
```

Every role carries a primary tag for Tag-as-Select filtering. The current vocabulary: `assert`, `always`, `base`, `cis`, `cli-tools`, `dev-tools`, `system`, `repositories`, `desktop`, `theme`, `gnome`, `cosmic`, `sway`, `tools`, `flatpak`, `user`, `firstboot`, `ai-review`, `rkvm`, `gpu`, `networking`, `containerd`, `libvirt`, `tuning`, `updates`, `transcribe`, `nas`, `tts`, `hardware`.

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
