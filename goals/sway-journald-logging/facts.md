# Facts

- Sway is launched via `greetd` + `tuigreet` using `sway_greetd_command` rendered into `/etc/greetd/config.toml` by `roles/sway/templates/etc/greetd/greetd-config.toml.j2`.
- When `sway_journald_logging` is `true` (default), `tuigreet --cmd` wraps `sway` with `systemd-cat --identifier={{ sway_journald_identifier }}` so all Sway and `wlroots` stdout/stderr logs are captured in `systemd-journald` (queryable via `journalctl -t <identifier>`).
- `sway_journald_logging` (bool, default `true`), `sway_journald_identifier` (str, default `"sway"`), and `sway_debug_logging` (bool, default `false`) are parameterized as Tier 2 role defaults in `roles/sway/defaults/main.yml` and documented in `roles/sway/meta/argument_specs.yml`.
- When `sway_debug_logging` is `true`, the Sway launch command includes `--debug` (`-d`); by default (`false`), standard logging verbosity is used.
- `roles/sway/tasks/assert.yml` (or `assert_config.yml`) validates that `sway_journald_logging` and `sway_debug_logging` are booleans and `sway_journald_identifier` is a non-empty string when journald logging is enabled.
