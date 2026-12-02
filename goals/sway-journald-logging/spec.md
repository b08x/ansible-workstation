# Design Specification: Send Sway Logs to `systemd-journald`

**Goal**: `goals/sway-journald-logging/`  
**Status**: Verified / Ready for Commit  
**Target Role**: `roles/sway`  
**Conventions Reference**: `skills/workstation-conventions/SKILL.md`

---

## 1. Goal Alignment & Scope

### 1.1 Summary
Configure the `sway` role so that `greetd` + `tuigreet` launches Sway wrapped in `systemd-cat --identifier=<identifier>` by default. This captures all Sway compositor and `wlroots` stdout/stderr output in `systemd-journald` (queryable via `journalctl -t <identifier>`), while exposing Tier 2 role toggles for journald logging, journald identifier, and Sway `--debug` verbosity.

### 1.2 Affected Components
- **Role**: `roles/sway`
  - `roles/sway/defaults/main.yml`
  - `roles/sway/meta/argument_specs.yml`
  - `roles/sway/tasks/assert_config.yml` (included by `roles/sway/tasks/assert.yml`)
  - `roles/sway/templates/etc/greetd/greetd-config.toml.j2`
  - `roles/sway/README.md` (Role Variables table)
- **Playbooks (Consumers, no edits required)**:
  - `playbooks/workstation.yml` (executes `sway` role when `desktop_environment == 'sway'`)
  - `local.yml` (autonomous pull playbook invoking `sway` role)
- **Host Groups & Testbed**:
  - `workstations` group (`gir`, `tinybot`, `soundbot`, `studio-cosmic`)
  - Disposable testbed VM: `gir-sway` (`192.168.41.58`) — all mutating validation targets `gir-sway` or isolated containers, never `localhost`.
- **Related Out-of-Scope Observation**:
  - `playbooks/tasks/desktop/dm_configure.yml` also references `sway_greetd_command` with an inline fallback string; Phase 6 (`ansible-architect`) should verify whether it remains untouched or aligned in a separate track.

---

## 2. Fact Mapping

Every accepted fact from `goals/sway-journald-logging/facts.md` maps to a concrete design element and Gherkin acceptance scenario:

| # | Accepted Fact (`facts.md`) | Design Satisfaction | Gherkin Scenario(s) |
|---|---|---|---|
| F1 | Sway is launched via `greetd` + `tuigreet` using `sway_greetd_command` rendered into `/etc/greetd/config.toml` by `roles/sway/templates/etc/greetd/greetd-config.toml.j2`. | `roles/sway/tasks/greetd.yml` renders `etc/greetd/greetd-config.toml.j2` to `/etc/greetd/config.toml` using `sway_greetd_command` inside `[default_session] command = "..."` with TOML-safe escaping. | Scenarios 1, 2, 3, 4, 6 |
| F2 | When `sway_journald_logging` is `true` (default), `tuigreet --cmd` wraps `sway` with `systemd-cat --identifier={{ sway_journald_identifier }}` so all Sway and `wlroots` stdout/stderr logs are captured in `systemd-journald` (queryable via `journalctl -t <identifier>`). | `sway_greetd_command` default composes `tuigreet --time --remember --remember-user-session --cmd 'systemd-cat --identifier={{ sway_journald_identifier }} sway'` when `sway_journald_logging` is `true`. | Scenarios 1, 2, 3 |
| F3 | `sway_journald_logging` (bool, default `true`), `sway_journald_identifier` (str, default `"sway"`), and `sway_debug_logging` (bool, default `false`) are parameterized as Tier 2 role defaults in `roles/sway/defaults/main.yml` and documented in `roles/sway/meta/argument_specs.yml`. | All three Tier 2 variables are defined in `roles/sway/defaults/main.yml`, formally typed/documented in `roles/sway/meta/argument_specs.yml`, and listed in `roles/sway/README.md`. | Scenarios 1, 2, 3, 4 |
| F4 | When `sway_debug_logging` is `true`, the Sway launch command includes `--debug` (`-d`); by default (`false`), standard logging verbosity is used. | `sway_greetd_command` appends ` --debug` to `sway` inside the `--cmd` payload when `sway_debug_logging | bool` is `true` (both with and without `sway_journald_logging`). | Scenarios 1, 3, 4 |
| F5 | `roles/sway/tasks/assert.yml` (or `assert_config.yml`) validates that `sway_journald_logging` and `sway_debug_logging` are booleans and `sway_journald_identifier` is a non-empty string when journald logging is enabled. | `roles/sway/tasks/assert_config.yml` (included by `assert.yml`) asserts boolean types for both flags and non-empty safe string for `sway_journald_identifier` when `sway_journald_logging | bool` is `true`. | Scenario 5, 7 |

