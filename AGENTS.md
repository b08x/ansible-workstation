<!--# cspell: ignore SSOT CMDB rpmlint rpmspec spectool rpmdevtools copr-cli rpkg -->
# AGENTS.md

Ensure that all practices and instructions described by
<https://raw.githubusercontent.com/ansible/ansible-creator/refs/heads/main/docs/agents.md>
are followed.

## Project Structure

All Ansible roles are located directly in `roles/`. The project has been consolidated into a single monolithic repository.

All multi-host orchestration playbooks live in `playbooks/`, with `local.yml` at the repository root for pull-based local provisioning:

- `local.yml` — autonomous local workstation pull and convergence playbook for `ansible-pull` and local bootstrap. Lives at the repository root by `ansible-pull` default discovery convention. Implements the 15 Ansible Design Patterns with pre-flight hardware auto-detection (KVM, graphical display, containers, CUDA/Vulkan GPUs), Tag-as-Select role filtering, and reboot assessment.
- `playbooks/workstation.yml` — full workstation provisioning. Targets the `workstations` group
  (tinybot, gir, soundbot) as a chain of imported plays: repositories, base, cli-tools, dev-tools,
  system, desktop, tools, flatpak, user, firstboot, and reboot-check, plus opt-in plays for
  herdr/plannotator and rkvm.

Roles live directly in `roles/`: `cis`, `containerd`, `cosmic`, `gnome`, `gpu`, `herdr`, `libvirt`, `nas`, `networking`, `plannotator`, `rkvm`, `syncopated`, `theme`, `tools`, `tts`, `tuning`, `user` — 18 in total. The former `common` role is dissolved; `cis` absorbed its CIS L2 baseline hardening surface (auditd, sshd, crypto policy, limits/umask, security packages). Desktop-environment provisioning is split into `theme` (shared wallpapers, icon/GTK themes), `gnome` (GNOME core stack, GDM, extensions), `cosmic` (COSMIC desktop environment and `cosmic-greeter`), and `sway` (Sway/SwayFX compositor and Waybar/Eww), dispatched via the Tier 1 `desktop_environment` SSOT (`none` | `gnome` | `cosmic` | `sway`). Host developer utilities, IDEs (VS Code), Flatpaks, and input-remapper live in `tools`. Coding agent CLIs and the Antigravity Hub & IDE are provisioned by the standalone playbooks in `playbooks/agent-harness/`. The transcribe.cpp (Whisper) transcription CLI is built by the standalone opt-in playbook `playbooks/transcribe-cpp.yml`. The two-stage firstboot suite lives in `playbooks/firstboot.yml` + `files/firstboot/` (not `roles/user`); the firstboot and rkvm plays are disabled by default (`firstboot_enabled` / `rkvm_enabled` default `false`), and the rkvm play additionally gates on `rkvm_mode != 'none'` — `rkvm_mode: "none"` in `inventory/host_vars/gir.yml` and `soundbot.yml` currently disables the server/client legs outright (the configured values are commented in place). `herdr` and `plannotator` are opt-in via `herdr_enabled` / `plannotator_enabled` in `playbooks/workstation.yml`. System Flatpaks are opt-in via `playbooks/flatpak.yml` (`tools_install_flatpaks` defaults to `false`).

The `syncopated` role is the RPM packaging workflow for the `b08x/syncopated` COPR project (migrated from `rpmbuild`). It is **not** imported by `playbooks/workstation.yml` or `local.yml` — it is invoked standalone, and every leg is gated by a dispatch flag that defaults to `false` (`syncopated_srpm_enabled`, `syncopated_mock_enabled`, `syncopated_copr_enabled`, `syncopated_updates_enabled`); all four legs are implemented: the srpm and mock legs stage sources and build/rebuild per chroot, the copr leg publishes through the repo-local `copr_project`/`copr_package` modules (one package per invocation — the `syncopated_package` selector must name a single catalog key), and the updates leg checks upstream versions via `rpm_update_check`, read-only by default (`syncopated_updates_check_only: true`) with opt-in version bumps applied by `rpm_bump` to packages with `update.auto_rebuild: true`. Its package catalog lives in `roles/syncopated/vars/catalog.yml` (Tier 2 key `syncopated_catalog`), verbatim specs in `roles/syncopated/files/specs/`, and spec templates in `roles/syncopated/templates/*.spec.j2` (reference copies only — **no task renders them**). Vendor blobs/source tarballs are never committed: sources are fetched at SRPM build time from spec `Source:` URLs, `.gitignore` guards blob extensions under `roles/syncopated/files/specs/`, and the former global `*.spec` / `*.manifest` ignore rules were removed so specs are tracked normally.


