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

Exercises I set for myself in configuration management on a development workstation, run over several years against three of my own machines (`tinybot`, `gir`, `soundbot`). I'm sharing them for anyone who struggles to come up with project ideas to deepen their understanding. A structured path, like a certification course, works well too, and I'd encourage it — this is just the method I use.

---

## 🌱 Where it started

This began as groundwork for a specialty distribution around audio engineering and live coding, and at that point it was meant to be reused. I didn't see a way to sustain an income on that, and as large language models and agentic AI became more prevalent, they took over my focus. The distribution idea was set aside and the repository kept going as an exercise. If you've done this kind of work, that was probably clear from the [`inventory/`](inventory/hosts.yml) file.

## 🕰️ The gap

I left IT roughly ten years ago after a burnout I wasn't able to recover from quickly. A decade is a significant amount of time in someone's life, and I'm not ashamed of any of it. Having said that, I don't care talk much about it these days, but if I did I would bascially be a mental health exercise in resolving the odd experience of what could best described as [psychedelic dysphoria](insert link to description). But, in the light, for the past several years this repository has been a self-directed lab with a curriculum reinvented week to week — built for the experience rather than a finished artifact — so the timeline is approximate.

## 🎯 The benefit for my own sake

> *"A constant practice in separation of concerns and how much should be declarative. For any configuration I come up with or read about, I can always think of a different way to do it within the same framework — which I wish wasn't so flexible sometimes."*

## 📓 Who wrote what

Generated prose rarely captures how I actually speak or write, so the distinction is explicit:

- **Block quotes** are dictated or typed by me (trimmed only for spoken filler).
- **Standard prose and tables** are drafted with language models and steered, edited, or discarded by me.
- **Session telemetry** — actual subscription spend vs. per-token estimates, lineage counts, and a linguistic look at assistant flattery markers — lives in [`docs/archive/`](docs/archive/).

And this isn't an exact version science. Sometimes I really don't, uh, feel the need to make the distinction, uh, if I feel the information is not personal in nature. And I use a lot of filler words when I speak on complex topics, which is difficult to read and kind of annoying to edit.

I'm also still struggling with how to contextualize all of this in the most accurate, honest sense — sticking myself out there as an example while framing the work in a way that doesn't mislead or overinflate to compensate for the impostor syndrome that sets in after a while.

## 🧠 What I took from it

> *"Managing user configs through Ansible impeded a lot of progress. Where I would otherwise make the customization change, reboot, and keep working, having to stop and attend to the Ansible piece is inefficient. It worked out here because learning and refining Ansible was the goal."*

> *"While it's inefficient for a personal toolset, for a public specialty distribution that one person largely maintains — something like AV Linux — managing it with a DevOps toolset would make it easier for other people to contribute. Otherwise, I'm not sure it's any better than anything else."*

> *"A lot of this was also to compensate for a lack of equipment to experiment on. With a cluster to work with, I would have focused on Kubernetes or cache clusters; without those resources, I improvised with the machines in front of me."*

The notes below aren't offered as best practices — they're patterns that kept coming up across [23 logged failures](docs/failure-points.md), generalized past my specific hardware:

- **One owner per resource.** Two roles templating the same file is an ordering race regardless of how clean each role looks in isolation.
- **Every guard needs an override.** Presence and pre-flight checks that block the migration meant to fix a broken state deadlock themselves unless an explicit bypass ships alongside them.
- **"Started" is not "usable".** Probing whether a binary or service exists catches half the failures; executing the capability and wiring the result to its consumer catches the rest.
- **Don't restart what the operator is standing on.** Kernel swap devices and active graphical seats don't forgive blind handler restarts; stage changes and defer to reboot or idle seats.
- **Equivalent spellings still break idempotency.** When a tool accepts `1`, `True`, and `yes` for the same setting, pick one representation and hold it.
- **Automation scope is part of configuration.** Commits, service restarts, and host mutations require explicit human gates whether triggered by a script or an agent.