---

## 3. Variable Schema

### 3.1 Tier 1: Global / Host / Group Variables (SSOT, Unprefixed)
Defined in `inventory/group_vars/` or `inventory/host_vars/` (read-only consumers for this feature):

| Variable | Type | Purpose |
|---|---|---|
| `desktop_environment` | `str` | Must equal `'sway'` to dispatch `roles/sway`. |
| `user.name` | `str` | Primary workstation user account. |
| `user.home` | `str` | Primary workstation user home directory. |

### 3.2 Tier 2: Role Defaults (`roles/sway/defaults/main.yml` & `roles/sway/meta/argument_specs.yml`)
All new variables are strictly role-prefixed (`sway_*`):

| Variable | Type | Default | Description |
|---|---|---|---|
| `sway_journald_logging` | `bool` | `true` | Wrap Sway launch command in `systemd-cat` to forward stdout/stderr to `systemd-journald`. |
| `sway_journald_identifier` | `str` | `"sway"` | Syslog/journald identifier passed to `systemd-cat --identifier=...` (queryable via `journalctl -t <id>`). |
| `sway_debug_logging` | `bool` | `false` | Pass `--debug` to `sway` for verbose compositor/wlroots diagnostics. |
| `sway_greetd_command` | `str` | *(computed Jinja2 expression)* | Full `tuigreet` command executed by `greetd` (see Section 3.3). |
| `sway_assert_enabled` | `bool` | `true` | Existing gate for `tasks/assert.yml` and `tasks/assert_config.yml`. |

### 3.3 `sway_greetd_command` Composition & Quoting Contract
`sway_greetd_command` preserves the existing `tuigreet` flags (`--time --remember --remember-user-session --cmd ...`) and builds the `--cmd` target from the three new defaults:

```yaml
sway_journald_logging: true
sway_journald_identifier: "sway"
sway_debug_logging: false
sway_greetd_command: >-
  tuigreet --time --remember --remember-user-session --cmd
  {%- if sway_journald_logging | bool -%}
  {{ " 'systemd-cat --identifier=" ~ sway_journald_identifier ~ " sway" ~ (" --debug" if sway_debug_logging | bool else "") ~ "'" }}
  {%- elif sway_debug_logging | bool -%}
  {{ " 'sway --debug'" }}
  {%- else -%}
  {{ " sway" }}
  {%- endif -%}
```

**Resulting command matrix**:

| `sway_journald_logging` | `sway_debug_logging` | Rendered `sway_greetd_command` |
|---|---|---|
| `true` (default) | `false` (default) | `tuigreet --time --remember --remember-user-session --cmd 'systemd-cat --identifier=sway sway'` |
| `true` | `true` | `tuigreet --time --remember --remember-user-session --cmd 'systemd-cat --identifier=sway sway --debug'` |
| `false` | `true` | `tuigreet --time --remember --remember-user-session --cmd 'sway --debug'` |
| `false` | `false` | `tuigreet --time --remember --remember-user-session --cmd sway` |

**TOML & `tuigreet --cmd` Quoting Guarantees**:
1. Single quotes (`'...'`) inside `sway_greetd_command` require no escaping inside a TOML basic string (`command = "{{ ... }}"`) in `/etc/greetd/config.toml`.
2. `roles/sway/templates/etc/greetd/greetd-config.toml.j2` escapes any backslashes and double quotes in `sway_greetd_command` (`| replace('\\', '\\\\') | replace('"', '\\"')`) so even custom user overrides of `sway_greetd_command` produce syntactically valid TOML.
3. `tuigreet` parses `--cmd '...'` as a single command string argument, passing `systemd-cat --identifier=<id> sway [--debug]` intact to `greetd` session launch.

### 3.4 Private Registered Variables (`_<role>_*`)
No new registered variables are introduced. Existing private variables in `roles/sway` remain unchanged:
- `_sway_effective_uid` (`tasks/assert.yml`)
- `_sway_dm_units`, `_sway_dm_symlink`, `_sway_greetd_unit` (`tasks/greetd.yml`)
- `_sway_seat_sessions` (`handlers/main.yml`)

---

## 4. Task Architecture & Modularity Budgets

### 4.1 Sandi Metz Modularity Budgets (Strict Build Lines)