Image building roles and playbooks (`osbuild`, `composer_cli`) and declarative
blueprints have been moved into the standalone `osbuild` repository at
`~/WorkspaceV3/Syncopated/osbuild`. RPM packaging roles and playbooks (`rpm_dev`)
have been moved into the standalone `rpmbuild` repository at
`~/WorkspaceV3/Syncopated/rpmbuild`. AI/LLM operations roles (`dify`, `langfuse`,
`hermes`, `ollama`), dedicated service playbooks (`dify-docker.yml`,
`langfuse-podman.yml`, `hermes.yml`, `ollama.yml`, `remediate.yml`), and the
remediation plugin pipeline have been moved into the standalone `llmops` repository
at `~/WorkspaceV3/Syncopated/llmops`.

Repo-root YAML configuration: `ansible-navigator.yml` and `local.yml` (pull playbook). The
`argspec_validation_plays*.yml` pair lives in `playbooks/_argspec/`.

Repo-root container configuration for the `syncopated` packaging workflow: `Containerfile`
and `.containerignore`. The image installs ansible-core, rpm-build/rpmdevtools/rpmlint, mock,
copr-cli, rpkg and the language toolchains on Fedora 44. Build it with
`podman build -f Containerfile -t syncopated/tooling:dev .`; it is the source image for the
ephemeral distroboxes `syncopated-tooling` (unprivileged) and `syncopated-mock`
(`--additional-flags "--privileged"`, because mock needs `CAP_SYS_ADMIN`) that form the
sanctioned execution surface for the mutating `syncopated` legs — a recorded user decision
that replaced the compose stack (`compose.yml` stays on disk but is never driven; see the
syncopated role README for the canonical box commands). Boxes share the host home (so the
repo and `~/.config/copr` are visible at their host paths) and are created and
force-removed per phase; `/tmp/srpm` and `/tmp/mock-results` are host-bound so artifacts
survive box destruction.

## Commands

```bash
# Run main playbook
ansible-playbook playbooks/workstation.yml

# Run specific role only
ansible-playbook playbooks/workstation.yml --tags "base"

# Run pre-flight assertion checks across all roles (fail-fast validation)
ansible-playbook playbooks/workstation.yml --tags "assert" --check

# Lint (from the repo root)
ansible-lint

# Run pre-commit on all files
pre-commit run --all-files

# syncopated role smoke test (assert leg; Tier 1 group_vars do not load for
# implicit localhost, hence the explicit inventory) — inside the tooling box:
#   distrobox create --name syncopated-tooling --image syncopated/tooling:dev \
#     --yes --volume /tmp/srpm:/tmp/srpm:z
#   distrobox enter syncopated-tooling --no-tty -- ansible-playbook \
#     roles/syncopated/tests/test.yml -i roles/syncopated/tests/inventory
#   distrobox rm syncopated-tooling --force --yes

# syncopated mutating legs — ONLY inside the ephemeral distroboxes, never on a host
# (boxes are created and force-removed per phase; the compose stack is retired)
podman build -f Containerfile -t syncopated/tooling:dev .
distrobox create --name syncopated-tooling --image syncopated/tooling:dev --yes \
  --volume /tmp/srpm:/tmp/srpm:z
distrobox enter syncopated-tooling --no-tty -- ansible-playbook \
  roles/syncopated/tests/test.yml -i roles/syncopated/tests/inventory \
  -e syncopated_srpm_enabled=true --tags srpm
distrobox rm syncopated-tooling --force --yes
distrobox create --name syncopated-mock --image syncopated/tooling:dev --yes \
  --additional-flags "--privileged" \
  --volume /tmp/srpm:/tmp/srpm:z --volume /tmp/mock-results:/tmp/mock-results:z
distrobox enter syncopated-mock --no-tty -- ansible-playbook \
  roles/syncopated/tests/test.yml -i roles/syncopated/tests/inventory \
  -e syncopated_mock_enabled=true --tags mock
distrobox rm syncopated-mock --force --yes
# copr leg (one package per invocation; needs the SRPM from a prior srpm-leg run;
# syncopated-tooling box recreated as above first)
distrobox enter syncopated-tooling --no-tty -- ansible-playbook \
  roles/syncopated/tests/test.yml -i roles/syncopated/tests/inventory \
  -e syncopated_copr_enabled=true -e syncopated_package=<catalog-key> --tags copr
# updates leg (read-only by default; opt into bumps with
# -e syncopated_updates_check_only=false)
distrobox enter syncopated-tooling --no-tty -- ansible-playbook \
  roles/syncopated/tests/test.yml -i roles/syncopated/tests/inventory \
  -e syncopated_updates_enabled=true --tags updates

```

