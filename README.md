<div align="left">

# Development Workstation

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![ansible-core](https://img.shields.io/badge/ansible--core-%E2%89%A5%202.15-black.svg)](https://docs.ansible.com/ansible-core/devel/)
[![python](https://img.shields.io/badge/python-3.12%2B-blue.svg)](https://www.python.org/)
[![Fedora](https://img.shields.io/badge/Fedora-44-294172.svg)](https://fedoraproject.org/)
[![AlmaLinux](https://img.shields.io/badge/AlmaLinux-10-blue.svg)](https://almalinux.org/)
[![Rocky Linux](https://img.shields.io/badge/Rocky%20Linux-10-green.svg)](https://rockylinux.org/)

</div>

An Ansible control repository that converges a Fedora 44 / AlmaLinux 10 / Rocky Linux 10 host into a developer workstation. Two entry points drive everything: [`local.yml`](local.yml) — pull-based local bootstrap via `ansible-pull` — and [`playbooks/workstation.yml`](playbooks/workstation.yml) — push-based provisioning for the `workstations` inventory group.

## Manual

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

## Roles

All 17 roles live in [`roles/`](roles/), each with its own `tasks/assert.yml` pre-flight check.

| Layer | Roles |
| :---- | :---- |
| Base system | [`cis`](roles/cis/) · [`tuning`](roles/tuning/README.md) · [`networking`](roles/networking/README.md) |
| Containers & VMs | [`containerd`](roles/containerd/README.md) · [`libvirt`](roles/libvirt/README.md) |
| Desktop | [`theme`](roles/theme/README.md) · [`gnome`](roles/gnome/README.md) · [`cosmic`](roles/cosmic/README.md) · [`sway`](roles/sway/README.md) |
| Hardware & services | [`gpu`](roles/gpu/README.md) · [`nas`](roles/nas/README.md) · [`tts`](roles/tts/README.md) · [`rkvm`](roles/rkvm/README.md) |
| Tools & user space | [`tools`](roles/tools/README.md) · [`user`](roles/user/README.md) |
| AI review | [`herdr`](roles/herdr/README.md) · [`plannotator`](roles/plannotator/README.md) |

## Metrics

[`ansible-metrics-readability.csv`](ansible-metrics-readability.csv) is a static snapshot of task-file complexity — kept as a baseline, not regenerated on demand.

## License

MIT — see [`LICENSE`](LICENSE). Two files remain GPL with upstream credit intact: [`plugins/callback/llm_analyzer.py`](plugins/callback/llm_analyzer.py) (GPL-3.0-or-later, © 2023 Sagi Shnaidman) and [`cpupower.service.j2`](roles/tuning/templates/usr/lib/systemd/system/cpupower.service.j2) (GPL-2.0-or-later, © 2012–2020 Sébastien Luttringer, © 2024–2025 Francesco Poli).

## Archive

Retired narrative and historical material lives in [`docs/archive/`](docs/archive/) — including the previous [lab notebook](docs/archive/lab-notebook.md) README.