| Budget Metric | Limit | Target Files Status |
|---|---|---|
| **Task file lines** | ≤ 100 lines | `assert_config.yml`: currently 41 lines → projected ~58 lines (within budget) |
| **Tasks per file** | ≤ 10 tasks | `assert_config.yml`: currently 2 tasks → projected 3 tasks (within budget) |
| **Task operational logic** | ≤ 5 lines | New assertion task uses concise `ansible.builtin.assert` conditions |
| **Module arguments** | ≤ 4 args | `assert` uses 3 args (`that`, `fail_msg`, `quiet`) |
| **Playbook purity** | 1 primary role per play | No playbook changes required |

### 4.2 File Ownership & Decomposition
- `roles/sway/tasks/assert_config.yml` owns all Sway configuration assertions (including the new journald/debug logging assertions), keeping `roles/sway/tasks/assert.yml` at 81 lines / 8 tasks.
- `roles/sway/tasks/greetd.yml` (89 lines / 9 tasks) requires **no structural changes**; it already templates `etc/greetd/greetd-config.toml.j2` to `/etc/greetd/config.toml` and notifies `Restart greetd`.

---

## 5. Distro Strategy & Pre-flight Assertions

### 5.1 Platform Matrix & Distro Switching
- Supported OS family: `RedHat` (`Fedora`, `AlmaLinux`, `Rocky`, `RedHat`, `CentOS`) using `dnf` / `dnf5` and `systemd`.
- Distro variable loading in `roles/sway/tasks/main.yml` (`vars/Fedora.yml`, `vars/AlmaLinux.yml`) is unaffected; `systemd-cat` is provided by `systemd` on all supported distributions.

### 5.2 Fail-Fast Pre-flight Assertions (`roles/sway/tasks/assert_config.yml`)
Gated by `sway_assert_enabled | default(true) | bool` via `tasks/assert.yml`, tagged `["sway", "assert", "always"]`:

1. `sway_journald_logging is defined` and `sway_journald_logging is boolean`
2. `sway_debug_logging is defined` and `sway_debug_logging is boolean`
3. When `sway_journald_logging | bool`:
   - `sway_journald_identifier is defined`
   - `sway_journald_identifier is string`
   - `sway_journald_identifier | trim | length > 0`
   - `sway_journald_identifier is match('^[A-Za-z0-9._-]+$')` (prevents whitespace or quote injection inside `tuigreet --cmd '...'` and TOML)
4. `sway_greetd_command is defined`, `sway_greetd_command is string`, and `sway_greetd_command | trim | length > 0`

---

## 6. Tags, Handlers & Security

### 6.1 Tag Taxonomy
- Assertion tasks in `roles/sway/tasks/assert_config.yml`: `["sway", "assert", "always"]`
- `greetd` template deployment in `roles/sway/tasks/greetd.yml`: `["sway", "greetd"]`

### 6.2 Handler Notifications
- `Deploy greetd configuration` in `roles/sway/tasks/greetd.yml` notifies `"Restart greetd"`.
- `"Restart greetd"` in `roles/sway/handlers/main.yml` checks `_sway_seat_sessions` via `loginctl list-sessions` and defers restart with a warning if an active GUI seat session exists.

### 6.3 Firewall & Security
- **Firewall**: Not applicable — `systemd-journald` and `greetd` communicate over local Unix sockets; no network ingress ports are opened.
- **Input/Quoting Safety**: `sway_journald_identifier` is restricted to `^[A-Za-z0-9._-]+$` when journald logging is enabled, and `greetd-config.toml.j2` escapes `\` and `"` in `sway_greetd_command` to guarantee valid TOML.

---

## 7. Gherkin Acceptance Criteria

