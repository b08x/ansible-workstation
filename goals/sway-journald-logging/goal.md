# Send Sway Logs to systemd-journald

Configure `roles/sway` so that Sway (and `swayfx`) sessions launched via `greetd`/`tuigreet` pipe their standard output and standard error directly to `systemd-journald` using `systemd-cat`, with parameterized Tier 2 role defaults for enabling journald logging, setting the syslog identifier, and toggling `--debug` verbosity.

Use the approved [facts](facts.md) as the shared understanding and the reviewed [implementation plan](plan.md) as the execution plan.

The goal is complete when `roles/sway` passes all syntax, assertion, lint, and modularity checks, and all accepted facts are verified.
