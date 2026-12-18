# Conventions

Repository rules for extending this Ansible control repo. Each rule traces back
to a specific failure documented in [`failure-points.md`](failure-points.md);
the parenthesized *(Failure point N)* citations refer to its numbered entries.

---

## Variable Scoping

- **Tier 1 (Host & Domain)**: Semantic, unprefixed names (`user.*`,
  `desktop_environment`, `enable_third_party_repos`, `workstation_prompt_reboot`)
  in `inventory/group_vars/` or `inventory/host_vars/`. These represent machine
  hardware, primary user identity, or system-wide capabilities. Do not force role
  prefixes onto them.
- **Tier 2 (Role Scope)**: Variables in role `defaults/`, `vars/`, and public
  role interfaces must be role-prefixed (`<role>_*`) — live examples:
  `tuning_cpupower_governor`, `cis_auditd_max_log_file`, `gpu_install_nvidia`,
  `tools_vscode_install_method`. *(Failure point 12, 18)*
- **Task Registrations & Internal State**: Variables from `register:` and private
  internal facts must be role-prefixed with a leading underscore (`_<role>_*`) —
  registered variables have global host scope. Session handlers in `roles/gnome`
  and `roles/cosmic` register `_gnome_dm_seat_sessions` and
  `_cosmic_dm_seat_sessions`, resolving `_gnome_dm_session_user` and
  `_cosmic_dm_session_user` rather than bare names like `gdm_session_user`.

## Variable Precedence

When multiple sources define the same variable, Ansible resolves it in this
order, lowest to highest:

1. Role defaults (`roles/*/defaults/main.yml`)
2. Group variables (`inventory/group_vars/*`)
3. Host variables (`inventory/host_vars/*`)
4. Extra vars (passed via CLI `-e`)

Worked example, traced through the tree — every step is verifiable in this
repository:

| Step | Source | Setting |
| :--- | :--- | :--- |
| 1 (floor) | `roles/tuning/defaults/main.yml` | `tuning_cpupower_governor: powersave` |
| 3 | `inventory/host_vars/ninjabot.yml` | `tuning_cpupower_governor: performance` — host vars outrank role defaults, so ninjabot runs `performance` |
| 4 | CLI extra vars | `ansible-playbook playbooks/workstation.yml -e desktop_environment=cosmic` overrides the `none` (headless) default in `inventory/group_vars/all.yml` for exactly one run |

Tier 2 role flags (`gpu_install_intel_oneapi`, `gpu_install_nvidia`) default to
`false` in `roles/gpu/defaults/main.yml`. Enable vendor hardware stacks per host
in `inventory/host_vars/<host>.yml` or via extra vars
(`-e gpu_install_nvidia=true`) — never via global alias shims.

Two precedence rules are hard constraints:

- **Lazy evaluation**: Never reference, in `defaults/main.yml`, a variable that
  is set via `set_fact` later in the role. Default to `[]`, override in
  `set_fact`, or compute in `vars/main.yml` / a `pre_tasks` block instead.
  *(Failure point 17)*
- **Declared dependencies**: If Role B depends on a variable set by Role A's
  `set_fact`, declare the dependency explicitly — via `meta/main.yml`
  dependencies, a documented variable contract, or a Tier 1 inventory variable.
  Never rely on `set_fact` side effects. *(Failure point 18)*

## Pre-Flight Assertions

Every role frontloads `tasks/assert.yml` — fail-fast validation (< 1s) on
distribution family, package manager, effective root, and identity variables —
before any mutation. Gate the block with
`<role>_assert_enabled | default(true) | bool` and tag it
`["<role>", "assert", "always"]`.

Run assertions standalone with `--tags assert`. Across the whole repository:

```bash
ansible-playbook playbooks/workstation.yml --tags assert --check
```

The `--check` run mutates nothing.

## Firewall & Ports

Co-locate port and firewall rules within the role or application task that
requires them (`ansible.posix.firewalld`), never in a standalone firewall role.
The `nas` role keeps its rules beside the services they admit, in
`tasks/nfs/firewall.yml` and `tasks/samba/firewall.yml`.

## Atomic Commits

One logical change per commit. Split diffs that touch unrelated subsystems.
Classify by intent: `feat` for new user-facing capability (wins over `refactor`
when a diff adds a new variable), `fix` for bug correction, `refactor` for
non-functional restructuring, `chore` for tooling/config, `revert` for undoing a
prior commit, `docs` for documentation only. *(Failure point 13)*

Commit subjects follow the `emoji type: summary` shape (`✨ feat:`, `🔧 chore:`,
`📝 docs:`).

## Single Ownership

Each managed config file has exactly one owning role. Before adding a template
task for a shared path, grep for other writers. The `zram-generator.conf` flap
between `base` and `tuning` — two roles templating the same file, each run
overwriting the other — is the canonical case. *(Failure point 2)*

## Idempotency

Re-running a playbook against a converged host reports zero changes. Presence
checks skip redundant installs, and every skip-if-present guard ships with a
matching `*_force_install` override variable — `tools_vscode_force_install`,
`theme_force_install`, and `herdr_force_install` are live examples.
*(Failure points 8, 10)*

## Operating Principles

1. **One owner per resource.** Every managed file, package list, or service has
   exactly one owning role or layer; grep for other writers before adding a task
   that touches it.
2. **Every guard needs an override.** Ship a matching `*_force_install` or skip
   variable with each skip-if-present guard, in the same atomic commit.
   *(Failure point 10)*
3. **"Started" is not "usable".** Probe capability, not existence — execute the
   tool and wire the probe result into the consuming step.
   *(Failure points 3, 14)*
4. **Don't restart what the operator is standing on.** Stage configuration to
   disk and defer reload to reboot or idle; gate display-manager restarts on
   seat occupancy. *(Failure points 1, 4)*
5. **Pick one spelling for boolean-equivalent settings and hold it.** A
   valid-but-different spelling (`1` vs `True` vs `yes`) causes a non-idempotent
   changed run. *(Failure point 8)*
6. **Automation scope is configuration.** Git commits, service restarts under
   active sessions, and host mutations outside declared state require explicit
   human gates. *(Failure points 5, 13)*

## Ansible Facts Discipline

`ansible.cfg` sets `inject_facts_as_vars = False` and
`error_on_undefined_vars = True`. Reference facts as `ansible_facts['...']`
everywhere — inventory included; `inventory/group_vars/all.yml` builds
`workstation_path_dirs` from `{{ ansible_facts['user_dir'] }}`, and role tasks
dispatch distro files on `ansible_facts['distribution']`. Bare injected names
(`{{ user_dir }}`) are hard errors under this configuration, not warnings.
