# `roles/cis`

CIS L2 hardening baseline for RedHat-family workstations: auditd, sshd, system crypto policy, umask and PAM limits, core dump prevention, and security baseline packages. The role replaced the hardening surface of the dissolved `common` role.

## Invocation

The role runs as part of base provisioning:

- [`playbooks/base.yml`](../../playbooks/base.yml) — `roles: - role: cis` tagged `["base", "cis", "system"]`. Imported by [`playbooks/workstation.yml`](../../playbooks/workstation.yml) as the "Base System Provisioning and CIS Hardening" play.
- [`local.yml`](../../local.yml) (Play 1) — invoked via `include_role` tagged `["base", "cis", "system", "assert"]`.

Run only the CIS hardening surface:

```bash
ansible-playbook playbooks/workstation.yml --tags "cis"
```

Run the pre-flight assertions alone, without mutating:

```bash
ansible-playbook playbooks/workstation.yml --tags "assert" --check
```

## Assert Gate

`tasks/assert.yml` runs first, gated by `cis_assert_enabled | default(true) | bool` and tagged `["cis", "assert", "always"]`. It fails fast unless:

- the host is RedHat-family (Fedora, AlmaLinux, Rocky, RedHat, CentOS),
- the package manager is `dnf` or `dnf5`,
- `systemd` is the active init manager (skipped when `cis_allow_containers` is `true` or the host itself is a container),
- the effective user is root (`id -u == 0`, registered as `_cis_effective_uid`),
- `cis_profile` is `workstation` or `server` and `cis_level` is `1` or `2`,
- every `cis_*` boolean gate is a boolean.

## Hardening Surfaces

| Surface | Tasks | What it does |
| --- | --- | --- |
| Packages | `packages.yml` | Installs `cis_distro_packages` (`audit`, `openssh-server`, `policycoreutils-python-utils`) from `vars/{{ ansible_distribution }}.yml` via `first_found` (Fedora and EL ship the same list; no COPR is managed by this role). |
| auditd (CIS L2) | `auditd.yml` | Templates `/etc/audit/auditd.conf` (bounded 32 MB × 16 logs = 512 MB rotation cap) and `/etc/audit/rules.d/30-workstation-cis.rules` (identity, sudoers, module, time-change watches with desktop syscall noise filtering; appends `-e 2` when `cis_auditd_rules_immutable` is `true`). Enables and starts `auditd`. Runs only when `cis_level >= 2`. |
| sshd | `sshd.yml` | Deploys `/etc/ssh/sshd_config.d/50-workstation-cis.conf` (`PermitRootLogin`, `ClientAliveInterval`, `ClientAliveCountMax`, `MaxAuthTries`), enables and starts `sshd`, notifies the `restart sshd` handler. |
| Crypto policy | `crypto.yml` | Queries `update-crypto-policies --show` and sets the policy only when it differs (`update-crypto-policies --set {{ cis_crypto_policy }}`). |
| Limits & umask | `limits.yml` | Deploys `/etc/profile.d/50-workstation-umask.sh` (default `umask 027`) and `/etc/security/limits.d/50-coredump-cis.conf` (`* hard core 0`). |

All deployed files set `backup: true`. Audit config changes notify `flag reboot required`, which touches `/var/run/reboot-required`; the role flushes handlers before exiting. Service management tasks are skipped on `docker`/`podman`/`container` virtualization types.

## Role Variables

Defaults from [`defaults/main.yml`](defaults/main.yml):

| Variable | Default | Description |
| --- | --- | --- |
| `cis_assert_enabled` | `true` | Run pre-flight assertions. |
| `cis_allow_containers` | `false` | Permit execution inside container guests (skips the systemd init assertion). |
| `cis_profile` | `"workstation"` | CIS profile: `workstation` or `server`. |
| `cis_level` | `2` | CIS benchmark level (`1` or `2`; auditd hardening requires `>= 2`). |
| `cis_packages_enabled` | `true` | Install the security baseline packages. |
| `cis_hardening_enabled` | `true` | Master gate for all hardening task groups. |
| `cis_hardening_auditd_enabled` | `true` | Gate the auditd hardening tasks. |
| `cis_hardening_sshd_enabled` | `true` | Gate the sshd hardening tasks. |
| `cis_hardening_crypto_enabled` | `true` | Gate the crypto policy tasks. |
| `cis_hardening_limits_enabled` | `true` | Gate the umask and limits tasks. |
| `cis_auditd_max_log_file` | `32` | `max_log_file` in `/etc/audit/auditd.conf` (MB). |
| `cis_auditd_num_logs` | `16` | `num_logs` — number of rotated audit logs. |
| `cis_auditd_space_left` | `75` | `space_left` threshold (MB). |
| `cis_auditd_admin_space_left` | `50` | `admin_space_left` threshold (MB). |
| `cis_auditd_rules_immutable` | `false` | Append `-e 2` to make the audit rules immutable. |
| `cis_sshd_permit_root_login` | `"no"` | `PermitRootLogin` in the sshd drop-in. |
| `cis_sshd_client_alive_interval` | `300` | `ClientAliveInterval` in seconds. |
| `cis_sshd_client_alive_count_max` | `3` | `ClientAliveCountMax`. |
| `cis_sshd_max_auth_tries` | `4` | `MaxAuthTries`. |
| `cis_crypto_policy` | `"DEFAULT"` | System-wide crypto policy applied via `update-crypto-policies`. |
| `cis_enforce_umask` | `true` | Deploy the default umask profile script. |
| `cis_default_umask` | `"027"` | Default umask written to `/etc/profile.d/50-workstation-umask.sh`. |
| `cis_disable_coredumps` | `true` | Deploy the core dump prevention limits file. |

## Notes

- Requires root (`become: true`); every deployed file is written in root context.
- Supports Fedora and EL 9/10 (`meta/main.yml`); requires `ansible-core >= 2.15`.
- Standalone assertion runs are supported via `--tags assert` or `tasks_from: assert.yml`.

## License

MIT (`meta/main.yml`)
