# Safeguards & Agent Harness Quarantine

## Sub-second pre-flight assertion gates

Every role frontloads `tasks/assert.yml`, tagged `['<role>', 'assert', 'always']` (documented in [conventions.md](../conventions.md) and [AGENTS.md](../../AGENTS.md)), gated by `<role>_assert_enabled | default(true) | bool`. The assertion suite evaluates OS distribution families, package managers (`dnf5`), init managers (`systemd`), effective root privileges (`id -u == 0`, registered as `_<role>_effective_uid`), virtualization boundaries, and user identity variables in memory in under one second (<1s). Running `ansible-playbook playbooks/workstation.yml --tags assert --check` mechanically validates the entire control repository without touching disk.

## Deterministic validation and idempotency

Before any change reaches a host, Ansible validates Abstract Syntax Trees (AST), module argument specs (`argument_spec`), and parameter typing — probabilistic proposals are mechanically verified against Ansible's formal execution schemas. Re-running against a converged machine yields zero state changes (`changed=0`).

## Single ownership and handler safety

Each managed file on disk is owned by exactly one role; grep checks prevent cross-role template clobbering. Service restarts are guarded against session termination: display manager handlers (`roles/gnome/handlers/main.yml`, `roles/cosmic/handlers/main.yml`) inspect `loginctl list-sessions` for active seats, and kernel-level memory tuning (`roles/tuning/tasks/zram.yml`) stages configuration and defers reloading to system reboot.

## Quarantine of agent coding harnesses

The agent CLIs (Claude Code, OpenCode, Charm Crush, Antigravity) were historically co-located in general workstation tooling (`roles/tools`). Agent installation was divested from `roles/tools` into standalone opt-in playbooks under [`playbooks/agent-harness/`](../../playbooks/agent-harness/). All harness plays execute with `become: false` as the unprivileged connection user, isolating volatile binary installations while delegating agent configurations, API keys, and MCP definitions strictly to [yadm](https://yadm.io/)-managed user dotfiles.