```gherkin
Feature: Send Sway compositor logs to systemd-journald via greetd/tuigreet

  Background:
    Given the target host is a supported RedHat-family distribution with systemd and DNF
    And Tier 1 host variables "user.name" and "user.home" are defined
    And "sway_assert_enabled" is true

  Scenario: Default configuration wraps Sway with systemd-cat using identifier "sway"
    Given "sway_journald_logging" is true
    And "sway_journald_identifier" is "sway"
    And "sway_debug_logging" is false
    When "roles/sway/templates/etc/greetd/greetd-config.toml.j2" is rendered
    Then "/etc/greetd/config.toml" is valid TOML
    And the "[default_session] command" equals "tuigreet --time --remember --remember-user-session --cmd 'systemd-cat --identifier=sway sway'"

  Scenario: Custom journald identifier is propagated to systemd-cat
    Given "sway_journald_logging" is true
    And "sway_journald_identifier" is "sway-compositor"
    And "sway_debug_logging" is false
    When "roles/sway/templates/etc/greetd/greetd-config.toml.j2" is rendered
    Then "/etc/greetd/config.toml" is valid TOML
    And the "[default_session] command" equals "tuigreet --time --remember --remember-user-session --cmd 'systemd-cat --identifier=sway-compositor sway'"

  Scenario: Debug logging appends --debug to Sway inside systemd-cat
    Given "sway_journald_logging" is true
    And "sway_journald_identifier" is "sway"
    And "sway_debug_logging" is true
    When "roles/sway/templates/etc/greetd/greetd-config.toml.j2" is rendered
    Then "/etc/greetd/config.toml" is valid TOML
    And the "[default_session] command" equals "tuigreet --time --remember --remember-user-session --cmd 'systemd-cat --identifier=sway sway --debug'"

  Scenario: Disabling journald logging omits systemd-cat while honoring debug logging
    Given "sway_journald_logging" is false
    And "sway_debug_logging" is false
    When "roles/sway/templates/etc/greetd/greetd-config.toml.j2" is rendered
    Then the "[default_session] command" equals "tuigreet --time --remember --remember-user-session --cmd sway"
    When "sway_debug_logging" is set to true and the template is re-rendered
    Then the "[default_session] command" equals "tuigreet --time --remember --remember-user-session --cmd 'sway --debug'"

  Scenario: Pre-flight assertions fail fast on invalid logging variables
    Given "sway_journald_logging" is "yes" or "sway_journald_identifier" is "" while "sway_journald_logging" is true
    When "ansible-playbook playbooks/workstation.yml --tags assert --check" is executed
    Then the pre-flight assertion in "roles/sway/tasks/assert_config.yml" fails before any configuration changes

  Scenario: Role argument specification documents all new Tier 2 defaults
    When "roles/sway/meta/argument_specs.yml" is inspected
    Then options "sway_journald_logging" (bool, default true), "sway_journald_identifier" (str, default "sway"), and "sway_debug_logging" (bool, default false) are defined

  Scenario: Idempotency, syntax, lint, and modularity budgets pass
    Given the updated "roles/sway" files are in place
    When "ansible-playbook playbooks/workstation.yml --syntax-check", "ansible-playbook local.yml --syntax-check", "ansible-playbook playbooks/workstation.yml --tags assert --check", and "ansible-lint" are executed
    Then all checks exit with code 0
    And a second run of the greetd configuration task against the testbed produces changed=0
    And every modified task file in "roles/sway/tasks/" has <= 100 lines, <= 10 tasks, <= 5 lines of operational logic per task, and <= 4 module arguments per task
```

---

## 8. Determined Task Breakdown

1. **[Phase 2 — Implement]** Add `sway_journald_logging`, `sway_journald_identifier`, `sway_debug_logging`, and updated `sway_greetd_command` expression to `roles/sway/defaults/main.yml`.
2. **[Phase 2 — Implement]** Document `sway_journald_logging`, `sway_journald_identifier`, `sway_debug_logging`, and updated `sway_greetd_command` default in `roles/sway/meta/argument_specs.yml`.
3. **[Phase 2 — Implement]** Update `roles/sway/templates/etc/greetd/greetd-config.toml.j2` to escape backslashes and double quotes in `sway_greetd_command` for guaranteed TOML validity.
4. **[Phase 2 — Implement]** Update the Tier 2 Role Variables table in `roles/sway/README.md` with the three new variables and updated `sway_greetd_command` description.
5. **[Phase 3 — Clean]** Audit all modified `roles/sway/tasks/*.yml` files against Sandi Metz modularity budgets (`<= 100` lines, `<= 10` tasks, `<= 5` operational lines/task, `<= 4` module args/task).
6. **[Phase 4 — Harden]** Add fail-fast assertions for `sway_journald_logging`, `sway_debug_logging`, `sway_journald_identifier`, and `sway_greetd_command` in `roles/sway/tasks/assert_config.yml` and verify idempotency/quoting safety.
7. **[Phase 5 — QA]** Run `ansible-playbook playbooks/workstation.yml --syntax-check`, `ansible-playbook local.yml --syntax-check`, `ansible-playbook playbooks/workstation.yml --tags assert --check`, `ansible-lint`, and Jinja2/TOML rendering checks across all 4 flag combinations.
8. **[Phase 6 — Architect]** Audit Tier 1/Tier 2 variable scoping, pattern compliance, and blast radius (including noting `playbooks/tasks/desktop/dm_configure.yml`).
