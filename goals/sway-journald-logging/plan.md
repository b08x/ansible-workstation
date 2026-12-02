# Implementation Plan: Send Sway Logs to systemd-journald

## Scope
- `roles/sway/defaults/main.yml`
- `roles/sway/meta/argument_specs.yml`
- `roles/sway/tasks/assert.yml` (or `roles/sway/tasks/assert_config.yml`)
- `roles/sway/templates/etc/greetd/greetd-config.toml.j2` (if needed, or `sway_greetd_command` / `greetd.yml`)
- `roles/sway/README.md` (if role variables table is documented there)

## Execution Phases
1. **Phase 1 (Spec)**: `ansible-specifier` produces design, variable schema, Gherkin acceptance criteria, and task breakdown from `goals/sway-journald-logging/facts.md`.
2. **Checkpoint**: User approves design and task breakdown.
3. **Phase 2 (Implement)**: `ansible-implementer` implements Tier 2 defaults, argument specs, and `sway_greetd_command` / `greetd` integration.
4. **Phase 3 (Clean)**: `ansible-cleaner` enforces Sandi Metz modularity budgets (`<= 100` lines, `<= 10` tasks, `<= 4` module args).
5. **Phase 4 (Harden)**: `ansible-hardener` adds/verifies pre-flight assertions for the new variables and checks idempotency/security.
6. **Phase 5 (QA)**: `ansible-qa` runs `--syntax-check`, `--tags assert --check`, `ansible-lint`, and template rendering verification.
7. **Phase 6 (Architect)**: `ansible-architect` audits pattern compliance, Tier 1/Tier 2 variable scoping, and blast radius.
