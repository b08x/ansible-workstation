# Daily Operations — Usage

How to run this repository: prerequisites, provisioning commands, bootstrap,
testing, and the Vagrant VM. For the conventions that govern changes,
see [`conventions.md`](conventions.md). For first-run provisioning, see
[`bootstrap.md`](bootstrap.md).

---

## Prerequisites

- ansible-core >= 2.15 (verified up to 2.20)
- Python 3.12+ (3.14 on Fedora 44)
- Root (uid 0) for the system layer — pre-flight assertions fail fast otherwise
- x86_64 architecture for supported workstation packages
- Target: Fedora 44, AlmaLinux 10, or Rocky Linux 10 (verified); pre-flight
  assertions also accept RHEL and CentOS, but those are not claimed as tested
  targets
- DNF or DNF5 package manager

## Look Before You Leap

Run this first, and before every full run: it executes every role's fail-fast
assertions and mutates nothing.

```bash
# Pre-flight assertions only (fail-fast validation, no mutations)
ansible-playbook playbooks/workstation.yml --tags "assert" --check
```

## Converge

With the assertions green, converge the host — the run defaults to headless
(`desktop_environment: none` in `inventory/group_vars/all.yml`); pass
`-e desktop_environment=gnome|cosmic|sway` to select a desktop environment, or
target a single role or fine-grained tags.

```bash
# From the repository root (defaults to headless base; desktop_environment: none)
ansible-playbook playbooks/workstation.yml

# Provision GNOME desktop environment
ansible-playbook playbooks/workstation.yml -e desktop_environment=gnome

# Provision COSMIC desktop environment
ansible-playbook playbooks/workstation.yml -e desktop_environment=cosmic

# Specific role only
ansible-playbook playbooks/workstation.yml --tags "system"

# Desktop stack roles with fine-grained tags
ansible-playbook playbooks/workstation.yml --tags "theme,gnome,cosmic,sway"

# Specific desktop or repository operations
ansible-playbook playbooks/workstation.yml -e desktop_environment=sway --tags "login_manager,reconcile"
ansible-playbook playbooks/workstation.yml --tags "upgrade"
```

`playbooks/workstation.yml` composes an import chain of 8 plays:
repositories, base + CIS hardening, system (`tuning`, `gpu`, `networking`,
`containerd`, `libvirt`), desktop (`theme`/`gnome`/`cosmic`/`sway` via the
`desktop_environment` SSOT, plus `login_manager` and `reconcile`), opt-in
system Flatpaks, opt-in `rkvm` play, opt-in post-flight backup cleanup
(`cleanup=true`), and the post-flight reboot check. The full play table is in
[`bootstrap.md`](bootstrap.md).

## Stay Converged

On a machine already under management, converge from the repository itself:

```bash
# System layer
ansible-playbook playbooks/workstation.yml -K --tags system

# Or full workstation convergence
ansible-playbook playbooks/workstation.yml -K
```

## Start From Bare Metal

On a fresh machine with an interactive terminal, `yadm bootstrap` runs the privileged
provisioning step through `bootstrap.d/02-ansible-pull.sh`, or you can clone the
repository and run `ansible-playbook playbooks/workstation.yml -K` directly. The
full lifecycle is in [`bootstrap.md`](bootstrap.md).

## Opt-In Subsystems

These subsystems are off by default. Enable each with the listed command.

| Playbook | Purpose | Enable |
| --- | --- | --- |
| [`playbooks/rkvm.yml`](../playbooks/rkvm.yml) | Software KVM sharing between hosts | `ansible-playbook playbooks/rkvm.yml -e rkvm_mode=server` (or `client`) |
| [`playbooks/flatpak.yml`](../playbooks/flatpak.yml) | Flathub and system Flatpaks | `ansible-playbook playbooks/flatpak.yml -e flatpak_install_enabled=true` |
| [`playbooks/reboot-check.yml`](../playbooks/reboot-check.yml) | Post-flight reboot assessment and verification summary | `ansible-playbook playbooks/reboot-check.yml` |

`rkvm_mode` requires a non-empty shared password: set `vault_rkvm_password`
via ansible-vault. The `syncopated` fallback in
`inventory/host_vars/gir.yml` and `inventory/host_vars/soundbot.yml` is a
shared development default, not a secret — override it for any real
deployment.

## Test Your Changes

**NEVER run test playbooks or mutation runs directly against the live
workstation.** All checks run inside dev containers, disposable VMs, or the
Vagrant testbed — never on the live host.

Before you commit, verify the change the way the repository verifies itself:

```bash
# Syntax validation
ansible-playbook playbooks/workstation.yml --syntax-check

# Pre-flight assertions (fail-fast, no mutations)
ansible-playbook playbooks/workstation.yml --tags "assert" --check

# Lint
ansible-lint
```

For anything beyond these static checks, run convergence testing inside the
dev container (nested rootless Podman — see
[`devcontainer-configuration.md`](devcontainer-configuration.md)) or in the
Vagrant VM:

```bash
# Inside the dev container: check-mode convergence
ansible-playbook playbooks/workstation.yml --check
ansible-playbook playbooks/workstation.yml --tags "assert" --check

# Vagrant: libvirt/KVM Fedora workstation VM (FEDORA_BOX override documented in bootstrap.md)
vagrant up fedora
```
