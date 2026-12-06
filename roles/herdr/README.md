# Ansible Role: herdr

Installs the [Herdr](https://herdr.dev) terminal multiplexer binary system-wide and manages `~/.config/herdr/config.toml` for the primary workstation user (`user.name`).

## Requirements

- Supported OS: Linux (`x86_64`, `aarch64`) or macOS (`Darwin` `x86_64`, `arm64`).
- Tier 1 SSOT variable `user.name` must be defined.
- Privilege escalation (`become: true`) for installing the binary into `herdr_install_dir`.

## Role Variables

| Variable | Default | Description |
|---|---|---|
| `herdr_enabled` | `true` | Master toggle for the `herdr` role |
| `herdr_assert_enabled` | `true` | Enable pre-flight assertions (`tasks/assert.yml`) |
| `herdr_version` | `"latest"` | Version to install (`"latest"` or pinned semver e.g. `"0.9.5"`) |
| `herdr_install_dir` | `"/usr/local/bin"` | Target directory for the `herdr` binary |
| `herdr_force_install` | `false` | Force re-download even when binary exists |
| `herdr_config` | *(see `defaults/main.yml`)* | Structured dictionary rendered to `~/.config/herdr/config.toml` |

## Dependencies

None.

## Example Playbook

```yaml
- name: Provision Herdr
  hosts: workstations
  roles:
    - role: herdr
      tags: ["herdr", "ai-review"]
```

## License

MIT