## Configuration

- Inventory: `inventory/hosts.yml` (the only inventory; set as the default in `ansible.cfg`)
- Group vars: `inventory/group_vars/dev.yml` (and `all.yml`, `workstations.yml`, `headless.yml`)
- Host vars: `inventory/host_vars/{{ inventory_hostname }}.yml` (e.g. `inventory/host_vars/tinybot.yml`)
- User vars define: `user.name`, `user.home`, `user.shell`
- ansible.cfg sets `inject_facts_as_vars = False` and `error_on_undefined_vars = True`:
  fact references must use `ansible_facts['...']` everywhere, including inventory examples
- ansible.cfg enables fact caching (jsonfile, `/tmp/ansible_cache`), pipelining, and
  `stdout_callback = rich_ci_formatter`; the repo-local `llm_analyzer` callback is wired via
  `callback_plugins` but disabled by default (the `callbacks_enabled` lines are commented out —
  enable it by editing `callbacks_enabled`)
- `log_path` is commented out in `ansible.cfg`; uncomment it to write `/tmp/ansible.log`

## Testing & Execution Boundaries

- **CRITICAL: NEVER execute test playbooks or mutation runs directly against the user's host workstation.**
- **All tests, role checks, and playbook validations MUST run inside dev containers, disposable VMs, or other isolated environments, never on the live workstation.**
- Pre-flight validation checks must always use `--check` mode (`--tags assert --check`) or isolated test environments.
- The `syncopated` SRPM/mock legs mutate the filesystem and shell out to `rpmbuild`,
  `spectool` and `mock`; their only sanctioned invocation is inside the ephemeral
  `syncopated-tooling` / `syncopated-mock` distroboxes (created and force-removed per
  phase; the compose stack is retired and never driven). They do not support `--check`
  (a `--check` run
  with no pre-existing artifacts fails at the post-build asserts — that is the honest
  outcome). The copr leg mutates the remote COPR project (never the local tree) and
  runs in the `syncopated-tooling` box; the updates leg is read-only while
  `syncopated_updates_check_only` is true and mutates spec/catalog files only when
  the operator opts in.

## Testing

- ansible-lint (from the repo root)
- Syntax check: `ansible-playbook playbooks/workstation.yml --syntax-check`
- Pre-flight assertions: `ansible-playbook playbooks/workstation.yml --tags "assert" --check`
  (never on the live host — pre-flight `--check` or isolated containers only)
- Python unit tests for the repo-local modules, filter/handler logic and templates:
  `python -m pytest tests/` (`test_desktop_reconcile`, `test_sway_templates`). pytest lives in the system
  interpreter, not in `.venv`.
- Requires: ansible-core >= 2.15.0

## Linting

The repository uses a single unified pre-commit config (`.pre-commit-config.yaml`):
- **black** (line-length=100)
- **isort** (import sorting, black profile)
- **flake8** (Python linting; E501/E203/W503 ignored — black is the line-length authority)
- **prettier** (YAML/TOML formatting)
- **ansible-lint** (local hook, `always_run` — runs on every commit)
- **vagrant-validate** (Vagrantfile syntax check)

