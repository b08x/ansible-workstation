# Daily Operations — Usage

How to run this repository: prerequisites, provisioning commands, bootstrap,
testing, and the Vagrant VM. For the architecture and role inventory, see
[`layering-architecture.md`](layering-architecture.md). For the conventions that govern changes,
see [`conventions.md`](conventions.md). For first-run provisioning, see
[`bootstrap.md`](bootstrap.md).

---

## Prerequisites

- ansible-core >= 2.15 (verified up to 2.20)
- Python 3.12+ (3.14 on Fedora 44)
- Root (uid 0) for the system layer — pre-flight assertions fail fast otherwise
- x86_64 architecture (the tools role pins linux-amd64/x64 upstream binaries)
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
ansible-playbook playbooks/workstation.yml --tags "tools"

# Desktop stack roles with fine-grained tags
ansible-playbook playbooks/workstation.yml --tags "theme,gnome,cosmic,sway"
```

`playbooks/workstation.yml` composes an import chain of 13 plays:
repositories, base + CIS hardening, CLI tools, dev toolchains, system
(`tuning`, `gpu`, `networking`, `containerd`, `libvirt`), desktop
(`theme`/`gnome`/`cosmic`/`sway` via the `desktop_environment` SSOT), host
tools, opt-in system Flatpaks, user setup, the default-disabled firstboot
suite, opt-in `ai-review` and `rkvm` plays, and the post-flight reboot check.
The full play table is in [`bootstrap.md`](bootstrap.md).

## Stay Converged

On a machine already under management, converge from the repository itself:
pull-based, root for the system layer, unprivileged for the user layer.

```bash
# System layer (root)
ansible-pull -U <repo-url> --tags system local.yml

# User layer (unprivileged)
ansible-pull -U <repo-url> --tags user local.yml

# Or directly
ansible-playbook local.yml
```

## Start From Bare Metal

A fresh machine converges itself through the two-stage firstboot flow, fully
automated from a Syncopated ISO or a stocked install — the full lifecycle is
in [`bootstrap.md`](bootstrap.md).

1. **Stage 1 — `syncopated-firstboot --stage 1`** (tty1 login hook
   `/etc/profile.d/syncopated-firstboot.sh`, fired while
   `~/.initial-firstboot` is absent) — waits for the network, runs
   `dnf upgrade -y --refresh`, sets up language toolchains, and runs the armed
   `ansible-pull` against `local.yml` when the image carries
   `/etc/syncopated-ansible-pull.conf`; the pull converges the system layer
   (and, with `firstboot_enabled` on, redeploys the firstboot suite through the
   imported `playbooks/firstboot.yml` and writes `~/.initial-firstboot` on a
   full-tag run), then the stage sets the default target to `graphical.target`
   and offers a reboot
2. **Stage 2 — `syncopated-firstboot --stage 2`** (XDG autostart launcher at
   the first graphical login, gated on the per-user
   `~/.local/state/syncopated/firstboot-stage2.done` marker) — offers to
   auto-run `yadm clone --bootstrap`, delegating drift preflight and the
   bootstrap step registry to the yadm orchestrator

On a machine that never saw the ISO flow, `yadm bootstrap` runs the same
privileged pull through `bootstrap.d/02-ansible-pull.sh` (conditional on the
same marker), so both paths converge exactly once.

## Opt-In Subsystems

These subsystems are off by default. Enable each with the listed command.

| Playbook | Purpose | Enable |
| --- | --- | --- |
| [`playbooks/firstboot.yml`](../playbooks/firstboot.yml) | Deploy the two-stage firstboot suite and write the pull-success marker | `ansible-playbook playbooks/firstboot.yml -e firstboot_enabled=true` |
| [`playbooks/rkvm.yml`](../playbooks/rkvm.yml) | Software KVM sharing between hosts | `ansible-playbook playbooks/rkvm.yml -e rkvm_mode=server` (or `client`) |
| [`playbooks/agent-harness/ai-review.yml`](../playbooks/agent-harness/ai-review.yml) | herdr terminal multiplexer and plannotator | `ansible-playbook playbooks/agent-harness/ai-review.yml -e herdr_enabled=true` (or `plannotator_enabled=true`) |
| [`playbooks/flatpak.yml`](../playbooks/flatpak.yml) | Flathub and system Flatpaks | `ansible-playbook playbooks/flatpak.yml -e tools_install_flatpaks=true` |
| [`playbooks/transcribe-cpp.yml`](../playbooks/transcribe-cpp.yml) | Build the transcribe.cpp (Whisper) transcription CLI | `ansible-playbook playbooks/transcribe-cpp.yml` |
| [`playbooks/updates.yml`](../playbooks/updates.yml) | Preview pending DNF/Flatpak/toolchain updates; apply them only when asked | `ansible-playbook playbooks/updates.yml` (preview) · add `-e apply_updates=true --tags apply` to apply |
| [`playbooks/reboot-check.yml`](../playbooks/reboot-check.yml) | Post-flight reboot assessment and verification summary | `ansible-playbook playbooks/reboot-check.yml` |

For the per-agent coding CLI playbooks (Claude, Codex, Mistral Vibe, and
others), see [`playbooks/agent-harness/README.md`](../playbooks/agent-harness/README.md).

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