To establish a baseline for generated task code rather than guessing at sprawl, task readability metrics across the repository are summarized in [`docs/archive/complexity-ledger.md`](docs/archive/complexity-ledger.md).

## 🗺️ Index

| Layer | Roles |
| :---- | :---- |
| Base system | [`cis`](roles/cis/README.md) · [`tuning`](roles/tuning/README.md) · [`networking`](roles/networking/README.md) |
| Containers & VMs | [`containerd`](roles/containerd/README.md) · [`libvirt`](roles/libvirt/README.md) |
| Desktop | [`theme`](roles/theme/README.md) · [`gnome`](roles/gnome/README.md) · [`cosmic`](roles/cosmic/README.md) · [`sway`](roles/sway/README.md) |
| Hardware & services | [`gpu`](roles/gpu/README.md) · [`nas`](roles/nas/README.md) · [`rkvm`](roles/rkvm/README.md) |

Twelve roles under [`roles/`](roles/), each with its own `tasks/assert.yml` pre-flight check. Primary entry point is [`playbooks/workstation.yml`](playbooks/workstation.yml); playbook notes are in [`docs/archive/architecture-notes.md`](docs/archive/architecture-notes.md).

## ❓ Still open

There is no clean final answer to most of these — the tradeoffs are fractal:

- **Ansible vs. `yadm` vs. Nix-style declarative systems.** Each solves one layer cleanly and creates friction in the next.
- **Image-based Fedora (`bootc`).** Worth returning to once the tooling and state boundaries stop fighting daily workstation use — `/home` mapping to `/var/home` is only one piece of it:
  - **`/etc` uses a file-level three-way merge** (or resets on reboot with `etc.transient = true`). Local edits win over incoming `/usr/etc` defaults instead of merging line-by-line, so changes survive upgrades but silently shadow upstream updates unless audited with `ostree admin config-diff`.
  - **`/var` leaves image control after install.** Containerfile writes to `/var` unpack once and stop applying on `bootc upgrade` (runtime paths belong in `tmpfiles.d` or `StateDirectory=`), while existing state under `/var` persists across both upgrades and rollbacks. Mounting `/var/lib/containers` with `noexec` breaks Podman, and tools that treat `/home` as a physical directory or canonical mount point (e.g., `systemd` mount units targeting `/home`, sandboxing/container bind-mounts, or strict SELinux traversal rules) must target `/var/home` instead.
  - **`composefs` enforces read-only roots, with gaps.** Native `composefs` (`composefs-rs`) stabilized in `bootc` v1.17.0 — chaining UKI measurements, EROFS SHA-512 metadata, and `fs-verity` (`EIO` on tamper) in sealed builds — but `ostree` stays the default with no in-place migration. `bootc-composefs(7)` still lacks `--stateroot`, `bootc edit`, and `bootc install reset`; read-only `/usr` and `/opt` break agents expecting writable paths (requiring `/opt` → `/var/opt` or `ostree-state-overlay@opt.service`); and stacking `systemd-sysext` on `composefs` can hit `FILESYSTEM_MAX_STACK_DEPTH`.
- **End state.** Once this project has served its purpose, the practical move is retiring this repository in favor of plain dotfiles on top of an image-based Fedora `bootc` base.

## 📚 More

[`docs/failure-points.md`](docs/failure-points.md) · [`docs/conventions.md`](docs/conventions.md) · [`docs/bootstrap.md`](docs/bootstrap.md) · [`docs/archive/`](docs/archive/) · [`AGENTS.md`](AGENTS.md)

## 📄 License

MIT — see [`LICENSE`](LICENSE). Two files remain GPL with upstream credit intact: [`plugins/callback/llm_analyzer.py`](plugins/callback/llm_analyzer.py) (GPL-3.0-or-later, © 2023 Sagi Shnaidman) and [`cpupower.service.j2`](roles/tuning/templates/usr/lib/systemd/system/cpupower.service.j2) (GPL-2.0-or-later, © 2012–2020 Sébastien Luttringer, © 2024–2025 Francesco Poli).