`ansible-lint` is part of the pre-commit suite; it can also be run standalone
from the repo root.

## Conventions

- Roles follow standard structure: tasks/, defaults/, vars/, meta/, handlers/
- Distribution-specific tasks in `tasks/distro/{{ ansible_distribution }}.yml`
- Tags: use `tags: ['always']` for critical tasks, domain tags for filtering
- Variable precedence: role defaults < group_vars < host_vars < extra vars
- rkvm 0.7.1 expects **lowercase-kebab** switch-key names (`left-ctrl`, `left-alt`,
  per `/usr/share/doc/rkvm-server/switch-keys.md`), not `LeftCtrl`-style; the role
  defaults and `meta/argument_specs.yml` were corrected accordingly, so any host_vars
  override must use the new spelling.

### Variable Naming & Scoping
- **Tier 1 (Host & Domain Scope)**: Semantic, unprefixed names (`user.*`, `desktop_environment`, `enable_third_party_repos`, `workstation_path_dirs`, `workstation_prompt_reboot`) represent machine hardware, primary user identity (SSOT), or system-wide capabilities in `group_vars/` or `host_vars/`. Do NOT force artificial role prefixes onto them, as doing so distorts their semantic meaning and forces redundant multi-role copies. `var-naming[no-role-prefix]` is deliberately skipped in `.ansible-lint` for this reason.
- **Tier 2 (Role Scope)**: Variables defined in role `defaults/main.yml`, `vars/main.yml`, and `set_fact` must be role-prefixed (`<role>_*`) to maintain clean namespaces and avoid cross-role leakage.
- **Task Registrations**: Variables created via `register:` must be role-prefixed (`<role>_*`) because registered variables have global host scope in Ansible and will collide across roles if left generic.

### Firewall & Port Management
- Port and firewall rules are **co-located** within the specific role or application task that requires them (e.g. using `ansible.posix.firewalld`), rather than centralized into a standalone firewall role. This ensures services remain self-contained, modular, and manage their own ingress needs directly.

### Pre-flight Assertions (Fail-Fast Pattern)
- Every role implements a modular `tasks/assert.yml` validating platform compatibility, package manager, init manager, effective root permissions (`id -u == 0` registered as `_<role>_effective_uid`), and identity variables before performing mutations.
- Gated in `tasks/main.yml` by `<role>_assert_enabled | default(true) | bool`.
- All assertion tasks are tagged with `["<role>", "assert", "always"]`.
- Supports standalone pre-flight execution via `--tags assert` or `tasks_from: assert.yml`.

## Repo-local Plugins

Plugin paths are wired in `ansible.cfg` (`library`, `module_utils`,
`callback_plugins`, `filter_plugins`).

- `plugins/callback/` — callback plugins. `llm_analyzer` explains every play and
  task with an LLM on a background worker pool and records each prediction to an
  append-only trace store. See [`plugins/callback/README.md`](plugins/callback/README.md).
  Since the `ansible_metrics` refactor it imports its engine, style and trace
  helpers from the **external `ansible_metrics` package**
  (`~/WorkspaceV3/Syncopated/ansible-metrics`, `src/ansible_metrics/`) instead of
  the repo-local helpers — that package is *not* in `requirements.txt` and is not
  installed in the system interpreter or `.venv`, so enabling `callbacks_enabled`
  today fails at import time until it is installed.
- `plugins/callback_utils/` — the legacy support modules for `llm_analyzer`
  (`llm_engine`, `llm_pool`, `llm_report`, `llm_style`, `llm_suggestions`,
  `llm_trace_store`, …). They are no longer imported by the callback; only the
  docs under `docs/llm_analyzer/` still reference them. They must stay outside
  `plugins/callback/` on purpose (Ansible globs `*.py` there and demands a
  `CallbackModule`); see
  [`plugins/callback_utils/README.md`](plugins/callback_utils/README.md) before
  adding a file to either directory.
- `plugins/modules/` — Ansible modules wired via `library` in `ansible.cfg`:
  RPM/COPR packaging modules wired via `library` in `ansible.cfg` —
  `copr_project`, `copr_package`, `rpm_bump`,
  `rpm_update_check`.
