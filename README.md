<div align="left">

# 🖥️ Development Workstation

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![ansible-core](https://img.shields.io/badge/ansible--core-%E2%89%A5%202.15-black.svg)](https://docs.ansible.com/ansible-core/devel/)
[![python](https://img.shields.io/badge/python-3.12%2B-blue.svg)](https://www.python.org/)
[![Fedora](https://img.shields.io/badge/Fedora-44-294172.svg)](https://fedoraproject.org/)
[![AlmaLinux](https://img.shields.io/badge/AlmaLinux-10-blue.svg)](https://almalinux.org/)
[![Rocky Linux](https://img.shields.io/badge/Rocky%20Linux-10-green.svg)](https://rockylinux.org/)
[![Podman](https://img.shields.io/badge/Podman-compose%20stack-892CA0.svg)](https://podman.io/)
[![mock](https://img.shields.io/badge/mock-chroot%20rebuilds-blue.svg)](https://rpm-software-management.github.io/mock/)
[![COPR](https://img.shields.io/badge/COPR-Syncopated%20project-512e5f.svg)](https://copr.fedorainfracloud.org/)
[![pre-commit](https://img.shields.io/badge/pre--commit-enabled-brightgreen.svg)](https://pre-commit.com/)
[![platform](https://img.shields.io/badge/platform-x86__64-lightgrey.svg)](https://en.wikipedia.org/wiki/X86-64)

</div>

An Ansible control repository that converges a Fedora 44 / AlmaLinux 10 / Rocky Linux 10 host into a developer workstation. Two entry points drive everything: [`local.yml`](local.yml) — pull-based local bootstrap via `ansible-pull` — and [`playbooks/workstation.yml`](playbooks/workstation.yml) — push-based provisioning for the `workstations` inventory group.

## 🎬 Screencast

<!-- SCREENCAST: an asciinema or GitLab-embeddable recording of a full
     convergence run lands here. Reserve room for a 16:9 embed (e.g.
     800x450) so the surrounding layout does not reflow when the player
     is dropped in. -->

<div align="center">

> 🎥 **SCREENCAST PLACEHOLDER** — a short demo will be embedded here.

</div>

## 📚 Manual

| Chapter | Task |
| :---- | :---- |
| [Getting started](docs/bootstrap.md) | Bootstrap a fresh host with `local.yml` / `ansible-pull`. |
| [Daily operations](docs/usage.md) | Run the playbook, filter roles by tag, assess reboots. |
| [Conventions & variable precedence](docs/conventions.md) | Follow repo scoping rules when setting variables or writing roles. |
| [Architecture & role inventory](docs/layering-architecture.md) | Understand the playbook and role layering before extending it. |
| [Troubleshooting catalog](docs/failure-points.md) | Diagnose convergence failures against logged failure points. |
| [Dev containers](docs/devcontainer-configuration.md) | Run playbook checks inside the dev container. |
| [LLM analyzer plugin](docs/llm_analyzer/README.md) | Install, configure, and tune the `llm_analyzer` callback. |
| [Agent harness](playbooks/agent-harness/README.md) | Provision coding agent CLIs and the Antigravity Hub & IDE. |

## 🧩 Roles

All 18 roles live in [`roles/`](roles/), each with its own `tasks/assert.yml` pre-flight check.

| Layer | Roles |
| :---- | :---- |
| Base system | [`cis`](roles/cis/) · [`tuning`](roles/tuning/README.md) · [`networking`](roles/networking/README.md) |
| Containers & VMs | [`containerd`](roles/containerd/README.md) · [`libvirt`](roles/libvirt/README.md) |
| Desktop | [`theme`](roles/theme/README.md) · [`gnome`](roles/gnome/README.md) · [`cosmic`](roles/cosmic/README.md) · [`sway`](roles/sway/README.md) |
| Hardware & services | [`gpu`](roles/gpu/README.md) · [`nas`](roles/nas/README.md) · [`tts`](roles/tts/README.md) · [`rkvm`](roles/rkvm/README.md) |
| Tools & user space | [`tools`](roles/tools/README.md) · [`user`](roles/user/README.md) |
| AI review | [`herdr`](roles/herdr/README.md) · [`plannotator`](roles/plannotator/README.md) |
| Packaging | [`syncopated`](roles/syncopated/README.md) — COPR / RPM packaging: catalog-driven srpm + mock build legs |

## 📐 Architecture Diagrams

GitLab renders these `mermaid` blocks natively. Every node below is grounded in
the playbooks and inventory as committed.

### Role composition — `playbooks/workstation.yml` import chain

```mermaid
classDiagram
    class workstation_yml["workstation.yml — push entry, 13 plays"]
    class repositories["repositories.yml — DNF conf, distro + negativo17 repos"]
    class base["base.yml — sudoers, hardware probes, cis"]
    class clidev["cli-tools.yml + dev-tools.yml — dnf package layers"]
    class system["system.yml — tuning, gpu, networking, containerd, libvirt"]
    class desktop["desktop.yml — SSOT dispatch: theme, gnome, cosmic, sway, login manager"]
    class toolsflatpak["tools.yml + flatpak.yml — tools role, flathub flatpaks"]
    class userfirstboot["user.yml + firstboot.yml — user role, two-stage firstboot"]
    class optin["opt-in plays — herdr, plannotator, rkvm"]
    class reboot["reboot-check.yml — needs-restarting assessment"]
    class standalone["standalone roles — nas, tts, syncopated (own entry points, not imported)"]

    workstation_yml --> repositories : play 1
    workstation_yml --> base : play 2
    workstation_yml --> clidev : plays 3-4
    workstation_yml --> system : play 5
    workstation_yml --> desktop : play 6
    workstation_yml --> toolsflatpak : plays 7-8
    workstation_yml --> userfirstboot : plays 9-10
    workstation_yml --> optin : plays 11-12
    workstation_yml --> reboot : play 13
    standalone ..> workstation_yml : not imported
```

### Inventory data model — groups and Tier 1 variable scoping

```mermaid
erDiagram
    ALL_GROUP["all — inventory-wide vars"] ||--o{ GROUP : children
    GROUP ||--o{ HOST : members
    GROUP ||--|| GROUP_VARS : "group_vars/<group>.yml"
    HOST ||--|| HOST_VARS : "host_vars/<host>.yml"
    GROUP_VARS ||--o{ TIER1 : defines
    HOST_VARS ||--o{ TIER1 : overrides
    TIER1 ||--o{ ROLE_DEFAULTS : "Tier 2 defaults lazily consume"
    ALL_GROUP {
        string ansible_user "b08x"
        string ansible_connection "ssh"
    }
    GROUP {
        string name "workstations, server, osbuild_targets, dev, builder, nas, dns"
    }
    HOST {
        string name "gir, tinybot, soundbot, bender, steve"
    }
    TIER1 {
        string user "user.* SSOT"
        string desktop "desktop_environment / desktop_environments SSOT"
        string reboot "workstation_prompt_reboot"
    }
    ROLE_DEFAULTS {
        string tier2 "role-prefixed defaults"
    }
```

### Provisioning flow — `ansible-pull local.yml`

```mermaid
sequenceDiagram
    actor Operator
    participant P1 as local.yml Play 1 (root)
    participant DESKTOP as playbooks/desktop.yml
    participant P3 as local.yml Play 3 (root)
    participant P4 as local.yml Play 4 (user)

    Operator->>P1: ansible-pull -U <repo> local.yml
    P1->>P1: pre-flight facts, group_vars, /etc/syncopated-user.conf
    P1->>P1: hardware probes (CUDA, Vulkan, KVM)
    P1->>P1: dnf conf, distro + negativo17 repos, upgrade
    P1->>P1: cis, tuning, gpu, networking roles
    P1->>P1: containerd (auto), libvirt (KVM detected)
    P1->>DESKTOP: import desktop SSOT dispatch
    DESKTOP->>DESKTOP: resolve selection, theme, DE roles, login manager
    P1->>P3: tools role + post-flight reboot assessment
    P3->>P4: user role (unprivileged, become_user user.name)
    P4-->>Operator: convergence + reboot summary
```

## 📊 Metrics

[`ansible-metrics-readability.csv`](ansible-metrics-readability.csv) is a static snapshot of task-file complexity — kept as a baseline, not regenerated on demand.

## ⚖️ License

MIT — see [`LICENSE`](LICENSE). Two files remain GPL with upstream credit intact: [`plugins/callback/llm_analyzer.py`](plugins/callback/llm_analyzer.py) (GPL-3.0-or-later, © 2023 Sagi Shnaidman) and [`cpupower.service.j2`](roles/tuning/templates/usr/lib/systemd/system/cpupower.service.j2) (GPL-2.0-or-later, © 2012–2020 Sébastien Luttringer, © 2024–2025 Francesco Poli).

## 🗄️ Archive

Retired narrative and historical material lives in [`docs/archive/`](docs/archive/) — including the previous [lab notebook](docs/archive/lab-notebook.md) README.
