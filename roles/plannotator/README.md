# Ansible Role: plannotator

Installs the [Plannotator](https://github.com/backnotprop/plannotator) binary system-wide, configures `~/.plannotator/config.json` and environment exports, non-destructively merges hooks into detected coding agent configs (`claude_code`, `opencode`, `codex`, `gemini_cli`), and optionally installs the `plannotator/herdr-annotate` bridge plugin.

## Requirements

- Supported OS: Linux (`x86_64`, `aarch64`) or macOS (`Darwin` `x86_64`, `arm64`).
- Tier 1 SSOT variable `user.name` must be defined.
- Privilege escalation (`become: true`) for installing the binary into `plannotator_install_dir`.

## Role Variables

| Variable | Default | Description |
|---|---|---|
| `plannotator_enabled` | `true` | Master toggle for the `plannotator` role |
| `plannotator_assert_enabled` | `true` | Enable pre-flight assertions (`tasks/assert.yml`) |
| `plannotator_version` | `"latest"` | Version to install (`"latest"` or pinned semver e.g. `"0.29.21"`) |
| `plannotator_install_dir` | `"/usr/local/bin"` | Target directory for the `plannotator` binary |
| `plannotator_force_install` | `false` | Force re-download even when binary exists |
| `plannotator_config` | `{"claudeCodeMod": true}` | JSON config written to `~/.plannotator/config.json` |
| `plannotator_env` | `PLANNOTATOR_*` dict | Environment variables exported via `environment.d` / shell profile |
| `plannotator_agents` | All 4 enabled | Per-agent toggles (`claude_code`, `opencode`, `codex`, `gemini_cli`) |
| `plannotator_herdr_bridge_enabled` | `true` | Install `plannotator/herdr-annotate` when `herdr` is installed |

## Dependencies

None (`roles/herdr` is optional; bridge installation skips cleanly if `herdr` is absent).

## Example Playbook

```yaml
- name: Provision Plannotator
  hosts: workstations
  roles:
    - role: plannotator
      tags: ["plannotator", "ai-review"]
```

## License

MIT