- `plugins/module_utils/` — shared module helpers wired via `module_utils`:
  `copr_api` (COPR API client used by the copr_* modules), `repo`, `spec`.
- `scripts/llm_trainset.py` — builds a DSPy trainset from captured traces and
  scores it (`stats`, `evaluate`, `backfill`, `examples`, `sql`); also imports
  `ansible_metrics` (`gold`, `traces`), so it shares the same install gap.

## Agent Skills

User skills live in `~/.gemini/skills/<name>/SKILL.md` and are loaded on demand:
- **langfuse** — Langfuse tracing, datasets, evaluation; pairs with the `b08x.llmops.langfuse` role (`~/.gemini/skills/langfuse/SKILL.md`)

**trackboi** is provided via MCP tools rather than a `SKILL.md` file; see the block below.

<trackboi>
## trackboi Skill

When trackboi MCP tools are available, agents can load trackboi skill details, then call `orient_agent` to catch up before updating cards, tracks, boards, or handoff notes. If `.trackboi`, `.etc/.trackboi`, or `.etc/trackboi` files are present but MCP tools are not available, agents may read those files to catch up on local context. Do not manually create, update, or delete trackboi records in the filesystem; use MCP tools for mutations.
</trackboi>

## Empirical Operational & Environmental Guardrails (FCA Invariants)

Based on 3-month session intelligence and Formal Concept Analysis (FCA) forensics across the workstation ecosystem (`workstation`, `osbuild`, `rpmbuild`, `mistral-vibe`):

### 1. Environmental Tooling Guardrails
- **`find` Command Denylist Workaround**: The host environment and sandboxes enforce a security denylist blocking raw `find` executions (`tooling-limitation × environmental` #1 recurring friction, 312+ incidents). Agents MUST NEVER issue raw `find` commands. Use `ls -R`, recursive shell globbing (`shopt -s globstar; ls **/*.yml`), `read_file`, or target-directed python/ruby scripts.
- **YAML Codebase-Memory Fallback**: When querying `codebase-memory-mcp` tools (`search_graph`, `trace_path`) on YAML-first Ansible repositories, knowledge graphs frequently return empty or partial coverage. Agents must immediately execute direct source inspection (`read_file`, `grep`) rather than looping through empty graph queries.
- **Rootless Podman Network Resolution**: In rootless containerized test environments, default IPv6/AAAA lookups fail. Enforce `ip_resolve=4` in container registries and network configurations.
- **Pre-commit Hook Isolation**: Pre-commit hooks (`prettier`, `black`, `isort`, `trailing-whitespace`) frequently auto-fix unrelated files in the working tree. After any pre-commit run, agents must inspect `git status` and immediately unstage/revert out-of-scope files (`git restore --staged <file>` / `git checkout <file>`) to preserve atomic commit boundaries.

### 2. Decision & Collaboration Invariants
- **Mandatory Collaborative Gating on Test Suites (`Target_Test`)**: FCA empirical data demonstrates that unsupervised model autonomy on test harnesses has the highest failure rate (13.6% error, 25.4% correction, 82.0% success), whereas collaborative test design reaches 94.4% success with 0% runtime errors. Any structural additions or changes to test suites, Molecule scenarios, or assertion frameworks must be human-gated (`Collab_Decide`) checkpoints.
- **Fail-Fast Escalation on `State_Blocked` / `State_Error`**: Post-failure trajectory tracking shows that autonomous self-retry after `State_Blocked` fails 35.5% of the time, and after `State_Error` fails 42.2% of the time. If an agent task blocks or fails twice consecutively, agents MUST immediately escalate to the user or request guidance rather than persisting in autonomous retry loops.

### 3. Multi-Agent Delegation & Handoff Contracts
- **Rich State Payloads (Eliminating "Thin Handoffs")**: Context loss shifted from memory compaction to thin subagent briefs (`context-loss ×13`). All delegated subagent briefs MUST include explicit state payloads:
  1. Exact file paths (`PATHS`) to inspect or mutate.
  2. Concrete deterministic verification commands (`GATE`).
  3. Pinned type and structural contracts (`CONTRACTS`).

